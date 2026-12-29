from datetime import date

import pytest

from career.ai.base import AIError, FakeProvider
from career.career import cv, worklog
from career.career.store import MemoryStore
from career.database.database import Database
from career.profile.models import Profile

REPORT = """09.12.2026
-Nimbusnet multiple SSID işlemi üreticiden gelen feedbackle tekrar test edildi ve testlerden geçti.
-Acme Kimya'da FP şikayeti gelen iki DX cihazına yeni DX2000-S4 modeli aktarıldı,
cihazlar takibimizde.
-AI stok listesinde kontroller gerçekleştirildi.
-Deniz ile beraber loglar incelendi, sorun donanımsal görünüyor. 1 saat
-Saha kurulumlarında presales'a restart sebebini bulma konusunda destek verildi. Yarım saat
"""


def ai_item(index, line, value="high", project="DX devices", people=(), context="A customer reported false positives.",
            outcome=None, customer=None):
    return {"index": index, "cv_line": line, "context": context, "outcome": outcome, "project": project, "customer": customer,
            "category": "Testing", "skills": ["Root cause analysis"], "value": value, "people": list(people)}


@pytest.fixture
def store(home):
    st = MemoryStore(Database(home.database))
    st.save_profile(Profile(name="Alex", job_title="Field Engineer", projects=["MobileAI"]))
    return st


def test_split_and_date():
    assert worklog.find_date(REPORT) == date(2026, 12, 9)
    assert worklog.find_date("2026-12-09 rapor") == date(2026, 12, 9)
    items = worklog.split_report(REPORT)
    assert len(items) == 5
    assert items[1].endswith("cihazlar takibimizde.")  # continuation line joins its item
    assert worklog.split_report("first thing\nsecond thing") == ["first thing", "second thing"]


@pytest.mark.parametrize("text,minutes", [
    ("loglar incelendi. 1 saat", 60), ("destek verildi. Yarım saat", 30), ("1,5 saat sürdü", 90), ("1 buçuk saat", 90),
    ("2 saat 15 dk", 135), ("45 dakika", 45), ("took 2h", 120), ("DX2000-S4 modeli aktarıldı", None), ("5 m mesafe", None),
])
def test_minutes(text, minutes):
    assert worklog.parse_minutes(text) == minutes


def test_rules_only(store):
    entry = worklog.save_report(store, REPORT)
    detail = worklog.entry_detail(store, entry.id)
    assert detail["day"] == "2026-12-09" and detail["analyzed_by"] == "rules" and detail["item_count"] == 5
    assert detail["minutes"] == 90
    first = detail["items"][0]
    assert first["category"] == "Testing" and first["on_cv"] is False  # rules never decide what goes on a CV
    assert detail["items"][3]["title"].endswith("görünüyor.")  # the trailing "1 saat" is not part of the line


def test_ai_reading_is_checked(store):
    provider = FakeProvider([{"items": [
        ai_item(0, "Validated multi-SSID failover on a cellular router after vendor feedback.", project="Nimbusnet"),
        ai_item(1, "Deployed the DX2000-S4 model to 2 devices, cutting false positives by 40%.", customer="Acme Kimya"),
        ai_item(2, "Checked the stock list.", value="low", project=None, context=None),
        ai_item(3, "Analyzed device logs with Deniz.", people=["Deniz"], context="Worked with Deniz on a hardware fault."),
        ai_item(4, "Supported presales on restart root cause.", value="medium", project="mobileai"),
    ]}])
    entry = worklog.save_report(store, REPORT, provider=provider)
    items = worklog.entry_detail(store, entry.id)["items"]
    assert entry.analyzed_by == "fake"
    assert items[0]["title"].startswith("Validated") and items[0]["on_cv"] is True
    assert items[1]["title"].startswith("Acme") and items[1]["customer"] == "Acme Kimya"  # "40%" isn't in the line
    assert items[2]["on_cv"] is False
    # a name in the AI's line: the line stays as written, off the CV, and the context is dropped
    assert items[3]["title"] == items[3]["source"].removesuffix(" 1 saat") and items[3]["context"] is None
    assert items[3]["on_cv"] is False
    assert items[4]["project"] == "MobileAI" and items[4]["on_cv"] is False  # matched to the known project


def test_ai_failure_falls_back(store):
    entry = worklog.save_report(store, REPORT, provider=FakeProvider([AIError("down")]))
    assert entry.analyzed_by == "rules"


def test_resubmit_keeps_decisions(store):
    entry = worklog.save_report(store, REPORT)
    items = worklog.items(store, entry.id)
    worklog.update_item(store, items[0].id, title="Validated router failover", on_cv=True)
    worklog.update_item(store, items[2].id, state="rejected")
    again = worklog.save_report(store, REPORT + "-Yeni bir madde eklendi ve test edildi.\n")
    assert again.id == entry.id
    rows = worklog.items(store, entry.id)
    assert len(rows) == 6
    assert rows[0].title == "Validated router failover" and rows[0].on_cv and rows[0].state == "confirmed"
    assert rows[2].state == "rejected"


def test_cv_lines_from_reports(store):
    entry = worklog.save_report(store, REPORT)
    items = worklog.items(store, entry.id)
    worklog.update_item(store, items[0].id, title="Validated multi-SSID router failover after vendor feedback",
                        project="Nimbusnet", on_cv=True, skills=["Network testing"])
    worklog.update_item(store, items[3].id, title="Diagnosed a hardware fault from device logs", project="MobileAI", on_cv=True)
    result = cv.generate(store)
    sections = {p: [b.text for b in bullets] for p, _, bullets in result.experience}
    assert sections == {"Nimbusnet": ["Validated multi-SSID router failover after vendor feedback."],
                        "MobileAI": ["Diagnosed a hardware fault from device logs."]}
    bullet = result.experience[0][2][0]
    assert bullet.state == "confirmed" and not bullet.weak
    assert bullet.evidence[0]["type"] == "report" and bullet.evidence[0]["value"].startswith("2026-12-09 · Nimbusnet")
    assert "Network testing" in result.skills
    worklog.update_item(store, items[0].id, state="rejected")
    assert [p for p, _, _ in cv.generate(store).experience] == ["MobileAI"]


def test_cv_merges_with_ai_and_checks(store):
    entry = worklog.save_report(store, REPORT)
    a, b, c = (worklog.items(store, entry.id)[i] for i in (0, 1, 3))
    for row in (a, b, c):
        worklog.update_item(store, row.id, project="DX devices", on_cv=True, value="high")
    provider = FakeProvider([{"bullets": [
        {"project": "DX devices", "text": "Validated router failover and deployed DX2000-S4 to field devices", "item_ids": [a.id, b.id]},
        {"project": "DX devices", "text": "Cut downtime by 30% through log analysis", "item_ids": [c.id]},
    ]}, {"titles": [{"index": 0, "cv_title": "Edge AI Camera Deployment"}]}])
    result = cv.generate(store, provider)
    assert result.experience[0][0] == "Edge AI Camera Deployment"  # the section reads well outside the company
    assert cv.to_dict(result)["experience"][0]["key"] == "DX devices"
    texts = [x.text for x in result.experience[0][2]]
    assert texts[0] == "Validated router failover and deployed DX2000-S4 to field devices."
    assert all("30%" not in t for t in texts) and len(texts) == 2  # invented number dropped; item gets its own line
    idle = FakeProvider([])
    cv.generate(store, idle)
    assert idle.calls == []  # unchanged items: the cached answer, no new call


def test_delete(store):
    entry = worklog.save_report(store, REPORT)
    worklog.delete_entry(store, entry.id)
    assert worklog.entries(store) == [] and worklog.items(store) == []
    with pytest.raises(KeyError):
        worklog.delete_entry(store, entry.id)
    with pytest.raises(ValueError):
        worklog.save_report(store, "   ")


def test_section_titles_are_checked_and_the_persons_own_win(store):
    entry = worklog.save_report(store, REPORT)
    for row in worklog.items(store, entry.id)[:2]:
        worklog.update_item(store, row.id, project="DX devices", on_cv=True, value="high")
    cv.generate(store)
    bad = FakeProvider([{"titles": [{"index": 0, "cv_title": "Fleet of 500 Edge AI Cameras"}]}])
    assert cv.name_sections(store, bad) == 0  # a number from nowhere is refused
    assert cv.load(store).experience[0][0] == "DX devices"
    cv.set_section_title(store, "DX devices", "Edge AI Camera Fleet")
    assert cv.name_sections(store, FakeProvider([]), redo=True) == 0  # the person's title is never replaced
    assert cv.load(store).experience[0][0] == "Edge AI Camera Fleet"
    cv.set_section_title(store, "DX devices", "  ")
    assert cv.load(store).experience[0][0] == "DX devices"  # empty: the internal name again
