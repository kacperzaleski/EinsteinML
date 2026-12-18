"""Resource search for side quests (joint). Every URL returned here came from a real search result.

Sources: arXiv and Semantic Scholar (no key), YouTube Data API (YOUTUBE_API_KEY, optional), and Grok's
server-side web search for articles, plus videos when there is no YouTube key.
Each function returns [] on any network or API failure, so a quest still builds with what it has.
"""
import os
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import httpx
from pydantic import BaseModel

from app.shared import llm
from app.shared.schemas import Resource

TIMEOUT = 12
_UA = {"User-Agent": "EinsteinML/0.1 (study app)"}
_ATOM = "{http://www.w3.org/2005/Atom}"


def _get(url: str, **params) -> httpx.Response | None:
    try:
        r = httpx.get(url, params=params, headers=_UA, timeout=TIMEOUT, follow_redirects=True)
        return r if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


def arxiv(query: str, n: int = 4) -> list[Resource]:
    r = _get("https://export.arxiv.org/api/query", search_query=f"all:{query}", max_results=n, sortBy="relevance")
    if not r:
        return []
    out = []
    try:
        for e in ET.fromstring(r.text).iter(f"{_ATOM}entry"):
            title = " ".join((e.findtext(f"{_ATOM}title") or "").split())
            url = (e.findtext(f"{_ATOM}id") or "").strip().replace("http://", "https://")
            year = (e.findtext(f"{_ATOM}published") or "")[:4]
            if title and url:
                out.append(Resource(kind="paper", title=title, url=url, source="arxiv",
                                    year=int(year) if year.isdigit() else None))
    except ET.ParseError:
        return []
    return out


def semantic_scholar(query: str, n: int = 5) -> list[Resource]:
    """Sorted by citations, so the seminal papers come first."""
    headers = {**_UA, **({"x-api-key": k} if (k := os.getenv("S2_API_KEY")) else {})}
    try:
        r = httpx.get("https://api.semanticscholar.org/graph/v1/paper/search", headers=headers, timeout=TIMEOUT,
                      params={"query": query, "limit": n, "fields": "title,url,year,citationCount,externalIds"})
    except httpx.HTTPError:
        return []
    if r.status_code != 200:
        return []
    papers = sorted(r.json().get("data") or [], key=lambda p: -(p.get("citationCount") or 0))
    out = []
    for p in papers:
        ax = (p.get("externalIds") or {}).get("ArXiv")
        url = f"https://arxiv.org/abs/{ax}" if ax else p.get("url")
        if p.get("title") and url:
            out.append(Resource(kind="paper", title=p["title"], url=url, source="semantic-scholar",
                                year=p.get("year"), why=f"{p.get('citationCount') or 0} citations"))
    return out


def youtube(query: str, n: int = 4) -> list[Resource]:
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        return []
    r = _get("https://www.googleapis.com/youtube/v3/search", part="snippet", type="video", maxResults=n,
             q=query, key=key, relevanceLanguage="en", safeSearch="strict")
    if not r:
        return []
    return [Resource(kind="video", title=i["snippet"]["title"], source="youtube",
                     url=f"https://www.youtube.com/watch?v={i['id']['videoId']}",
                     why=i["snippet"].get("channelTitle", ""))
            for i in r.json().get("items", []) if i.get("id", {}).get("videoId")]


class _Found(BaseModel):
    title: str
    url: str
    kind: str  # "article" or "video"
    why: str


class _Results(BaseModel):
    results: list[_Found]


def web(query: str, level: str, videos: bool, n: int = 4) -> list[Resource]:
    """Grok web search for articles (and videos if asked). Keeps only URLs the search really visited."""
    want = "articles, tutorials or blog posts" + (" and YouTube videos" if videos else "")
    try:
        found, seen = llm.web_search(
            system="You find learning resources. Use web search. Only return pages you actually opened.",
            prompt=(f"Find up to {n} high-quality {want} for a {level} student learning: {query}. "
                    "Prefer well-known authors, university courses and established blogs. "
                    'For each, give title, exact url, kind ("article" or "video") and one short reason.'),
            schema=_Results)
    except (llm.LLMUnavailable, httpx.HTTPError, ValueError):
        return []
    out = []
    for f in found.results:
        if f.url not in seen:  # the model wrote a URL its search never returned: drop it
            continue
        kind = "video" if f.kind == "video" or "youtube.com" in f.url or "youtu.be" in f.url else "article"
        if kind == "video" and not videos:
            continue
        out.append(Resource(kind=kind, title=f.title, url=f.url, source="web", why=f.why))
    return out


def alive(url: str) -> bool:
    """False only for a dead link (404/410 or unreachable); sites that block bots still count as alive."""
    try:
        r = httpx.head(url, headers=_UA, timeout=8, follow_redirects=True)
        if r.status_code == 405:
            r = httpx.get(url, headers=_UA, timeout=8, follow_redirects=True)
        return r.status_code not in (404, 410)
    except httpx.HTTPError:
        return False


def resources(paper_query: str, video_query: str, article_query: str, level: str) -> list[Resource]:
    """Everything for one quest step, deduplicated by URL and checked for dead links."""
    has_yt = bool(os.getenv("YOUTUBE_API_KEY"))
    jobs = [lambda: semantic_scholar(paper_query), lambda: arxiv(paper_query),
            lambda: web(article_query or video_query, level, videos=not has_yt)]
    if has_yt:
        jobs.append(lambda: youtube(video_query))
    with ThreadPoolExecutor(len(jobs)) as ex:
        found = [r for rs in ex.map(lambda f: f(), jobs) for r in rs]
    uniq = list({r.url: r for r in found}.values())
    with ThreadPoolExecutor(8) as ex:
        ok = list(ex.map(lambda r: alive(r.url), uniq))
    return [r for r, good in zip(uniq, ok) if good]
