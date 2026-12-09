import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .auth import router as auth_router
from .bot import handle_update, set_webhook
from .db import init_db

log = logging.getLogger("ufq")
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        await set_webhook()
    except Exception as exc:  # webhook xatosi serverni to'xtatmasin
        log.warning("Webhook o'rnatilmadi: %s", exc)
    yield


app = FastAPI(title="UFQ", lifespan=lifespan)
app.include_router(auth_router)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default=""),
):
    expected = config.WEBHOOK_SECRET.encode()
    given = x_telegram_bot_api_secret_token.encode()
    if not expected or not hmac.compare_digest(given, expected):
        raise HTTPException(403, "Ruxsat yo'q")
    update = await request.json()
    try:
        await handle_update(update)
    except Exception:
        log.exception("Update qayta ishlashda xato")
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
