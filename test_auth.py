import re
import time

import pytest
from fastapi.testclient import TestClient

from ufq import bot, config
from ufq.db import get_conn
from ufq.utils import normalize_phone

HDR = {"X-Telegram-Bot-Api-Secret-Token": "testsecret"}
PHONE = "+998901234567"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "testsecret")
    monkeypatch.setattr(config, "SECRET_KEY", "k")
    monkeypatch.setattr(config, "BOT_TOKEN", "")
    sent = []

    async def fake_tg(method, payload):
        sent.append((method, payload))
        return {}

    monkeypatch.setattr(bot, "tg", fake_tg)
    from ufq.main import app

    with TestClient(app) as c:
        c.sent = sent
        yield c


def link(client, phone=PHONE, tg_id=111, contact_user_id=111):
    update = {
        "message": {
            "chat": {"id": tg_id, "type": "private"},
            "from": {"id": tg_id, "first_name": "Ace"},
            "contact": {"phone_number": phone.lstrip("+"), "user_id": contact_user_id},
        }
    }
    r = client.post("/telegram/webhook", json=update, headers=HDR)
    assert r.status_code == 200


def last_code(client):
    texts = [p["text"] for m, p in client.sent if m == "sendMessage" and "kirish kodi" in p["text"]]
    return re.search(r"\d{6}", texts[-1]).group()


def test_normalize_phone():
    assert normalize_phone("90 123 45 67") == PHONE
    assert normalize_phone("998901234567") == PHONE
    assert normalize_phone("+998 90 123-45-67") == PHONE


def test_webhook_rejects_wrong_secret(client):
    r = client.post("/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "x"})
    assert r.status_code == 403
    assert client.post("/telegram/webhook", json={}).status_code == 403


def test_invalid_phone(client):
    assert client.post("/api/auth/request-code", json={"phone": "12345"}).status_code == 400


def test_unlinked_phone_asks_to_open_bot(client):
    r = client.post("/api/auth/request-code", json={"phone": PHONE})
    assert r.status_code == 404
    assert "message" in r.json()["detail"]


def test_other_persons_contact_is_rejected(client):
    link(client, contact_user_id=999)
    with get_conn() as c:
        assert c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_full_login_flow(client):
    link(client)
    assert client.post("/api/auth/request-code", json={"phone": PHONE}).status_code == 200
    code = last_code(client)
    r = client.post("/api/auth/verify-code", json={"phone": PHONE, "code": code})
    assert r.status_code == 200
    token = r.json()["token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["phone"] == PHONE
    assert me.json()["role"] == "people"
    # kod ikkinchi marta ishlamaydi
    again = client.post("/api/auth/verify-code", json={"phone": PHONE, "code": code})
    assert again.status_code == 400
    # chiqishdan keyin token yaroqsiz
    client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_resend_is_throttled(client):
    link(client)
    assert client.post("/api/auth/request-code", json={"phone": PHONE}).status_code == 200
    assert client.post("/api/auth/request-code", json={"phone": PHONE}).status_code == 429


def test_five_wrong_codes_lock_the_code(client):
    link(client)
    client.post("/api/auth/request-code", json={"phone": PHONE})
    code = last_code(client)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(config.CODE_MAX_ATTEMPTS):
        assert client.post("/api/auth/verify-code", json={"phone": PHONE, "code": wrong}).status_code == 400
    r = client.post("/api/auth/verify-code", json={"phone": PHONE, "code": code})
    assert r.status_code == 429


def test_expired_code(client):
    link(client)
    client.post("/api/auth/request-code", json={"phone": PHONE})
    code = last_code(client)
    with get_conn() as c:
        c.execute("UPDATE login_codes SET expires_at = ?", (int(time.time()) - 1,))
    assert client.post("/api/auth/verify-code", json={"phone": PHONE, "code": code}).status_code == 400


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_index_and_health(client):
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
