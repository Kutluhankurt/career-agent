"""AI assistants already installed on this computer, used through their command line.

People who use Claude Code or Codex can let Career Agent analyze sessions with the
same subscription: no API key and no extra account. Each call runs headless in an
empty temporary folder, with no tools, so the assistant sees only the session
context it is given and can't read or change anything on disk.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from career.ai.base import AIError, AIProvider

TIMEOUT = 180  # seconds; a headless start plus one short answer


def extract_json(text: str) -> str:
    """The JSON object in an answer that may wrap it in prose or a code fence."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise AIError("The assistant's answer contained no JSON object.")
    return text[start:end + 1]


class CLIProvider(AIProvider):
    binary = ""
    login_hint = ""

    def available(self) -> bool:
        return shutil.which(self.binary) is not None

    def _run(self, args: list[str], prompt: str, cwd: Path) -> subprocess.CompletedProcess:
        exe = shutil.which(self.binary)
        if not exe:
            raise AIError(f"{self.binary} is not installed.")
        try:
            return subprocess.run([exe, *args], input=prompt, capture_output=True, text=True, timeout=TIMEOUT,
                                  cwd=cwd, check=False, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired as exc:
            raise AIError(f"{self.binary} took longer than {TIMEOUT} s to answer.") from exc
        except OSError as exc:
            raise AIError(f"Couldn't run {self.binary}: {exc}") from exc

    def _failed(self, detail: str) -> AIError:
        detail = detail.strip().splitlines()[-1][:300] if detail.strip() else "no output"
        if re.search(r"log ?in|logged|auth|401|unauthori[sz]ed|token|credential|api key", detail, re.IGNORECASE):
            return AIError(f"{self.name} isn't signed in ({detail}). {self.login_hint}")
        return AIError(f"{self.name} failed: {detail}")


class ClaudeCodeProvider(CLIProvider):
    """Claude Code (`claude -p`), on the user's Claude subscription."""

    name = "claude-code"
    default_model = "sonnet"  # a few calls a day: understanding matters more than speed
    binary = "claude"
    login_hint = "Run `claude` once and sign in."

    def _complete_json(self, system: str, user: str, schema: dict[str, Any], effort: str) -> str:
        args = ["-p", "--model", self.model, "--output-format", "json", "--json-schema", json.dumps(schema),
                "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--no-session-persistence",
                "--disable-slash-commands"]
        with tempfile.TemporaryDirectory(prefix="career-ai-") as tmp:
            result = self._run(args, user, Path(tmp))
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise self._failed(result.stderr or result.stdout) from None
        if data.get("is_error") or data.get("subtype") not in (None, "success"):
            raise self._failed(str(data.get("result") or data.get("subtype") or result.stderr))
        if isinstance(data.get("structured_output"), dict):
            return json.dumps(data["structured_output"])
        return extract_json(str(data.get("result", "")))


class CodexProvider(CLIProvider):
    """OpenAI Codex CLI (`codex exec`), on the user's ChatGPT plan."""

    name = "codex"
    default_model = ""  # Codex's own default
    binary = "codex"
    login_hint = "Run `codex login`."

    def _complete_json(self, system: str, user: str, schema: dict[str, Any], effort: str) -> str:
        prompt = (f"{system}\n\nDo not run commands or read files: answer from the context below only.\n"
                  f"Reply with one JSON object and nothing else (no prose, no code fence), matching this JSON schema:\n"
                  f"{json.dumps(schema)}\n\n{user}")
        with tempfile.TemporaryDirectory(prefix="career-ai-") as tmp:
            out = Path(tmp) / "answer.txt"
            args = ["exec", "--skip-git-repo-check", "--sandbox", "read-only", "-c", f'model_reasoning_effort="{effort}"',
                    "--output-last-message", str(out)]
            if self.model:
                args += ["--model", self.model]
            result = self._run([*args, "-"], prompt, Path(tmp))
            answer = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
        if not answer.strip():
            # Codex exits 0 even when it couldn't reach the model; the reason is in its log
            errors = [line for line in (result.stderr + result.stdout).splitlines() if "ERROR" in line or "error" in line]
            raise self._failed(errors[-1] if errors else result.stderr)
        return extract_json(answer)


def detect() -> list[dict[str, str]]:
    """AI available on this computer without an API key, best first:
    [{"provider": "claude-code", "label": "Claude Code", "model": ""}, ...]."""
    found = []
    if ClaudeCodeProvider().available():
        found.append({"provider": "claude-code", "label": "Claude Code", "model": ""})
    if CodexProvider().available():
        found.append({"provider": "codex", "label": "Codex", "model": ""})
    model = _ollama_model()
    if model:
        found.append({"provider": "local", "label": f"Ollama ({model})", "model": model})
    return found


def _ollama_model(url: str | None = None) -> str | None:
    """The first model Ollama has pulled, if Ollama is running."""
    import httpx

    url = (url or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")
    if not url.startswith("http"):
        url = f"http://{url}"
    try:
        models = httpx.get(f"{url}/api/tags", timeout=1.5).json().get("models", [])
    except (httpx.HTTPError, ValueError):
        return None
    return models[0].get("name") if models else None
