"""Forward a Slack message the owner tagged "log this" to the owner's Centaur DM thread.

An agent session starts a run with the message's permalink and text. The run
posts them, plus an optional Linear-ready spec, as the bot into a fixed DM
thread. The destination comes from deployment env, never from the input, so
a forged request can only add a post to the owner's own thread.
"""

import os
from typing import Any

WORKFLOW_NAME = "log_to_dm"
WORKFLOW_STARTERS = {"principal"}

OWNER_ENV = "LOG_TO_DM_OWNER"
CHANNEL_ENV = "LOG_TO_DM_CHANNEL"
THREAD_TS_ENV = "LOG_TO_DM_THREAD_TS"

MAX_QUOTE_CHARS = 3000
MAX_SPEC_CHARS = 6000


def _destination() -> tuple[str, str, str]:
    names = (OWNER_ENV, CHANNEL_ENV, THREAD_TS_ENV)
    values = tuple(os.environ.get(name, "").strip() for name in names)
    missing = [name for name, value in zip(names, values) if not value]
    if missing:
        raise RuntimeError(f"log_to_dm is not configured: missing {', '.join(missing)}")
    return values


def _quote(text: str) -> str:
    if len(text) > MAX_QUOTE_CHARS:
        text = text[:MAX_QUOTE_CHARS] + "…"
    return "\n".join(f"> {line}" for line in text.splitlines())


def format_log(permalink: str, text: str, author_id: str = "", spec: str = "") -> str:
    header = f"*Logged* from <@{author_id}>: {permalink}" if author_id else f"*Logged*: {permalink}"
    parts = [header, _quote(text)]
    if spec:
        parts.append("*Linear-ready spec*\n" + spec[:MAX_SPEC_CHARS])
    return "\n\n".join(parts)


async def handler(inp: dict[str, Any], ctx: Any) -> dict[str, Any]:
    owner, channel, thread_ts = _destination()
    if str(inp.get("requester_id", "")).strip() != owner:
        return {"posted": False, "reason": "requester_not_owner"}

    permalink = str(inp.get("permalink", "")).strip()
    text = str(inp.get("text", "")).strip()
    if not permalink.startswith("https://") or "/archives/" not in permalink:
        raise ValueError("permalink must be a Slack message permalink")
    if not text:
        raise ValueError("text must not be empty")

    message = format_log(
        permalink,
        text,
        author_id=str(inp.get("author_id", "")).strip(),
        spec=str(inp.get("spec", "")).strip(),
    )
    posted = await ctx.step(
        "post-to-dm",
        lambda: ctx.post_to_slack(channel, message, thread_ts=thread_ts),
    )
    return {"posted": True, "ts": (posted or {}).get("ts")}
