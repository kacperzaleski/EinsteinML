"""Read the signed-in student's JKU Moodle courses using Moodle's web-service API.

Credentials are loaded only at request time from MOODLE_CREDENTIALS_FILE. They are
sent to Moodle's HTTPS token endpoint, never returned to the frontend, and never
written to application storage. This is intended for the local, single-user demo.
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.knowledge import graph
from app.shared import store
from app.shared.schemas import Assignment, Course

MOODLE_URL = "https://moodle.jku.at"
MOODLE_SERVICE = os.getenv("MOODLE_SERVICE", "moodle_mobile_app")
router = APIRouter(prefix="/moodle", tags=["moodle"])


class MoodleSyncResult(BaseModel):
    connected_as: str
    imported_courses: int
    imported_assignments: int
    courses: list[Course]
    notice: str = "Course enrollment is context, not proof of mastery. Use an interview to assess your starting point."


def _credentials() -> tuple[str, str]:
    secret_path = os.getenv("MOODLE_CREDENTIALS_FILE", "").strip()
    if not secret_path:
        raise HTTPException(503, "Set MOODLE_CREDENTIALS_FILE to a private JSON file with username and password.")
    try:
        payload = json.loads(Path(secret_path).expanduser().read_text(encoding="utf-8"))
        username = str(payload["username"]).strip()
        password = str(payload["password"])
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Moodle secret file is missing or must contain username and password.") from None
    if not username or not password:
        raise HTTPException(503, "Moodle secret file is missing username or password.")
    return username, password


def _moodle_error(payload: Any) -> str | None:
    if isinstance(payload, dict) and (payload.get("exception") or payload.get("error")):
        # Moodle messages describe the missing service/function without echoing credentials.
        return str(payload.get("message") or payload.get("error") or "Moodle rejected the request")[:300]
    return None


async def _api_call(client: httpx.AsyncClient, token: str, function: str, **params: Any) -> Any:
    form: dict[str, Any] = {
        "wstoken": token,
        "wsfunction": function,
        "moodlewsrestformat": "json",
    }
    for key, value in params.items():
        if isinstance(value, (list, tuple)):
            form.update({f"{key}[{index}]": item for index, item in enumerate(value)})
        else:
            form[key] = value
    response = await client.post(
        f"{MOODLE_URL}/webservice/rest/server.php",
        data=form,
    )
    response.raise_for_status()
    payload = response.json()
    error = _moodle_error(payload)
    if error:
        raise RuntimeError(error)
    return payload


def _tokens(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) > 2}


def _concepts_for(text: str, concepts) -> list[str]:
    words = _tokens(text)
    mapped = []
    for concept in concepts:
        names = _tokens(f"{concept.name} {concept.id.replace('-', ' ')}")
        # Avoid mapping on a single generic word; a full phrase or two matching terms is stronger.
        if names and (len(names) == 1 and next(iter(names)) in words or len(names) > 1 and len(names & words) >= 2):
            mapped.append(concept.id)
    return mapped


def _unix_date(value: Any):
    try:
        timestamp = int(value)
        return datetime.fromtimestamp(timestamp).date() if timestamp > 0 else None
    except (TypeError, ValueError, OverflowError, OSError):
        return None


@router.post("/sync", response_model=MoodleSyncResult)
async def sync_courses():
    """Authenticate from the local secret file, then replace the imported JKU course snapshot."""
    username, password = _credentials()
    timeout = httpx.Timeout(25.0, connect=8.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            token_response = await client.post(
                f"{MOODLE_URL}/login/token.php",
                data={"username": username, "password": password, "service": MOODLE_SERVICE},
            )
            token_response.raise_for_status()
            token_data = token_response.json()
            if not isinstance(token_data, dict) or not token_data.get("token"):
                message = str((token_data or {}).get("error") or (token_data or {}).get("errorcode") or "Moodle did not issue a web-service token")
                raise HTTPException(502, f"Moodle sign-in failed: {message[:240]}")
            token = str(token_data["token"])

            try:
                site = await _api_call(client, token, "core_webservice_get_site_info")
                enrolled = await _api_call(
                    client, token, "core_course_get_enrolled_courses_by_timeline_classification",
                    classification="inprogress", limit=100,
                )
            except RuntimeError as exc:
                raise HTTPException(502, f"Moodle API rejected the connection: {exc}") from None

            if not isinstance(enrolled, list):
                raise HTTPException(502, "Moodle returned an unexpected enrolled-courses response.")

            ontology = graph.get_graph().concepts
            assignments_by_course: dict[int, list[dict[str, Any]]] = {}
            contents_by_course: dict[int, list[dict[str, Any]]] = {}
            course_ids = [int(c["id"]) for c in enrolled if isinstance(c, dict) and str(c.get("id", "")).isdigit()]

            if course_ids:
                try:
                    assign_result = await _api_call(client, token, "mod_assign_get_assignments", courseids=course_ids)
                    for item in assign_result.get("courses", []) if isinstance(assign_result, dict) else []:
                        if isinstance(item, dict) and str(item.get("id", "")).isdigit():
                            assignments_by_course[int(item["id"])] = item.get("assignments") or []
                except (RuntimeError, httpx.HTTPError, ValueError):
                    # Enrollment still provides a useful import when assignment access is disabled.
                    pass

                for course_id in course_ids:
                    try:
                        sections = await _api_call(client, token, "core_course_get_contents", courseid=course_id)
                        if isinstance(sections, list):
                            contents_by_course[course_id] = sections
                    except (RuntimeError, httpx.HTTPError, ValueError):
                        continue

            imported: list[Course] = []
            for raw in enrolled:
                if not isinstance(raw, dict) or not str(raw.get("id", "")).isdigit():
                    continue
                moodle_id = int(raw["id"])
                course_id = f"moodle-{moodle_id}"
                section_names = [str(s.get("name", "")) for s in contents_by_course.get(moodle_id, []) if isinstance(s, dict)]
                raw_assignments = assignments_by_course.get(moodle_id, [])
                assignment_models = []
                for item in raw_assignments:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    description = str(item.get("intro", ""))
                    assignment_models.append(Assignment(
                        id=f"moodle-assignment-{item['id']}", course_id=course_id,
                        title=str(item.get("name") or "Moodle assignment"), description=description,
                        due=_unix_date(item.get("duedate")),
                        concept_ids=_concepts_for(f"{item.get('name', '')} {description}", ontology),
                        source_url=f"{MOODLE_URL}/mod/assign/view.php?id={item['id']}",
                    ))
                context = " ".join([
                    str(raw.get("fullname", "")), str(raw.get("shortname", "")),
                    str(raw.get("summary", "")), *section_names,
                    *(a.title + " " + a.description for a in assignment_models),
                ])
                imported.append(Course(
                    id=course_id, title=str(raw.get("fullname") or raw.get("shortname") or f"Course {moodle_id}"),
                    semester="Current Moodle courses", description=str(raw.get("summary", "")),
                    concept_ids=_concepts_for(context, ontology), assignments=assignment_models,
                    source_url=f"{MOODLE_URL}/course/view.php?id={moodle_id}",
                ))

    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "Timed out while connecting to JKU Moodle.") from None
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach JKU Moodle. Check your connection and try again.") from None
    except (ValueError, KeyError, TypeError):
        raise HTTPException(502, "JKU Moodle returned data the importer could not read.") from None

    # Preserve manually imported courses and replace only the previous JKU snapshot.
    existing = graph.get_courses()
    preserved = [c for c in existing if not (c.id.startswith("moodle-") and (c.source_url or "").startswith(MOODLE_URL + "/course/view.php?id="))]
    store.save("courses", [*preserved, *imported])
    return MoodleSyncResult(
        connected_as=str(site.get("fullname") or site.get("username") or "JKU Moodle account"),
        imported_courses=len(imported), imported_assignments=sum(len(c.assignments) for c in imported),
        courses=imported,
    )
