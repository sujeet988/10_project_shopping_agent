"""The Streamlit page, with the API call faked."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
USAGE = {"llm_calls": 1, "input_tokens": 10, "output_tokens": 2}


@pytest.fixture
def api(monkeypatch):
    """Records what the app sends. Set api.reply or api.error to change the answer."""

    class FakeApi:
        reply = "Here is honey"
        error = None
        sent = []

        def post(self, url, json, timeout):
            self.sent.append(json["messages"])
            if self.error:
                raise self.error
            request = httpx.Request("POST", url)
            return httpx.Response(200, json={"reply": self.reply, "request_id": "1", "usage": USAGE}, request=request)

    fake = FakeApi()
    fake.sent = []
    monkeypatch.setattr(httpx, "post", fake.post)
    return fake


def ask(app, text):
    app.chat_input[0].set_value(text).run()
    assert not app.exception


def test_reply_is_shown_and_history_is_sent(api):
    app = AppTest.from_file(APP, default_timeout=30).run()
    ask(app, "honey")
    ask(app, "order number 1")
    assert [m["role"] for m in api.sent[-1]] == ["user", "assistant", "user"]
    assert app.session_state["messages"][-1]["content"] == "Here is honey"


def test_empty_reply_gets_a_fallback(api):
    api.reply = ""
    app = AppTest.from_file(APP, default_timeout=30).run()
    ask(app, "honey")
    assert "did not get an answer" in app.session_state["messages"][-1]["content"]


def test_api_down_shows_an_error_and_keeps_history_clean(api):
    api.error = httpx.ConnectError("refused")
    app = AppTest.from_file(APP, default_timeout=30).run()
    ask(app, "honey")
    assert "Cannot reach the API" in app.error[0].value
    assert app.session_state["messages"] == []
