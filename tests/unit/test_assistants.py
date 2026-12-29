import json
import os
import stat
import sys
from pathlib import Path

import pytest

from career.ai import PROVIDERS, get_provider
from career.ai.assistants import ClaudeCodeProvider, CodexProvider, detect, extract_json
from career.ai.base import AIError
from career.config.settings import AISettings

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="fake CLIs are POSIX scripts")

ANSWER = {"activity": "Supervisor result review", "project": None, "category": "Testing", "confidence": 0.8,
          "skills": ["Test analysis"], "evidence": ["AI-Supervisor Results"]}


@pytest.fixture
def fake_bin(tmp_path, monkeypatch):
    """Put executable scripts first on PATH; each one records its argv, stdin and cwd."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:9")  # nothing listens there

    def make(name: str, body: str) -> Path:
        script = bin_dir / name
        log = tmp_path / f"{name}.json"
        script.write_text(f"""#!/usr/bin/env python3
import json, os, sys
log = {{"argv": sys.argv[1:], "stdin": sys.stdin.read(), "cwd": os.getcwd()}}
open({str(log)!r}, "w").write(json.dumps(log))
{body}
""")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        return log

    return make


def test_assistants_come_before_api_keys():
    assert PROVIDERS.index("claude-code") < PROVIDERS.index("codex") < PROVIDERS.index("claude")
    assert PROVIDERS[-1] == "none"
    assert isinstance(get_provider(AISettings(provider="claude-code")), ClaudeCodeProvider)
    assert isinstance(get_provider(AISettings(provider="codex")), CodexProvider)


def test_detect_finds_installed_assistants(fake_bin):
    fake_bin("claude", "")
    found = [f["provider"] for f in detect()]
    assert found[0] == "claude-code"


def test_claude_code_returns_structured_output(fake_bin):
    log = fake_bin("claude", f"print(json.dumps({{'type': 'result', 'subtype': 'success', 'is_error': False, "
                             f"'result': '', 'structured_output': {ANSWER!r}}}))")
    from career.analysis.context import ContextPacket

    ctx = ContextPacket(session_id="s", date="2026-10-19", time="09:18-09:30", active_minutes=12, applications={"Chrome": 12},
                        window_titles=["AI-Supervisor 18.10.2026 Results"], subjects=["AI-Supervisor Results"], sites=[],
                        workspaces=[], files=[], commands=[], tickets=[])
    result = ClaudeCodeProvider().analyze(ctx)
    assert result.activity == "Supervisor result review"
    call = json.loads(log.read_text())
    assert "AI-Supervisor Results" in call["stdin"]          # the context goes in on stdin
    assert call["argv"][call["argv"].index("--tools") + 1] == ""  # no tools: it can't touch the disk
    assert call["argv"][call["argv"].index("--model") + 1] == "sonnet"
    assert "career-ai-" in call["cwd"]                       # an empty folder: no project instructions load


def test_claude_code_not_signed_in(fake_bin):
    fake_bin("claude", "print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, "
                       "'result': 'Not logged in · Please run /login'}))")
    with pytest.raises(AIError, match="isn't signed in.*claude"):
        ClaudeCodeProvider().summarize({"x": 1})


def test_codex_reads_the_last_message(fake_bin):
    log = fake_bin("codex", """
out = sys.argv[sys.argv.index("--output-last-message") + 1]
open(out, "w").write('Here you go:\\n```json\\n{"text": "Reviewed test results."}\\n```')
""")
    assert CodexProvider().summarize({"x": 1}) == "Reviewed test results."
    call = json.loads(log.read_text())
    assert call["argv"][:2] == ["exec", "--skip-git-repo-check"] and call["argv"][-1] == "-"
    assert "read-only" in call["argv"] and "JSON schema" in call["stdin"]


def test_codex_expired_login_is_an_error_even_with_exit_0(fake_bin):
    fake_bin("codex", """
print("[2026-10-19T07:24:13] ERROR: Failed to refresh token: 401 Unauthorized", file=sys.stderr)
out = sys.argv[sys.argv.index("--output-last-message") + 1]
open(out, "w").write("")
""")
    with pytest.raises(AIError, match="isn't signed in.*codex login"):
        CodexProvider().summarize({"x": 1})


def test_missing_cli_is_unavailable(fake_bin, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    assert not CodexProvider().available()
    with pytest.raises(AIError, match="not installed"):
        CodexProvider().summarize({"x": 1})


def test_extract_json():
    assert json.loads(extract_json('Sure! {"a": 1} hope it helps')) == {"a": 1}
    with pytest.raises(AIError):
        extract_json("no json here")
