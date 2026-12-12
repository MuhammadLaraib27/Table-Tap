from pydantic import BaseModel

class InvoiceLine(BaseModel):
    name: str
    price: str
    quantity: int
    line_total: str

class InvoiceOut(BaseModel):
    invoice_no: str
    order_id: int
    public_id: str
    table_no: int
    issued_at: str
    restaurant_name: str
    logo_url: str | None
    lines: list[InvoiceLine]
    subtotal: str
    tax_percent: str
    tax: str
    service_charge_percent: str
    service_charge: str
    total: str

class ShareOut(BaseModel):
    share_url: str
    share_token: str