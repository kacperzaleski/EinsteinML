"""The only place that talks to an LLM. Use complete() for text, structured() for typed JSON.

Three providers:
- "anthropic" (default): Claude. Credentials: `ant auth login` once, or ANTHROPIC_API_KEY in .env.
- "grok": xAI Grok over its REST Responses API. Credentials: XAI_API_KEY in .env.
- "openai": OpenAI over its REST Responses API. Credentials: OPENAI_API_KEY in .env.

Pick the default with EINSTEIN_PROVIDER, or select a provider per call. If the chosen provider has no
credentials, another configured provider is used, so one key is enough to get a live demo.

Works without credentials: check available() and fall back to fixture/mock data.
"""
import json
import os
from functools import lru_cache
from collections.abc import Iterator
from typing import Literal, TypeVar

import anthropic
import httpx
from pydantic import BaseModel

Provider = Literal["anthropic", "grok", "openai"]

MODEL = os.getenv("EINSTEIN_MODEL", "claude-opus-5-5")
GROK_MODEL = os.getenv("GROK_MODEL", "grok-4.3")
GROK_BASE_URL = os.getenv("GROK_BASE_URL", "https://api.grok.com/v1")
# Server-side web search: xAI's docs show it on grok-4.7; override if a cheaper model supports it.
GROK_SEARCH_MODEL = os.getenv("GROK_SEARCH_MODEL", "grok-4.7")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
_provider = os.getenv("EINSTEIN_PROVIDER", "anthropic").lower()
PROVIDER: Provider = _provider if _provider in ("anthropic", "grok", "openai") else "anthropic"
# On a safety decline the API re-runs the request on a fallback model inside the same call.
_FALLBACK = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
# Our effort levels -> Grok's reasoning.effort. "xhigh" exists only on grok-4.6+, so cap at "high".
_GROK_EFFORT = {"low": "low", "medium": "medium", "high": "high", "xhigh": "high", "max": "high"}

T = TypeVar("T", bound=BaseModel)


class LLMUnavailable(RuntimeError):
    pass


@lru_cache
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic()


def _anthropic_ok() -> bool:
    try:
        c = _client()
    except TypeError:  # no Anthropic API key or CLI credentials configured
        return False
    return any(getattr(c, k, None) for k in ("api_key", "auth_token", "credentials"))


def _openai_key() -> str:
    return os.getenv("OPENAI_API_KEY", "").strip().strip("\"'")


_warned_bad_key = False


def _grok_key() -> str:
    """The xAI key, or "" if unset or not an xAI key (xAI keys start with "xai-"; others get HTTP 400)."""
    global _warned_bad_key
    k = os.getenv("XAI_API_KEY", "").strip().strip("\"'")
    if k and not k.startswith("xai-"):
        if not _warned_bad_key:
            print("EinsteinML: XAI_API_KEY is not an xAI key (should start with xai-); ignoring it.")
            _warned_bad_key = True
        return ""
    return k


def _resolve(provider: Provider | None) -> Provider:
    """Use the requested provider, falling back through the other configured providers."""
    want = provider or PROVIDER
    has = {"anthropic": _anthropic_ok(), "grok": bool(_grok_key()), "openai": bool(_openai_key())}
    order = [want, *(p for p in ("anthropic", "grok", "openai") if p != want)]
    for candidate in order:
        if has[candidate]:
            return candidate
    raise LLMUnavailable("no LLM credentials (set ANTHROPIC_API_KEY, XAI_API_KEY, or OPENAI_API_KEY)")


def available(provider: Provider | None = None) -> bool:
    """True if some provider can serve a call (the requested one, or the other as a fallback)."""
    try:
        _resolve(provider)
        return True
    except LLMUnavailable:
        return False


def active_model(provider: Provider | None = None) -> str:
    """Model id a call would use right now, e.g. for /api/health."""
    try:
        active = _resolve(provider)
        return {"grok": GROK_MODEL, "openai": OPENAI_MODEL, "anthropic": MODEL}[active]
    except LLMUnavailable:
        return MODEL


def _check(resp) -> None:
    if resp.stop_reason == "refusal":
        raise LLMUnavailable("model declined the request")


# --- Grok ---------------------------------------------------------------------------------------

def _grok(system: str, messages: list[dict], effort: str, max_tokens: int, schema: type[BaseModel] | None,
          tools: list[dict] | None = None, model: str | None = None) -> dict:
    body: dict = {
        "model": model or GROK_MODEL,
        "instructions": system,
        "input": [{"role": m["role"], "content": m["content"]} for m in messages],
        "max_output_tokens": max_tokens,
        "reasoning": {"effort": _GROK_EFFORT.get(effort, "medium")},
        "store": False,
    }
    if tools:
        body["tools"] = tools
        body["include"] = ["no_inline_citations"]
    if schema is not None:
        body["text"] = {"format": {"type": "json_schema", "name": schema.__name__,
                                   "schema": schema.model_json_schema()}}
    try:
        r = httpx.post(f"{GROK_BASE_URL}/responses", json=body, timeout=300,
                       headers={"Authorization": f"Bearer {_grok_key()}"})
    except httpx.HTTPError as e:
        raise LLMUnavailable(f"grok request failed: {e}") from e
    if r.status_code >= 400:  # bad key (400/401), out of credits, rate limited, outage: callers fall back
        raise LLMUnavailable(f"grok error {r.status_code}: {r.text[:300]}")
    return r.json()


def _grok_text(data: dict) -> str:
    """Join the output_text parts of a Responses API result."""
    parts = [c.get("text", "")
             for item in data.get("output", []) if item.get("type") == "message"
             for c in item.get("content", []) if c.get("type") == "output_text"]
    refusals = [c.get("refusal", "")
                for item in data.get("output", []) if item.get("type") == "message"
                for c in item.get("content", []) if c.get("type") == "refusal"]
    if not parts and refusals:
        raise LLMUnavailable("model declined the request")
    return "".join(parts)


# --- OpenAI -------------------------------------------------------------------------------------

def _strict_schema(node):
    """OpenAI strict mode: every object needs additionalProperties=false and all properties required."""
    if isinstance(node, dict):
        node = {k: ({n: _strict_schema(sub) for n, sub in v.items()} if k in ("properties", "$defs") and isinstance(v, dict)
                    else _strict_schema(v)) for k, v in node.items() if k not in ("default", "title")}
        if node.get("type") == "object" or "properties" in node:
            node["additionalProperties"] = False
            node["required"] = list(node.get("properties", {}))
        return node
    if isinstance(node, list):
        return [_strict_schema(v) for v in node]
    return node


def _openai(system: str, messages: list[dict], max_tokens: int,
            schema: type[BaseModel] | None = None) -> dict:
    body: dict = {
        "model": OPENAI_MODEL,
        "instructions": system,
        "input": [{"role": m["role"], "content": m["content"]} for m in messages],
        "max_output_tokens": max_tokens,
        "store": False,
    }
    if schema is not None:
        body["text"] = {"format": {"type": "json_schema", "name": schema.__name__.strip("_") or "out",
                                    "schema": _strict_schema(schema.model_json_schema()), "strict": True}}
    try:
        r = httpx.post("https://api.openai.com/v1/responses", json=body, timeout=300,
                       headers={"Authorization": f"Bearer {_openai_key()}"})
    except httpx.HTTPError as e:
        raise LLMUnavailable(f"openai request failed: {e}") from e
    if r.status_code >= 400:
        raise LLMUnavailable(f"openai error {r.status_code}: {r.text[:300]}")
    return r.json()


def _openai_text(data: dict) -> str:
    parts = [c.get("text", "")
             for item in data.get("output", []) if item.get("type") == "message"
             for c in item.get("content", []) if c.get("type") == "output_text"]
    refusals = [c.get("refusal", "")
                for item in data.get("output", []) if item.get("type") == "message"
                for c in item.get("content", []) if c.get("type") == "refusal"]
    if not parts and refusals:
        raise LLMUnavailable("model declined the request")
    return "".join(parts)


# --- Public API ---------------------------------------------------------------------------------

def complete(system: str, messages: list[dict], effort: str = "medium", max_tokens: int = 16000,
             provider: Provider | None = None) -> str:
    """messages: [{"role": "user"|"assistant", "content": str}, ...]"""
    active = _resolve(provider)
    if active == "grok":
        return _grok_text(_grok(system, messages, effort, max_tokens, schema=None))
    if active == "openai":
        return _openai_text(_openai(system, messages, max_tokens))
    try:
        resp = _client().beta.messages.create(
            model=MODEL, max_tokens=max_tokens, system=system, messages=messages,
            output_config={"effort": effort}, **_FALLBACK,
        )
    except (anthropic.AuthenticationError, TypeError) as e:  # TypeError: no credentials resolved at all
        raise LLMUnavailable("no valid Anthropic credentials") from e
    _check(resp)
    return "".join(b.text for b in resp.content if b.type == "text")


def _responses_stream(url: str, key: str, body: dict) -> Iterator[str]:
    body["stream"] = True
    try:
        with httpx.stream("POST", url, json=body, timeout=300,
                          headers={"Authorization": f"Bearer {key}"}) as response:
            if response.status_code >= 400:
                detail = response.read().decode(errors="replace")[:300]
                raise LLMUnavailable(f"stream request failed {response.status_code}: {detail}")
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if not raw or raw == "[DONE]":
                    continue
                try:
                    event = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                event_type = event.get("type", "")
                if event_type in ("response.output_text.delta", "output_text.delta"):
                    delta = event.get("delta", "")
                    if delta:
                        yield delta
                elif event_type in ("response.failed", "error"):
                    raise LLMUnavailable("model stream failed")
    except httpx.HTTPError as e:
        raise LLMUnavailable(f"stream request failed: {e}") from e


def stream_complete(system: str, messages: list[dict], effort: str = "medium", max_tokens: int = 16000,
                    provider: Provider | None = None) -> Iterator[str]:
    """Yield generated text deltas from the selected provider."""
    active = _resolve(provider)
    if active == "anthropic":
        try:
            with _client().beta.messages.stream(
                model=MODEL, max_tokens=max_tokens, system=system, messages=messages,
                output_config={"effort": effort}, **_FALLBACK,
            ) as response:
                yield from response.text_stream
        except (anthropic.AuthenticationError, TypeError) as e:
            raise LLMUnavailable("no valid Anthropic credentials") from e
        return

    request = {
        "model": GROK_MODEL if active == "grok" else OPENAI_MODEL,
        "instructions": system,
        "input": [{"role": m["role"], "content": m["content"]} for m in messages],
        "max_output_tokens": max_tokens,
        "store": False,
    }
    if active == "grok":
        request["reasoning"] = {"effort": _GROK_EFFORT.get(effort, "medium")}
        yield from _responses_stream(f"{GROK_BASE_URL}/responses", _grok_key(), request)
    else:
        yield from _responses_stream("https://api.openai.com/v1/responses", _openai_key(), request)


def structured(system: str, prompt: str, schema: type[T], effort: str = "medium", max_tokens: int = 16000,
               provider: Provider | None = None) -> T:
    """One user prompt in, a validated `schema` instance out."""
    active = _resolve(provider)
    if active == "grok":
        text = _grok_text(_grok(system, [{"role": "user", "content": prompt}], effort, max_tokens, schema=schema))
        return schema.model_validate_json(text)
    if active == "openai":
        text = _openai_text(_openai(system, [{"role": "user", "content": prompt}], max_tokens, schema=schema))
        try:
            return schema.model_validate_json(text)
        except ValueError as e:  # runaway or truncated JSON: let callers use their offline fallback
            raise LLMUnavailable(f"openai returned invalid JSON: {str(e)[:120]}") from e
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


def web_search(system: str, prompt: str, schema: type[T], allowed_domains: list[str] | None = None,
               effort: str = "low", max_tokens: int = 8000) -> tuple[T, set[str]]:
    """Grok with server-side web search. Returns (parsed answer, every URL the search actually visited).

    Callers must keep only URLs in that set: the model may still write a plausible URL it never saw.
    Needs XAI_API_KEY (no Claude fallback: this is Grok's server-side tool).
    """
    if not _grok_key():
        raise LLMUnavailable("web search needs XAI_API_KEY")
    tool: dict = {"type": "web_search"}
    if allowed_domains:
        tool["allowed_domains"] = allowed_domains[:5]
    data = _grok(system, [{"role": "user", "content": prompt}], effort, max_tokens, schema=schema,
                 tools=[tool], model=GROK_SEARCH_MODEL)
    seen = set(data.get("citations") or [])
    for item in data.get("output", []):
        for c in item.get("content", []) if item.get("type") == "message" else []:
            seen |= {a["url"] for a in c.get("annotations", []) if a.get("type") == "url_citation" and a.get("url")}
    return schema.model_validate_json(_grok_text(data)), seen
