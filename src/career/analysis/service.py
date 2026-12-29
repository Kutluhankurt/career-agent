"""Rebuilds the sessions of one local calendar day from stored events."""

from datetime import date, datetime, time, timedelta

from career.analysis.models import WorkSession
from career.analysis.sessions import SessionEngine
from career.analysis.signals import Lexicon, compact
from career.config.settings import Settings
from career.database.database import Database


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min).astimezone()  # local midnight, tz-aware
    return start, start + timedelta(days=1)


def rebuild_day(db: Database, settings: Settings, day: date, open_until: datetime | None = None) -> tuple[int, list[WorkSession]]:
    """Returns (number of events used, sessions). Safe to run any number of times."""
    since, until = day_bounds(day)
    events = db.list_events(since=since, until=until)
    engine = SessionEngine(settings.sessions, idle_threshold=settings.collector.idle_threshold, lexicon=build_lexicon(db))
    sessions = engine.build(events, open_until=open_until)
    db.replace_sessions(since, until, sessions)
    return len(events), sessions


def build_lexicon(db: Database) -> Lexicon:
    """The person's own work names: repositories, projects and their folders, and setup answers.

    Exact names (repositories, folders already linked to a project) come first, so the
    spelling the rest of the system already uses wins over a project's display name.
    """
    from career.career.evidence import TruthState
    from career.career.store import MemoryStore

    store = MemoryStore(db)
    lexicon = Lexicon()
    for name in store.get_state("known_repos", []):
        lexicon.add(name)
    projects = [p for p in store.projects() if p.state != TruthState.REJECTED]
    for project in projects:
        for alias in project.aliases or []:
            if alias.startswith("workspace:"):
                # aliases are stored lowercase; show the project's own spelling when it is the same name
                folder = alias.split(":", 1)[1]
                lexicon.add(folder, project.name if compact(project.name) == compact(folder) else folder)
    profile = store.get_profile()
    for name in profile.projects:
        for term in profile_terms(name):
            lexicon.add(term)
    for text in (profile.job_title, profile.focus, *profile.projects):
        lexicon.add_vocabulary(text)
    for project in projects:
        lexicon.add(project.name)
    return lexicon


def profile_terms(name: str) -> list[str]:
    """Names inside a setup answer: 'AI safety camera testing for MobileAI / VisionAI / Multiview NX'
    → ['MobileAI', 'VisionAI', 'Multiview NX']. A whole long description is never a term on its own:
    it would only match a title that repeats it."""
    import re

    terms = []
    for part in re.split(r"\s+(?:for|and|ve|için)\s+|[/,;()]", name):
        part = part.strip()
        words = part.split()
        # product-like names: CamelCase, ACRONYM or Capitalised words ("Multiview NX", "Homely")
        if 1 <= len(words) <= 3 and all(re.search(r"[A-Z]", w) for w in words) and not part.isupper() or (
                len(words) == 1 and part.isupper() and len(part) >= 3):
            terms.append(part)
    return terms
