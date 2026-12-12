import secrets
from pathlib import Path
from io import BytesIO
from PIL import Image
from app.core.config import settings

ALLOWED = {"image/jpeg", "image/png", "image/webp"}

def save_image(file_bytes: bytes, content_type: str) -> str:
    img = Image.open(BytesIO(file_bytes))
    if img.width > 800:
        ratio = 800 / img.width
        img = img.resize((800, int(img.height * ratio)), Image.Resampling.LANCZOS)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    media = Path(settings.MEDIA_DIR); media.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(16)}.webp"
    path = media / name
    img.save(path, "WEBP", quality=85)
    return f"{settings.API_BASE_URL}/media/{name}"