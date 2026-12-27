"""Verify possession of the browser key on each student request."""

import hashlib
import re
from datetime import timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from .models import DeviceProof, now

WINDOW = 120
HEADER = re.compile(r"(04[0-9a-f]{128})\.([0-9]{10})\.([0-9a-f]{32})\.([0-9a-f]{128})")


async def request_body(request: Request) -> bytes:
    # Only administrators can upload multipart forms. Leave their streams alone.
    if request.headers.get("content-type", "").lower().startswith("multipart/"):
        return b""
    return await request.body()


def verify_browser(db, request, user_id, content: bytes, *, login=False):
    """The nonce and digest are committed with the login or authorization check."""
    header = request.headers.get("x-recall-proof", "")
    match = HEADER.fullmatch(header)
    if not match:
        if login:
            raise HTTPException(
                400, "无法保存设备密钥，请使用支持 HTTPS 的普通浏览器并允许站点存储。"
            )
        raise HTTPException(401, "缺少设备密钥，请重新登录")
    point, stamp, nonce, signature = match.groups()
    instant = now()
    if abs(instant.timestamp() - int(stamp)) > WINDOW:
        raise HTTPException(401, "设备验证超时，请刷新页面重试")

    path = request.scope["raw_path"].decode("ascii")
    if request.url.query:
        path += "?" + request.url.query
    # Login signs the name and registration signs the code. Never sign passwords.
    digest = hashlib.sha256(content).hexdigest()
    message = "\n".join(("RECALL-1", stamp, nonce, request.method, path, digest)).encode()
    try:
        key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), bytes.fromhex(point))
        # Web Crypto returns a pair of fixed-width integers. cryptography expects DER.
        der = encode_dss_signature(int(signature[:64], 16), int(signature[64:], 16))
        key.verify(der, message, ec.ECDSA(hashes.SHA256()))
    except (ValueError, InvalidSignature):
        raise HTTPException(401, "设备签名无效，请重新登录") from None

    used = hashlib.sha256(bytes.fromhex(point + nonce)).hexdigest()
    db.execute(delete(DeviceProof).where(DeviceProof.expires < instant))
    first_use = db.scalar(
        insert(DeviceProof)
        .values(digest=used, expires=instant + timedelta(seconds=2 * WINDOW + 1))
        .on_conflict_do_nothing()
        .returning(DeviceProof.digest)
    )
    if not first_use:
        raise HTTPException(401, "设备签名已使用，请重试")
    return "p256:" + hashlib.sha256(f"{user_id}:{point}".encode()).hexdigest()
