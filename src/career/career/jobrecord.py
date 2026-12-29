"""The person's CV record: jobs, schools, projects and approved work, used to prepare a CV for a posting.

The dashboard does the matching (dashboard/src/engine); this module keeps the record, checks what is written
and adds the confirmed CV lines Career Agent recorded itself. Nothing here leaves the computer.
"""

import json
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from career.career import cv
from career.career.evidence import TruthState
from career.career.store import MemoryStore

_KEY = "job_record"      # {"profile": ..., "events": [...]}
_DAYS = "earlier_days"   # activity from before Career Agent, for the calendar

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Month = Annotated[str, StringConstraints(pattern=r"^\d{4}(-(0[1-9]|1[0-2]))?$")]
Email = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)]


class Item(BaseModel):
    """Unknown fields are kept out, so a record never grows beyond what the CV needs."""
    model_config = ConfigDict(extra="ignore")


class Link(Item):
    label: Text
    url: Text


class Person(Item):
    name: str = ""
    headline: str = ""
    summary: str = ""
    location: str | None = None
    email: Email | None = None
    links: list[Link] = []


class Job(Item):
    organization: Text
    role: Text
    start: Month | None = None
    end: Month | None = None
    location: str | None = None
    highlights: list[Text] = []


class School(Item):
    institution: Text
    degree: Text
    start: Month | None = None
    end: Month | None = None


class Language(Item):
    name: Text
    level: Text


class Project(Item):
    id: Text
    name: Text
    description: str = ""
    url: str | None = None
    repository: str | None = None
    visibility: Literal["public", "private"] = "private"
    featured: bool = False
    organization: str | None = None
    story: dict[str, str] | None = None


class Profile(Item):
    person: Person = Person()
    skills: list[Text] = []
    experience: list[Job] = []
    education: list[School] = []
    languages: list[Language] = []
    projects: list[Project] = []
    recorded: dict[str, Text] = {}


class Impact(Item):
    metric: str | None = None
    verified: bool = False


class Event(Item):
    id: Annotated[str, StringConstraints(pattern=r"^evt_[a-z0-9]+$")]
    type: str = "project_contribution"
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    summary: str = Field(default="", max_length=4000)
    skills: list[Text] = []
    project: str | None = None
    evidence: list[dict[str, Any]] = []
    impact: Impact = Impact()
    status: Literal["reviewed", "verified", "published"]
    source: str = "manual"
    period: dict[str, str] | None = None
    createdAt: str


def _event(event: Event) -> dict:
    return {k: v for k, v in event.model_dump().items() if v is not None}


def _stored(store: MemoryStore) -> dict:
    saved = store.get_state(_KEY) or {}
    profile = Profile.model_validate(saved.get("profile") or {})
    if not saved:
        known = store.get_profile()
        profile.person.name, profile.person.headline = known.name, known.job_title
    return {"profile": _full(profile), "events": saved.get("events") or []}


def _full(profile: Profile) -> dict:
    """Every list present, so the dashboard needs no defaults; unset optional fields stay out.
    A job's `end: null` means "still there", which is not the same as a missing end."""
    out = profile.model_dump(exclude_none=True)
    for key in ("experience", "education"):
        for shown, item in zip(out[key], getattr(profile, key), strict=True):
            if "end" in item.model_fields_set and item.end is None:
                shown["end"] = None
    return out


def _recorded(store: MemoryStore) -> list[dict]:
    """Confirmed CV lines per project. Guesses and lines without enough proof stay out."""
    built = cv.load(store)
    out = []
    for name, _, bullets in built.experience:
        lines = [{"id": f"evt_{b.key}", "text": b.text,
                  "date": max((str(e.get("observed_at") or "")[:10] for e in b.evidence), default="") or date.today().isoformat()}
                 for b in bullets if b.state == TruthState.CONFIRMED and not b.weak]
        if lines:
            out.append({"key": built.section_keys.get(name, name), "name": name, "lines": lines})
    return out


def load(store: MemoryStore) -> dict:
    return {**_stored(store), "recorded": _recorded(store)}


def save(store: MemoryStore, profile: Profile, event: Event | None = None) -> dict:
    events = _stored(store)["events"]
    if event and event.id not in {e["id"] for e in events}:
        events.append(_event(event))
    store.set_state(_KEY, {"profile": _full(profile), "events": events})
    return load(store)


def earlier_days(store: MemoryStore) -> list[dict]:
    return store.get_state(_DAYS) or []


def import_tracefolio(store: MemoryStore, folder: Path, replace: bool = False) -> dict[str, int]:
    """Copy a Tracefolio profile folder once. Only approved records come along, and of the activity only
    the day, project and minutes: no prompts, no file names."""
    if store.get_state(_KEY) and not replace:
        raise ValueError("There is already a CV record. Use --replace to overwrite it.")
    path = folder / "profile" / "profile.json"
    if not path.is_file():
        raise ValueError(f"No Tracefolio profile in {folder}")
    profile = Profile.model_validate_json(path.read_text(encoding="utf-8"))

    def rows(name: str) -> list[dict]:
        file = folder / name
        return [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines() if x.strip()] if file.is_file() else []

    events = [_event(Event.model_validate(e)) for e in rows("profile/events.jsonl")
              if e.get("status") in ("reviewed", "verified", "published")]
    days: dict[str, dict[str, float]] = {}
    for a in rows("activity/activity.jsonl"):
        day = days.setdefault(a["date"], {})
        day[a["project"]] = day.get(a["project"], 0) + a["activeMinutes"]
    store.set_state(_KEY, {"profile": _full(profile), "events": events})
    store.set_state(_DAYS, [{"date": d, "projects": [{"name": n, "minutes": m} for n, m in p.items()]} for d, p in sorted(days.items())])
    return {"records": len(events), "jobs": len(profile.experience), "projects": len(profile.projects), "days": len(days)}
