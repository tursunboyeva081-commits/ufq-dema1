import os
import secrets

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "").lstrip("@")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
# SECRET_KEY berilmasa, har ishga tushganda tasodifiy yaratiladi:
# bunda eski sessiyalar yaroqsiz bo'ladi. Renderda albatta o'rnating.
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
PUBLIC_URL = os.getenv("PUBLIC_URL", "").rstrip("/")
DB_PATH = os.getenv("DB_PATH", "ufq.db")
SESSION_TTL_HOURS = int(os.getenv("SESSION_TTL_HOURS", "72"))

CODE_TTL_SECONDS = 300
CODE_RESEND_SECONDS = 60
CODE_MAX_ATTEMPTS = 5
