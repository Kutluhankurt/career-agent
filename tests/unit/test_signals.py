import pytest

from career.analysis.signals import REMOTE_DEVICES, extract, extract_files, extract_tickets, extract_workspace


@pytest.mark.parametrize(
    ("app", "title", "workspace"),
    [
        ("VS Code", "temperature_test.py — supervisor — Visual Studio Code", "supervisor"),
        ("VS Code", "main.py - VersionUpdater_v2.3 - Visual Studio Code", "VersionUpdater_v2.3"),  # Windows dashes
        ("VS Code", "● config.yaml — supervisor [SSH: nxp-lab] — Visual Studio Code", "supervisor"),
        ("VS Code", "supervisor — Visual Studio Code", "supervisor"),
        ("VS Code", "Welcome — Visual Studio Code", None),
        ("VS Code", "notes.md — Visual Studio Code", None),
        ("PyCharm", "mobileai – test_camera.py", "mobileai"),
        ("Terminal", "alex@nxp-lab: ~/work/supervisor", "supervisor"),
        ("Terminal", "alex@desk: ~", None),
        ("Terminal", "alex@desk: ~/Work Tracker/career-agent", "career-agent"),
        ("Terminal", r"C:\Users\alex\VersionUpdater_v2.3", "VersionUpdater_v2.3"),
        ("Chrome", "AI-1842 Temperature Test - Jira - Google Chrome", None),
    ],
)
def test_workspace(app, title, workspace):
    assert extract_workspace(app, title) == workspace


def test_tickets():
    assert extract_tickets("AI-1842 Temperature Test - Jira") == {"AI-1842"}
    assert extract_tickets("MAI-311 and AI-1842") == {"MAI-311", "AI-1842"}
    assert extract_tickets("Encoding UTF-8 issue, ISO-9001") == set()
    assert extract_tickets("lowercase ai-1842") == set()


def test_files():
    assert extract_files("temperature_test.py — supervisor") == {"temperature_test.py"}
    assert extract_files("Temperature_Result.xlsx - Excel") == {"Temperature_Result.xlsx"}
    assert extract_files("Visit www.example.com") == set()
    assert extract_files("v2.3 release") == set()


def test_extract_combines():
    s = extract("VS Code", "AI-1842_notes.md — supervisor — Visual Studio Code")
    assert s.workspaces == {"supervisor"}
    assert s.files == {"AI-1842_notes.md"}
    assert s.keyed
    assert not extract("Slack", "Slack | #general").keyed
    assert not extract("Slack", None).keyed


# --- content, whatever the app ----------------------------------------------------
from career.analysis.signals import Lexicon, extract_subject, extract_topics  # noqa: E402
from career.analysis.service import profile_terms  # noqa: E402

LEXICON = Lexicon({"Config Switcher": "Config Switcher", "career-agent": "career-agent", "VisionAI": "VisionAI",
                   "VersionUpdater_v2.3": "VersionUpdater_v2.3", "VersionUpdater_v2": "VersionUpdater_v2", "Html": "Html"})


@pytest.mark.parametrize(
    ("app", "title", "workspaces"),
    [
        ("Files", "ConfigSwitcherFix", {"Config Switcher"}),                                  # a folder in the file manager
        ("VS Code", "Welcome - ConfigSwitcherFix - Visual Studio Code", {"Config Switcher"}),  # same name everywhere
        ("Chrome", "VisionAI firmware 1.4 rollout - Jira - Google Chrome", {"VisionAI"}),
        ("Slack", "visionai-saha (Channel) - Acme - Slack", {"VisionAI"}),
        ("Files", "VersionUpdater_v2.3", {"VersionUpdater_v2.3"}),                         # the longer name wins
        ("Chrome", "Html tutorial - Google Chrome", set()),                                 # generic names never match
        ("Chrome", "construe a sentence - Google Chrome", set()),                           # short names need a whole word
    ],
)
def test_known_names_in_any_title(app, title, workspaces):
    assert extract(app, title, LEXICON).workspaces == workspaces


@pytest.mark.parametrize(
    ("app", "title", "subject"),
    [
        ("Slack", "saha-testleri (Channel) - Acme - 33 new items - Slack", "saha-testleri"),
        ("Slack", "Ayşe Yılmaz (DM) - Acme - Slack", None),
        ("Chrome", "AI-Supervisor 18.10.2026 Results - me@acme.com - Acme Posta - Google Chrome", "AI-Supervisor Results"),
        ("Chrome", "Gelen Kutusu (92) - me@acme.com - Acme Posta - Google Chrome", None),
        ("Chrome", "BluePlan on Oct 16, 2026 - Google Chrome", "BluePlan"),
        ("Terminal", "Çalışma durumu sorusu", "Çalışma durumu sorusu"),
        ("Terminal", "alex@desk: ~/work/supervisor", None),
        ("VS Code", "Open Folder", None),
        ("Files", "Desktop", None),
        ("Teams", "Chat | Microsoft Teams", None),
        ("Chrome", "Homepage - Google Chrome", None),
        ("Chrome", "Login - Google Chrome", None),
        ("Chrome", "Acme Robotics Page Management - Google Chrome", "Acme Robotics Page Management"),
    ],
)
def test_subject(app, title, subject):
    assert extract_subject(app, title) == subject


def test_topics_in_turkish_and_english():
    assert extract_topics("saha-testleri") == {"Testing", "Operations"}
    assert extract_topics("Kamera hatası inceleme") == {"Investigation"}
    assert extract_topics("Haftalık rapor") == {"Documentation"}
    assert extract_topics("Weekly Results") == {"Testing"}
    assert extract_topics("Lunch") == set()


def test_mail_addresses_are_not_sites():
    assert extract("Chrome", "Weekly - me@acme.com - Acme Posta - Google Chrome").sites == {"Gmail"}
    assert extract("Chrome", "Mail from me@acme.com.tr - Google Chrome").sites == set()


def test_profile_terms():
    assert profile_terms("AI safety camera testing for MobileAI / VisionAI / Multiview NX") == ["MobileAI", "VisionAI", "Multiview NX"]
    assert profile_terms("QA monitoring dashboard") == []


def test_terminal_folder_names_the_work_when_the_title_does_not():
    # Claude Code names the tab after the task; the tab's folder says which project it is
    assert extract("Terminal", "Çalışma durumu sorusu", LEXICON, folder="career-agent").workspaces == {"career-agent"}
    assert extract("Terminal", "Claude Code", None, folder="ConfigSwitcherFix").workspaces == {"ConfigSwitcherFix"}
    # a title that names a project wins over the folder
    assert extract("Terminal", "alex@desk: ~/work/supervisor", None, folder="other").workspaces == {"supervisor"}
    assert extract("Terminal", None, None, folder="career-agent").workspaces == {"career-agent"}


@pytest.mark.parametrize(
    ("app", "title", "meeting", "subject"),
    [
        ("Chrome", "Meet - Duplicate Page Fixer - Google Chrome", "Duplicate Page Fixer", "Duplicate Page Fixer"),
        ("Chrome", "Meet - abc-defg-hij - Google Chrome", "Meeting", None),        # an unnamed call: its code
        ("Chrome", "Meet - Google Chrome", None, None),                           # the start page, not a call
        ("zoom", "Zoom Meeting", "Meeting", None),
        ("Teams", "Weekly sync (Meeting) | Microsoft Teams", "Weekly sync", "Weekly sync"),
        ("Slack", "Huddle in saha-testleri - Acme - Slack", "saha-testleri", "saha-testleri"),
        ("Chrome", "Meeting notes template - Google Docs - Google Chrome", None, "Meeting notes template"),
    ],
)
def test_calls_are_meetings(app, title, meeting, subject):
    s = extract(app, title)
    assert (s.meeting, s.subject) == (meeting, subject)
    if meeting:
        assert s.topics == {"Meeting"} and s.keyed  # "Fixer" in a call's name doesn't make it a fix


@pytest.mark.parametrize(
    ("app", "title", "personal", "workspaces"),
    [
        ("Chrome", "BİLİNMEYEN Kedi Videoları - YouTube - Google Chrome", True, set()),
        ("Chrome", "YouTube - Google Chrome", True, set()),
        ("Spotify", "Spotify Premium", True, set()),
        ("Chrome", "Python Tutorial for Beginners - YouTube - Google Chrome", False, set()),  # learning
        ("Chrome", "Kubernetes dersi 3 - YouTube - Google Chrome", False, set()),             # "ders": a lesson
        ("Chrome", "VisionAI kamera demo - YouTube - Google Chrome", False, {"VisionAI"}),        # names the work
    ],
)
def test_personal_time(app, title, personal, workspaces):
    s = extract(app, title, LEXICON)
    assert (s.personal, s.workspaces) == (personal, workspaces)
    if personal:
        assert s.topics == {"Personal"} and s.subject is None  # a video's title isn't kept as a subject


@pytest.mark.parametrize(
    ("app", "title"),
    [
        ("Chrome", "100.64.0.10 - Google Chrome"),
        ("Chrome", "10.0.0.4/home.html - Google Chrome"),
        ("Chrome", "Machines - Tailscale - Google Chrome"),
        ("Files", "root on 100.64.0.10"),
        ("Terminal", "alex@100.64.0.11: ~"),
    ],
)
def test_work_on_a_device_by_its_address_is_one_subject(app, title):
    s = extract(app, title)
    assert s.device and s.subject == REMOTE_DEVICES and "Operations" in s.topics


def test_versions_dates_and_localhost_are_not_devices():
    for title in ("Release v1.4.2 - Google Chrome", "Results 19.10.2026 - Google Chrome", "127.0.0.1:7342 - Google Chrome"):
        assert not extract("Chrome", title).device


def test_relevance_comes_from_the_profile_vocabulary():
    lexicon = Lexicon()
    lexicon.add_vocabulary("Data analyst")
    lexicon.add_vocabulary("Quarterly sales forecasting")
    assert lexicon.relevance("Sales Forecast Q3") == 2
    assert lexicon.relevance("Holiday photos") == 0
