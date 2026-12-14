import asyncio

import pytest

from workflows import log_to_dm

PERMALINK = "https://example.slack.com/archives/C123/p1700000000000001"


class FakeCtx:
    def __init__(self):
        self.posts = []

    async def step(self, name, fn):
        return await fn()

    async def post_to_slack(self, channel, text, **kwargs):
        self.posts.append((channel, text, kwargs))
        return {"ts": "1.2"}


@pytest.fixture(autouse=True)
def destination(monkeypatch):
    monkeypatch.setenv("LOG_TO_DM_OWNER", "U1")
    monkeypatch.setenv("LOG_TO_DM_CHANNEL", "D1")
    monkeypatch.setenv("LOG_TO_DM_THREAD_TS", "100.1")


def run(inp, ctx):
    return asyncio.run(log_to_dm.handler(inp, ctx))


def test_posts_to_the_configured_thread():
    ctx = FakeCtx()
    result = run({"requester_id": "U1", "permalink": PERMALINK, "text": "fix the\nbug", "spec": "Title: x"}, ctx)

    assert result == {"posted": True, "ts": "1.2"}
    channel, text, kwargs = ctx.posts[0]
    assert (channel, kwargs) == ("D1", {"thread_ts": "100.1"})
    assert PERMALINK in text
    assert "> fix the\n> bug" in text
    assert "*Linear-ready spec*\nTitle: x" in text


def test_ignores_other_requesters():
    ctx = FakeCtx()
    assert run({"requester_id": "U2", "permalink": PERMALINK, "text": "x"}, ctx)["posted"] is False
    assert ctx.posts == []


def test_input_cannot_choose_the_destination():
    ctx = FakeCtx()
    run({"requester_id": "U1", "permalink": PERMALINK, "text": "x", "channel": "C999", "thread_ts": "9"}, ctx)
    assert ctx.posts[0][0] == "D1"
    assert ctx.posts[0][2] == {"thread_ts": "100.1"}


def test_rejects_non_permalinks():
    with pytest.raises(ValueError):
        run({"requester_id": "U1", "permalink": "http://evil.test", "text": "x"}, FakeCtx())


def test_fails_when_unconfigured(monkeypatch):
    monkeypatch.delenv("LOG_TO_DM_CHANNEL")
    with pytest.raises(RuntimeError, match="LOG_TO_DM_CHANNEL"):
        run({"requester_id": "U1", "permalink": PERMALINK, "text": "x"}, FakeCtx())
