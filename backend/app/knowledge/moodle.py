"""JKU Moodle scraper: log in with Playwright, then list your courses and their contents. Owner: A.

Credentials: MOODLE_USERNAME / MOODLE_PASSWORD in the gitignored .env. They are only typed into the
JKU login page in a local browser; never send them (or scraped course material) to Olostep or an LLM.
Output and the reusable browser session go to data/moodle/ (gitignored): course material is personal.

Run from backend/:  uv run python -m app.knowledge.moodle [--headed] [--limit N] [--all]
--headed opens a visible Edge window, e.g. to finish a second login factor by hand.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime
from html import unescape
from pathlib import Path
from typing import Any

import httpx

from app.knowledge.moodle_parse import parse_course_page
from app.shared.store import DATA, ROOT

BASE = os.getenv("MOODLE_URL", "https://moodle.jku.at").rstrip("/")
OUT = DATA / "moodle"
STATE = OUT / "state.json"
LOGIN_TIMEOUT_MS = 30_000
MANUAL_TIMEOUT_MS = 180_000


class MoodleError(RuntimeError):
    pass


def load_env(path: Path = ROOT / ".env") -> None:
    """Fill missing MOODLE_* variables from .env, so the CLI works without scripts/dev.sh."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(MOODLE_[A-Z_]+)\s*=\s*(.*)\s*$", line)
        if m and not os.getenv(m.group(1)):
            os.environ[m.group(1)] = m.group(2).strip().strip('"').strip("'")


def credentials() -> tuple[str, str]:
    user, pw = os.getenv("MOODLE_USERNAME", "").strip(), os.getenv("MOODLE_PASSWORD", "")
    if not user or not pw:
        raise MoodleError("Set MOODLE_USERNAME and MOODLE_PASSWORD in .env")
    return user, pw


def _on_moodle(url: str) -> bool:
    return url.startswith(BASE) and "/login/" not in url


def login(headed: bool = False) -> list[dict[str, Any]]:
    """Return Moodle cookies, reusing data/moodle/state.json when that session is still valid."""
    from playwright.sync_api import TimeoutError as PWTimeout, sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=not headed)
        ctx = browser.new_context(storage_state=str(STATE) if STATE.exists() else None)
        page = ctx.new_page()
        page.goto(f"{BASE}/my/courses.php", wait_until="domcontentloaded")
        if _logged_in(page):
            cookies = ctx.cookies(BASE)
            browser.close()
            return cookies

        user, pw = credentials()
        page.goto(f"{BASE}/login/index.php", wait_until="domcontentloaded")
        try:
            page.wait_for_selector("input[name='Ecom_User_ID']", timeout=LOGIN_TIMEOUT_MS)
            page.fill("input[name='Ecom_User_ID']", user)
            page.fill("input[name='Ecom_Password']", pw)
            page.press("input[name='Ecom_Password']", "Enter")
            page.wait_for_url(lambda u: _on_moodle(u), timeout=MANUAL_TIMEOUT_MS if headed else LOGIN_TIMEOUT_MS)
            page.wait_for_load_state("domcontentloaded")
        except PWTimeout:
            where, msg = page.url.split("?")[0], " ".join(page.inner_text("body").split())[:300]
            browser.close()
            raise MoodleError(f"Login did not reach Moodle (now at {where}). Page says: {msg}. "
                              "If JKU asks for a second factor, rerun with --headed and finish it in the window.")
        _accept_policy(page)
        if not _logged_in(page):
            browser.close()
            raise MoodleError("Login finished but Moodle still shows a guest session")
        ctx.storage_state(path=str(STATE))
        cookies = ctx.cookies(BASE)
        browser.close()
        return cookies


def _logged_in(page) -> bool:
    page.goto(f"{BASE}/my/courses.php", wait_until="domcontentloaded")
    html = page.content()
    return _on_moodle(page.url) and "logout.php" in html \
        and "als Gast angemeldet" not in html and "logged in as a guest" not in html


def _accept_policy(page) -> None:
    """JKU shows a terms-of-use banner on first visit; confirm it so later pages render normally."""
    for label in ("Fortsetzen", "Continue"):
        btn = page.get_by_role("button", name=label)
        if btn.count():
            btn.first.click()
            page.wait_for_load_state("domcontentloaded")
            return


def client(cookies: list[dict[str, Any]]) -> httpx.Client:
    jar = httpx.Cookies()
    for c in cookies:
        jar.set(c["name"], c["value"], domain=c["domain"], path=c.get("path", "/"))
    return httpx.Client(cookies=jar, follow_redirects=True, timeout=30,
                        headers={"User-Agent": "Mozilla/5.0 EinsteinML"})


def sesskey(html: str) -> str:
    m = re.search(r'"sesskey":"([^"]+)"', html) or re.search(r'name="sesskey"\s+value="([^"]+)"', html)
    if not m:
        raise MoodleError("No sesskey on the page: the session is probably not logged in")
    return m.group(1)


def courses_from_ajax(body: Any) -> list[dict[str, Any]]:
    """Unwrap Moodle's lib/ajax/service.php response for the course-overview call."""
    if not isinstance(body, list) or not body:
        raise MoodleError(f"Unexpected ajax response: {str(body)[:200]}")
    first = body[0]
    if first.get("error"):
        raise MoodleError(f"Moodle ajax error: {first.get('exception', {}).get('message', first)}")
    return [{"id": c["id"], "fullname": unescape(c.get("fullname", "")), "shortname": unescape(c.get("shortname", "")),
             "category": unescape(c.get("coursecategory", "")),
             "url": c.get("viewurl", f"{BASE}/course/view.php?id={c['id']}"),
             "summary": unescape(re.sub(r"<[^>]+>", " ", c.get("summary") or "")).strip()}
            for c in first.get("data", {}).get("courses", [])]


def list_courses(http: httpx.Client, classification: str = "inprogress") -> list[dict[str, Any]]:
    """classification: "inprogress" (this semester, as on Meine Kurse), "all", "past" or "future"."""
    key = sesskey(http.get(f"{BASE}/my/courses.php").text)
    method = "core_course_get_enrolled_courses_by_timeline_classification"
    r = http.post(f"{BASE}/lib/ajax/service.php", params={"sesskey": key, "info": method},
                  json=[{"index": 0, "methodname": method,
                         "args": {"offset": 0, "limit": 0, "classification": classification, "sort": "fullname"}}])
    r.raise_for_status()
    return courses_from_ajax(r.json())


def course_contents(http: httpx.Client, course_id: int) -> dict[str, Any]:
    r = http.get(f"{BASE}/course/view.php", params={"id": course_id})
    if not _on_moodle(str(r.url)):
        raise MoodleError(f"Course {course_id} redirected to {str(r.url).split('?')[0]}: session expired")
    return parse_course_page(r.text)


def scrape(headed: bool = False, limit: int | None = None, classification: str = "inprogress") -> Path:
    cookies = login(headed=headed)
    with client(cookies) as http:
        courses = list_courses(http, classification)
        print(f"{len(courses)} courses")
        for c in courses[:limit]:
            page = course_contents(http, c["id"])
            c["sections"] = page["sections"]
            n = sum(len(s["activities"]) for s in page["sections"])
            print(f"  {c['fullname']}: {len(page['sections'])} sections, {n} activities")
    out = OUT / "courses.json"
    out.write_text(json.dumps({"scraped_at": datetime.now().isoformat(timespec="seconds"), "source": BASE,
                               "courses": courses}, indent=1, ensure_ascii=False), encoding="utf-8")
    export_js(out)
    return out


_TYPE_PREFIX = re.compile(r"^((?:VL|UE|KV|SE|PR|KS|PS|IK)(?:\s*/\s*(?:VL|UE|KV|SE|PR|KS|PS|IK))*)\s+(.+)$")


def split_fullname(fullname: str) -> tuple[str, str]:
    """'344.036, VL Probabilistic Models, Gerhard Widmer, 2026W' -> ('VL', 'Probabilistic Models')."""
    parts = [p.strip() for p in fullname.split(",")]
    title = parts[1] if len(parts) > 1 else parts[0]
    m = _TYPE_PREFIX.match(title)
    return (re.sub(r"\s+", "", m.group(1)), m.group(2)) if m else ("", title)


def export_js(courses_json: Path) -> Path:
    """Write moodle-data.js (window.MOODLE) next to courses.json so docs/jku-courses.html can load it over file://."""
    data = json.loads(courses_json.read_text(encoding="utf-8"))
    out = []
    for c in data["courses"]:
        kind, name = split_fullname(c["fullname"])
        out.append({"name": name, "type": kind, "url": c.get("url"), "sections": [
            s for s in c.get("sections", []) if s["activities"] or s["summary"]]})
    js = courses_json.with_name("moodle-data.js")
    js.write_text("window.MOODLE = " + json.dumps({"scraped_at": data.get("scraped_at"), "courses": out},
                                                  ensure_ascii=False) + ";\n", encoding="utf-8")
    return js


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--headed", action="store_true", help="show the browser, e.g. for a second login factor")
    ap.add_argument("--limit", type=int, help="only fetch contents of the first N courses")
    ap.add_argument("--all", action="store_true", help="all enrolled courses, not just this semester's")
    args = ap.parse_args()
    load_env()
    try:
        print("wrote", scrape(headed=args.headed, limit=args.limit,
                              classification="all" if args.all else "inprogress"))
    except MoodleError as e:
        raise SystemExit(f"Moodle: {e}")


if __name__ == "__main__":
    main()
