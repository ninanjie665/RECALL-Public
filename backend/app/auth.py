import hashlib
import os
import secrets
from datetime import timedelta
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from .db import database
from .device_proof import request_body, verify_browser
from .models import (
    Config,
    Device,
    Invitation,
    Login,
    Membership,
    Question,
    Source,
    Subject,
    TextTranslation,
    User,
    now,
)

router = APIRouter()
SESSION_COOKIE = os.getenv("SESSION_COOKIE", "recall")
DB = Annotated[Session, Depends(database)]
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())


def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def check(ok, msg="未找到记录", code=404):
    if not ok:
        raise HTTPException(code, msg)
    return ok


def current(db: DB, request: Request, content: Annotated[bytes, Depends(request_body)]):
    row = db.execute(
        select(User, Login.device_id)
        .join(Login, Login.user_id == User.id)
        .where(
            Login.digest == token_digest(request.cookies.get(SESSION_COOKIE, "")),
            Login.expires > now(),
            User.active,
        )
    ).first()
    u, device_id = check(row, "请先登录", 401)
    if u.role != "admin":
        digest = verify_browser(db, request, u.id, content)
        check(
            device_id
            and db.scalar(
                select(Device.id).where(
                    Device.id == device_id,
                    Device.user_id == u.id,
                    Device.digest == digest,
                    Device.state == "approved",
                )
            ),
            "设备授权已失效，请重新登录",
            401,
        )
        # Reserve this nonce before entering a handler, even for read-only routes.
        db.commit()
    return u


Member = Annotated[User, Depends(current)]


def admin(user: Member):
    check(user.role == "admin", "仅管理员可操作", 403)
    return user


Admin = Annotated[User, Depends(admin)]


def profile(u):
    return dict(
        id=u.id,
        username=u.username,
        nickname=u.nickname,
        role=u.role,
        active=u.active,
        quota=u.quota,
        recent=u.recent,
    )


class NamedAccount(BaseModel):
    username: str = Field(min_length=1, max_length=48, pattern=r"^[\w.-]+$")


class Credentials(NamedAccount):
    password: str = Field(min_length=8, max_length=128)


class Account(Credentials):
    # Ordinary accounts can only be created by redeeming an invitation.
    role: Literal["admin"]


class Update(BaseModel):
    nickname: str | None = Field(None, max_length=48)
    active: bool
    quota: int = Field(ge=0, le=100000)
    password: str | None = Field(None, min_length=8, max_length=128)


class Course(BaseModel):
    model_config = {"str_strip_whitespace": True}
    icon: int = Field(1, ge=1, le=8)
    restricted: bool = False
    user_ids: list[int] = Field(default_factory=list)
    name: str = Field(min_length=1, max_length=80)
    english: str = Field(min_length=1, max_length=100)
    language: Literal["zh", "en", "both"]


def bootstrap(db):
    if not db.get(Config, 1):
        db.add(Config(id=1))
    if not db.scalar(select(User)):
        cred = Credentials(username="admin", password=os.environ["ADMIN_PASSWORD"])
        u = User(username="admin", password=hasher.hash(cred.password), role="admin", quota=200)
        db.add(u)
        db.flush()
        for sid in db.scalars(select(Subject.id).where(~Subject.archived)):
            db.add(Membership(user_id=u.id, subject_id=sid, enrolled=True))
    db.commit()


def set_token(response, name, value, days):
    response.set_cookie(
        name,
        value,
        max_age=days * 86400,
        httponly=True,
        samesite="strict",
        secure=os.getenv("COOKIE_SECURE", "true").lower() == "true",
    )


def browser_label(agent):
    # The label is informational only. Authentication uses the browser key.
    platforms = {
        "iPhone": "iPhone",
        "iPad": "iPad",
        "Android": "Android",
        "Windows": "Windows",
        "Macintosh": "macOS",
        "Linux": "Linux",
    }
    browsers = {
        "MicroMessenger/": "微信",
        "Edg": "Edge",
        "OPR/": "Opera",
        "SamsungBrowser/": "Samsung Internet",
        "Firefox/": "Firefox",
        "FxiOS/": "Firefox",
        "CriOS/": "Chrome",
        "Chrome/": "Chrome",
        "Safari/": "Safari",
    }
    platform = next((v for k, v in platforms.items() if k in agent), "未知系统")
    browser = next((v for k, v in browsers.items() if k in agent), "其他浏览器")
    return f"{platform} / {browser}"


def login_device(db, user, request, *, invite_code=None):
    content = (invite_code or user.username).encode()
    digest = verify_browser(db, request, user.id, content, login=True)
    device = db.scalar(select(Device).where(Device.user_id == user.id, Device.digest == digest))
    if not device:
        device = Device(
            user_id=user.id,
            digest=digest,
            code=secrets.token_hex(5).upper(),
            label=browser_label(request.headers.get("user-agent", "")),
        )
        db.add(device)
        db.flush()
    return device


@router.post("/login")
def login(body: Credentials, db: DB, request: Request, response: Response):
    u = db.scalar(select(User).where(User.username == body.username))
    encoded = u.password if u else dummy
    try:
        hasher.verify(encoded, body.password)
    except VerificationError:
        raise HTTPException(401, "账号或密码错误") from None
    check(u and u.active, "账号不可用", 401)
    # Serialize login, account changes and approval decisions for this account.
    db.refresh(u, with_for_update=True)
    check(u.active and u.password == encoded, "账号已更新，请重新登录", 401)
    previous = token_digest(request.cookies.get(SESSION_COOKIE, ""))
    db.execute(delete(Login).where((Login.expires < now()) | (Login.digest == previous)))
    device_id = None
    if u.role != "admin":
        device = login_device(db, u, request)
        if device.state != "approved":
            db.commit()
            response.delete_cookie(SESSION_COOKIE)
            response.status_code = 202 if device.state == "pending" else 403
            return {
                "status": device.state,
                "code": device.code,
                "label": device.label,
                "detail": f"此设备尚未获准登录，请联系管理员核对申请码 {device.code}。",
            }
        device.last_login = now()
        device_id = device.id
    return start_session(db, response, u, device_id)


def start_session(db, response, u, device_id):
    token = secrets.token_urlsafe(32)
    db.add(
        Login(
            user_id=u.id,
            device_id=device_id,
            digest=token_digest(token),
            expires=now() + timedelta(days=7),
        )
    )
    db.commit()
    set_token(response, SESSION_COOKIE, token, 7)
    return profile(u)


@router.post("/logout")
def logout(db: DB, request: Request, response: Response, user: Member):
    db.execute(delete(Login).where(Login.digest == token_digest(request.cookies[SESSION_COOKIE])))
    db.commit()
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user: Member):
    return profile(user)


@router.get("/admin/users")
def users(db: DB, user: Admin):
    return [profile(u) for u in db.scalars(select(User).order_by(User.id))]


def reserve_name(db, username):
    # Serialize competing administrators for this name, even before a user exists.
    db.execute(text("SELECT pg_advisory_xact_lock(73261, hashtext(:name))"), {"name": username})
    check(not db.scalar(select(User.id).where(User.username == username)), "用户名已被使用", 409)
    pending = db.scalar(
        select(Invitation.id).where(
            Invitation.username == username,
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
            Invitation.expires > now(),
        )
    )
    check(not pending, "这个名字已有有效邀请，请先撤销旧邀请", 409)


@router.post("/admin/users")
def add_account(body: Account, db: DB, user: Admin):
    reserve_name(db, body.username)
    u = User(username=body.username, role=body.role, password=hasher.hash(body.password))
    db.add(u)
    db.commit()
    return profile(u)


@router.put("/admin/users/{uid}")
def update_account(uid: int, body: Update, db: DB, user: Admin):
    u = check(db.get(User, uid, with_for_update=True))
    check(user.id != uid or body.active, "不能停用当前账号", 400)
    if "nickname" in body.model_fields_set:
        u.nickname = (body.nickname or "").strip() or None
    u.active, u.quota = body.active, body.quota
    if body.password:
        u.password = hasher.hash(body.password)
    if not u.active or body.password:
        db.execute(delete(Login).where(Login.user_id == uid))
    db.commit()
    return profile(u)


def allowed(user):
    query = select(Subject.id).where(~Subject.archived)
    if user.role != "admin":
        query = query.where(
            ~Subject.restricted
            | Subject.id.in_(select(Membership.subject_id).filter_by(user_id=user.id, granted=True))
        )
    return query


def access(db, user, sid):
    return check(db.scalar(allowed(user).where(Subject.id == sid)), "课程不可用或没有访问权限", 403)


def course_data(s):
    return dict(id=s.id, name=s.name, english=s.english, language=s.language, icon=s.icon)


@router.get("/catalog")
def catalog(db: DB, user: Member):
    return [
        course_data(s)
        for s in db.scalars(
            select(Subject).where(Subject.id.in_(allowed(user))).order_by(Subject.id)
        )
    ]


@router.get("/subjects")
def subjects(db: DB, user: Member):
    ids = select(Membership.subject_id).filter_by(user_id=user.id, enrolled=True)
    return [
        course_data(s)
        for s in db.scalars(
            select(Subject)
            .where(Subject.id.in_(allowed(user)), Subject.id.in_(ids))
            .order_by(Subject.id)
        )
    ]


@router.put("/subjects/{sid}/enrollment")
def enroll(sid: int, db: DB, user: Member, added: bool = True):
    access(db, user, sid)
    row = db.get(Membership, (sid, user.id))
    if not row:
        row = Membership(user_id=user.id, subject_id=sid)
        db.add(row)
    row.enrolled = added
    if not added and user.recent == sid:
        user.recent = None
    db.commit()
    return {"added": added}


@router.post("/subjects/{sid}/visit")
def visit(sid: int, db: DB, user: Member):
    access(db, user, sid)
    user.recent = sid
    db.commit()
    return {"recent": sid}


@router.get("/admin/subjects")
def all_subjects(db: DB, user: Admin):
    from collections import Counter

    from sqlalchemy import func

    from .review import signature

    grants = {}
    for m in db.scalars(select(Membership).where(Membership.granted)):
        grants.setdefault(m.subject_id, []).append(m.user_id)

    def counts(table, *filters):
        return dict(
            db.execute(
                select(table.subject_id, func.count()).where(*filters).group_by(table.subject_id)
            ).all()
        )

    files = counts(Source, Source.current, ~Source.deleted)
    lines = counts(TextTranslation)
    translated = Counter(
        q.subject_id
        for q in db.scalars(
            select(Question).where(Question.active, Question.translation.isnot(None))
        )
        if q.translation.get("signature") == signature(q.body)
    )
    return [
        dict(
            **course_data(s),
            restricted=s.restricted,
            user_ids=grants.get(s.id, []),
            files=files.get(s.id, 0),
            translated=translated.get(s.id, 0),
            lines=lines.get(s.id, 0),
        )
        for s in db.scalars(select(Subject).where(~Subject.archived).order_by(Subject.id))
    ]


def save_course(db, body, s):
    for k, v in body.model_dump(exclude={"user_ids"}, exclude_unset=s.id is not None).items():
        setattr(s, k, v)
    db.add(s)
    db.flush()
    if "user_ids" in body.model_fields_set or not s.restricted:
        ids = set(body.user_ids) if s.restricted else set()
        check(
            ids == set(db.scalars(select(User.id).where(User.id.in_(ids)))), "指定用户不存在", 422
        )
        for m in db.scalars(select(Membership).filter_by(subject_id=s.id)):
            m.granted = m.user_id in ids
            ids.discard(m.user_id)
        for uid in ids:
            db.add(Membership(subject_id=s.id, user_id=uid, granted=True))
    db.commit()
    return course_data(s)


@router.post("/admin/subjects", status_code=201)
def create_course(body: Course, db: DB, user: Admin):
    return save_course(db, body, Subject())


@router.put("/admin/subjects/{sid}")
def update_course(sid: int, body: Course, db: DB, user: Admin):
    access(db, user, sid)
    return save_course(db, body, db.get(Subject, sid))


@router.delete("/admin/subjects/{sid}")
def delete_course(sid: int, db: DB, user: Admin):
    access(db, user, sid)
    s = db.get(Subject, sid)
    s.archived = True
    s.name = f"[归档 {sid}] " + s.name[:55]
    db.commit()
    return {"archived": True}
