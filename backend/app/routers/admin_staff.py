from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db, require_role, get_staff_context, StaffContext
from app.core.errors import AppException
from app.core.security import hash_password
from app.models.staff_user import StaffUser
from app.models.staff_session import StaffSession
from app.schemas.admin import StaffIn, StaffPatch, StaffAdminOut
from sqlalchemy.exc import IntegrityError
from sqlalchemy import delete
from app.services import auth_service

router = APIRouter(prefix="/api/v1/admin/staff", tags=["admin-staff"],
                   dependencies=[Depends(require_role("admin"))])

def _out(u: StaffUser) -> StaffAdminOut:
    return StaffAdminOut(id=u.id, username=u.username, role=u.role, is_active=u.is_active)

@router.get("", response_model=list[StaffAdminOut])
async def list_staff(db: AsyncSession = Depends(get_db)):
    r = await db.execute(select(StaffUser).order_by(StaffUser.id))
    return [_out(u) for u in r.scalars().all()]

@router.post("", response_model=StaffAdminOut, status_code=201)
async def create_staff(body: StaffIn, db: AsyncSession = Depends(get_db)):
    u = StaffUser(username=body.username.lower(), password_hash=hash_password(body.password),
                  role=body.role, is_active=True)
    db.add(u)
    try: await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppException(409, "USERNAME_TAKEN", "Username already exists")
    await db.refresh(u)
    return _out(u)


@router.patch("/{uid}", response_model=StaffAdminOut)
async def patch_staff(
    uid: int,
    body: StaffPatch,
    ctx: StaffContext = Depends(get_staff_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.user.role != "admin":
        raise AppException(403, "FORBIDDEN", "Admin only")

    u = await db.get(StaffUser, uid)
    if not u:
        raise AppException(404, "NOT_FOUND", "Not found")

    data = body.model_dump(exclude_unset=True)

    # Self lockout protection
    if uid == ctx.user.id and (
        data.get("is_active") is False or (data.get("role") and data["role"] != "admin")
    ):
        raise AppException(400, "FORBIDDEN", "Cannot disable or demote yourself")

    # Last-admin protection
    if data.get("role") == "kitchen" or data.get("is_active") is False:
        if u.role == "admin":
            n = (await db.execute(
                select(func.count()).select_from(StaffUser).where(
                    StaffUser.role == "admin",
                    StaffUser.is_active == True,
                    StaffUser.id != uid,
                )
            )).scalar() or 0
            if n == 0:
                raise AppException(409, "LAST_ADMIN", "At least one admin must remain")

    # Password change → kill other devices, keep current
    if "password" in data:
        new_pw = data.pop("password")
        await auth_service.change_staff_password(
            db, staff=u, new_password=new_pw, current_jti=ctx.jti
        )

    if "role" in data:
        u.role = data.pop("role")

    if "is_active" in data:
        u.is_active = data.pop("is_active")
        if u.is_active is False:
            await auth_service.revoke_all_sessions(db, staff_id=uid)

    await db.commit()
    await db.refresh(u)
    return _out(u)