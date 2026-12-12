from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.errors import (AppException, app_exception_handler,
                             validation_exception_handler, unhandled_exception_handler)
from app.db.session import init_db
from app.routers import (customer, staff_auth, staff_orders, admin_menu, admin_tables,
                          admin_settings, admin_staff, admin_invoices, admin_reports, ws)

@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    if not settings.DEBUG:
        if len(settings.JWT_SECRET) < 32 or settings.JWT_SECRET.startswith("dev-"):
            raise RuntimeError("JWT_SECRET must be >=32 chars, not default. Set in .env.")
    await init_db()
    yield

app = FastAPI(title="TableTap API", version="1.1.0", lifespan=lifespan,
              docs_url="/docs", openapi_url="/openapi.json")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list,
                   allow_credentials=False, allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Content-Disposition"])

# media
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR, check_dir=False), name="media")

app.include_router(customer.router)
app.include_router(staff_auth.router)
app.include_router(staff_orders.router)
app.include_router(admin_menu.router)
app.include_router(admin_tables.router)
app.include_router(admin_settings.router)
app.include_router(admin_staff.router)
app.include_router(admin_invoices.router)
app.include_router(admin_reports.router)
app.include_router(ws.router)

@app.get("/health")
async def health():
    return {"status": "ok", "app": "tabletap", "version": "1.1.0"}