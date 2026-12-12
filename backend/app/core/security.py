from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from app.core.config import settings

_hasher = PasswordHasher()

def hash_password(p: str) -> str:
    return _hasher.hash(p)

def verify_password(p: str, h: str) -> bool:
    try:
        return _hasher.verify(h, p)
    except (VerifyMismatchError, Exception):
        return False

def create_customer_token(*, table_id: int, table_no: int, sid: str) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.CUSTOMER_TOKEN_MINUTES)
    payload = {
        "role": "customer", "table_id": table_id, "table_no": table_no, "sid": sid,
        "iat": int(now.timestamp()), "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG), settings.CUSTOMER_TOKEN_MINUTES * 60

def create_staff_token(*, staff_id: int, role: str, jti: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"typ": "staff", "sub": str(staff_id), "role": role, "jti": jti, "iat": int(now.timestamp())},
        settings.JWT_SECRET, algorithm=settings.JWT_ALG,
    )

def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALG])