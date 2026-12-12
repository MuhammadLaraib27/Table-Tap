import uuid, secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request, Header
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db, get_current_customer
from app.core.errors import AppException
from app.core.rate_limit import limiter, session_key
from app.core.security import create_customer_token
from app.models.table import Table
from app.models.category import Category
from app.models.menu_item import MenuItem
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
from app.models.invoice import Invoice
from app.models.restaurant_settings import RestaurantSettings
from app.models.idempotency_key import IdempotencyKey
from app.schemas.auth import SessionRequest, SessionResponse
from app.schemas.menu import MenuResponse, CategoryOut, MenuItemOut, RestaurantHeader
from app.schemas.order import OrderCreateIn, OrderOut, OrderItemOut, StatusHistoryOut
from app.schemas.invoice import InvoiceOut, InvoiceLine, ShareOut
from app.services import order_service
from app.services import auth_service
from app.services.ws_manager import ws_manager
from app.utils.money import money_str
from app.core.config import settings

router = APIRouter(prefix="/api/v1", tags=["customer"])

def _order_out(o: Order, table_no: int, invoice_no: str | None = None, with_history=False, history=None) -> OrderOut:
    return OrderOut(
        id=o.id, public_id=o.public_id, table_no=table_no, session_id=o.session_id, status=o.status,
        items=[OrderItemOut(id=i.id, menu_item_id=i.menu_item_id, name=i.name_snapshot,
                            price=money_str(i.price_snapshot), quantity=i.quantity, note=i.note,
                            line_total=money_str(i.line_total)) for i in o.items],
        subtotal=money_str(o.subtotal), tax_percent=money_str(o.tax_percent), tax=money_str(o.tax),
        service_charge_percent=money_str(o.service_charge_percent), service_charge=money_str(o.service_charge),
        total=money_str(o.total), created_at=o.created_at.isoformat(), updated_at=o.updated_at.isoformat(),
        invoice_no=invoice_no,
        status_history=[StatusHistoryOut(from_status=h.from_status, to_status=h.to_status,
                                          changed_by_staff_id=h.changed_by_staff_id,
                                          changed_at=h.changed_at.isoformat()) for h in (history or [])] if with_history else None,
    )

@router.post("/session", response_model=SessionResponse)
@limiter.limit("60/minute")
async def create_session(
    request: Request, body: SessionRequest, db: AsyncSession = Depends(get_db)
):
    result = await auth_service.create_customer_session(
        db, table_no=body.table_no, sig=body.sig, session_id=body.session_id,
    )
    return SessionResponse(**result)

@router.get("/menu", response_model=MenuResponse)
async def menu(_: dict = Depends(get_current_customer), db: AsyncSession = Depends(get_db)):
    s = await db.get(RestaurantSettings, 1)
    cats = (await db.execute(select(Category).where(Category.is_active == True).order_by(Category.sort_order, Category.name))).scalars().all()
    items = (await db.execute(select(MenuItem).where(MenuItem.is_active == True).order_by(MenuItem.sort_order, MenuItem.name))).scalars().all()
    by_cat = {}
    for i in items: by_cat.setdefault(i.category_id, []).append(i)
    result = []
    for c in cats:
        its = by_cat.get(c.id, [])
        if not its: continue
        result.append(CategoryOut(id=c.id, name=c.name, sort_order=c.sort_order,
            items=[MenuItemOut(id=i.id, name=i.name, description=i.description, price=money_str(i.price),
                               image_url=i.image_url, is_available=i.is_available, sort_order=i.sort_order) for i in its]))
    return MenuResponse(restaurant=RestaurantHeader(name=s.restaurant_name if s else "TableTap",
                                                    logo_url=s.logo_url if s else None), categories=result)

@router.post("/orders/preview")
async def preview_order(body: OrderCreateIn, _: dict = Depends(get_current_customer),
                        db: AsyncSession = Depends(get_db)):
    p = await order_service.build_order_preview(db, body.items)
    return {"subtotal": p["subtotal"], "tax_percent": p["tax_percent"], "tax": p["tax"],
            "service_charge_percent": p["service_charge_percent"], "service_charge": p["service_charge"],
            "total": p["total"],
            "items": [{"menu_item_id": m.id, "name": m.name, "price": money_str(m.price),
                       "quantity": q, "note": n, "line_total": money_str(l)} for (m, q, n, l) in p["lines"]]}

@router.post("/orders", response_model=OrderOut)
@limiter.limit("10/minute", key_func=session_key)
async def place_order(request: Request, body: OrderCreateIn,
                      idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
                      user: dict = Depends(get_current_customer), db: AsyncSession = Depends(get_db)):
    # idempotency (our addition)
    if idempotency_key:
        existing = await db.get(IdempotencyKey, idempotency_key)
        if existing:
            o = await db.get(Order, existing.order_id)
            if o and o.session_id == user["sid"]:
                inv = (await db.execute(select(Invoice).where(Invoice.order_id == o.id))).scalar_one_or_none()
                return _order_out(o, user["table_no"], inv.invoice_no if inv else None)

    order = await order_service.create_order(db, body.items, user["table_id"], user["sid"])
    if idempotency_key:
        db.add(IdempotencyKey(key=idempotency_key, order_id=order.id))
        await db.commit()

    inv = (await db.execute(select(Invoice).where(Invoice.order_id == order.id))).scalar_one_or_none()
    out = _order_out(order, user["table_no"], inv.invoice_no if inv else None)
    await ws_manager.broadcast({"event": "order.created", "data": out.model_dump()})
    return out

@router.get("/orders", response_model=list[OrderOut])
async def list_my_orders(user: dict = Depends(get_current_customer), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Order).where(Order.session_id == user["sid"]).order_by(Order.created_at.desc()))
    orders = res.scalars().all()
    invs = (await db.execute(select(Invoice).where(Invoice.order_id.in_([o.id for o in orders])))).scalars().all()
    inv_map = {i.order_id: i.invoice_no for i in invs}
    return [_order_out(o, user["table_no"], inv_map.get(o.id)) for o in orders]

@router.get("/orders/{order_id}", response_model=OrderOut)
async def get_my_order(order_id: int, user: dict = Depends(get_current_customer), db: AsyncSession = Depends(get_db)):
    o = await db.get(Order, order_id)
    if not o or o.session_id != user["sid"]:
        raise AppException(404, "NOT_FOUND", "Order not found")
    inv = (await db.execute(select(Invoice).where(Invoice.order_id == o.id))).scalar_one_or_none()
    return _order_out(o, user["table_no"], inv.invoice_no if inv else None)

@router.get("/orders/{order_id}/invoice", response_model=InvoiceOut)
async def get_invoice(order_id: int, user: dict = Depends(get_current_customer), db: AsyncSession = Depends(get_db)):
    o = await db.get(Order, order_id)
    if not o or o.session_id != user["sid"]:
        raise AppException(404, "NOT_FOUND", "Order not found")
    inv = (await db.execute(select(Invoice).where(Invoice.order_id == o.id))).scalar_one_or_none()
    if not inv: raise AppException(404, "NOT_FOUND", "Invoice not found")
    return await _build_invoice(db, o, inv)

@router.get("/orders/{order_id}/invoice.pdf")
async def invoice_pdf(order_id: int, _: dict = Depends(get_current_customer)):
    raise AppException(501, "NOT_IMPLEMENTED", "PDF generation coming in next iteration")

@router.post("/orders/{order_id}/invoice/share", response_model=ShareOut)
async def share_invoice(order_id: int, user: dict = Depends(get_current_customer), db: AsyncSession = Depends(get_db)):
    o = await db.get(Order, order_id)
    if not o or o.session_id != user["sid"]:
        raise AppException(404, "NOT_FOUND", "Order not found")
    inv = (await db.execute(select(Invoice).where(Invoice.order_id == o.id))).scalar_one_or_none()
    if not inv: raise AppException(404, "NOT_FOUND", "Invoice not found")
    return ShareOut(share_url=f"{settings.API_BASE_URL}/api/v1/invoices/shared/{inv.share_token}.pdf",
                    share_token=inv.share_token)

@router.get("/invoices/shared/{token}.pdf")
async def shared_invoice(token: str, db: AsyncSession = Depends(get_db)):
    inv = (await db.execute(select(Invoice).where(Invoice.share_token == token))).scalar_one_or_none()
    if not inv: raise AppException(404, "NOT_FOUND", "Not found")
    raise AppException(501, "NOT_IMPLEMENTED", "PDF coming next iteration")

async def _build_invoice(db, order: Order, inv: Invoice) -> InvoiceOut:
    table = await db.get(Table, order.table_id)
    s = await db.get(RestaurantSettings, 1)
    return InvoiceOut(
        invoice_no=inv.invoice_no, order_id=order.id, public_id=order.public_id,
        table_no=table.table_no if table else 0, issued_at=inv.issued_at.isoformat(),
        restaurant_name=s.restaurant_name if s else "TableTap", logo_url=s.logo_url if s else None,
        lines=[InvoiceLine(name=i.name_snapshot, price=money_str(i.price_snapshot),
                            quantity=i.quantity, line_total=money_str(i.line_total)) for i in order.items],
        subtotal=money_str(order.subtotal), tax_percent=money_str(order.tax_percent), tax=money_str(order.tax),
        service_charge_percent=money_str(order.service_charge_percent),
        service_charge=money_str(order.service_charge), total=money_str(order.total),
    )