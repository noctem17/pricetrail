import pytest
import requests

from app.notifiers import TelegramNotifier


class FakeResponse:
    def __init__(self, status_code=200):
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


def test_telegram_sends_message_to_the_bot_api(monkeypatch):
    calls = []

    def fake_post(url, json, timeout):
        calls.append((url, json))
        return FakeResponse()

    monkeypatch.setattr(requests, "post", fake_post)
    TelegramNotifier("TOKEN123", "-100200").send("Nuevo mínimo histórico", "Televisor a $1.000.000")

    url, body = calls[0]
    assert url == "https://api.telegram.org/botTOKEN123/sendMessage"
    assert body["chat_id"] == "-100200"
    assert "Nuevo mínimo histórico" in body["text"]
    assert "Televisor a $1.000.000" in body["text"]


def test_telegram_raises_error_when_the_api_fails(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: FakeResponse(401))
    with pytest.raises(requests.HTTPError):
        TelegramNotifier("MALO", "1").send("t", "m")


def test_telegram_is_not_created_without_environment_variables(monkeypatch):
    monkeypatch.delenv("PT_TOKEN", raising=False)
    monkeypatch.delenv("PT_CHAT", raising=False)
    assert TelegramNotifier.from_env("PT_TOKEN", "PT_CHAT") is None


def test_telegram_is_created_from_environment_variables(monkeypatch):
    monkeypatch.setenv("PT_TOKEN", "abc")
    monkeypatch.setenv("PT_CHAT", "42")
    notifier = TelegramNotifier.from_env("PT_TOKEN", "PT_CHAT")
    assert notifier.token == "abc"
    assert notifier.chat_id == "42"
