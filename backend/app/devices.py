"""Administrator decisions for browser-bound student sessions."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import delete, select

from .auth import DB, Admin, check
from .models import DEVICE_LIMIT, Device, Login, User, now

router = APIRouter(prefix="/admin/devices")
SLOTS = range(1, DEVICE_LIMIT + 1)


class Decision(BaseModel):
    action: Literal["approve", "reject", "revoke", "restore"]


@router.get("")
def devices(db: DB, admin: Admin):
    rows = db.execute(
        select(Device, User.username, User.active)
        .join(User, Device.user_id == User.id)
        .where(User.role == "student")
        .order_by(Device.created.desc())
    )
    return {
        "limit": len(SLOTS),
        "devices": [
            dict(
                id=d.id,
                username=username,
                active=active,
                label=d.label,
                code=d.code,
                state=d.state,
                created=d.created,
                last_login=d.last_login,
                decided_at=d.decided_at,
            )
            for d, username, active in rows
        ],
    }


@router.post("/{device_id}")
def decide(device_id: int, body: Decision, db: DB, admin: Admin):
    # Contenders for a user's last slot must see all prior decisions before counting.
    uid = check(db.scalar(select(Device.user_id).where(Device.id == device_id)))
    user = check(db.get(User, uid, with_for_update=True))
    d = check(db.get(Device, device_id))
    check(user.role == "student" and d.user_id == uid, "设备与账号不匹配", 409)
    allowed = {
        "approve": ("pending",),
        "reject": ("pending",),
        "revoke": ("approved",),
        "restore": ("rejected", "revoked"),
    }
    check(d.state in allowed[body.action], "设备状态已变更，请刷新后重试", 409)
    if body.action in ("approve", "restore"):
        check(user.active, "账号已停用", 409)
        occupied = set(
            db.scalars(select(Device.slot).where(Device.user_id == uid, Device.state == "approved"))
        )
        d.slot = next((slot for slot in SLOTS if slot not in occupied), None)
        check(d.slot, f"该用户已绑定 {DEVICE_LIMIT} 台设备，请先解绑旧设备", 409)
        d.state = "approved"
    else:
        d.state = "revoked" if body.action == "revoke" else "rejected"
        d.slot = None
        db.execute(delete(Login).where(Login.device_id == device_id))
    d.decided_at = now()
    d.decided_by = admin.id
    db.commit()
    return {"state": d.state}
