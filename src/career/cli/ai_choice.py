"""Choosing who helps understand the work: AI already on this computer first, an API key last."""

import click
import typer

from career.ai import API_PROVIDERS, LABELS
from career.ai.keys import has_key, set_key
from career.cli.output import console

_ENV = {"claude": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}


def choose_ai(current: str, current_model: str = "") -> tuple[str, str]:
    """Ask which AI to use; returns (provider, model). Keys go to the OS keychain."""
    from career.ai.assistants import detect

    found = detect()
    options: list[tuple[str, str]] = []  # (provider, model)
    if found:
        console.print("\n[bold]AI found on this computer[/] [dim](uses your existing subscription: no API key, no extra cost)[/]")
        for f in found:
            options.append((f["provider"], f["model"]))
            console.print(f"  {len(options)}. {f['label']}")
    else:
        console.print("\n[dim]No AI assistant (Claude Code, Codex, Ollama) found on this computer.[/]")
    console.print("[bold]Other choices[/]")
    for p in API_PROVIDERS:
        options.append((p, ""))
        console.print(f"  {len(options)}. {LABELS[p]} [dim](needs an API key and API credit)[/]")
    options.append(("none", ""))
    console.print(f"  {len(options)}. Rules only [dim](fully offline; less understanding)[/]")

    names = [p for p, _ in options]
    default = names.index(current) + 1 if current in names and current != "none" else 1
    choice = typer.prompt("Number", type=click.IntRange(1, len(options)), default=default)
    provider, model = options[choice - 1]
    if provider == current and not model:
        model = current_model
    if provider in API_PROVIDERS:
        _ask_key(provider)
    return provider, model


def _ask_key(provider: str) -> None:
    if has_key(provider) and not typer.confirm("A key is already configured. Replace it?", default=False):
        return
    key = typer.prompt(f"{LABELS[provider]} key (stored in your OS keychain, empty to skip)", hide_input=True, default="",
                       show_default=False)
    if not key:
        return
    try:
        set_key(provider, key)
        console.print("[green]Saved to the OS keychain.[/]")
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Couldn't use the keychain: {exc}[/]\nSet the environment variable {_ENV[provider]} instead.")


def check_ai(provider: str, model: str) -> None:
    """One real request, so a missing sign-in shows up now rather than in the logs."""
    from career.ai import get_provider
    from career.ai.base import AIError
    from career.config.settings import AISettings

    p = get_provider(AISettings(provider=provider, model=model))
    if p is None:
        console.print("Using built-in rules. No data leaves this computer.")
        return
    label = f"{LABELS.get(provider, provider)}" + (f" ({p.model})" if p.model else "")
    if not p.available():
        console.print(f"{label}: [yellow]not available[/]")
        if provider in API_PROVIDERS:
            console.print(f"[dim]Make sure the SDK is installed: uv pip install 'career-agent[{provider}]'[/]")
        elif provider == "local":
            console.print(f"[dim]Start Ollama and pull the model: ollama pull {p.model}[/]")
        return
    with console.status(f"Checking {label}…"):
        try:
            p.summarize({"check": "Reply with a one-sentence test summary."})
        except AIError as exc:
            console.print(f"{label}: [yellow]{exc}[/]")
            return
    console.print(f"{label}: [green]ready[/]")
