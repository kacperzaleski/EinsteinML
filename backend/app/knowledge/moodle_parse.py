"""Parse Moodle 4.x course pages into sections and activities. Owner: A."""
import re
from html import unescape

from bs4 import BeautifulSoup

_WS = re.compile(r"\s+")


def _collapse(text: str) -> str:
    return _WS.sub(" ", text).strip()


def _course_title(soup: BeautifulSoup) -> str:
    for sel in (
        "#page-header h1.h2",
        ".page-header-headings h1.h2",
        "#page-header .h2",
        ".page-header-headings .h2",
    ):
        el = soup.select_one(sel)
        if el:
            return _collapse(el.get_text())
    title_tag = soup.find("title")
    if not title_tag:
        return ""
    part = title_tag.get_text().split("|")[0].strip()
    for prefix in ("Course: ", "Kurs: "):
        if part.startswith(prefix):
            part = part[len(prefix) :].strip()
            break
    return _collapse(part)


def _section_name(section: BeautifulSoup) -> str:
    sn = section.select_one(".sectionname")
    if sn:
        link = sn.find("a")
        return _collapse((link or sn).get_text())
    for attr in ("data-sectionname", "aria-label"):
        raw = section.get(attr)
        if raw:
            return _collapse(raw)
    return ""


def _section_summary(section: BeautifulSoup) -> str:
    for sel in (".summarytext", ".summary"):
        el = section.select_one(sel)
        if el:
            return _collapse(el.get_text())
    return ""


def _activity_type(activity: BeautifulSoup) -> str:
    for cls in activity.get("class") or []:
        if cls.startswith("modtype_"):
            return cls.removeprefix("modtype_")
    return ""


def _strip_accesshide(root: BeautifulSoup) -> None:
    for span in root.select(".accesshide"):
        span.decompose()


def _activity_link(activity: BeautifulSoup) -> str | None:
    a = activity.select_one("a.aalink")
    if a and a.get("href"):
        return a["href"].strip()
    name_el = activity.select_one(".activityname")
    if name_el:
        a = name_el.find("a", href=True)
        if a:
            return a["href"].strip()
    return None


def _activity_description(activity: BeautifulSoup) -> str:
    for sel in (".contentafterlink", ".activity-altcontent", ".description"):
        el = activity.select_one(sel)
        if el:
            return _collapse(el.get_text())
    return ""


def _plain_activity_name(activity: BeautifulSoup) -> str:
    raw = activity.get("data-activityname")
    if raw:
        return _collapse(raw)
    inst = activity.select_one(".instancename")
    if inst:
        _strip_accesshide(inst)
        return _collapse(inst.get_text())
    name_el = activity.select_one(".activityname")
    if name_el:
        _strip_accesshide(name_el)
        return _collapse(name_el.get_text())
    return ""


def _parse_activity(activity: BeautifulSoup) -> dict:
    act_type = _activity_type(activity)
    url = _activity_link(activity)
    description = _activity_description(activity)

    if act_type == "label":
        body = activity.select_one(".contentwithoutlink, .activity-content, .mod-indent-outer")
        root = body if body else activity
        _strip_accesshide(root)
        text = unescape(_collapse(root.get_text()))
        text = re.sub(r"^(Aktivität .+? auswählen|Select activity .+?)\s+", "", text)
        name = text[:120] if text else _plain_activity_name(activity)
        if not description:
            description = text
        return {"name": name, "type": act_type, "url": url, "description": description}

    name = _plain_activity_name(activity)
    return {"name": name, "type": act_type, "url": url, "description": description}


def _is_section_li(tag: object) -> bool:
    if not hasattr(tag, "name") or tag.name != "li":
        return False
    classes = tag.get("class") or []
    return "section" in classes and "main" in classes


def _is_activity_li(tag: object) -> bool:
    if not hasattr(tag, "name") or tag.name != "li":
        return False
    classes = tag.get("class") or []
    return "activity" in classes and any(c.startswith("modtype_") for c in classes)


def parse_course_page(html: str) -> dict:
    """Return {"title": str, "sections": [{"name": str, "summary": str, "activities": [{"name": str, "type": str, "url": str | None, "description": str}]}]}"""
    try:
        soup = BeautifulSoup(html or "", "html.parser")
    except Exception:
        return {"title": "", "sections": []}

    title = _course_title(soup)
    sections: list[dict] = []

    for section_el in soup.find_all(_is_section_li):
        activities = [_parse_activity(a) for a in section_el.find_all(_is_activity_li)]
        name = _section_name(section_el)
        if not name and not activities:
            continue
        sections.append(
            {
                "name": name,
                "summary": _section_summary(section_el),
                "activities": activities,
            }
        )

    return {"title": title, "sections": sections}