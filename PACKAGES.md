# TableTap API: Packages Actually Used

Checked on **13 December 2026**. I scanned every `import` in `app/` and `scripts/`, then installed *only* these packages in a clean virtualenv (Python 3.12), imported the app and ran the full end-to-end test (guest flow, kitchen WebSocket, admin endpoints) against PostgreSQL 16. Everything passed.

**Result: 13 direct packages → 41 packages in total** (the old `requirements.txt` had 78).

## 1. Packages the code really uses

| # | Package | Version to use | Old pin | Latest on PyPI | What for | Where in the code |
|---|---|---|---|---|---|---|
| 1 | `fastapi` | **0.168.0** | 0.167.0 | 0.168.0 | Web framework, routing, dependency injection, WebSocket, `StaticFiles` | `main.py`, all routers, `core/deps.py`, `core/errors.py` |
| 2 | `uvicorn[standard]` | 0.56.0 | 0.56.0 | 0.56.0 | ASGI server. The `[standard]` extra installs `websockets`, **required** for `/ws/kitchen` | run command, `Dockerfile` |
| 3 | `SQLAlchemy[asyncio]` | 2.1.10 | 2.1.10 | 2.1.10 | Async ORM (the `[asyncio]` extra brings `greenlet`) | `db/`, `models/`, `routers/`, `services/` (29 files) |
| 4 | `asyncpg` | 0.32.0 | 0.32.0 | 0.32.0 | PostgreSQL driver, used through the `postgresql+asyncpg://` URL (not imported directly) | `DATABASE_URL` |
| 5 | `pydantic-settings` | 2.16.4 | 2.16.4 | 2.16.4 | Loads settings from `.env` / environment | `core/config.py` |
| 6 | `PyJWT` | 2.15.1 | 2.15.1 | 2.15.1 | Customer and staff tokens (imported as `jwt`) | `core/security.py` |
| 7 | `argon2-cffi` | 25.1.0 | 25.1.0 | 25.1.0 | Password hashing | `core/security.py` |
| 8 | `slowapi` | 0.1.10 | 0.1.10 | 0.1.10 | Rate limiting (brings `limits`) | `core/rate_limit.py`, `main.py`, routers |
| 9 | `Pillow` | 13.0.0 | 13.0.0 | 13.0.0 | Image resize/convert to WebP, QR caption text | `services/image_service.py`, `services/qr_service.py` |
| 10 | `qrcode` | 8.2 | 8.2 | 8.2 | QR code generation | `services/qr_service.py` |
| 11 | `python-multipart` | 0.0.34 | 0.0.34 | 0.0.34 | Needed by FastAPI for file upload (`UploadFile`) | `routers/admin_menu.py` |
| 12 | `tzdata` | 2026.6 | *(missing)* | 2026.6 | Timezone database for `ZoneInfo("Asia/Karachi")`; slim Docker images may not ship one | `invoice_service.py`, `admin_reports.py` |
| 13 | `alembic` | 1.20.1 | *(missing)* | 1.20.1 | Database migrations. **Not wired up yet**; the README mentioned it but it was never in the project (see `AUDIT.md`, H-3) | none yet |

`pydantic` and `starlette` are pulled in automatically by FastAPI, so they do not need their own line (current versions: pydantic 2.14.4, starlette 1.10.0).

### What is already up to date
Only **`fastapi`** has a newer release (0.167.0 → 0.168.0). Every other pinned package was already the latest version on PyPI. I tested the whole app on 0.168.0 and it works.

## 2. Development-only packages (`requirements-dev.txt`)

| Package | Version | Purpose |
|---|---|---|
| `pytest` | 9.2.0 | Test runner (no tests exist yet) |
| `pytest-asyncio` | 1.5.0 | Async tests |
| `httpx` | 0.29.0 | Test client for FastAPI |
| `ruff` | 0.17.7 | Linter and formatter (it found 31 unused imports) |

These should not be installed in the production Docker image.

## 3. Packages to remove (40 from the old file)

**Never imported by the code**
`requests`, `sentry-sdk`, `opentelemetry-sdk`, `opentelemetry-semantic-conventions`, `opentelemetry-proto`, `opentelemetry-exporter-*` (4 packages), `protobuf`, `googleapis-common-protos`, `email-validator`, `dnspython`, `Jinja2`, `markdown-it-py`, `mdurl`, `rich`, `rich-toolkit`, `Pygments`, `typer`, `shellingham`, `fastapi-cli`, `fastapi-cloud-cli`, `rignore`, `truststore`, `pydantic-extra-types`, `certifi`, `charset-normalizer`, `urllib3`

(`opentelemetry-api` still appears in the lock file. It is installed automatically as a dependency of another package, so you do not need to list it.)

If you want Sentry or OpenTelemetry later, add them back on purpose (`sentry-sdk` is the likely first one; see `AUDIT.md`, L-2).

**Moved to dev**
`pytest`, `pytest-asyncio`, `pluggy`, `iniconfig`, `httpx`, `httpcore`

**Unknown origin: please check before anything goes to production**
`agent-detector`, `detect-installer`, `fastar`, `httpx2`, `httpcore2`

Nothing in the code imports them, and removing them changed nothing: the app installed and passed every test without them. They exist on PyPI, but I could not connect them to this stack. They most likely came from the machine or tool the freeze was taken from. Do not install packages you cannot explain.

## 4. Files

| File | Use |
|---|---|
| `requirements.txt` | The 13 runtime packages, pinned to the versions I tested. **Replace the old file with this one.** |
| `requirements-dev.txt` | Runtime + test/lint tools (`pip install -r requirements-dev.txt`) |
| `requirements.lock.txt` | Exact versions of all 41 packages, including transitive ones, for reproducible builds |

## 5. How to update safely

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

pip list --outdated                 # see what has a newer version
pip install -U fastapi              # update one package at a time
pip check                           # confirm nothing is broken
python -m scripts.seed && uvicorn app.main:app   # smoke test
pip freeze > requirements.lock.txt  # refresh the lock file
```

Also run `pip install pip-audit && pip-audit -r requirements.txt` regularly to catch packages with known security problems.

For the Docker image, the existing `Dockerfile` already installs from `requirements.txt`, so just replace the file and rebuild. Use `requirements.lock.txt` instead if you want byte-for-byte reproducible builds.
