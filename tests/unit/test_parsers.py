import os
import subprocess
import sys

import pytest

from career.collector.linux import parse_active_window_id, parse_tpgid, parse_window_props, terminal_cwd, workspace_for
from career.collector.macos import parse_front_window, parse_hid_idle


def test_xprop_active_window_id():
    assert parse_active_window_id("_NET_ACTIVE_WINDOW(WINDOW): window id # 0x3a00007\n") == "0x3a00007"
    assert parse_active_window_id("_NET_ACTIVE_WINDOW(WINDOW): window id # 0x0\n") is None
    assert parse_active_window_id("_NET_ACTIVE_WINDOW:  not found.\n") is None


def test_xprop_window_props():
    out = (
        '_NET_WM_NAME(UTF8_STRING) = "temperature_test.py — supervisor — Visual Studio Code"\n'
        'WM_NAME(STRING) = "temperature_test.py"\n'
        'WM_CLASS(STRING) = "code", "Code"\n'
        "_NET_WM_PID(CARDINAL) = 4242\n"
    )
    props = parse_window_props(out)
    assert props["_NET_WM_NAME"] == ["temperature_test.py — supervisor — Visual Studio Code"]
    assert props["WM_CLASS"] == ["code", "Code"]
    assert props["_NET_WM_PID"] == "4242"


def test_xprop_escaped_quotes():
    props = parse_window_props('_NET_WM_NAME(UTF8_STRING) = "say \\"hi\\" \\\\ there"\n')
    assert props["_NET_WM_NAME"] == ['say "hi" \\ there']


def test_xprop_missing_props_ignored():
    props = parse_window_props("_NET_WM_PID:  not found.\n")
    assert props == {}


def test_macos_front_window():
    w = parse_front_window("Code\n812\ntemperature_test.py — supervisor\n")
    assert (w.application, w.pid, w.title) == ("Code", 812, "temperature_test.py — supervisor")
    w = parse_front_window("Finder\n300\n\n")
    assert w.title is None
    assert parse_front_window("") is None


def test_macos_hid_idle():
    out = '    | |   "HIDIdleTime" = 12500000000\n'
    assert parse_hid_idle(out) == 12.5
    assert parse_hid_idle("nothing") is None


def test_tpgid_from_proc_stat():
    # field 8 is the terminal's foreground group; the command name may hold spaces and ")"
    assert parse_tpgid("17583 (bash) S 17551 17583 17583 34820 17602 4194560 0 0") == 17602
    assert parse_tpgid("42 (my (odd) prog) R 1 42 42 0 -1 4194560") == -1
    assert parse_tpgid("garbage") is None


def test_workspace_for_folder(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    repo = tmp_path / "work" / "career-agent"
    (repo / ".git").mkdir(parents=True)
    (repo / "src" / "career").mkdir(parents=True)
    assert workspace_for(str(repo / "src" / "career")) == "career-agent"   # the repository, from deep inside
    assert workspace_for(str(tmp_path / "work")) == "work"                   # a plain folder names itself
    assert workspace_for(str(tmp_path)) is None                              # home says nothing
    assert workspace_for("/etc") is None                                     # outside home neither


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux pseudo-terminals")
def test_terminal_cwd_reads_the_tab_program_folder(tmp_path):
    import fcntl
    import termios

    master, slave = os.openpty()

    def own_terminal():  # like a terminal emulator does for each tab
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

    proc = subprocess.Popen(["sleep", "10"], cwd=tmp_path, stdin=slave, stdout=slave, stderr=slave,
                            preexec_fn=own_terminal)
    try:
        os.read(master, 0)  # touch the tab, as typing would
        assert terminal_cwd(os.getpid()) == str(tmp_path)
    finally:
        proc.kill()
        proc.wait()
        os.close(master)
        os.close(slave)
    assert terminal_cwd(None) is None
