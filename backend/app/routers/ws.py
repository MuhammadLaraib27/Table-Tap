import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from app.core.security import decode_token
from app.db.session import SessionLocal
from app.models.staff_user import StaffUser
from app.models.staff_session import StaffSession
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["ws"])

@router.websocket("/ws/kitchen")
async def kitchen_ws(ws: WebSocket):
    await ws.accept()
    try:
        try: msg = await asyncio.wait_for(ws.receive_json(), timeout=5.0)
        except asyncio.TimeoutError: await ws.close(code=4001); return
        if msg.get("type") != "auth" or not msg.get("token"): await ws.close(code=4001); return
        try: payload = decode_token(msg["token"])
        except Exception: await ws.close(code=4001); return
        if payload.get("typ") != "staff": await ws.close(code=4001); return
        async with SessionLocal() as db:
            sess = await db.get(StaffSession, payload["jti"])
            user = await db.get(StaffUser, int(payload["sub"])) if sess else None
            if not sess or not user or not user.is_active or user.role not in ("admin","kitchen"):
                await ws.close(code=4003); return
        ws_manager.attach(ws)
        await ws.send_json({"type": "auth_ok"})
        while True:
            await ws.receive_text()
    except WebSocketDisconnect: pass
    except Exception: pass
    finally:
        ws_manager.disconnect(ws)