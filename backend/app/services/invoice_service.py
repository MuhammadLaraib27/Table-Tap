import secrets
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.invoice import Invoice
from app.models.invoice_counter import InvoiceCounter
from app.core.config import settings

async def next_invoice_number(db: AsyncSession) -> str:
    local_today = datetime.now(ZoneInfo(settings.TIMEZONE)).date()
    counter = await db.get(InvoiceCounter, local_today)
    if not counter:
        counter = InvoiceCounter(day=local_today, last_number=0)
        db.add(counter)
        await db.flush()
    counter.last_number += 1
    return f"INV-{local_today.strftime('%Y%m%d')}-{counter.last_number:04d}"

async def create_invoice(db: AsyncSession, order_id: int) -> Invoice:
    number = await next_invoice_number(db)
    inv = Invoice(order_id=order_id, invoice_no=number, share_token=secrets.token_urlsafe(32))
    db.add(inv)
    await db.flush()
    return inv