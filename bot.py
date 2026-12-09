import logging
import sqlite3
import time

import httpx

from . import config
from .db import get_conn
from .utils import PHONE_RE, normalize_phone

log = logging.getLogger("ufq.bot")
API_URL = "https://api.telegram.org/bot{token}/{method}"


async def tg(method: str, payload: dict) -> dict:
    """Telegram Bot API chaqiruvi. Xato matnlarida bot tokeni chiqmaydi."""
    if not config.BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan")
    url = API_URL.format(token=config.BOT_TOKEN, method=method)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json=payload)
        data = resp.json()
    except (httpx.HTTPError, ValueError):
        raise RuntimeError("Telegram bilan aloqa xatosi") from None
    if not data.get("ok"):
        raise RuntimeError(f"Telegram xatosi: {data.get('description')}")
    return data["result"]


async def send_message(chat_id: int, text: str, reply_markup: dict | None = None):
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return await tg("sendMessage", payload)


async def set_webhook():
    if not (config.BOT_TOKEN and config.PUBLIC_URL and config.WEBHOOK_SECRET):
        log.warning("Webhook o'rnatilmadi: BOT_TOKEN, PUBLIC_URL yoki WEBHOOK_SECRET yo'q")
        return
    await tg(
        "setWebhook",
        {
            "url": f"{config.PUBLIC_URL}/telegram/webhook",
            "secret_token": config.WEBHOOK_SECRET,
            "allowed_updates": ["message"],
        },
    )


def _share_contact_keyboard() -> dict:
    return {
        "keyboard": [[{"text": "Raqamni ulashish", "request_contact": True}]],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }


async def handle_update(update: dict) -> None:
    msg = update.get("message")
    if not msg or msg.get("chat", {}).get("type") != "private":
        return
    chat_id = msg["chat"]["id"]
    sender = msg.get("from", {})

    if msg.get("contact"):
        await _handle_contact(chat_id, sender, msg["contact"])
        return

    text = (msg.get("text") or "").strip()
    if text.startswith("/start"):
        await send_message(
            chat_id,
            "UFQ'ga xush kelibsiz. Kirish kodlari shu yerga yuboriladi. "
            "Boshlash uchun pastdagi tugma orqali telefon raqamingizni ulashing.",
            _share_contact_keyboard(),
        )


async def _handle_contact(chat_id: int, sender: dict, contact: dict) -> None:
    # Faqat o'zining kontaktini ulashishi mumkin (boshqaning raqami qabul qilinmaydi)
    if contact.get("user_id") != sender.get("id"):
        await send_message(
            chat_id,
            "Faqat o'zingizning raqamingizni ulashing: pastdagi tugmadan foydalaning.",
            _share_contact_keyboard(),
        )
        return

    phone = normalize_phone(contact.get("phone_number", ""))
    if not PHONE_RE.match(phone):
        await send_message(chat_id, "Hozircha faqat O'zbekiston raqamlari (+998) qabul qilinadi.")
        return

    try:
        with get_conn() as c:
            c.execute(
                """
                INSERT INTO users (phone, telegram_id, chat_id, first_name, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    phone = excluded.phone,
                    chat_id = excluded.chat_id,
                    first_name = excluded.first_name
                """,
                (phone, sender["id"], chat_id, sender.get("first_name"), int(time.time())),
            )
    except sqlite3.IntegrityError:
        await send_message(chat_id, "Bu raqam boshqa Telegram akkauntiga bog'langan.")
        return

    markup = None
    if config.PUBLIC_URL:
        markup = {"inline_keyboard": [[{"text": "UFQ'ni ochish", "web_app": {"url": config.PUBLIC_URL}}]]}
    await send_message(
        chat_id,
        f"Raqamingiz ulandi: {phone}. Endi UFQ'ga kirib, shu raqamni kiriting: kod shu yerga keladi.",
        markup,
    )
