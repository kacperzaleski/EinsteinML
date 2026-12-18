"""Export data/splits/<slug>.js knowledge splits into Obsidian vaults under data/vault/<slug>/."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SPLITS_DIR = ROOT / "data" / "splits"
VAULT_ROOT = ROOT / "data" / "vault"

JS_HEADER = "window.SPLITS = window.SPLITS || {};\n"
WINDOWS_PATH_BUDGET = 240
_WIN_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIKILINK_RE = re.compile(r"(?<!!)\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|([^\]]+))?\]\]")


def parse_split_js(text: str) -> tuple[str, dict[str, Any]]:
    if not text.startswith(JS_HEADER):
        raise ValueError("split file must start with window.SPLITS bootstrap line")
    rest = text[len(JS_HEADER) :]
    m = re.match(
        r'window\.SPLITS\[(?P<q>["\'])(?P<slug>(?:\\.|[^"\'\\])+)\1\]\s*=\s*',
        rest,
        flags=re.DOTALL,
    )
    if not m:
        raise ValueError("could not find window.SPLITS[slug] = ... assignment")
    slug = json.loads(f'"{m.group("slug")}"') if "\\" in m.group("slug") else m.group("slug")
    payload_start = m.end()
    decoder = json.JSONDecoder()
    obj, end = decoder.raw_decode(rest, payload_start)
    tail = rest[end:].lstrip()
    if tail and not tail.startswith(";"):
        raise ValueError(f"unexpected trailing content after JSON object: {tail[:40]!r}")
    if not isinstance(obj, dict):
        raise ValueError("split payload must be a JSON object")
    return slug, obj


def load_split_path(path: Path) -> tuple[str, dict[str, Any]]:
    return parse_split_js(path.read_text(encoding="utf-8"))


def sanitize_segment(text: str, fallback: str = "item") -> str:
    text = _WIN_INVALID.sub("-", text or "")
    text = re.sub(r"\s+", " ", text).strip(" .")
    if not text:
        text = fallback
    if len(text) > 80:
        # Windows drops trailing dots and spaces from path segments, so never end on them.
        text = text[:77].rstrip(" .") + "~"
    return text


def hex_rgb(r: int, g: int, b: int) -> int:
    return (r << 16) + (g << 8) + b


def yaml_scalar(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    s = str(value)
    if not s:
        return '""'
    if re.fullmatch(r"[A-Za-z0-9_./:-]+", s):
        return s
    return json.dumps(s, ensure_ascii=False)


def fmt_frontmatter(meta: dict[str, Any]) -> str:
    lines = ["---"]
    for key, val in meta.items():
        if val is None or val == "" or val == []:
            continue
        if key == "tags" and isinstance(val, list):
            if not val:
                continue
            lines.append("tags:")
            for t in val:
                lines.append(f"  - {yaml_scalar(t)}")
        else:
            lines.append(f"{key}: {yaml_scalar(val)}")
    lines.append("---")
    return "\n".join(lines)


def wikilink(target: str, display: str | None = None) -> str:
    if display and display != target:
        return f"[[{target}|{display}]]"
    return f"[[{target}]]"


def link_list(targets: list[str], displays: dict[str, str] | None = None) -> str:
    if not targets:
        return "_None_"
    displays = displays or {}
    return ", ".join(wikilink(t, displays.get(t)) for t in targets)


@dataclass
class NotePlan:
    rel_path: str  # vault-relative, forward slashes, with .md
    link_target: str  # without .md
    display: str
    entity_type: str
    body: str
    frontmatter: dict[str, Any]


@dataclass
class ExportStats:
    slug: str
    courses: int = 0
    parts: int = 0
    sessions: int = 0
    topics: int = 0
    assignments: int = 0
    notes: int = 0
    broken_links: list[str] = field(default_factory=list)


class VaultBuilder:
    def __init__(self, slug: str, data: dict[str, Any]) -> None:
        self.slug = slug
        self.data = data
        self.vault_dir = VAULT_ROOT / slug
        self.notes: list[NotePlan] = []
        self.link_targets: set[str] = set()
        self.id_to_link: dict[str, str] = {}
        self.id_meta: dict[str, dict[str, Any]] = {}
        self.children_of: dict[str, list[str]] = defaultdict(list)
        self.prereq_of: dict[str, list[str]] = defaultdict(list)
        self.required_by_assign: dict[str, list[str]] = defaultdict(list)
        self._used_paths: set[str] = set()
        self._part_link_by_key: dict[str, str] = {}

    def build(self) -> None:
        self._index_graph()
        self._plan_home()
        for course in self.data.get("courses") or []:
            self._plan_course(course)
        self._attach_reverse_sections()

    def _index_graph(self) -> None:
        for course in self.data.get("courses") or []:
            cname = course["name"]
            for part in course.get("parts") or []:
                ptype = part.get("type") or "part"
                for session in part.get("sessions") or []:
                    sid = session["id"]
                    self.id_meta[sid] = {
                        "type": "session",
                        "course": cname,
                        "part": ptype,
                    }
                    for topic in session.get("topics") or []:
                        self._index_topic(topic, cname, ptype, sid, parent_id=None)
                for assign in part.get("assignments") or []:
                    aid = assign["id"]
                    self.id_meta[aid] = {
                        "type": "assignment",
                        "course": cname,
                        "part": ptype,
                    }
                    for rid in assign.get("requires") or []:
                        self.required_by_assign[rid].append(aid)
                    for task in assign.get("tasks") or []:
                        for rid in task.get("requires") or []:
                            self.required_by_assign[rid].append(aid)

    def _index_topic(
        self,
        topic: dict[str, Any],
        course: str,
        part: str,
        session_id: str,
        parent_id: str | None,
    ) -> None:
        tid = topic["id"]
        self.id_meta[tid] = {
            "type": "topic",
            "course": course,
            "part": part,
            "session": session_id,
            "parent": parent_id,
        }
        if parent_id:
            self.children_of[parent_id].append(tid)
        for p in topic.get("prereqs") or []:
            self.prereq_of[p].append(tid)
        for child in topic.get("children") or []:
            self._index_topic(child, course, part, session_id, tid)

    def _unique_rel_path(self, desired: PurePosixPath) -> PurePosixPath:
        """Ensure vault-relative path is unique and within Windows length budget."""
        base = desired
        stem, suffix = base.stem, base.suffix or ".md"
        parent = str(base.parent)
        candidate = base
        n = 1
        while True:
            rel = str(candidate).replace("\\", "/")
            full = self.vault_dir / rel
            if (
                rel not in self._used_paths
                and len(str(full.resolve())) <= WINDOWS_PATH_BUDGET
            ):
                self._used_paths.add(rel)
                return candidate
            short = hashlib.sha1(rel.encode()).hexdigest()[:6]
            candidate = PurePosixPath(parent) / f"{stem}~{short}{suffix}"
            n += 1
            if n > 20:
                raise RuntimeError(f"could not allocate unique path for {desired}")

    def _register_note(self, rel_posix: PurePosixPath, **kwargs: Any) -> str:
        rel_posix = self._unique_rel_path(rel_posix)
        rel = str(rel_posix).replace("\\", "/")
        if not rel.endswith(".md"):
            rel += ".md"
            rel_posix = PurePosixPath(rel)
        link_target = rel[:-3]
        plan = NotePlan(
            rel_path=rel,
            link_target=link_target,
            display=kwargs["display"],
            entity_type=kwargs["entity_type"],
            body=kwargs.get("body", ""),
            frontmatter=kwargs.get("frontmatter", {}),
        )
        self.notes.append(plan)
        self.link_targets.add(link_target)
        eid = kwargs.get("entity_id")
        if eid:
            self.id_to_link[eid] = link_target
        return link_target

    def _plan_home(self) -> None:
        lines = [
            f"# {self.data.get('name', self.slug)}",
            "",
            self.data.get("about") or "",
            "",
            f"_Generated from split `{self.slug}` at {self.data.get('generated_at', '')}_",
            "",
            "## Courses",
            "",
        ]
        for course in self.data.get("courses") or []:
            cname = course["name"]
            course_link = self._course_link_name(cname)
            ns = sum(len(p.get("sessions") or []) for p in course.get("parts") or [])
            nt = 0
            na = 0
            for part in course.get("parts") or []:
                for session in part.get("sessions") or []:
                    nt += self._count_topics(session.get("topics") or [])
                na += len(part.get("assignments") or [])
            lines.append(
                f"- {wikilink(course_link, cname)} — {ns} sessions, {nt} topics, {na} assignments"
            )
        lines.extend(["", "## Map", "", "Open [[Semester.canvas]] for the column layout.", ""])
        fm = {"type": "home", "split": self.slug, "tags": ["home"]}
        self._register_note(
            PurePosixPath("Home.md"),
            display="Home",
            entity_type="home",
            frontmatter=fm,
            body="\n".join(lines),
        )

    def _count_topics(self, topics: list[dict[str, Any]]) -> int:
        n = 0
        for t in topics:
            n += 1
            n += self._count_topics(t.get("children") or [])
        return n

    def _course_dir(self, course_name: str) -> str:
        return sanitize_segment(course_name, "course")

    def _course_link_name(self, course_name: str) -> str:
        d = self._course_dir(course_name)
        return f"{d}/{sanitize_segment(course_name, 'course')}"

    def _part_folder(self, course_name: str, part_type: str, index: int) -> str:
        cd = self._course_dir(course_name)
        label = part_type
        if index:
            label = f"{part_type}-{index + 1}"
        return f"{cd}/{label}"

    def _plan_course(self, course: dict[str, Any]) -> None:
        cname = course["name"]
        cd = self._course_dir(cname)
        course_rel = PurePosixPath(f"{cd}/{sanitize_segment(cname, 'course')}.md")
        part_counts: dict[str, int] = defaultdict(int)

        part_links: list[str] = []
        for part in course.get("parts") or []:
            ptype = part.get("type") or "part"
            idx = part_counts[ptype]
            part_counts[ptype] += 1
            part_links.append(self._plan_part(course, part, ptype, idx))

        body_lines = [
            f"# {cname}",
            "",
            "Course hub for this split.",
            "",
            "## Parts",
            "",
            link_list(part_links, {p: p.split("/")[-1] for p in part_links}),
            "",
            "## Assignments",
            "",
        ]
        assign_links = [
            self.id_to_link[a["id"]]
            for part in course.get("parts") or []
            for a in part.get("assignments") or []
            if a["id"] in self.id_to_link
        ]
        body_lines.append(link_list(assign_links) if assign_links else "_None_")
        body_lines.append("")
        self._register_note(
            course_rel,
            display=cname,
            entity_type="course",
            frontmatter={"type": "course", "course": cname, "tags": ["course"]},
            body="\n".join(body_lines),
        )

    def _plan_part(
        self,
        course: dict[str, Any],
        part: dict[str, Any],
        ptype: str,
        index: int,
    ) -> str:
        cname = course["name"]
        folder = self._part_folder(cname, ptype, index)
        part_title = f"{cname} - {ptype}" if index == 0 else f"{cname} - {ptype} {index + 1}"
        part_rel = PurePosixPath(f"{folder}/{sanitize_segment(part_title, 'part')}.md")
        session_links: list[str] = []
        course_link = self._course_link_name(cname)

        part_key = f"{cname}\0{ptype}\0{index}"
        expected_rel = str(part_rel).replace("\\", "/")
        if not expected_rel.endswith(".md"):
            expected_rel += ".md"
        self._part_link_by_key[part_key] = expected_rel[:-3]

        for session in part.get("sessions") or []:
            session_links.append(
                self._plan_session(course, part, ptype, folder, session, part_key)
            )

        for assign in part.get("assignments") or []:
            self._plan_assignment(cname, ptype, folder, assign)

        moodle = part.get("moodle_url") or ""
        body = "\n".join(
            [
                f"# {part_title}",
                "",
                f"Part of {wikilink(course_link, cname)}.",
                "",
                f"Moodle: {moodle}" if moodle else "",
                "",
                "## Sessions",
                "",
                link_list(session_links),
                "",
            ]
        )
        link = self._register_note(
            part_rel,
            display=part_title,
            entity_type="part",
            entity_id=f"part:{cname}:{ptype}:{index}",
            frontmatter={
                "type": "part",
                "course": cname,
                "part": ptype,
                "tags": ["part"],
            },
            body=body,
        )
        self._part_link_by_key[part_key] = link
        return link

    def _session_slug(self, session: dict[str, Any]) -> str:
        tail = session["id"].split("/")[-1]
        slug = sanitize_segment(tail, "session")
        if len(slug) > 48:
            slug = "s-" + hashlib.sha1(session["id"].encode()).hexdigest()[:10]
        return slug

    def _path_len(self, rel: PurePosixPath) -> int:
        return len(str((self.vault_dir / str(rel)).resolve()))

    def _plan_session(
        self,
        course: dict[str, Any],
        part: dict[str, Any],
        ptype: str,
        part_folder: str,
        session: dict[str, Any],
        part_key: str,
    ) -> str:
        cname = course["name"]
        slug = self._session_slug(session)
        sess_rel = PurePosixPath(f"{part_folder}/{slug}.md")
        src = session.get("source") or {}
        deck = src.get("deck") if isinstance(src, dict) else None
        pages = src.get("pages") if isinstance(src, dict) else None
        source_lines = []
        if deck or pages:
            source_lines.append("## Source")
            source_lines.append("")
            if deck:
                source_lines.append(f"- Deck: `{deck}`")
            if pages:
                source_lines.append(f"- Pages: {pages}")
            source_lines.append("")

        topic_links: list[str] = []
        topic_root = PurePosixPath(part_folder) / slug
        session_flat = self._path_len(topic_root) > WINDOWS_PATH_BUDGET - 40
        for topic in session.get("topics") or []:
            topic_links.append(
                self._plan_topic(
                    topic,
                    cname,
                    ptype,
                    topic_root,
                    session["id"],
                    flat=session_flat,
                )
            )

        part_link = self._part_link_by_key[part_key]
        body = "\n".join(
            [
                f"# {session.get('name', session['id'])}",
                "",
                session.get("summary") or "_Session overview._",
                "",
                *source_lines,
                "## Topics",
                "",
                link_list(topic_links),
                "",
                "## Part of",
                "",
                wikilink(part_link),
                "",
            ]
        )
        return self._register_note(
            sess_rel,
            display=session.get("name", session["id"]),
            entity_type="session",
            entity_id=session["id"],
            frontmatter={
                "type": "session",
                "course": cname,
                "part": ptype,
                "id": session["id"],
                "pages": pages or "",
                "tags": ["session"],
            },
            body=body,
        )

    def _plan_topic(
        self,
        topic: dict[str, Any],
        course: str,
        part: str,
        topic_root: PurePosixPath,
        session_id: str,
        parent_chain: list[str] | None = None,
        flat: bool = False,
    ) -> str:
        parent_chain = parent_chain or []
        tid = topic["id"]
        name_slug = sanitize_segment(topic.get("name") or tid.split("/")[-1], "topic")
        if flat or self._prefer_flat(topic_root, parent_chain, name_slug):
            short = hashlib.sha1(tid.encode()).hexdigest()[:8]
            rel = PurePosixPath(f"{topic_root}/t-{short}.md")
            flat = True
        else:
            rel = topic_root
            for seg in parent_chain:
                rel = rel / (sanitize_segment(seg, "node")[:32].rstrip(" .") or "node")
            rel = PurePosixPath(f"{rel}/{name_slug}.md")
            if self._path_len(rel) > WINDOWS_PATH_BUDGET:
                short = hashlib.sha1(tid.encode()).hexdigest()[:8]
                rel = PurePosixPath(f"{topic_root}/t-{short}.md")
                flat = True

        is_leaf = not (topic.get("children") or [])
        tags = ["topic"]
        if is_leaf:
            tags.append("leaf")
        fm = {
            "type": "topic",
            "course": course,
            "part": part,
            "id": tid,
            "pages": topic.get("pages") or "",
            "level": topic.get("level"),
            "tags": tags,
        }
        body_parts = [
            f"# {topic.get('name', tid)}",
            "",
            topic.get("summary") or "",
            "",
        ]
        probe = topic.get("probe")
        answer = topic.get("answer")
        if isinstance(probe, dict):
            probe, answer = probe.get("question"), probe.get("answer", answer)
        if probe:
            body_parts.extend(
                [
                    "> [!question]- Probe",
                    f"> {probe}",
                    ">",
                    f"> **Answer:** {answer or '_—_'}",
                    "",
                ]
            )
        ont = topic.get("ontology")
        if ont:
            body_parts.extend(["## Ontology", "", f"`{ont}`", ""])

        parent_id = self.id_meta.get(tid, {}).get("parent")
        prereqs = topic.get("prereqs") or []
        children = [c["id"] for c in topic.get("children") or []]

        body_parts.extend(
            [
                "## Part of",
                "",
                "_Pending parent link_",
                "",
                "## Contains",
                "",
                "_Pending children_",
                "",
                "## Needs first",
                "",
                "_Pending prereqs_",
                "",
                "## Needed by",
                "",
                "_Pending reverse links_",
                "",
            ]
        )
        link = self._register_note(
            rel,
            display=topic.get("name", tid),
            entity_type="topic",
            entity_id=tid,
            frontmatter=fm,
            body="\n".join(body_parts),
        )

        for child in topic.get("children") or []:
            self._plan_topic(
                child,
                course,
                part,
                topic_root,
                session_id,
                parent_chain + [topic.get("name") or name_slug],
                flat=flat,
            )
        return link

    def _prefer_flat(self, topic_root: PurePosixPath, parent_chain: list[str], name_slug: str) -> bool:
        rel = topic_root
        for seg in parent_chain:
            rel = rel / sanitize_segment(seg, "node")
        rel = PurePosixPath(f"{rel}/{name_slug}.md")
        full = self.vault_dir / str(rel)
        return len(str(full.resolve())) > WINDOWS_PATH_BUDGET

    def _plan_assignment(
        self,
        course: str,
        part: str,
        part_folder: str,
        assign: dict[str, Any],
    ) -> str:
        aid = assign["id"]
        title = assign.get("name") or aid
        rel = PurePosixPath(f"{self._course_dir(course)}/Assignments/{sanitize_segment(title, 'assignment')}.md")
        req_links = [self.id_to_link[r] for r in assign.get("requires") or [] if r in self.id_to_link]
        task_lines = ["## Tasks", ""]
        for task in assign.get("tasks") or []:
            t_req = [self.id_to_link[r] for r in task.get("requires") or [] if r in self.id_to_link]
            task_lines.append(f"- **{task.get('name', 'Task')}** — requires {link_list(t_req)}")
        body = "\n".join(
            [
                f"# {title}",
                "",
                assign.get("summary") or "",
                "",
                f"URL: {assign.get('url') or ''}",
                "",
                "## Requires",
                "",
                link_list(req_links),
                "",
                *task_lines,
                "",
            ]
        )
        return self._register_note(
            rel,
            display=title,
            entity_type="assignment",
            entity_id=aid,
            frontmatter={
                "type": "assignment",
                "course": course,
                "part": part,
                "id": aid,
                "due": assign.get("due") or "",
                "status": assign.get("status") or "",
                "tags": ["assignment"],
            },
            body=body,
        )

    def _attach_reverse_sections(self) -> None:
        for note in self.notes:
            eid = note.frontmatter.get("id")
            if note.entity_type == "topic" and eid:
                meta = self.id_meta.get(eid, {})
                parent_id = meta.get("parent")
                if parent_id and parent_id in self.id_to_link:
                    parent_link = self.id_to_link[parent_id]
                else:
                    session_id = meta.get("session")
                    parent_link = self.id_to_link.get(session_id) if session_id else None

                children = self.children_of.get(eid, [])
                prereqs = []
                # recover prereqs from original tree — stored in body placeholder; re-parse from id_meta
                prereq_links = [
                    self.id_to_link[p]
                    for p in self._topic_prereqs(eid)
                    if p in self.id_to_link
                ]
                child_links = [self.id_to_link[c] for c in children if c in self.id_to_link]
                needed = []
                for n in self.prereq_of.get(eid, []):
                    if n in self.id_to_link:
                        needed.append(self.id_to_link[n])
                for a in self.required_by_assign.get(eid, []):
                    if a in self.id_to_link:
                        needed.append(self.id_to_link[a])
                # dedupe preserving order
                seen: set[str] = set()
                needed_unique = []
                for x in needed:
                    if x not in seen:
                        seen.add(x)
                        needed_unique.append(x)

                note.body = note.body.replace(
                    "_Pending parent link_",
                    wikilink(parent_link) if parent_link else "_None_",
                )
                note.body = note.body.replace(
                    "_Pending children_",
                    link_list(child_links),
                )
                note.body = note.body.replace(
                    "_Pending prereqs_",
                    link_list(prereq_links),
                )
                note.body = note.body.replace(
                    "_Pending reverse links_",
                    link_list(needed_unique),
                )

    def _topic_prereqs(self, tid: str) -> list[str]:
        for course in self.data.get("courses") or []:
            for part in course.get("parts") or []:
                for session in part.get("sessions") or []:
                    for topic in session.get("topics") or []:
                        found = self._find_topic(topic, tid)
                        if found:
                            return found.get("prereqs") or []
        return []

    def _find_topic(self, node: dict[str, Any], tid: str) -> dict[str, Any] | None:
        if node.get("id") == tid:
            return node
        for ch in node.get("children") or []:
            hit = self._find_topic(ch, tid)
            if hit:
                return hit
        return None

    def write(self) -> ExportStats:
        self.build()
        if self.vault_dir.exists():
            for p in sorted(self.vault_dir.rglob("*"), reverse=True):
                if p.is_file():
                    p.unlink()
                elif p.is_dir():
                    try:
                        p.rmdir()
                    except OSError:
                        pass
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        for note in self.notes:
            path = self.vault_dir / note.rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            text = fmt_frontmatter(note.frontmatter) + "\n\n" + note.body
            path.write_text(text, encoding="utf-8")

        self._write_canvas()
        self._write_graph_json()
        broken = validate_links(self.vault_dir, self.link_targets)
        stats = ExportStats(slug=self.slug, broken_links=broken)
        stats.courses = len(self.data.get("courses") or [])
        stats.parts = sum(len(c.get("parts") or []) for c in self.data.get("courses") or [])
        stats.sessions = sum(
            len(p.get("sessions") or [])
            for c in self.data.get("courses") or []
            for p in c.get("parts") or []
        )
        stats.topics = sum(1 for n in self.notes if n.entity_type == "topic")
        stats.assignments = sum(1 for n in self.notes if n.entity_type == "assignment")
        stats.notes = len(self.notes)
        return stats

    def _write_canvas(self) -> None:
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []
        node_id = 0

        def nid() -> str:
            nonlocal node_id
            node_id += 1
            return f"n{node_id:04d}"

        # aggregate canvas_files rows (course_link, part_link, session_link)
        by_course: dict[str, list[tuple[str, str]]] = defaultdict(list)
        part_counts: dict[tuple[str, str], int] = defaultdict(int)
        for course in self.data.get("courses") or []:
            cname = course["name"]
            cl = self._course_link_name(cname)
            for part in course.get("parts") or []:
                ptype = part.get("type") or "part"
                idx = part_counts[(cname, ptype)]
                part_counts[(cname, ptype)] += 1
                part_key = f"{cname}\0{ptype}\0{idx}"
                part_link = self._part_link_by_key.get(part_key, "")
                for session in part.get("sessions") or []:
                    if session["id"] in self.id_to_link and part_link:
                        by_course[cl].append((part_link, self.id_to_link[session["id"]]))

        y_part = 0
        for ci, (course_link, pairs) in enumerate(by_course.items()):
            x = ci * 450
            cid = nid()
            nodes.append(
                {
                    "id": cid,
                    "type": "file",
                    "x": x,
                    "y": 0,
                    "width": 360,
                    "height": 120,
                    "file": f"{course_link}.md",
                    "color": "4",
                }
            )
            parts_in_course: dict[str, str] = {}
            y = 160
            for part_link, sess_link in pairs:
                if part_link not in parts_in_course:
                    pid = nid()
                    parts_in_course[part_link] = pid
                    nodes.append(
                        {
                            "id": pid,
                            "type": "file",
                            "x": x,
                            "y": y,
                            "width": 360,
                            "height": 100,
                            "file": f"{part_link}.md",
                            "color": "2",
                        }
                    )
                    edges.append(
                        {
                            "id": f"e-{cid}-{pid}",
                            "fromNode": cid,
                            "toNode": pid,
                            "fromSide": "bottom",
                            "toSide": "top",
                        }
                    )
                    y += 130
                pid = parts_in_course[part_link]
                sid = nid()
                nodes.append(
                    {
                        "id": sid,
                        "type": "file",
                        "x": x + 20,
                        "y": y,
                        "width": 320,
                        "height": 80,
                        "file": f"{sess_link}.md",
                        "color": "5",
                    }
                )
                edges.append(
                    {
                        "id": f"e-{pid}-{sid}",
                        "fromNode": pid,
                        "toNode": sid,
                        "fromSide": "bottom",
                        "toSide": "top",
                    }
                )
                y += 100

        canvas = {"nodes": nodes, "edges": edges}
        (self.vault_dir / "Semester.canvas").write_text(
            json.dumps(canvas, indent=2), encoding="utf-8"
        )
        self.link_targets.add("Semester.canvas")

    def _write_graph_json(self) -> None:
        obs = self.vault_dir / ".obsidian"
        obs.mkdir(parents=True, exist_ok=True)
        graph = {
            "collapse-filter": True,
            "search": "",
            "showTags": True,
            "showAttachments": False,
            "hideUnresolved": False,
            "showOrphans": True,
            "collapse-color-groups": False,
            "colorGroups": [
                {"query": "[type:course]", "color": {"a": 1, "rgb": hex_rgb(46, 125, 50)}},
                {"query": "[type:part]", "color": {"a": 1, "rgb": hex_rgb(251, 140, 0)}},
                {"query": "[type:session]", "color": {"a": 1, "rgb": hex_rgb(2, 136, 209)}},
                {"query": "[type:topic]", "color": {"a": 1, "rgb": hex_rgb(123, 31, 162)}},
                {"query": "[type:assignment]", "color": {"a": 1, "rgb": hex_rgb(198, 40, 40)}},
            ],
            "collapse-display": True,
            "showArrow": False,
            "textFadeMultiplier": 0,
            "nodeSizeMultiplier": 1,
            "lineSizeMultiplier": 1,
            "collapse-forces": True,
            "centerStrength": 0.5,
            "repelStrength": 10,
            "linkStrength": 1,
            "linkDistance": 250,
            "scale": 0.8,
        }
        (obs / "graph.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")


def resolve_wikilink(target: str, link_targets: set[str]) -> bool:
    target = target.strip()
    if target in link_targets:
        return True
    # Obsidian alias path: case-insensitive on Windows
    lower_map = {t.lower(): t for t in link_targets}
    if target.lower() in lower_map:
        return True
    return False


def validate_links(vault_dir: Path, link_targets: set[str]) -> list[str]:
    broken: list[str] = []
    for md in vault_dir.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        for m in _WIKILINK_RE.finditer(text):
            target = m.group(1).strip()
            if target.endswith(".md"):
                target = target[:-3]
            if target.endswith(".canvas") and (vault_dir / target).is_file():
                continue
            if not resolve_wikilink(target, link_targets):
                broken.append(f"{md.relative_to(vault_dir)}: [[{target}]]")
    return broken


def discover_split_files() -> list[Path]:
    if not SPLITS_DIR.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(SPLITS_DIR.glob("*.js")):
        if p.name.startswith("_"):
            continue
        out.append(p)
    return out


def export_split(path: Path, slug: str | None = None) -> ExportStats:
    file_slug, data = load_split_path(path)
    use_slug = slug or file_slug
    builder = VaultBuilder(use_slug, data)
    return builder.write()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export window.SPLITS JS files to Obsidian vaults under data/vault/<slug>/."
    )
    parser.add_argument(
        "slugs",
        nargs="*",
        help="Split slugs to export (default: every data/splits/*.js except _*)",
    )
    parser.add_argument(
        "--file",
        dest="file",
        metavar="PATH",
        help="Export one split file (e.g. data/splits/_scratch/demo.js); slug comes from the file",
    )
    args = parser.parse_args(argv)

    jobs: list[Path] = []
    if args.file:
        jobs.append(Path(args.file))
    elif args.slugs:
        for s in args.slugs:
            jobs.append(SPLITS_DIR / f"{s}.js")
    else:
        jobs = discover_split_files()

    if not jobs:
        print("No split files found.", file=sys.stderr)
        return 1

    all_stats: list[ExportStats] = []
    for path in jobs:
        if not path.is_file():
            print(f"skip missing {path}", file=sys.stderr)
            continue
        try:
            stats = export_split(path)
            all_stats.append(stats)
            print(
                f"exported {stats.slug}: "
                f"{stats.notes} notes "
                f"({stats.courses} courses, {stats.parts} parts, "
                f"{stats.sessions} sessions, {stats.topics} topics, "
                f"{stats.assignments} assignments)"
            )
            if stats.broken_links:
                print(f"  link validation: FAIL ({len(stats.broken_links)} broken)")
                for line in stats.broken_links[:15]:
                    print(f"    {line}")
                if len(stats.broken_links) > 15:
                    print(f"    ... and {len(stats.broken_links) - 15} more")
            else:
                print("  link validation: OK")
        except Exception as exc:
            print(f"error exporting {path}: {exc}", file=sys.stderr)
            return 1

    if not all_stats:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())