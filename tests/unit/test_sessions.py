from datetime import datetime, timedelta

import pytest

from career.analysis import signals as sig
from career.analysis.sessions import SessionEngine
from career.events.models import Event, EventType
from tests.fixtures import day
from tests.fixtures.loader import TZ, load


def engine():
    return SessionEngine(idle_threshold=300)


def focus(t: datetime, app: str, title: str) -> Event:
    return Event(timestamp=t, type=EventType.WINDOW_FOCUS, application=app, window_title=title)


T0 = datetime(2026, 10, 16, 9, 0, tzinfo=TZ)


def m(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


# --- fixtures from roadmap §52 ------------------------------------------------
def test_supervisor_temperature_is_one_session():
    data, events = load("supervisor_temperature")
    sessions = engine().build(events)
    assert len(sessions) == data["expected"]["sessions"]
    s = sessions[0]
    assert s.label == data["expected"]["label"]
    assert {"VS Code", "Chrome", "Terminal", "Excel", "Slack"} <= set(s.applications)
    assert {"temperature_test.py", "Temperature_Result.xlsx", "config.yaml"} <= set(s.files)
    assert s.tickets == {"AI-1842": pytest.approx(s.tickets["AI-1842"])}
    assert s.start.astimezone(TZ).strftime("%H:%M") == "09:12"
    assert s.end.astimezone(TZ).strftime("%H:%M") == "10:04"
    assert s.score >= 0.8


def test_idle_period_splits():
    data, events = load("idle_period")
    sessions = engine().build(events)
    assert len(sessions) == data["expected"]["sessions"]
    assert [x.label for x in sessions] == ["logParser_v2", "logParser_v2"]
    assert sessions[1].end.astimezone(TZ).strftime("%H:%M") == "14:18"  # ends at agent_stopped


def test_short_excursion_stays_inside():
    data, events = load("python_development")
    sessions = engine().build(events)
    assert len(sessions) == 1
    assert sessions[0].label == data["expected"]["label"]
    assert "logParser_v2" in sessions[0].workspaces  # visible as context, not as its own session


def test_sustained_switch_splits():
    data, events = load("jira_investigation")
    sessions = engine().build(events)
    assert [s.label for s in sessions] == data["expected"]["labels"]
    assert sessions[1].start.astimezone(TZ).strftime("%H:%M") == "11:12"


# --- rules ----------------------------------------------------------------------
def test_slack_glance_does_not_split():
    events = [
        focus(m(0), "VS Code", "a.py — supervisor — Visual Studio Code"),
        focus(m(20), "Slack", "Slack | #general"),
        focus(m(22), "VS Code", "a.py — supervisor — Visual Studio Code"),
        Event(timestamp=m(40), type=EventType.IDLE_STARTED),
    ]
    assert len(engine().build(events)) == 1


def test_long_unkeyed_app_splits_after_three_switch_windows():
    events = [
        focus(m(0), "VS Code", "a.py — supervisor — Visual Studio Code"),
        focus(m(20), "Outlook", "Inbox - Outlook"),
        Event(timestamp=m(40), type=EventType.IDLE_STARTED),
    ]
    sessions = engine().build(events)
    assert [s.label for s in sessions] == ["supervisor", "Outlook"]


def test_email_then_project_work_splits():
    events = [
        focus(m(0), "Outlook", "Inbox - Outlook"),
        focus(m(20), "VS Code", "a.py — supervisor — Visual Studio Code"),
        Event(timestamp=m(45), type=EventType.IDLE_STARTED),
    ]
    assert [s.label for s in engine().build(events)] == ["Outlook", "supervisor"]


def test_short_pause_does_not_split_but_long_one_does():
    def events(pause):
        return [
            focus(m(0), "VS Code", "a.py — supervisor — Visual Studio Code"),
            Event(timestamp=m(10), type=EventType.IDLE_STARTED),
            Event(timestamp=m(10 + pause), type=EventType.IDLE_ENDED),
            focus(m(10 + pause), "VS Code", "a.py — supervisor — Visual Studio Code"),
            Event(timestamp=m(30 + pause), type=EventType.IDLE_STARTED),
        ]

    short = engine().build(events(6))
    assert len(short) == 1
    assert short[0].idle_seconds == pytest.approx(360)
    assert len(engine().build(events(40))) == 2


def test_tiny_sessions_merge_or_drop():
    lone_blip = [focus(m(0), "Chrome", "News"), Event(timestamp=m(1), type=EventType.IDLE_STARTED)]
    assert engine().build(lone_blip) == []


def test_last_focus_is_capped_unless_open():
    events = [focus(m(0), "VS Code", "a.py — supervisor — Visual Studio Code")]
    closed = engine().build(events)
    assert closed[0].active_seconds == 300  # idle_threshold
    live = engine().build(events, open_until=m(42))
    assert live[0].active_seconds == 42 * 60
    assert live[0].is_open


def test_max_span_caps_missing_markers():
    events = [
        focus(m(0), "VS Code", "a.py — supervisor — Visual Studio Code"),
        focus(m(600), "VS Code", "a.py — supervisor — Visual Studio Code"),  # 10 h later, no marker
        Event(timestamp=m(630), type=EventType.AGENT_STOPPED),
    ]
    sessions = engine().build(events)
    assert sessions[0].active_seconds == 7200
    assert len(sessions) == 2


def test_ids_are_stable_across_rebuilds():
    _, events = load("jira_investigation")
    assert [s.id for s in engine().build(events)] == [s.id for s in engine().build(events)]


def test_empty():
    assert engine().build([]) == []


# --- roadmap Sprint 3 success criterion ----------------------------------------
def test_full_day_500_events_become_10_to_20_sessions():
    events = day.generate()
    assert 450 <= len(events) <= 650
    sessions = engine().build(events)
    assert 10 <= len(sessions) <= 20
    # matches the ground-truth plan block for block
    assert len(sessions) == len(day.PLAN)
    # boundaries within 2 minutes of the truth (a glance at the switch can land on either side)
    for session, block in zip(sessions, day.PLAN):
        planned = datetime.combine(day.DAY, datetime.strptime(block[0], "%H:%M").time(), tzinfo=TZ)
        assert abs((session.start - planned).total_seconds()) <= 120, (session.label, block[0])
    labels = [s.label.split(" · ")[0] for s in sessions]
    assert labels == ["Outlook", "supervisor", "VersionUpdater_v2.3", "mobilai", "supervisor", "Outlook",
                      "logParser_v2", "mobilai", "VersionUpdater_v2.3", "supervisor", "logParser_v2", "mobilai"]


def test_restart_after_crash_caps_the_last_window():
    events = [
        focus(m(0), "VS Code", "a.py — supervisor — Visual Studio Code"),
        Event(timestamp=m(180), type=EventType.AGENT_STARTED),  # no agent_stopped: it crashed
        focus(m(180), "VS Code", "a.py — supervisor — Visual Studio Code"),
        Event(timestamp=m(200), type=EventType.AGENT_STOPPED),
    ]
    sessions = engine().build(events)
    assert [s.active_seconds for s in sessions] == [300, 1200]


def test_window_recorded_during_idle_is_not_work():
    events = [
        Event(timestamp=m(0), type=EventType.AGENT_STARTED),
        focus(m(0), "Chrome", "Page Management - Google Chrome"),
        Event(timestamp=m(0), type=EventType.IDLE_STARTED),
        focus(m(5), "Chrome", "Page Management - Google Chrome"),   # title refresh while away
        Event(timestamp=m(20), type=EventType.IDLE_ENDED),
        focus(m(20), "VS Code", "a.py — supervisor — Visual Studio Code"),
        Event(timestamp=m(30), type=EventType.AGENT_STOPPED),
    ]
    [s] = engine().build(events)
    assert s.active_seconds == 600


def test_a_call_is_its_own_session_even_with_glances_at_project_tabs():
    events = [
        focus(m(0), "VS Code", "app.py — config-switcher — Visual Studio Code"),
        focus(m(15), "Chrome", "Meet - Duplicate Page Fixer - Google Chrome"),
        focus(m(18), "Chrome", "config-switcher: README - GitHub - Google Chrome"),   # 30 s look during the call
        focus(m(18.5), "Chrome", "Meet - Duplicate Page Fixer - Google Chrome"),
        focus(m(30), "VS Code", "app.py — config-switcher — Visual Studio Code"),
        focus(m(45), "VS Code", "app.py — config-switcher — Visual Studio Code"),
    ]
    sessions = engine().build(events, open_until=m(46))
    assert [s.label for s in sessions] == ["config-switcher", "Meeting · Duplicate Page Fixer", "config-switcher"]
    assert sessions[1].start == m(15)


def test_a_glance_at_a_project_does_not_name_the_session():
    events = [focus(m(0), "Slack", "proje-takip (Channel) - Acme - Slack"),
              focus(m(1), "VS Code", "app.py — config-switcher — Visual Studio Code"),
              focus(m(1.1), "Slack", "proje-takip (Channel) - Acme - Slack"),
              focus(m(20), "Slack", "proje-takip (Channel) - Acme - Slack")]
    [session] = engine().build(events, open_until=m(21))
    assert session.workspaces == {} and session.label == "proje-takip"


def test_a_call_ends_when_other_work_holds():
    events = [
        focus(m(0), "Chrome", "Meet - Duplicate Page Fixer - Google Chrome"),
        focus(m(14), "Chrome", "Google Meet - Google Chrome"),                 # left the call
        focus(m(14.2), "Slack", "proje-takip (Channel) - Acme - Slack"),
        focus(m(17), "Chrome", "Stok Listesi - Google Sheets - Google Chrome"),
        focus(m(20), "Slack", "proje-takip (Channel) - Acme - Slack"),
    ]
    sessions = engine().build(events, open_until=m(26))
    assert [s.label.split(" · ")[0] for s in sessions] == ["Meeting", "proje-takip"]
    assert sessions[0].end <= m(14.3) and sessions[1].is_open and not sessions[0].is_open


def test_moving_between_projects_after_a_call_ends_it():
    events = [
        focus(m(0), "Chrome", "Meet - Duplicate Page Fixer - Google Chrome"),
        focus(m(14), "Terminal", "alex@desk: ~/work/career-agent"),
        focus(m(14.3), "VS Code", "app.py — config-switcher — Visual Studio Code"),
        focus(m(15), "Terminal", "alex@desk: ~/work/career-agent"),
        focus(m(16), "VS Code", "app.py — config-switcher — Visual Studio Code"),
        focus(m(21), "VS Code", "app.py — config-switcher — Visual Studio Code"),
    ]
    sessions = engine().build(events, open_until=m(26))
    assert sessions[0].label.startswith("Meeting") and sessions[0].end == m(14)
    assert not sessions[0].is_open


def test_a_short_call_or_video_stays_in_the_work_around_it():
    events = [
        focus(m(0), "VS Code", "app.py — config-switcher — Visual Studio Code"),
        focus(m(15), "Chrome", "Meet - Quick sync - Google Chrome"),                 # 8 minutes: under apart_min
        focus(m(23), "VS Code", "app.py — config-switcher — Visual Studio Code"),
        focus(m(30), "Chrome", "Funny cats - YouTube - Google Chrome"),              # 12 minutes: its own session
        focus(m(42), "VS Code", "app.py — config-switcher — Visual Studio Code"),
    ]
    sessions = engine().build(events, open_until=m(55))
    assert [s.label for s in sessions] == ["config-switcher", "Personal", "config-switcher"]


def test_pages_browsed_in_turn_are_what_the_session_was_about():
    pages = [f"{name} - Google Chrome" for name in (
        "Page Management", "Stok Listesi", "Device Report", "Field Results", "Release Notes", "Model Zoo",
        "Camera Calibration", "Firmware Builds", "Site Survey", "Ticket Board", "Install Guide", "Wiring Plan")]
    events = [focus(m(i), "Chrome", page) for i, page in enumerate(pages)]  # a minute each, under a tenth
    events.append(focus(m(12), "Slack", "proje-takip (Channel) - Acme - Slack"))
    events.append(focus(m(12.2), "Chrome", pages[0]))
    [session] = engine().build(events, open_until=m(13))
    assert "Page Management" in session.subjects and "Stok Listesi" in session.subjects
    assert "proje-takip" not in session.subjects  # a glance still isn't


def test_a_device_web_ui_pages_stay_the_device():
    events = [focus(m(0), "Chrome", "100.64.0.10 - Google Chrome"),
              focus(m(1), "Chrome", "Setup - Google Chrome"),
              focus(m(3), "Chrome", "Live Cam - Google Chrome"),
              focus(m(5), "Chrome", "Weekly Sales Report - Google Chrome"),
              focus(m(6), "Chrome", "Setup - Google Chrome")]
    spans = engine().build_spans(events, open_until=m(7))
    assert [s.signals.device for s in spans] == [True, True, True, False, False]


def test_the_subject_closest_to_the_profile_names_the_session_with_a_tenth():
    lexicon = sig.Lexicon()
    lexicon.add_vocabulary("Sales forecasting")
    events = [focus(m(0), "Chrome", "Holiday Photos - Google Chrome"),
              focus(m(4), "Chrome", "Forecast Sheet - Google Chrome"),       # 2 of 20 minutes
              focus(m(6), "Chrome", "Office Party - Google Chrome"),
              focus(m(10), "Chrome", "Lunch Menu - Google Chrome"),
              focus(m(14), "Chrome", "Parking - Google Chrome"),
              focus(m(18), "Chrome", "Weather - Google Chrome")]
    [session] = SessionEngine(idle_threshold=300, lexicon=lexicon).build(events, open_until=m(20))
    assert session.label == "Forecast Sheet"
    [session] = engine().build(events, open_until=m(20))  # without that profile, nothing stands out
    assert session.label == "Chrome"
