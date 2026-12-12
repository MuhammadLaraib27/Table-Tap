from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.security import decode_token

limiter = Limiter(key_func=get_remote_address)

def session_key(request) -> str:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            payload = decode_token(auth[7:])
            if payload.get("sid"):
                return f"sid:{payload['sid']}"
        except Exception:
            pass
    return get_remote_address(request)