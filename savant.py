"""Minimal client for the SubQ API (OpenAI-compatible Chat Completions)."""
import json
import os
from pathlib import Path
from urllib import request as _request
from urllib.error import HTTPError, URLError

BASE_URL = "https://api.subq.ai/v1"
MODEL = "subq-savant-1.4"
DOTENV_PATH = Path(".env")


class SavantError(Exception):
    pass


def load_env(path: Path | None = None) -> None:
    """Load KEY=VALUE lines from .env into os.environ without overwriting."""
    p = Path(path) if path is not None else DOTENV_PATH
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def chat(
    messages: list[dict],
    response_format: dict | None = None,
    max_tokens: int = 8000,
    reasoning_effort: str | None = None,
    timeout: int = 600,
) -> str:
    load_env()
    key = os.environ.get("SUBQ_API_KEY")
    if not key:
        raise SavantError("SUBQ_API_KEY is not set")
    payload = {"model": MODEL, "messages": messages, "max_tokens": max_tokens}
    if response_format is not None:
        payload["response_format"] = response_format
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort
    req = _request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:500]
        raise SavantError(f"Savant HTTP {e.code}: {body}") from e
    except URLError as e:
        raise SavantError(f"Savant connection failed: {e.reason}") from e
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SavantError(f"Savant returned non-JSON: {raw[:200]!r}") from e
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise SavantError(f"Unexpected Savant response: {str(data)[:300]}") from e
