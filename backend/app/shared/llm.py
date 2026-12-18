"""The only place that talks to Claude. Use complete() for text, structured() for typed JSON.

Works without credentials: check available() and fall back to fixture/mock data.
Credentials: `ant auth login` once, or ANTHROPIC_API_KEY in .env.
"""
import os
from functools import lru_cache
from typing import TypeVar

import anthropic
from pydantic import BaseModel

MODEL = os.getenv("EINSTEIN_MODEL", "claude-opus-5-5")
# On a safety decline the API re-runs the request on a fallback model inside the same call.
_FALLBACK = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

T = TypeVar("T", bound=BaseModel)


class LLMUnavailable(RuntimeError):
    pass


@lru_cache
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic()


def available() -> bool:
    """True if some credential resolved (API key, auth token, or an `ant auth login` profile)."""
    c = _client()
    return any(getattr(c, k, None) for k in ("api_key", "auth_token", "credentials"))


def _check(resp) -> None:
    if resp.stop_reason == "refusal":
        raise LLMUnavailable("model declined the request")


def complete(system: str, messages: list[dict], effort: str = "medium", max_tokens: int = 16000) -> str:
    """messages: [{"role": "user"|"assistant", "content": str}, ...]"""
    try:
        resp = _client().beta.messages.create(
            model=MODEL, max_tokens=max_tokens, system=system, messages=messages,
            output_config={"effort": effort}, **_FALLBACK,
        )
    except (anthropic.AuthenticationError, TypeError) as e:  # TypeError: no credentials resolved at all
        raise LLMUnavailable("no valid Anthropic credentials") from e
    _check(resp)
    return "".join(b.text for b in resp.content if b.type == "text")


def structured(system: str, prompt: str, schema: type[T], effort: str = "medium", max_tokens: int = 16000) -> T:
    """One user prompt in, a validated `schema` instance out."""
    try:
        resp = _client().beta.messages.parse(
            model=MODEL, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema, output_config={"effort": effort}, **_FALLBACK,
        )
    except (anthropic.AuthenticationError, TypeError) as e:  # TypeError: no credentials resolved at all
        raise LLMUnavailable("no valid Anthropic credentials") from e
    _check(resp)
    return resp.parsed_output
