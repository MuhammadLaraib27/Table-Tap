from datetime import datetime, date
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db, require_role
from app.core.config import settings
from app.models.order import Order
from app.models.order_item import OrderItem
from app.utils.money import money_str

router = APIRouter(prefix="/api/v1/admin/reports", tags=["admin-reports"],
                   dependencies=[Depends(require_role("admin"))])

@router.get("/daily")
async def daily_report(date_str: str | None = Query(None, alias="date"), db: AsyncSession = Depends(get_db)):
    tz = ZoneInfo(settings.TIMEZONE)
    if date_str:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
    else:
        d = datetime.now(tz).date()
    start = datetime.combine(d, datetime.min.time(), tzinfo=tz)
    end = datetime.combine(d, datetime.max.time(), tzinfo=tz)

    rows = (await db.execute(select(Order).where(Order.created_at >= start, Order.created_at <= end))).scalars().all()
    served = [o for o in rows if o.status != "cancelled"]
    cancelled = [o for o in rows if o.status == "cancelled"]

    from decimal import Decimal
    subtotal = sum((o.subtotal for o in served), Decimal("0.00"))
    tax = sum((o.tax for o in served), Decimal("0.00"))
    sc = sum((o.service_charge for o in served), Decimal("0.00"))
    total = sum((o.total for o in served), Decimal("0.00"))

    # top items
    if served:
        top = (await db.execute(
            select(OrderItem.name_snapshot, func.sum(OrderItem.quantity).label("qty"))
            .where(OrderItem.order_id.in_([o.id for o in served]))
            .group_by(OrderItem.name_snapshot).order_by(func.sum(OrderItem.quantity).desc()).limit(10)
        )).all()
    else:
        top = []

    return {
        "date": d.isoformat(),
        "order_count": len(served), "cancelled_count": len(cancelled),
        "subtotal": money_str(subtotal), "tax": money_str(tax),
        "service_charge": money_str(sc), "total": money_str(total),
        "top_items": [{"name": name, "quantity": int(qty)} for name, qty in top],
    }