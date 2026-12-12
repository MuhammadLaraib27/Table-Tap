# TableTap API v1.1 — Frontend ready

## For Ahmad (frontend dev)

### Run backend
```bash
# Postgres chal raha ho, phir:
cp .env.example .env
# .env edit: JWT_SECRET (openssl rand -hex 32), DATABASE_URL
pip install -r requirements.txt
python -m scripts.seed
uvicorn app.main:app --reload

tabletap/
├── app/
│   ├── __init__.py
│   ├── main.py                    FastAPI app, exception handlers, CORS
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py              All env vars per spec
│   │   ├── security.py            JWT (PyJWT) + argon2
│   │   ├── errors.py              Custom exceptions + handlers
│   │   ├── deps.py                get_db, get_current_staff, get_current_customer
│   │   └── rate_limit.py          slowapi limiter (basic setup)
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── session.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── settings.py            Restaurant settings (single row)
│   │   ├── table.py               Table with table_no, sig, sig_rotated_at
│   │   ├── category.py
│   │   ├── menu_item.py           is_available + is_active
│   │   ├── order.py               subtotal, tax%, tax, sc%, sc, total
│   │   ├── order_item.py          per-line note
│   │   ├── order_status_history.py
│   │   ├── invoice.py             invoice_no, share_token
│   │   ├── invoice_counter.py
│   │   ├── staff_user.py
│   │   ├── staff_session.py
│   │   └── idempotency_key.py     our addition
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── errors.py              ErrorResponse, ValidationErrorDetails
│   │   ├── auth.py                LoginRequest, StaffTokenResponse, SessionRequest, CustomerTokenResponse
│   │   ├── menu.py                CategoryOut, MenuItemOut, MenuResponse
│   │   ├── order.py               OrderCreateIn, OrderOut, OrderItemOut, StatusUpdateIn, PreviewIn
│   │   ├── settings.py            SettingsOut, SettingsPatchIn
│   │   ├── admin.py               CategoryIn/Out, ItemIn/Out, TableIn/Out, StaffIn/Out, etc
│   │   ├── invoice.py             InvoiceOut, ShareOut
│   │   └── common.py              PaginatedResponse
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── customer.py            /session, /menu, /orders, /orders/preview, /orders/{id}, /orders/{id}/invoice...
│   │   ├── staff_auth.py          /staff/login, /staff/logout, /staff/me
│   │   ├── staff_orders.py        /admin/orders, /admin/orders/{id}, status update, WS /ws/kitchen
│   │   ├── admin_menu.py          /admin/categories, /admin/items, /admin/uploads/image
│   │   ├── admin_tables.py        /admin/tables, QR creation, regenerate, qr.png
│   │   ├── admin_settings.py      /admin/settings
│   │   ├── admin_reports.py       /admin/reports/daily
│   │   ├── admin_staff.py         /admin/staff
│   │   └── admin_invoices.py      /admin/invoices
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth_service.py        Session creation, staff session lifecycle
│   │   ├── order_service.py       Price calc, transaction, limits
│   │   ├── qr_service.py          Generate QR PNG with caption
│   │   ├── invoice_service.py     Invoice number generation
│   │   ├── ws_manager.py          WebSocket manager
│   │   └── image_service.py       Image processing (resize + webp)
│   └── utils/
│       ├── __init__.py
│       ├── enums.py               OrderStatus, StaffRole
│       └── money.py               Decimal helpers
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial.py
├── alembic.ini
├── tests/
│   └── (basic tests to prove it works)
├── scripts/
│   ├── seed.py                    Night Bite demo
│   └── create_admin.py
├── .env.example
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md