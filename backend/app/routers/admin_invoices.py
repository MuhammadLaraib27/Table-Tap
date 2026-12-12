from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.deps import get_db, require_role
from app.models.invoice import Invoice
from app.models.order import Order
from app.models.table import Table
from app.models.restaurant_settings import RestaurantSettings
from app.schemas.invoice import InvoiceOut, InvoiceLine
from app.schemas.common import Paginated
from app.utils.money import money_str
from app.core.errors import AppException

router = APIRouter(prefix="/api/v1/admin/invoices", tags=["admin-invoices"],
                   dependencies=[Depends(require_role("admin"))])

@router.get("", response_model=Paginated[dict])
async def list_invoices(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                        db: AsyncSession = Depends(get_db)):
    total = (await db.execute(select(func.count()).select_from(Invoice))).scalar() or 0
    rows = (await db.execute(select(Invoice).order_by(Invoice.issued_at.desc())
                             .offset((page-1)*page_size).limit(page_size))).scalars().all()
    items = []
    for inv in rows:
        o = await db.get(Order, inv.order_id)
        t = await db.get(Table, o.table_id) if o else None
        items.append({"invoice_no": inv.invoice_no, "order_id": inv.order_id,
                      "public_id": o.public_id if o else None,
                      "table_no": t.table_no if t else None,
                      "total": money_str(o.total) if o else None,
                      "issued_at": inv.issued_at.isoformat()})
    return Paginated[dict](items=items, total=total, page=page, page_size=page_size)

@router.get("/{invoice_no}", response_model=InvoiceOut)
async def get_invoice(invoice_no: str, db: AsyncSession = Depends(get_db)):
    inv = (await db.execute(select(Invoice).where(Invoice.invoice_no == invoice_no))).scalar_one_or_none()
    if not inv: raise AppException(404, "NOT_FOUND", "Not found")
    o = await db.get(Order, inv.order_id)
    t = await db.get(Table, o.table_id)
    s = await db.get(RestaurantSettings, 1)
    return InvoiceOut(
        invoice_no=inv.invoice_no, order_id=o.id, public_id=o.public_id, table_no=t.table_no,
        issued_at=inv.issued_at.isoformat(),
        restaurant_name=s.restaurant_name if s else "TableTap", logo_url=s.logo_url if s else None,
        lines=[InvoiceLine(name=i.name_snapshot, price=money_str(i.price_snapshot),
                            quantity=i.quantity, line_total=money_str(i.line_total)) for i in o.items],
        subtotal=money_str(o.subtotal), tax_percent=money_str(o.tax_percent), tax=money_str(o.tax),
        service_charge_percent=money_str(o.service_charge_percent),
        service_charge=money_str(o.service_charge), total=money_str(o.total),
    )