import hmac
import secrets
import time

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from . import config
from .bot import send_message
from .db import get_conn
from .utils import PHONE_RE, hash_value, normalize_phone

router = APIRouter(prefix="/api/auth", tags=["auth"])


class PhoneIn(BaseModel):
    phone: str


class VerifyIn(BaseModel):
    phone: str
    code: str


def _bot_url() -> str:
    return f"https://t.me/{config.BOT_USERNAME}" if config.BOT_USERNAME else ""


@router.post("/request-code")
async def request_code(body: PhoneIn):
    phone = normalize_phone(body.phone)
    if not PHONE_RE.match(phone):
        raise HTTPException(400, "Telefon raqami noto'g'ri. Format: +998901234567")

    now = int(time.time())
    code = None
    chat_id = None
    throttled = False
    with get_conn() as c:
        user = c.execute("SELECT chat_id FROM users WHERE phone = ?", (phone,)).fetchone()
        if user:
            last = c.execute(
                "SELECT created_at FROM login_codes WHERE phone = ? ORDER BY id DESC LIMIT 1",
                (phone,),
            ).fetchone()
            if last and now - last["created_at"] < config.CODE_RESEND_SECONDS:
                throttled = True
            else:
                code = f"{secrets.randbelow(10**6):06d}"
                chat_id = user["chat_id"]
                c.execute(
                    "INSERT INTO login_codes (phone, code_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
                    (phone, hash_value(code), now + config.CODE_TTL_SECONDS, now),
                )

    if not user:
        raise HTTPException(
            404,
            detail={
                "message": "Bu raqam hali ulanmagan. Avval botni oching va raqamingizni ulashing.",
                "bot_url": _bot_url(),
            },
        )
    if throttled:
        raise HTTPException(429, "Kod yaqinda yuborilgan. Bir daqiqadan keyin qayta urinib ko'ring.")

    try:
        await send_message(
            chat_id,
            f"UFQ kirish kodi: {code}\nKod 5 daqiqa amal qiladi. Uni hech kimga bermang.",
        )
    except RuntimeError:
        raise HTTPException(502, "Kodni Telegramga yuborib bo'lmadi. Botda /start bosib, qayta urinib ko'ring.")
    return {"ok": True}


@router.post("/verify-code")
def verify_code(body: VerifyIn):
    phone = normalize_phone(body.phone)
    now = int(time.time())
    error = None
    token = None
    user = None

    with get_conn() as c:
        row = c.execute(
            "SELECT * FROM login_codes WHERE phone = ? AND used = 0 ORDER BY id DESC LIMIT 1",
            (phone,),
        ).fetchone()
        if not row or row["expires_at"] < now:
            error = (400, "Kod topilmadi yoki muddati tugagan. Yangi kod so'rang.")
        elif row["attempts"] >= config.CODE_MAX_ATTEMPTS:
            error = (429, "Urinishlar tugadi. Yangi kod so'rang.")
        elif not hmac.compare_digest(row["code_hash"], hash_value(body.code.strip())):
            c.execute("UPDATE login_codes SET attempts = attempts + 1 WHERE id = ?", (row["id"],))
            error = (400, "Kod noto'g'ri.")
        else:
            user = c.execute(
                "SELECT id, phone, first_name, region, role FROM users WHERE phone = ?", (phone,)
            ).fetchone()
            if not user:
                error = (400, "Akkaunt topilmadi. Botda raqamni qayta ulashing.")
            else:
                c.execute("UPDATE login_codes SET used = 1 WHERE id = ?", (row["id"],))
                token = secrets.token_urlsafe(32)
                c.execute(
                    "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                    (hash_value(token), user["id"], now + config.SESSION_TTL_HOURS * 3600, now),
                )

    if error:
        raise HTTPException(*error)
    return {"token": token, "user": dict(user)}


def current_user(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Kirish talab qilinadi.")
    token_hash = hash_value(authorization[7:])
    with get_conn() as c:
        row = c.execute(
            """
            SELECT u.id, u.phone, u.first_name, u.region, u.role
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (token_hash, int(time.time())),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Sessiya tugagan. Qayta kiring.")
    return dict(row)


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user


@router.post("/logout")
def logout(authorization: str = Header(default="")):
    if authorization.startswith("Bearer "):
        with get_conn() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_value(authorization[7:]),))
    return {"ok": True}
