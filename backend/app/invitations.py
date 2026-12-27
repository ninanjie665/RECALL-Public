"""Single-use, administrator-named invitations. No account exists before redemption."""

import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from .auth import (
    DB,
    Admin,
    NamedAccount,
    check,
    hasher,
    login_device,
    reserve_name,
    start_session,
    token_digest,
)
from .models import Invitation, Login, User, now

router = APIRouter()
INVALID = "邀请无效、已使用或已过期，请联系管理员重新邀请。"


class Issue(NamedAccount):
    nickname: str | None = Field(None, max_length=48)
    model_config = ConfigDict(extra="forbid")
    role: Literal["admin", "student"] = "student"
    days: Literal[1, 3, 7, 30] = 7


class Code(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[0-9A-F]{32}$", min_length=32, max_length=32)


class Register(Code):
    password: str = Field(min_length=8, max_length=128)


def state(invite):
    if invite.used_at:
        return "used"
    if invite.revoked_at:
        return "revoked"
    return "expired" if invite.expires <= now() else "pending"


def describe(invite):
    return {
        "id": invite.id,
        "username": invite.username,
        "nickname": invite.nickname,
        "role": invite.role,
        "suffix": invite.suffix,
        "created": invite.created,
        "expires": invite.expires,
        "status": state(invite),
        "used_at": invite.used_at,
        "revoked_at": invite.revoked_at,
    }


@router.get("/admin/invitations")
def index(db: DB, admin: Admin):
    return [describe(i) for i in db.scalars(select(Invitation).order_by(Invitation.id.desc()))]


@router.post("/admin/invitations", status_code=201)
def issue(body: Issue, db: DB, admin: Admin):
    reserve_name(db, body.username)
    code = secrets.token_hex(16).upper()
    invite = Invitation(
        username=body.username,
        nickname=(body.nickname or "").strip() or None,
        created_by=admin.id,
        role=body.role,
        digest=token_digest(code),
        suffix=code[-6:],
        expires=now() + timedelta(days=body.days),
    )
    db.add(invite)
    db.commit()
    return {**describe(invite), "code": code}


@router.post("/admin/invitations/{invite_id}/revoke")
def revoke(invite_id: int, db: DB, admin: Admin):
    invite = check(db.get(Invitation, invite_id, with_for_update=True))
    check(state(invite) == "pending", "邀请状态已变更，请刷新后重试", 409)
    invite.revoked_at = now()
    db.commit()
    return describe(invite)


def find_pending(db, code, *, lock=False):
    stmt = select(Invitation).where(Invitation.digest == token_digest(code))
    invite = db.scalar(stmt.with_for_update() if lock else stmt)
    check(invite and state(invite) == "pending", INVALID, 410)
    return invite


@router.post("/invitations/preview")
def preview(body: Code, db: DB):
    invite = find_pending(db, body.code)
    return {
        "username": invite.username,
        "nickname": invite.nickname,
        "role": invite.role,
        "expires": invite.expires,
    }


@router.post("/register", status_code=201)
def register(body: Register, db: DB, request: Request, response: Response):
    # A registration link never silently replaces an existing login.
    session = request.cookies.get("recall")
    if session:
        logged_in = db.scalar(
            select(Login.id).where(Login.digest == token_digest(session), Login.expires > now())
        )
        check(not logged_in, "请先退出当前账号，再打开邀请链接。", 409)
    invite = find_pending(db, body.code, lock=True)
    user = User(
        username=invite.username,
        nickname=invite.nickname,
        role=invite.role,
        password=hasher.hash(body.password),
    )
    db.add(user)
    db.flush()
    if invite.role == "admin":
        check(invite.expires > now(), INVALID, 410)
        invite.used_by, invite.used_at = user.id, now()
        return start_session(db, response, user, None)
    device = login_device(db, user, request, invite_code=body.code)
    instant = now()
    check(instant < invite.expires, INVALID, 410)
    device.state, device.slot = "approved", 1
    device.decided_by, device.decided_at = invite.created_by, instant
    device.last_login = instant
    invite.used_by, invite.used_at = user.id, instant
    # One commit for account, invitation, key, and session. Any error rolls back all four.
    return start_session(db, response, user, device.id)
