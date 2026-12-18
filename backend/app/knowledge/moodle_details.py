"""Fetch the detail page of Moodle activities (assignments, pages, files, quizzes, ...). Owner: A.

Reads data/moodle/courses.json (from app.knowledge.moodle), writes data/moodle/details.json (full texts),
data/moodle/details.js (truncated, for static HTML over file://) and downloads files to data/moodle/files/<course_id>/.
Course material is personal: nothing here leaves the machine.

Run from backend/:  uv run python -m app.knowledge.moodle_details [--headed] [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.knowledge import moodle
from app.knowledge.moodle import MoodleError, _on_moodle

TYPES = ("assign", "page", "resource", "quiz", "url", "checkmark")
FILES = moodle.OUT / "files"
MAX_BYTES = 40 * 1024 * 1024
DELAY = 0.3
JS_TEXT, JS_EXCERPT = 3000, 1500
INTRO_SEL = ".activity-description, #intro"
_WS = re.compile(r"\s+")


def _text(el: Any) -> str:
    if el is None:
        return ""
    for hidden in el.select(".accesshide, .sr-only, script, style"):
        hidden.decompose()
    return "\n".join(l for l in (_WS.sub(" ", s).strip() for s in el.get_text("\n").splitlines()) if l)


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def _links(root: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for a in root.select("a[href*='pluginfile.php']") if root else []:
        href = a["href"].strip()
        if href not in [o["url"] for o in out]:
            out.append({"name": _WS.sub(" ", a.get_text()).strip(), "url": href})
    return out


def _intro_nodes(soup: BeautifulSoup) -> list[Any]:
    nodes = soup.select(INTRO_SEL)
    return nodes[:1] if nodes else []


def parse_dates(html: str) -> dict[str, str]:
    """{"Opened": "Monday, 6 October 2026, 8:00 AM", "Due": ...} from the activity-dates block."""
    dates: dict[str, str] = {}
    for div in _soup(html).select("[data-region=activity-dates] > div, .activity-dates > div"):
        label, sep, value = _text(div).partition(":")
        if sep and value.strip():
            dates[label.strip()] = value.strip()
    return dates


def parse_status(html: str) -> dict[str, str]:
    status: dict[str, str] = {}
    for tr in _soup(html).select(".submissionstatustable tr"):
        cells = tr.find_all(["th", "td"], recursive=False)
        if len(cells) == 2 and (k := _text(cells[0])):
            status[k] = _text(cells[1]).replace("\n", " ")
    return status


def parse_assign(html: str) -> dict[str, Any]:
    soup = _soup(html)
    files = [l for n in soup.select(f"{INTRO_SEL}, #assign_files_tree") for l in _links(n)]
    return {"intro": "\n".join(_text(n) for n in _intro_nodes(soup)), "dates": parse_dates(html),
            "status": parse_status(html), "file_links": files}


def parse_page(html: str) -> dict[str, Any]:
    soup = _soup(html)
    main = soup.select_one("#region-main .box.generalbox") or soup.select_one("#region-main [role=main]") \
        or soup.select_one("#region-main")
    return {"content": _text(main), "dates": parse_dates(html), "file_links": _links(main)}


def parse_quiz(html: str) -> dict[str, Any]:
    """Quizzes and checkmarks: intro text, dates and, when shown as text, the checkmark exercise list."""
    soup = _soup(html)
    ex = soup.select(".examples, .checkmarkexamples, table.examples")
    return {"intro": "\n".join(_text(n) for n in _intro_nodes(soup)), "dates": parse_dates(html),
            "content": "\n".join(_text(n) for n in ex), "status": parse_status(html),
            "file_links": [l for n in soup.select(INTRO_SEL) for l in _links(n)]}


def find_file_link(html: str) -> dict[str, str] | None:
    """The main pluginfile.php link on a resource page that did not redirect straight to the file."""
    soup = _soup(html)
    for sel in (".resourceworkaround a[href*='pluginfile.php']", "#region-main a[href*='pluginfile.php']",
                "a[href*='pluginfile.php']"):
        links = _links(soup.select_one(sel).parent if soup.select_one(sel) else None)
        if links:
            return links[0]
    return None


def parse_url_target(html: str) -> str:
    a = _soup(html).select_one(".urlworkaround a[href], #region-main .urlworkaround a[href]")
    return a["href"].strip() if a else ""


def sanitize(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", unquote(name)).strip(" .")
    return name[:120] or "file"


def _filename(r: httpx.Response) -> str:
    cd = r.headers.get("content-disposition", "")
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
    return sanitize(m.group(1) if m else Path(urlparse(str(r.url)).path).name)


def pdf_text(path: Path) -> tuple[int, str]:
    import logging

    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    reader = PdfReader(str(path))
    return len(reader.pages), "\n".join((p.extract_text() or "") for p in reader.pages)


def _rel(p: Path) -> str:
    return p.relative_to(moodle.OUT.parent.parent).as_posix() if moodle.OUT.parent.parent in p.parents else str(p)


def _store(r: httpx.Response, course_id: int) -> dict[str, Any] | None:
    mime = r.headers.get("content-type", "").split(";")[0].strip().lower()
    size = int(r.headers.get("content-length") or 0)
    if mime.startswith(("video/", "audio/")) or size > MAX_BYTES:
        return None
    dest = FILES / str(course_id)
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / _filename(r)
    total = 0
    with path.open("wb") as f:
        for chunk in r.iter_bytes():
            total += len(chunk)
            if total > MAX_BYTES:
                f.close()
                path.unlink(missing_ok=True)
                return None
            f.write(chunk)
    info: dict[str, Any] = {"name": path.name, "path": _rel(path), "mime": mime, "bytes": total, "pages": None,
                            "text_path": None}
    if mime == "application/pdf" or path.suffix.lower() == ".pdf":
        try:
            info["pages"], text = pdf_text(path)
            txt = path.with_name(path.name + ".txt")
            txt.write_text(text, encoding="utf-8")
            info["text_path"] = _rel(txt)
        except Exception as e:  # noqa: BLE001 - encrypted/corrupt PDFs shouldn't stop the run
            info["error"] = f"pdf: {e}"[:200]
    return info


def _get(http: httpx.Client, url: str, course_id: int, follow: bool = True) -> httpx.Response:
    time.sleep(DELAY)
    r = http.send(http.build_request("GET", url), stream=True, follow_redirects=follow)
    if follow and not _on_moodle(str(r.url)):
        r.close()
        raise MoodleError(f"{url.split('?')[0]} redirected to {str(r.url).split('?')[0]}: session expired")
    return r


def download(http: httpx.Client, url: str, course_id: int) -> dict[str, Any] | None:
    r = _get(http, url, course_id)
    try:
        r.raise_for_status()
        if r.headers.get("content-type", "").startswith("text/html"):
            return None
        return _store(r, course_id)
    finally:
        r.close()


def fetch_activity(http: httpx.Client, url: str, typ: str, course_id: int) -> dict[str, Any]:
    out: dict[str, Any] = {"course_id": course_id, "type": typ, "intro": "", "dates": {}, "status": {},
                           "content": "", "files": []}
    r = _get(http, url, course_id, follow=typ != "url")
    try:
        if typ == "url" and r.is_redirect:
            out["content"] = r.headers.get("location", "")
            return out
        r.raise_for_status()
        if typ == "resource" and not r.headers.get("content-type", "").startswith("text/html"):
            if f := _store(r, course_id):
                out["files"].append(f)
            return out
        r.read()
        html = r.text
    finally:
        r.close()
    if "/login/" in str(r.url) and typ != "url":
        raise MoodleError("Got the login page: session expired")
    links: list[dict[str, str]] = []
    if typ == "assign":
        p = parse_assign(html)
        out.update(intro=p["intro"], dates=p["dates"], status=p["status"])
        links = p["file_links"]
    elif typ == "page":
        p = parse_page(html)
        out.update(content=p["content"], dates=p["dates"])
        links = p["file_links"]
    elif typ in ("quiz", "checkmark"):
        p = parse_quiz(html)
        out.update(intro=p["intro"], dates=p["dates"], content=p["content"], status=p["status"])
        links = p["file_links"]
    elif typ == "url":
        out["content"] = parse_url_target(html)
    elif typ == "resource":
        if link := find_file_link(html):
            links = [link]
    for link in links:
        try:
            if f := download(http, link["url"], course_id):
                out["files"].append(f)
        except httpx.HTTPError as e:
            out.setdefault("errors", []).append(f"{link['name']}: {e}"[:200])
    return out


def _read_excerpt(f: dict[str, Any]) -> str:
    if not f.get("text_path"):
        return ""
    p = moodle.OUT.parent.parent / f["text_path"]
    return _WS.sub(" ", p.read_text(encoding="utf-8", errors="ignore")).strip()[:JS_EXCERPT] if p.exists() else ""


def truncated(acts: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for url, a in acts.items():
        b = dict(a)
        for k in ("intro", "content"):
            b[k] = (a.get(k) or "")[:JS_TEXT]
        b["files"] = [{**f, "excerpt": _read_excerpt(f)} for f in a.get("files", [])]
        out[url] = b
    return out


def write_outputs(acts: dict[str, Any]) -> Path:
    scraped = datetime.now().isoformat(timespec="seconds")
    out = moodle.OUT / "details.json"
    out.write_text(json.dumps({"scraped_at": scraped, "activities": acts}, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    (moodle.OUT / "details.js").write_text(
        "window.MOODLE_DETAILS = " + json.dumps({"scraped_at": scraped, "activities": truncated(acts)},
                                                ensure_ascii=False) + ";\n", encoding="utf-8")
    return out


def todo(courses: dict[str, Any]) -> list[tuple[str, str, int, str]]:
    seen: set[str] = set()
    items = []
    for c in courses["courses"]:
        for s in c.get("sections", []):
            for a in s["activities"]:
                if a["type"] in TYPES and a.get("url") and a["url"] not in seen:
                    seen.add(a["url"])
                    items.append((a["url"], a["type"], c["id"], a["name"]))
    return items


def scrape(headed: bool = False, limit: int | None = None) -> Path:
    courses = json.loads((moodle.OUT / "courses.json").read_text(encoding="utf-8"))
    items = todo(courses)[:limit]
    acts: dict[str, Any] = {}
    with moodle.client(moodle.login(headed=headed)) as http:
        for i, (url, typ, cid, name) in enumerate(items, 1):
            try:
                acts[url] = {**fetch_activity(http, url, typ, cid), "name": name}
            except MoodleError:
                raise
            except (httpx.HTTPError, OSError) as e:
                acts[url] = {"course_id": cid, "type": typ, "name": name, "error": str(e)[:200], "intro": "",
                             "dates": {}, "status": {}, "content": "", "files": []}
                print(f"  failed {typ} {name}: {e}")
            if i % 25 == 0 or i == len(items):
                print(f"{i}/{len(items)}")
    return write_outputs(acts)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--limit", type=int, help="only fetch the first N activities")
    args = ap.parse_args()
    moodle.load_env()
    try:
        print("wrote", scrape(headed=args.headed, limit=args.limit))
    except MoodleError as e:
        raise SystemExit(f"Moodle: {e}")


if __name__ == "__main__":
    main()
