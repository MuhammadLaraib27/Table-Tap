import uuid
import secrets
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from time import time
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    verify_password, hash_password,
    create_customer_token, create_staff_token,
)
from app.core.errors import AppException
from app.models.staff_user import StaffUser
from app.models.staff_session import StaffSession
from app.models.table import Table


# ---------------------------------------------------------------- throttling
class LoginThrottle:
    """In-memory per-process login fail counter. V1.1 spec section 8.3."""

    def __init__(self, window_seconds: int = 60):
        self.window = window_seconds
        self._by_user_ip: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._by_user: dict[str, list[float]] = defaultdict(list)

    def _prune(self, lst: list[float]) -> list[float]:
        cutoff = time() - self.window
        return [t for t in lst if t > cutoff]

    def retry_after(self, ip: str, username: str) -> int | None:
        """Return seconds to wait, or None if allowed now."""
        uname = username.lower()

        key = (uname, ip)
        self._by_user_ip[key] = self._prune(self._by_user_ip[key])
        if len(self._by_user_ip[key]) >= 5:
            return max(1, int(self.window - (time() - self._by_user_ip[key][0])))

        self._by_user[uname] = self._prune(self._by_user[uname])
        if len(self._by_user[uname]) >= 20:
            return max(1, int(self.window - (time() - self._by_user[uname][0])))
        return None

    def record_failure(self, ip: str, username: str):
        now = time()
        self._by_user_ip[(username.lower(), ip)].append(now)
        self._by_user[username.lower()].append(now)

    def clear(self, ip: str, username: str):
        uname = username.lower()
        self._by_user_ip.pop((uname, ip), None)
        self._by_user.pop(uname, None)


login_throttle = LoginThrottle(window_seconds=60)


# ---------------------------------------------------------------- customer
async def create_customer_session(
    db: AsyncSession, *, table_no: int, sig: str, session_id: str | None
) -> dict:
    res = await db.execute(
        select(Table).where(Table.table_no == table_no, Table.is_active == True)
    )
    table = res.scalar_one_or_none()
    if not table or not secrets.compare_digest(table.sig, sig):
        raise AppException(401, "INVALID_QR", "This QR code is not valid")

    sid = session_id or str(uuid.uuid4())
    token, ttl = create_customer_token(
        table_id=table.id, table_no=table.table_no, sid=sid
    )
    return {"access_token": token, "session_id": sid,
            "table_no": table.table_no, "expires_in": ttl}


# ---------------------------------------------------------------- staff
async def _cleanup_stale_sessions(db: AsyncSession) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.STAFF_SESSION_IDLE_DAYS)
    await db.execute(delete(StaffSession).where(StaffSession.last_seen_at < cutoff))


async def login_staff(
    db: AsyncSession, *, username: str, password: str, ip: str, user_agent: str | None
) -> dict:
    uname = username.lower()

    wait = login_throttle.retry_after(ip, uname)
    if wait is not None:
        raise AppException(429, "RATE_LIMITED", "Too many login attempts",
                           {"retry_after_seconds": wait})

    res = await db.execute(select(StaffUser).where(StaffUser.username == uname))
    user = res.scalar_one_or_none()

    # Constant work regardless of user existence (timing side-channel)
    ok = verify_password(password, user.password_hash if user else "$argon2id$v=19$m=65536,t=3,p=4$" + "A" * 22 + "$" + "B" * 43)

    if not user or not user.is_active or not ok:
        login_throttle.record_failure(ip, uname)
        raise AppException(401, "INVALID_CREDENTIALS", "Invalid username or password")

    login_throttle.clear(ip, uname)
    await _cleanup_stale_sessions(db)

    sess = StaffSession(staff_id=user.id, user_agent=(user_agent or "")[:200])
    db.add(sess)
    await db.commit()
    await db.refresh(sess)

    token = create_staff_token(staff_id=user.id, role=user.role, jti=sess.id)
    return {"access_token": token, "role": user.role, "username": user.username}


async def logout_staff(db: AsyncSession, *, jti: str) -> None:
    await db.execute(delete(StaffSession).where(StaffSession.id == jti))
    await db.commit()


async def revoke_all_sessions(db: AsyncSession, *, staff_id: int) -> None:
    await db.execute(delete(StaffSession).where(StaffSession.staff_id == staff_id))
    await db.commit()


async def revoke_other_sessions(
    db: AsyncSession, *, staff_id: int, keep_jti: str
) -> None:
    await db.execute(
        delete(StaffSession).where(
            StaffSession.staff_id == staff_id, StaffSession.id != keep_jti
        )
    )
    await db.commit()


async def change_staff_password(
    db: AsyncSession, *, staff: StaffUser, new_password: str, current_jti: str
) -> None:
    staff.password_hash = hash_password(new_password)
    await db.commit()
    await revoke_other_sessions(db, staff_id=staff.id, keep_jti=current_jti)