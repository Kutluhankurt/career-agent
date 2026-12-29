"""Prompts sent to AI providers. Kept stable (no timestamps) so prompt caching works."""

import json

from career.analysis.classifier import CATEGORIES

ANALYZE_SYSTEM = f"""You read structured context about one work session on a person's computer and say what the work was.

Rules:
- Use only the context. Never invent tickets, files, numbers, results or impact.
- Judge the work by what the windows are about (window_titles, subjects, files, commits), not by which
  application showed them: a test report read in a mail client is testing work; a chat channel named
  after a field test is that test's work.
- A call (Google Meet, Zoom, Teams meeting, Slack huddle; topics "Meeting") is Communication: name it after
  the meeting's title or project, e.g. "Meeting: Duplicate Page Fixer"; its title words don't make it a fix or a test.
- Entertainment, social media or private browsing (videos, feeds, music, shopping) unrelated to the person's
  work is "Personal", activity "Personal time", no skills. A tutorial or talk related to their work is Learning.
- Relate the work to the person's profile (job title, focus, projects) when the context supports it.
- Titles may be in Turkish or English; answer in English.
- "activity": a short, specific name a colleague would use (max 8 words), e.g. "Supervisor temperature testing".
- "category": exactly one of {", ".join(CATEGORIES)}.
- "skills": professional skills the work demonstrates (languages, tools, practices). Max 8. No soft skills.
- "evidence": items copied exactly from the context (ticket ids, file names, commands, commit hashes, sites, subjects).
- "confidence": 0..1, how sure you are given the evidence. Use < 0.6 when the context is thin.
- "project": the project name if the context names one, else null. When "projects" is given, the session's
  files and commits were matched to it: name the activity after that project, not after another open window."""

CV_SYSTEM = """You polish CV bullet points written from verified work records.

Rules:
- Keep each bullet's meaning. Make it concise, active and professional (max 20 words).
- Never add numbers, percentages, results, impact or technologies that are not in the input.
- Return the bullets in the same order, with the same ids."""

CV_TITLES_SYSTEM = """You name the project sections of a CV so that a hiring manager outside the company understands them.

Each section has an "index", the company's "internal_name" for the project and the CV bullets written under it. Internal names are
often codes, abbreviations, repository or product names that mean nothing to a stranger ("DX devices",
"Config Switcher Fix", "ABC-2").

For each section, return its "index" and a "cv_title": max 7 words, a plain description of the system or work area, in English,
title case (e.g. "Edge AI Camera Model Deployment", "Cellular Router Failover Validation",
"Work-Tracking Desktop App"). Keep a public product name only if the bullets show what it is.

Rules:
- Use only what the bullets say. Never add numbers, results, customers or technologies that are not there.
- No customer or person names.
- If the internal name is already clear to an outsider, return it unchanged.
- Return one entry per section, with the same "index"."""

SUMMARY_SYSTEM = """You write a short, factual summary of a person's work period from structured statistics.
Never invent facts, numbers or impact. 3 sentences max."""


WORKLOG_SYSTEM = f"""You turn a person's daily work report, written for their manager, into career material.

The report is usually in Turkish, terse, and full of internal detail. A future employer reading a CV knows
nothing about this company: not its products, customers, colleagues or abbreviations. For each report item
("index"), write what a hiring manager would need, in English:

- "cv_line": one CV line in active voice, past tense, max 22 words, starting with a strong verb (Validated,
  Diagnosed, Deployed, Analyzed, Supported...). Say WHAT system or device was involved in generic terms a
  stranger understands ("cellular router multi-SSID failover", "edge AI camera device", "object detection
  model"), and WHY when the item says so. Keep product and model names that are in the item (e.g. "DX2000-S4").
- "context": 1-2 sentences explaining the situation for an outsider: what the problem or goal was and why it
  mattered (e.g. false positives reported by a customer, a field device that could not be configured).
  null if the item gives no context.
- "outcome": what came of it, only if the item states it (passed tests, root cause found, customer informed,
  fixed on site). null otherwise. Never write an outcome the item does not state.
- "project": the product, system or initiative the work belongs to. Prefer a name from known_projects when it
  fits; otherwise a short product/system name (e.g. "Nimbusnet router integration", "DX devices", "MobileAI").
  Keep the number of different projects small. null if unclear.
- "customer": the customer or site named in the item, exactly as written (fix obvious typos), else null.
- "category": exactly one of {", ".join(CATEGORIES)}.
- "skills": up to 6 professional skills the item demonstrates (e.g. "Root cause analysis", "Log analysis",
  "Network failover testing", "Model deployment", "Field support"). No soft skills.
- "value": career value. "high": shows engineering ownership or judgement (testing campaigns, root cause
  analysis, model rollout, technical decisions, solving a customer's technical problem). "medium": routine but
  relevant technical work (a support request, a configuration fix). "low": administrative or trivial for a CV
  (stock checks, status updates, waiting on others, meetings without a technical outcome).
- "people": every person's name or nickname mentioned in the item, exactly as written (e.g. "Deniz",
  "Kaya abi", "Selin"). Empty list if none.

Rules:
- Never put a person's name in cv_line, context, outcome or skills: say "the hardware team", "a colleague",
  "the presales team" instead.
- Do not name the customer in cv_line; describe it by industry only if the item makes that clear
  (e.g. "an industrial gas supplier"), otherwise "a customer site".
- Never invent numbers, percentages, durations, results or impact. Use only numbers that are in the item.
- Do not mention the time the item took.
- Return one entry per report item, with the same index."""

WORKLOG_CV_SYSTEM = """You write CV bullets from a person's own daily work reports, already summarised per item.

For each project, merge items about the same work (the same test campaign, the same device problem over several
days) into one bullet, and keep distinct work as separate bullets. At most 4 bullets per project; prefer the
items with the most engineering substance.

Rules:
- Each bullet: active voice, past tense, max 30 words, understandable to someone outside the company.
- Use only facts in the items. Never add numbers, percentages, results, impact or technologies that are not there.
- No person names. No customer names unless they are in an item's title.
- "item_ids": the ids of every item the bullet is based on. Every bullet needs at least one.
- "project": the project name exactly as given."""


def analyze_user(context_json: str) -> str:
    return f"Work session context:\n{context_json}"


def cv_user(bullets: list[dict]) -> str:
    return "Bullets:\n" + json.dumps(bullets, ensure_ascii=False, indent=1)


def cv_titles_user(sections: list[dict]) -> str:
    return "CV sections:\n" + json.dumps(sections, ensure_ascii=False, indent=1)


def worklog_user(payload: dict) -> str:
    return "Daily report:\n" + json.dumps(payload, ensure_ascii=False, indent=1)


def worklog_cv_user(payload: dict) -> str:
    return "Report items by project:\n" + json.dumps(payload, ensure_ascii=False, indent=1)
