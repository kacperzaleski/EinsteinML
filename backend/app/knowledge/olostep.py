"""Olostep scrape client. Owner: A. Key: OLOSTEP_API_KEY (server .env only)."""
from __future__ import annotations

import os
from typing import Any

import httpx

BASE_URL = "https://api.olostep.com/v1"
# JKU Artificial Intelligence program overviews in the Studienhandbuch.
JKU_AI_BSC = "https://studienhandbuch.jku.at/uk033536?lang=de"
JKU_AI_MSC = "https://studienhandbuch.jku.at/uk066993?lang=de"


class OlostepError(RuntimeError):
    pass


def available() -> bool:
    return bool(os.getenv("OLOSTEP_API_KEY", "").strip())


def _headers() -> dict[str, str]:
    key = os.getenv("OLOSTEP_API_KEY", "").strip()
    if not key:
        raise OlostepError("OLOSTEP_API_KEY not set")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def scrape(url: str, *, formats: list[str] | None = None, wait_ms: int = 0) -> dict[str, Any]:
    """POST /v1/scrapes. Returns the full JSON body (synchronous)."""
    payload: dict[str, Any] = {
        "url_to_scrape": url,
        "formats": formats or ["markdown", "text"],
    }
    if wait_ms:
        payload["wait_before_scraping"] = wait_ms
    with httpx.Client(timeout=120) as client:
        r = client.post(f"{BASE_URL}/scrapes", headers=_headers(), json=payload)
    data = r.json()
    if r.status_code >= 400 or data.get("object") == "error":
        detail = data.get("detail") or data.get("title") or r.text
        raise OlostepError(f"Olostep scrape failed ({r.status_code}): {detail}")
    return data


def _content_from_result(result: dict[str, Any]) -> str:
    text = (result.get("markdown_content") or result.get("text_content") or "").strip()
    if text:
        return text
    # Large payloads: follow hosted URL when present.
    for key in ("markdown_hosted_url", "text_hosted_url", "html_hosted_url"):
        hosted = result.get(key)
        if not hosted:
            continue
        with httpx.Client(timeout=60) as client:
            r = client.get(hosted)
            r.raise_for_status()
            return r.text
    return ""


def scrape_text(url: str, *, wait_ms: int = 0) -> str:
    """Scrape a URL and return markdown/text content for ingest."""
    data = scrape(url, formats=["markdown", "text"], wait_ms=wait_ms)
    result = data.get("result") or {}
    text = _content_from_result(result)
    if not text:
        raise OlostepError(f"Olostep returned empty content for {url}")
    return text
