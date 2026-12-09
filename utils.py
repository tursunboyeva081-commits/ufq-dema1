import hashlib
import hmac
import re

from . import config

PHONE_RE = re.compile(r"^\+998\d{9}$")


def normalize_phone(raw: str) -> str:
    """'90 123 45 67', '998901234567', '+998 90 123-45-67' -> '+998901234567'."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits if digits else ""


def hash_value(value: str) -> str:
    return hmac.new(
        config.SECRET_KEY.encode(), value.encode(), hashlib.sha256
    ).hexdigest()
