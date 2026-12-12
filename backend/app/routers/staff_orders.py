from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db, require_role
from app.core.errors import AppException
from app.models.order import Order
from app.models.order_status_history import OrderStatusHistory
from app.models.invoice import Invoice
from app.models.table import Table
from app.models.staff_user import StaffUser
from app.schemas.order import OrderOut, OrderItemOut, StatusHistoryOut, StatusUpdateIn
from app.schemas.common import Paginated
from app.services import order_service
from app.services.ws_manager import ws_manager
from app.utils.enums import OrderStatus
from app.utils.money import money_str

router = APIRouter(prefix="/api/v1/admin", tags=["staff-orders"])

async def _order_full(db, order_id, with_history=True):
    o = await db.get(Order, order_id)
    if not o: raise AppException(404, "NOT_FOUND", "Order not found")
    table = await db.get(Table, o.table_id)
    inv = (await db.execute(select(Invoice).where(Invoice.order_id == o.id))).scalar_one_or_none()
    hist = None
    if with_history:
        hist = (await db.execute(
            select(OrderStatusHistory).where(OrderStatusHistory.order_id == o.id).order_by(OrderStatusHistory.changed_at)
        )).scalars().all()
    return OrderOut(
        id=o.id, public_id=o.public_id, table_no=table.table_no if table else 0,
        session_id=o.session_id, status=o.status,
        items=[OrderItemOut(id=i.id, menu_item_id=i.menu_item_id, name=i.name_snapshot,
                            price=money_str(i.price_snapshot), quantity=i.quantity, note=i.note,
                            line_total=money_str(i.line_total)) for i in o.items],
        subtotal=money_str(o.subtotal), tax_percent=money_str(o.tax_percent), tax=money_str(o.tax),
        service_charge_percent=money_str(o.service_charge_percent), service_charge=money_str(o.service_charge),
        total=money_str(o.total), created_at=o.created_at.isoformat(), updated_at=o.updated_at.isoformat(),
        invoice_no=inv.invoice_no if inv else None,
        status_history=[StatusHistoryOut(from_status=h.from_status, to_status=h.to_status,
                                          changed_by_staff_id=h.changed_by_staff_id,
                                          changed_at=h.changed_at.isoformat()) for h in (hist or [])] if hist else None,
    )

@router.get("/orders", response_model=Paginated[OrderOut])
async def list_orders(
    status: str | None = None, table_no: int | None = None,
    date_from: str | None = None, date_to: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    user: StaffUser = Depends(require_role("admin", "kitchen")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Order).order_by(Order.created_at.desc())
    if status:
        statuses = [s.strip() for s in status.split(",")]
        q = q.where(Order.status.in_(statuses))
    if table_no:
        t = (await db.execute(select(Table).where(Table.table_no == table_no))).scalar_one_or_none()
        if t: q = q.where(Order.table_id == t.id)
    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar() or 0
    q = q.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(q)).scalars().all()
    items = [await _order_full(db, r.id, with_history=False) for r in rows]
    return Paginated[OrderOut](items=items, total=total, page=page, page_size=page_size)

@router.get("/orders/{order_id}", response_model=OrderOut)
async def get_order(order_id: int,
                    user: StaffUser = Depends(require_role("admin", "kitchen")),
                    db: AsyncSession = Depends(get_db)):
    return await _order_full(db, order_id)

@router.patch("/orders/{order_id}/status", response_model=OrderOut)
async def update_status(order_id: int, body: StatusUpdateIn,
                        user: StaffUser = Depends(require_role("admin", "kitchen")),
                        db: AsyncSession = Depends(get_db)):
    o = await db.get(Order, order_id)
    if not o: raise AppException(404, "NOT_FOUND", "Order not found")
    try: new_status = OrderStatus(body.status)
    except ValueError: raise AppException(422, "VALIDATION_ERROR", "Invalid status",
                                         {"fields": [{"field": "status", "message": "invalid"}]})
    o = await order_service.transition(db, o, new_status, user.id)
    out = await _order_full(db, o.id)
    await ws_manager.broadcast({"event": "order.updated", "data": out.model_dump()})
    return out