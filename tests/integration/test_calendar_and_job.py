"""The calendar and the CV record behind the CV for a job posting."""

import json

import pytest
from fastapi.testclient import TestClient

from career.career import cv, jobrecord
from career.career.store import MemoryStore
from career.database.database import Database
from career.server.app import create_app
from tests.fixtures import day


@pytest.fixture
def api(seeded, home):
    return TestClient(create_app(home))


@pytest.fixture
def memory(seeded, home):
    return MemoryStore(Database(home.database))


@pytest.fixture
def folder(tmp_path):
    """A Tracefolio profile with an approved record, a draft, and activity that holds private text."""
    root = tmp_path / "tf"
    (root / "profile").mkdir(parents=True)
    (root / "activity").mkdir()
    (root / "profile" / "profile.json").write_text(json.dumps({
        "version": 1, "person": {"name": "Ada", "email": "ada@example.com"}, "identities": {"gitEmails": ["ada@example.com"]},
        "experience": [{"organization": "Acme", "role": "Engineer", "start": "2025", "end": None}, {"organization": "Beta", "role": "Intern"}]}))
    event = {"id": "evt_1", "title": "Built it", "skills": ["Python"], "status": "reviewed", "createdAt": "2026-10-01T10:00:00Z"}
    (root / "profile" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in (event, {**event, "id": "evt_2", "status": "draft"})))
    (root / "activity" / "activity.jsonl").write_text("\n".join(json.dumps(a) for a in (
        {"date": "2026-10-01", "project": "Old", "activeMinutes": 20, "prompts": ["secret"], "files": ["private.py"]},
        {"date": "2026-10-01", "project": "Old", "activeMinutes": 10},
        {"date": day.DAY.isoformat(), "project": "Old", "activeMinutes": 999})))
    return root


def by_date(api):
    out = api.get(f"/api/calendar?date={day.DAY.isoformat()}&weeks=4").json()
    assert out["end"] == day.DAY.isoformat() == out["days"][-1]["date"]
    return {d["date"]: d for d in out["days"]}


def test_calendar_matches_today(api):
    today = api.get(f"/api/today?date={day.DAY.isoformat()}").json()
    d = by_date(api)[day.DAY.isoformat()]
    assert abs(d["active_seconds"] - today["active_seconds"]) <= today["session_count"]
    assert d["session_count"] == today["session_count"] and d["source"] == "career"
    assert sum(p["active_seconds"] for p in d["projects"]) == d["active_seconds"]


def test_imported_days_only_fill_the_time_before_recording(api, memory, folder):
    counts = jobrecord.import_tracefolio(memory, folder)
    assert counts == {"records": 1, "jobs": 2, "projects": 0, "days": 2}
    days = by_date(api)
    assert days["2026-10-01"]["source"] == "tracefolio" and days["2026-10-01"]["active_seconds"] == 1800
    assert "Old" not in {p["name"] for p in days[day.DAY.isoformat()]["projects"]}
    assert "secret" not in json.dumps(memory.get_state("earlier_days")) and "private.py" not in json.dumps(memory.get_state("earlier_days"))


def test_import_never_overwrites_by_accident(memory, folder):
    jobrecord.import_tracefolio(memory, folder)
    with pytest.raises(ValueError, match="already"):
        jobrecord.import_tracefolio(memory, folder)
    jobrecord.import_tracefolio(memory, folder, replace=True)
    out = jobrecord.load(memory)
    assert [e["id"] for e in out["events"]] == ["evt_1"]
    now, before = out["profile"]["experience"]
    assert now["end"] is None and "end" not in before  # still there / not known yet


def test_a_new_person_starts_with_what_setup_knows(api):
    out = api.get("/api/job/record").json()
    assert out["events"] == [] and out["profile"]["experience"] == []
    assert out["profile"]["person"]["name"] == api.get("/api/profile").json()["name"]


def test_saving_an_answer(api):
    profile = api.get("/api/job/record").json()["profile"]
    profile["experience"].append({"organization": "Acme", "role": "Engineer", "start": "2025-02", "end": None, "highlights": []})
    event = {"id": "evt_a", "title": "Ran it on AWS", "skills": ["AWS"], "status": "reviewed", "createdAt": "2026-10-01T10:00:00Z"}
    for _ in range(2):  # sent twice, saved once
        out = api.put("/api/job/record", json={"profile": profile, "event": event}).json()
    assert out["profile"]["experience"] == profile["experience"]
    assert [e["title"] for e in out["events"]] == ["Ran it on AWS"] and out["events"][0]["evidence"] == []
    assert api.get("/api/job/record").json() == out


@pytest.mark.parametrize(("change", "field"), [
    ({"experience": [{"organization": "Acme", "role": "Engineer", "start": "last year"}]}, "start"),
    ({"experience": [{"organization": " ", "role": "Engineer"}]}, "organization"),
    ({"person": {"name": "A", "email": "nope"}}, "email"),
])
def test_a_wrong_answer_is_refused_and_named(api, change, field):
    before = api.get("/api/job/record").json()
    r = api.put("/api/job/record", json={"profile": {**before["profile"], **change}})
    assert r.status_code == 400 and field in r.json()["detail"]
    assert api.get("/api/job/record").json() == before


def test_only_confirmed_lines_are_offered(api, memory):
    cv.generate(memory)
    shown = {b.text: b for _, _, bullets in cv.load(memory).experience for b in bullets}
    offered = {line["text"] for p in api.get("/api/job/record").json()["recorded"] for line in p["lines"]}
    assert offered == {t for t, b in shown.items() if b.state == "confirmed" and not b.weak}
    text, bullet = next((t, b) for t, b in shown.items() if t not in offered and len(b.evidence) > 1)
    cv.edit_bullet(memory, bullet.id, text)
    assert text in {line["text"] for p in api.get("/api/job/record").json()["recorded"] for line in p["lines"]}
