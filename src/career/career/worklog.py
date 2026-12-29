"""Work log: the daily reports a person writes for their manager, turned into career material.

A report to a manager is full of things a CV reader can't use (colleagues' names, stock checks,
"waiting for the customer") and short on the context a CV reader needs (what the system was,
why the work mattered). Each line of a report becomes an item with:

  * title    — what was done, in CV wording (English)
  * context  — the situation, for someone outside the company
  * outcome  — what came of it, only if the report says so
  * project / customer / category / skills / minutes
  * value    — high | medium | low career value; high lines go on the CV by default

Rules split the report and read durations ("yarım saat", "1 saat", "45 dk") deterministically.
An AI provider, when configured, writes the title/context/outcome; its answer is checked like
every other AI answer here: no number that isn't in the line, no colleague's name. Without AI the
line itself is kept and the person decides.
"""

import hashlib
import json
import logging
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from career.ai.base import AIError, AIProvider
from career.analysis import prompts
from career.analysis.classifier import CATEGORIES
from career.career.evidence import TruthState
from career.career.store import MemoryStore, new_id
from career.database.models import ProjectRow, WorklogEntryRow, WorklogItemRow

log = logging.getLogger(__name__)

VALUES = ("high", "medium", "low")
_NUMBERS = re.compile(r"\d+(?:[.,]\d+)?")
_BULLET = re.compile(r"^\s*(?:[-–—•*▪●◦]\s*|\d{1,2}[.)]\s+)(?=\S)")  # "-item" and "- item" alike
_DATE_PATTERNS = [
    (re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b"), ("d", "m", "y")),
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), ("y", "m", "d")),
]

# --- durations --------------------------------------------------------------------
_NUM = r"(\d+(?:[.,]\d+)?)"
_DURATION = re.compile(
    rf"(?:(?P<half>yarım|yarim|half an?)\s*(?:saat|hour))"
    rf"|(?:(?P<one>bir|one|an)\s+(?:saat|hour)\b)"
    rf"|(?:{_NUM}\s*(?P<bucuk>buçuk|bucuk)?\s*(?:saat|sa\b|hours?\b|hrs?\b|h\b))"
    rf"|(?:(?P<min>\d+)\s*(?:dk\b|dakika|min\w*\b))",
    re.IGNORECASE)
# a trailing "1 saat." / "Yarım saat" / "(45 dk)" that only states the time spent
_TRAILING_DURATION = re.compile(
    r"[\s,;:(-]*(?:(?:yarım|yarim|bir|\d+(?:[.,]\d+)?)\s*(?:buçuk\s*)?(?:saat|sa|hours?|hrs?|h)"
    r"(?:\s*\d+\s*(?:dk|dakika|min\w*))?|\d+\s*(?:dk|dakika|min\w*))[\s.)]*$", re.IGNORECASE)


def parse_minutes(text: str) -> int | None:
    """Time spent stated in a line: 'yarım saat' → 30, '1 saat' → 60, '1,5 saat' → 90, '2 saat 15 dk' → 135."""
    total = 0.0
    found = False
    for m in _DURATION.finditer(text):
        found = True
        if m.group("half"):
            total += 30
        elif m.group("one"):
            total += 60
        elif m.group(3):
            hours = float(m.group(3).replace(",", "."))
            total += hours * 60 + (30 if m.group("bucuk") else 0)
        elif m.group("min"):
            total += int(m.group("min"))
    return round(total) if found and 0 < total <= 16 * 60 else None


def strip_duration(text: str) -> str:
    return _TRAILING_DURATION.sub("", text).strip(" -–,;")


# --- splitting ----------------------------------------------------------------------
def find_date(text: str) -> date | None:
    head = "\n".join(text.strip().splitlines()[:2])
    for pattern, order in _DATE_PATTERNS:
        m = pattern.search(head)
        if m:
            parts = dict(zip(order, (int(g) for g in m.groups()), strict=True))
            try:
                return date(parts["y"], parts["m"], parts["d"])
            except ValueError:
                continue
    return None


def split_report(text: str) -> list[str]:
    """The report's items. Lines starting with a bullet open an item; other lines continue it.
    A report with no bullets at all is one item per line. A first line holding only a date is dropped."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    lines = [ln for ln in lines if ln.strip()]
    if lines and find_date(lines[0]) and len(re.sub(r"[\d./\-\s]", "", lines[0])) < 12:
        lines = lines[1:]
    has_bullets = any(_BULLET.match(ln) for ln in lines)
    items: list[str] = []
    for ln in lines:
        if not has_bullets or _BULLET.match(ln) or not items:
            items.append(_BULLET.sub("", ln).strip())
        else:
            items[-1] += " " + ln.strip()
    return [i for i in items if len(i) >= 3]


# --- rules ---------------------------------------------------------------------------
_RULE_CATEGORIES = [
    ("Testing", r"\btest|doğrula|validat|verif"),
    ("Investigation", r"incele|araştır|bug|hata|\blog|şüphe|investigat|debug|root cause|kök neden|çökme|crash"),
    ("Operations", r"kurulum|güncelle|aktar|imaj|deploy|install|update|restart|servis|yapılandır|config"),
    ("Documentation", r"rapor|doküman|döküman|document|report"),
    ("Communication", r"toplantı|meeting|bilgilendir|görüş|konuş|call"),
    ("Planning", r"plan|stok|stock|liste"),
]


def rule_category(text: str) -> str:
    low = text.lower()
    for category, pattern in _RULE_CATEGORIES:
        if re.search(pattern, low):
            return category
    return "Other"


def rule_item(source: str) -> dict:
    return {"title": strip_duration(source)[:300], "context": None, "outcome": None, "project": None, "customer": None,
            "category": rule_category(source), "skills": [], "value": "low" if len(source) < 45 else "medium"}


# --- AI -------------------------------------------------------------------------------
class AIReportItem(BaseModel):
    # not "title": strict_schema drops schema keys named title/description
    index: int
    cv_line: str = Field(max_length=300)
    context: str | None = None
    outcome: str | None = None
    project: str | None = None
    customer: str | None = None
    category: str
    skills: list[str] = Field(default_factory=list)
    value: Literal["high", "medium", "low"]
    people: list[str] = Field(default_factory=list)

    @field_validator("skills", mode="before")
    @classmethod
    def _few(cls, v):
        return v[:6] if isinstance(v, list) else v


class AIReport(BaseModel):
    items: list[AIReportItem]


def _numbers(*texts: str | None) -> set[str]:
    return {n.replace(",", ".") for t in texts if t for n in _NUMBERS.findall(t)}


def _mentions(text: str, names: list[str]) -> bool:
    low = text.casefold()
    return any(re.search(rf"(?<!\w){re.escape(n.casefold())}", low) for n in names if len(n.strip()) >= 3)


def checked(ai: AIReportItem, source: str) -> dict:
    """The AI's reading of one line, with anything it may not say removed:
    numbers that aren't in the line, and the names of people it mentioned."""
    rules = rule_item(source)
    allowed = _numbers(source)
    people = [p for p in ai.people if p.strip()]
    out = dict(rules)

    def ok(text: str | None) -> bool:
        return bool(text and text.strip()) and not (_numbers(text) - allowed) and not _mentions(text, people)

    if ok(ai.cv_line):
        out["title"] = ai.cv_line.strip()
    else:
        out["unchecked"] = True  # the line stays as written: never put on the CV without the person
    for field in ("context", "outcome"):
        value = getattr(ai, field)
        out[field] = value.strip() if ok(value) else None
    out["project"] = (ai.project or "").strip()[:120] or None
    out["customer"] = (ai.customer or "").strip()[:120] or None
    out["category"] = ai.category if ai.category in CATEGORIES else rules["category"]
    out["skills"] = [s.strip() for s in ai.skills if s.strip() and not _mentions(s, people)][:6]
    out["value"] = ai.value
    return out


def understand(sources: list[str], provider: AIProvider | None, profile_bits: dict, projects: list[str]) -> tuple[list[dict], str]:
    """One dict per source line, and who understood them ("rules" or the provider's name)."""
    if provider and provider.available() and sources:
        payload = {"person": profile_bits, "known_projects": projects,
                   "report": [{"index": i, "text": s} for i, s in enumerate(sources)]}
        try:
            answer = provider.structured(prompts.WORKLOG_SYSTEM, prompts.worklog_user(payload), AIReport, effort="medium")
            by_index = {a.index: a for a in answer.items}
            if by_index:
                return [checked(by_index[i], s) if i in by_index else rule_item(s) for i, s in enumerate(sources)], provider.name
        except AIError as exc:
            log.warning("Work log understood by rules only: %s", exc)
    return [rule_item(s) for s in sources], "rules"


# --- storage ---------------------------------------------------------------------------
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def match_project(store: MemoryStore, name: str | None) -> tuple[str | None, str | None]:
    """(project_id, canonical name): a known project when the name or one of its aliases matches."""
    if not name:
        return None, None
    key = _norm(name)
    for p in store.projects():
        if p.state == TruthState.REJECTED:
            continue
        aliases = {_norm(a.split(":", 1)[-1]) for a in (p.aliases or [])}
        if _norm(p.name) == key or key in aliases:
            return p.id, p.name
    named = next((n for n in store.get_profile().projects if _norm(n) == key), None)
    return None, named or name


def save_report(store: MemoryStore, text: str, day: date | None = None, provider: AIProvider | None = None) -> WorklogEntryRow:
    """Store (or replace) the report for its day and understand each line.
    Lines the person already edited or decided on keep their decision when the same line comes back."""
    text = text.strip()
    if not text:
        raise ValueError("The report is empty.")
    day = day or find_date(text) or date.today()
    sources = split_report(text)
    if not sources:
        raise ValueError("No work items found in the report. Put each item on its own line.")
    key = day.isoformat()
    now = store.now()
    entry = next(iter(store.all(WorklogEntryRow, WorklogEntryRow.day == key)), None)
    old = {(_norm(i.source)): i for i in store.all(WorklogItemRow, WorklogItemRow.entry_id == entry.id)} if entry else {}
    kept = {k: i for k, i in old.items() if i.edited or i.state != TruthState.INFERRED}

    profile = store.get_profile()
    known = [p.name for p in store.projects() if p.state != TruthState.REJECTED]
    fresh = [s for s in sources if _norm(s) not in kept]
    understood, by = understand(fresh, provider, {"job_title": profile.job_title, "focus": profile.focus}, known)
    readings = dict(zip(fresh, understood, strict=True))

    entry = entry or WorklogEntryRow(id=new_id(), day=key, created_at=now)
    entry.raw_text, entry.updated_at = text, now
    if fresh or not old:
        entry.analyzed_by = by
    rows: list[WorklogItemRow] = []
    for pos, source in enumerate(sources):
        prev = kept.get(_norm(source))
        if prev:
            prev.position, prev.entry_id, prev.day = pos, entry.id, key
            rows.append(prev)
            continue
        r = readings[source]
        project_id, project = match_project(store, r["project"])
        rows.append(WorklogItemRow(
            id=new_id(), entry_id=entry.id, day=key, position=pos, source=source, title=r["title"], context=r["context"],
            outcome=r["outcome"], project=project, project_id=project_id, customer=r["customer"], category=r["category"],
            skills=r["skills"], minutes=parse_minutes(source), value=r["value"], state=TruthState.INFERRED.value,
            on_cv=r["value"] == "high" and by != "rules" and not r.get("unchecked"), edited=False, created_at=now, updated_at=now))
    store.remove(WorklogItemRow, WorklogItemRow.entry_id == entry.id)
    store.save(entry, *rows)
    return entry


def update_item(store: MemoryStore, item_id: str, **fields) -> WorklogItemRow:
    row = store.get(WorklogItemRow, item_id)
    if row is None:
        raise KeyError(item_id)
    for name in ("title", "context", "outcome", "customer"):
        if name in fields:
            value = (fields[name] or "").strip() or None
            if name == "title" and not value:
                continue
            setattr(row, name, value)
            row.edited = True
    if "project" in fields:
        row.project_id, row.project = match_project(store, (fields["project"] or "").strip() or None)
        row.edited = True
    if "skills" in fields and fields["skills"] is not None:
        row.skills = [s.strip() for s in fields["skills"] if s.strip()][:8]
        row.edited = True
    if fields.get("value") in VALUES:
        row.value = fields["value"]
    if fields.get("on_cv") is not None:
        row.on_cv = bool(fields["on_cv"])
        if row.on_cv:
            row.state = TruthState.CONFIRMED.value
    if fields.get("state"):
        row.state = fields["state"]
        if row.state == TruthState.REJECTED:
            row.on_cv = False
    if row.edited and row.state == TruthState.INFERRED:
        row.state = TruthState.CONFIRMED.value
    row.updated_at = store.now()
    store.save(row)
    return row


def delete_entry(store: MemoryStore, entry_id: str) -> None:
    if store.get(WorklogEntryRow, entry_id) is None:
        raise KeyError(entry_id)
    store.remove(WorklogItemRow, WorklogItemRow.entry_id == entry_id)
    store.remove(WorklogEntryRow, WorklogEntryRow.id == entry_id)


def items(store: MemoryStore, entry_id: str | None = None) -> list[WorklogItemRow]:
    where = [WorklogItemRow.entry_id == entry_id] if entry_id else []
    return sorted(store.all(WorklogItemRow, *where), key=lambda i: (i.day, i.position))


# --- CV ---------------------------------------------------------------------------------
OTHER_PROJECT = "Other work"
_MAX_PER_PROJECT = 4
_MAX_ITEMS = 150


class AICVBullet(BaseModel):
    project: str
    text: str = Field(max_length=400)
    item_ids: list[str]


class AICVBullets(BaseModel):
    bullets: list[AICVBullet]


def cv_items(store: MemoryStore) -> list[WorklogItemRow]:
    """Items the CV may use: put on the CV and not rejected, newest first."""
    rows = [i for i in items(store) if i.on_cv and i.state != TruthState.REJECTED]
    return sorted(rows, key=lambda i: (i.day, -i.position), reverse=True)[:_MAX_ITEMS]


def _one_per_item(rows: list[WorklogItemRow]) -> list[dict]:
    out, per = [], {}
    rank = {"high": 0, "medium": 1, "low": 2}
    for i in sorted(rows, key=lambda i: rank.get(i.value, 1)):
        project = i.project or OTHER_PROJECT
        if per.get(project, 0) >= _MAX_PER_PROJECT + 2:
            continue
        per[project] = per.get(project, 0) + 1
        out.append({"project": project, "text": i.title.rstrip(".") + ".", "item_ids": [i.id]})
    return out


def _valid_bullets(answer: AICVBullets, rows: list[WorklogItemRow]) -> list[dict] | None:
    by_id = {i.id: i for i in rows}
    projects = {i.project or OTHER_PROJECT for i in rows}
    out, used, per = [], set(), {}
    for b in answer.bullets:
        ids = [x for x in b.item_ids if x in by_id]
        if not ids or b.project not in projects or not b.text.strip():
            continue
        allowed = _numbers(*[t for x in ids for t in (by_id[x].source, by_id[x].title, by_id[x].context, by_id[x].outcome)])
        if _numbers(b.text) - allowed:
            continue  # a number appeared from nowhere
        if per.get(b.project, 0) >= _MAX_PER_PROJECT:
            continue
        per[b.project] = per.get(b.project, 0) + 1
        used.update(ids)
        text = b.text.strip()
        out.append({"project": b.project, "text": text if text.endswith(".") else text + ".", "item_ids": ids})
    if not out:
        return None
    # high-value items the model left out still get their own line
    for b in _one_per_item([i for x, i in by_id.items() if x not in used and i.value == "high"]):
        if per.get(b["project"], 0) < _MAX_PER_PROJECT:
            per[b["project"]] = per.get(b["project"], 0) + 1
            out.append(b)
    return out


def cv_bullets(store: MemoryStore, provider: AIProvider | None = None) -> list[dict]:
    """CV bullets from the work log: [{"project", "text", "item_ids"}]. With AI, items about the same work are
    merged into one line per piece of work; the answer is cached until the items change."""
    rows = cv_items(store)
    if not rows:
        return []
    payload: dict[str, list[dict]] = {}
    for i in rows:
        payload.setdefault(i.project or OTHER_PROJECT, []).append(
            {"id": i.id, "day": i.day, "title": i.title, "context": i.context, "outcome": i.outcome, "customer": i.customer,
             "value": i.value})
    digest = hashlib.sha1(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    cache = store.get_state("worklog_cv_cache") or {}
    if cache.get("digest") == digest and cache.get("bullets"):
        return cache["bullets"]
    if provider and provider.available():
        try:
            answer = provider.structured(prompts.WORKLOG_CV_SYSTEM, prompts.worklog_cv_user(payload), AICVBullets, effort="medium")
            bullets = _valid_bullets(answer, rows)
            if bullets:
                store.set_state("worklog_cv_cache", {"digest": digest, "bullets": bullets})
                return bullets
        except AIError as exc:
            log.warning("Work log CV lines written one per item: %s", exc)
    return _one_per_item(rows)


def evidence_for(rows: list[WorklogItemRow]) -> list[dict]:
    out = []
    for i in rows:
        value = f"{i.day} · {i.source}"
        value = value if len(value) <= 160 else value[:157] + "…"
        out.append({"id": hashlib.sha1(f"report|{i.id}".encode()).hexdigest()[:12], "type": "report", "label": "Daily report",
                    "value": value, "observed_at": i.day, "session_id": None})
        if i.context:
            out.append({"id": hashlib.sha1(f"context|{i.id}".encode()).hexdigest()[:12], "type": "report", "label": "Context",
                        "value": i.context, "observed_at": i.day, "session_id": None})
    return out


# --- API shapes ---------------------------------------------------------------------------
def project_color(store: MemoryStore, project_id: str | None) -> int | None:
    p = store.get(ProjectRow, project_id) if project_id else None
    return p.color if p else None


def item_dict(store: MemoryStore, i: WorklogItemRow) -> dict:
    return {"id": i.id, "day": i.day, "source": i.source, "title": i.title, "context": i.context, "outcome": i.outcome,
            "project": i.project, "project_color": project_color(store, i.project_id), "customer": i.customer,
            "category": i.category, "skills": i.skills or [], "minutes": i.minutes, "value": i.value, "state": i.state,
            "on_cv": i.on_cv, "edited": i.edited}


def entry_summary(e: WorklogEntryRow, rows: list[WorklogItemRow]) -> dict:
    return {"id": e.id, "day": e.day, "analyzed_by": e.analyzed_by, "item_count": len(rows),
            "on_cv_count": sum(1 for i in rows if i.on_cv and i.state != TruthState.REJECTED),
            "minutes": sum(i.minutes or 0 for i in rows) or None, "updated_at": e.updated_at.isoformat()}


def entries(store: MemoryStore) -> list[dict]:
    all_items = items(store)
    by_entry: dict[str, list[WorklogItemRow]] = {}
    for i in all_items:
        by_entry.setdefault(i.entry_id, []).append(i)
    rows = sorted(store.all(WorklogEntryRow), key=lambda e: e.day, reverse=True)
    return [entry_summary(e, by_entry.get(e.id, [])) for e in rows]


def entry_detail(store: MemoryStore, entry_id: str) -> dict | None:
    e = store.get(WorklogEntryRow, entry_id)
    if e is None:
        return None
    rows = items(store, entry_id)
    return {**entry_summary(e, rows), "raw_text": e.raw_text, "items": [item_dict(store, i) for i in rows]}


__all__ = ["cv_bullets", "cv_items", "delete_entry", "evidence_for", "entries", "entry_detail", "find_date", "item_dict", "items", "parse_minutes", "save_report",
           "split_report", "update_item"]
