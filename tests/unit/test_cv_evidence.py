from types import SimpleNamespace

from career.career.cv import _backed, _clean, _named_skills, _presentable


def ev(type_: str, value: str) -> dict:
    return {"id": value, "type": type_, "value": value, "label": type_}


def test_private_and_noisy_evidence_stays_off_the_cv():
    leisure = {"şaşırtan kediler neler yapıyor?"}
    assert _presentable(ev("window", "/run/user/1000/gvfs/sftp:host=100.64.0.12,user=root/x.xml"), leisure) is None
    assert _presentable(ev("window", "100.64.0.12 - Google Chrome"), leisure) is None
    assert _presentable(ev("file", "assistants.py.tmp.17602.e123"), leisure) is None
    assert _presentable(ev("browser", "YouTube"), leisure) is None
    assert _presentable(ev("window", "Şaşırtan Kediler Neler Yapıyor?"), leisure) is None
    assert _presentable(ev("file", "assistants.py"), leisure)["value"] == "assistants.py"


def test_window_titles_lose_app_noise_and_duplicates():
    out = _clean([ev("window", "proje-takip (Channel) - Acme Robotics - 33 new items - Slack"),
                  ev("window", "proje-takip (Channel) - Acme Robotics - 2 new items - Slack"),
                  ev("window", "Acme Robotics | VisionAI - Google Chrome")], set())
    assert [e["value"] for e in out] == ["#proje-takip (Slack)", "Acme Robotics | VisionAI"]


def test_bullets_only_name_skills_their_evidence_shows():
    rows = [SimpleNamespace(evidence=[ev("file", "git.py"), ev("file", "devices.csv"), ev("ticket", "ABC-2")])]
    assert _backed("Python", rows)
    assert not _backed("CSS", rows)
    assert not _backed("Excel", rows)   # a .csv is not proof of Excel
    assert _backed("Jira", rows)        # a ticket is
    assert _named_skills("Built testing workflows using CSS.") == {"CSS"}


def test_report_lines_never_need_more_evidence():
    from career.career.cv import _weak

    report = [{"id": "r", "type": "report", "value": "Re-tested router failover", "label": "Daily report"}]
    assert not _weak("inferred", report)
    assert not _weak("confirmed", report)
    assert _weak("inferred", [ev("file", "a.py"), ev("file", "b.py")])
    assert _weak("confirmed", [ev("file", "a.py")])
