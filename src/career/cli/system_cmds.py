"""System commands: dashboard, config, export, import, backup, restore, autostart."""

from datetime import datetime
from pathlib import Path

import click
import typer

from career.agent import read_agent_info
from career.ai import API_PROVIDERS
from career.ai.keys import delete_key, has_key
from career.cli.ai_choice import check_ai, choose_ai
from career.cli.output import console, tilde
from career.config import get_paths, load_settings, save_settings
from career.database.database import Database


def dashboard(open_browser: bool) -> None:
    from career.server.app import STATIC, run

    paths = get_paths().ensure()
    settings = load_settings(paths.config)
    url = f"http://{settings.server.host}:{settings.server.port}"
    if not (STATIC / "index.html").exists():
        console.print("[yellow]The dashboard UI isn't built in this install; the API is still available.[/]")
    console.print(f"Career Agent dashboard: [bold]{url}[/]  (Ctrl+C to stop)")
    run(paths, settings, open_browser=open_browser)


def config_show() -> None:
    paths = get_paths()
    settings = load_settings(paths.config)
    console.print(f"[dim]{tilde(paths.config)}[/]\n")
    for section, values in settings.model_dump().items():
        console.print(f"[bold][{section}][/]")
        for k, v in values.items():
            console.print(f"  {k} = {v!r}")
    provider = settings.ai.provider
    if provider in API_PROVIDERS:
        console.print(f"\nAPI key for {provider}: {'configured' if has_key(provider) else '[yellow]missing[/]'} (OS keychain)")


def config_set(key: str, value: str) -> None:
    paths = get_paths()
    settings = load_settings(paths.config).model_dump()
    if "." not in key:
        raise typer.BadParameter("Use section.key, for example collector.idle_threshold")
    section, name = key.split(".", 1)
    if section not in settings or name not in settings[section]:
        raise typer.BadParameter(f"Unknown setting {key}. See `career config`.")
    current = settings[section][name]
    if isinstance(current, bool):
        parsed = value.lower() in ("1", "true", "yes", "on")
    elif isinstance(current, (int, float)):
        parsed = type(current)(value)
    elif isinstance(current, list):
        parsed = [v.strip() for v in value.split(",") if v.strip()]
    else:
        parsed = value
    settings[section][name] = parsed
    from career.config.settings import Settings

    save_settings(Settings.model_validate(settings), paths.config)
    console.print(f"{key} = {parsed!r}. Restart the agent for collector changes to apply.")


def config_ai() -> None:
    paths = get_paths()
    settings = load_settings(paths.config)
    provider, model = choose_ai(settings.ai.provider, settings.ai.model)
    if provider in API_PROVIDERS:
        model = typer.prompt("Model (empty = provider default)", default=model, show_default=False).strip()
    settings.ai.provider, settings.ai.model = provider, model
    save_settings(settings, paths.config)
    check_ai(provider, model)
    if read_agent_info(paths):
        console.print("[dim]Restart the agent to use it: career stop && career start[/]")


def config_forget_key(provider: str) -> None:
    delete_key(provider)
    console.print(f"Removed the {provider} key from the keychain.")


def export(fmt: str, output: Path | None) -> None:
    from career import data

    db = Database(get_paths().ensure().database)
    stamp = datetime.now().strftime("%Y-%m-%d")
    if fmt == "json":
        path = data.export_json(db, output or Path.cwd() / f"career-export-{stamp}.json")
    elif fmt == "csv":
        path = data.export_csv(db, output or Path.cwd() / f"career-export-{stamp}")
    else:
        path = data.export_markdown(db, output or Path.cwd() / f"career-export-{stamp}.md")
    console.print(f"Exported to {path}")


def import_(file: Path) -> None:
    from career import data

    counts = data.import_json(Database(get_paths().ensure().database), file)
    total = sum(counts.values())
    console.print(f"Imported {total:,} new records" + (": " + ", ".join(f"{k} {v}" for k, v in counts.items() if v) if total else "."))


def import_tracefolio(folder: Path, replace: bool) -> None:
    from career.career import jobrecord
    from career.career.store import MemoryStore

    try:
        counts = jobrecord.import_tracefolio(MemoryStore(Database(get_paths().ensure().database)), folder, replace)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print("Imported " + ", ".join(f"{v} {k}" for k, v in counts.items()) + ".")


def backup(output: Path | None) -> None:
    from career import data

    path = data.backup(get_paths().ensure(), output)
    console.print(f"Backup saved: {path}\n[dim]Contains the database and configuration. API keys are not included.[/]")


def restore(file: Path) -> None:
    from career import data
    from career.agent import read_agent_info

    paths = get_paths()
    if read_agent_info(paths):
        raise typer.BadParameter("Stop the agent first: career stop")
    if not typer.confirm(f"Replace the current data with {file.name}? The current database is kept as career.db.before-restore",
                         default=False):
        return
    data.restore(paths, file)
    console.print("Restored.")


def autostart(action: str) -> None:
    from career import autostart as auto

    if action == "on":
        console.print(f"Career Agent will start at login ({auto.enable()}).")
    elif action == "off":
        console.print("Autostart removed." if auto.disable() else "Autostart wasn't enabled.")
    else:
        console.print("Autostart: " + ("on" if auto.is_enabled() else "off"))
