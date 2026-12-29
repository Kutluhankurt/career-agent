<div align="center">

# Career Agent

### Your work, remembered.

**A local-first AI agent that quietly turns your everyday computer work into a living career record and a CV where every line is backed by real evidence. Then it tailors that CV to the job you want.**

[![CI](https://github.com/Kutluhankurt/career-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Kutluhankurt/career-agent/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%C2%B7%20macOS%20%C2%B7%20Windows-555)
![Local-first](https://img.shields.io/badge/data-stays%20on%20your%20machine-2ea44f)
[![Contributions welcome](https://img.shields.io/badge/contributions-welcome-ff69b4)](#-help-build-it)

<img src="docs/images/today.png" alt="Today view: meaningful work, live session, skills and what needs review" width="820">

</div>

---

## Why?

Ask anyone what they accomplished last quarter and they'll struggle. The work happened: the bug
hunts, the test campaigns, the tooling nobody asked for. It just was never written down.

Time trackers don't help. They tell you *"VS Code: 3h 21m"*. That's not a career.

Career Agent tells you this instead:

```
09:12–10:04  Supervisor temperature testing                     Likely · 88%
             Supervisor · Testing
             Skills    Python · pytest · Test analysis · Jira
             Based on  AI-1842 · temperature_test.py · pytest · Temperature_Result.xlsx
                       abc123 "Fix temperature validation"
```

…and months later, it writes your CV from it:

> **Supervisor Platform**
> - Designed and executed temperature testing workflows with Python, Excel and Jira.
> - Investigated and validated temperature test behaviour in Supervisor.

Every one of those bullets links back to the tickets, files and commits that prove it. Nothing is invented.

## What it does

<table>
<tr>
<td width="50%" valign="top">

**👀 Observes, without spying**
The focused window, idle time, file saves (names only) and Git commits. Never keystrokes,
screenshots, passwords, microphone or camera.

**🧩 Understands sessions**
500 raw events become ~12 meaningful work sessions, with deterministic rules first and AI only where the rules are unsure.
It reads what a window is *about*, not which app shows it: a test report in your mail, a field-test Slack channel
or a project folder all count as that work.

**🧠 Remembers your career**
Projects, skills and achievements grow into a **Career Memory** with a truth state on every
fact: *observed · inferred · confirmed · rejected*.

**📅 Shows your year at a glance**
A calendar of the last six months: which days you worked, for how long and on which projects.

</td>
<td width="50%" valign="top">

**✅ Learns from you**
A 30-second daily review (`Y` / `E` / `N`) confirms what it understood. Once you've confirmed a pattern, it stops asking.

**📝 Reads your daily report**
Paste the report you send your manager. Each line becomes CV material you can edit, keep or leave out.

**📄 Proves it**
A CV in Markdown, Word, PDF or JSON. Hover any line in the dashboard to see what backs it.
AI may polish wording, but it can never add a number.

**🔒 Stays yours**
Local SQLite, no account, no cloud. Export, back up or delete everything with one command.

</td>
</tr>
</table>

## A CV for one job posting

<img src="docs/images/jobs.png" alt="Job suggestions with work mode, job type, level, pay and matching skills" width="820">

1. **Pick a posting.** Choose a suggestion, paste a link or the text, or press the **Prepare CV** bookmark on a posting
   you have open. The bookmark is how LinkedIn and Indeed postings work.
2. **See how you fit.** What the posting asks for, what your record already shows and what is missing.
3. **Answer a few short questions.** Only about what this posting needs. Answers are kept for the next one, and you can skip them.
4. **Save the CV as PDF.** At most two pages, with the work that matters for this job first. You upload it yourself:
   Career Agent never applies for you.

No API key, account or AI is needed: the matching runs in your browser.

<img src="docs/images/job-intro.png" alt="Before the questions: the posting, what you have and what is missing" width="820">

<details>
<summary><b>Where the suggestions come from, and the bookmark</b></summary>

- Suggestions come from open job feeds: Himalayas, Remotive, Jobicy, Remote OK and Arbeitnow. Four of them list remote jobs
  only, and Arbeitnow is mostly Germany. For office and hybrid jobs elsewhere, use the LinkedIn and Indeed search links with the bookmark.
- Cards show remote / hybrid / on-site, job type, level and pay only when the site states them.
- To add the bookmark, open **Job CV** and drag **Prepare CV** to your bookmarks bar, or copy its code by hand.
- The bookmark reads only the posting you have open, and only when you press it. Career Agent never fetches LinkedIn or
  Indeed pages itself. LinkedIn's terms discourage tools that read its pages, so using the bookmark there is your choice;
  pasting the text always works.
- It is confirmed on LinkedIn; on Indeed it has only been tried on a sample page.
</details>

## A look inside

<table>
<tr>
<td><img src="docs/images/timeline.png" alt="Timeline with session detail and raw observations"></td>
<td><img src="docs/images/cv.png" alt="CV with evidence connectors"></td>
</tr>
<tr>
<td align="center"><sub><b>Timeline</b>: every session, and exactly what it was based on</sub></td>
<td align="center"><sub><b>CV</b>: point at a line to see what proves it</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/images/calendar.png" alt="Calendar of active days"></td>
</tr>
<tr>
<td colspan="2" align="center"><sub><b>Calendar</b>: when you worked in the last six months, and on what</sub></td>
</tr>
<tr>
<td><img src="docs/images/review.png" alt="Review card"></td>
<td><img src="docs/images/memory-dark.png" alt="Career Memory in dark mode"></td>
</tr>
<tr>
<td align="center"><sub><b>Review</b>: confirm, edit or reject in seconds</sub></td>
<td align="center"><sub><b>Career Memory</b>: projects, skills, achievements (dark mode)</sub></td>
</tr>
</table>

<details>
<summary><b>More: Insights and phone layout</b></summary>
<br>
<img src="docs/images/insights.png" alt="Weekly insights" width="620">
<img src="docs/images/phone.png" alt="Phone layout" width="240">
</details>

<sub>Screenshots use the bundled demo data (`scripts/seed_demo.py`) and made-up job postings.</sub>

## Quick start

```bash
git clone https://github.com/Kutluhankurt/career-agent.git
cd career-agent
./scripts/install.sh            # macOS / Linux, installs the `career` command (no root)
career setup                    # role, projects, tools, which AI helps: 1 minute
career start                    # starts observing in the background
```

### AI without an API key

If you already use **Claude Code** or **Codex**, Career Agent uses them: same sign-in, same subscription,
no API key and no extra cost. `career setup` (and the dashboard's first run) lists what it finds on your
computer first, then **Ollama** if you have a model pulled; an API key is only the last option, and
"rules only" works fully offline.

| Choice | What it needs |
|---|---|
| Claude Code | `claude` installed and signed in (Sonnet by default, a few calls a day) |
| Codex | `codex` installed and signed in (`codex login`) |
| Ollama | Ollama running with a model pulled, e.g. `ollama pull qwen2.5:7b`. Nothing leaves the computer |
| Claude / OpenAI / Gemini API | an API key with credit, stored in your OS keychain |
| Rules only | nothing |

Change it any time with `career config ai`; it sends one test request so a missing sign-in shows up right away.

<details>
<summary>Windows, AI extras and development installs</summary>

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

```bash
CAREER_AGENT_EXTRAS=claude ./scripts/install.sh   # API SDKs only: openai, gemini, all-ai (Claude Code / Codex need none)
uv sync --extra claude && uv run career --help    # run from the checkout without installing
```

Linux needs `xprop` (`sudo apt install x11-utils`). macOS asks for the Accessibility
permission the first time it reads window titles.
</details>

Then, during your day:

```bash
career status        # is it running? what's the current window?
career today         # meaningful work, sessions, projects, top skills
career review        # confirm what it understood (Y / E / N)
career dashboard     # the UI above, at http://127.0.0.1:7342
career cv --format pdf
```

Want to try it without recording anything? Load ten days of demo work:

```bash
CAREER_AGENT_HOME=/tmp/demo uv run python scripts/seed_demo.py
CAREER_AGENT_HOME=/tmp/demo uv run career dashboard
```

<details>
<summary><b>All commands</b></summary>

| Command | What it does |
|---|---|
| `career setup` | first-run questions (also in the dashboard) |
| `career start` · `stop` · `pause 60` · `resume` · `status` | control the background agent |
| `career events --today` · `sessions` | what was observed / how it was grouped |
| `career today` · `review` | your day and the review queue |
| `career analyze [--days N] [--deep]` | (re)analyse recent days; `--deep` asks the AI about every session |
| `career analyze --week` · `--month` | what you worked on, skills that grew, achievements, patterns |
| `career skills` · `projects` · `achievements` · `memory` | Career Memory |
| `career cv [--format md\|pdf\|docx\|json] [--regenerate]` | your evidence-backed CV |
| `career dashboard` | local web UI, including Calendar, daily Report and Job CV |
| `career config` · `config ai` · `config set section.key value` | settings; which AI helps (assistants on this computer first, API key last) |
| `career export --format json\|csv\|md` · `import` · `backup` · `restore` | your data, portable |
| `career autostart on\|off` | start at login |
</details>

## How it works

```
 Your computer                                   Career Agent (all local)
┌──────────────┐   ┌────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│ windows      │   │ normalized │   │   Session    │   │   Context    │   │  Rules first │
│ idle / sleep ├──▶│   events   ├──▶│    Engine    ├──▶│   Builder    ├──▶│  AI if unsure│
│ files · git  │   │  (SQLite)  │   │  (no AI)     │   │ files·git·…  │   │  (validated) │
└──────────────┘   └────────────┘   └──────────────┘   └──────────────┘   └──────┬───────┘
                                                                                  ▼
          ┌──────────┐   ┌──────────────┐   ┌───────────────────────────────────────────┐
          │    CV    │◀──│  You review  │◀──│ Career Memory: projects · skills ·         │
          │ evidence │   │  Y / E / N   │   │ achievements · evidence · truth states    │
          └──────────┘   └──────────────┘   └───────────────────────────────────────────┘
```

- **Rules before AI.** Sessions, projects and a first classification are deterministic, so it works fully offline and costs nothing.
- **Content over apps.** Your repositories, project folders and the product names from your setup answers are recognised in
  any window title; work words in Turkish or English ("test results", "hata", "rapor") hint at the kind of work.
  Repositories you create or clone during the day are picked up within 5 minutes.
- **AI is a guest, not the source of truth.** It receives one structured context packet per session, must answer in a strict schema, and anything it cites that isn't in the context is thrown away.
- **Evidence or it didn't happen.** Achievements need a real story (problem → investigation → implementation → testing → verification), and impact numbers come only from you.
- **Pluggable providers.** Claude Code, Codex and Ollama on your computer first; Claude, OpenAI or Gemini APIs; or none at all.

More detail: [ROADMAP.md](ROADMAP.md) (status) · [docs/DASHBOARD_UX.md](docs/DASHBOARD_UX.md) (UI/UX) · [docs/API.md](docs/API.md) (local API) · [docs/ROADMAP.txt](docs/ROADMAP.txt) (master plan)

## Privacy, by design

| ✅ Collected (locally) | ❌ Never collected |
|---|---|
| App name and window title of the focused window | Keystrokes, clipboard, passwords |
| Idle / active time | Screenshots, screen recording |
| File **names** you save inside your repositories | File **contents** |
| Git commit messages, changed files, line counts | Microphone, camera, location |

Titles that look like secrets (`sk-…`, `ghp_…`, `password=…`) are redacted before storage.
Incognito windows, password managers and apps you exclude are stored only as "Private".
`career pause` stops everything. API keys live in your OS keychain, never in files or logs.

When an AI helps, it receives only one session's context packet: titles, file names, commits, counts. Claude Code
and Codex run headless in an empty temporary folder with no tools, so they can't read or change anything on disk.
Pick Ollama or "rules only" to keep everything on the machine. A daily report you paste is also read by the AI you chose.

Looking for jobs sends only your search words and country, and only to Himalayas; the other feeds are downloaded and
filtered on your computer. Pasting a link opens that page. Your record and your CV are never sent to a job site.

## 🤝 Help build it

**Career Agent is young, open source, and I'd love your help.** Whether you want to fix a typo or
build a whole new collector, you're welcome here. Some places where help would make a real difference:

- 🪟 **Windows & 🍎 macOS testers.** The collectors are written but need real-world mileage.
  Running `uv run pytest -m platform` and using it for a day is a huge contribution.
- 🧭 **Wayland support.** Native Wayland windows aren't visible today (GNOME / KDE extensions?).
- 🧩 **New context sources.** Browser extension, IDE plugins, Jira / GitHub / Linear integrations (optional, never required).
- 🧠 **Smarter understanding.** Better session rules, achievement detection, skill taxonomy, prompts.
- 🌍 **Translations.** Calendar and Job CV speak English and Turkish; the other pages are English only for now.
- 💼 **Job feeds.** Open, key-free sources with office and hybrid jobs, for any country.
- 🎨 **Design & UX.** The dashboard aims for calm and simple. Ideas and polish welcome.
- 📦 **Packaging.** Signed binaries, Homebrew, winget, AUR.

Start with [CONTRIBUTING.md](CONTRIBUTING.md), pick an issue labelled
[`good first issue`](https://github.com/Kutluhankurt/career-agent/labels/good%20first%20issue), or open one with your idea.

### 💬 Get in touch

**Want to help shape it, have an idea, or just want to talk about it? Reach out. I read everything.**

- 💡 Ideas and questions: [GitHub Discussions](https://github.com/Kutluhankurt/career-agent/discussions)
- 🐛 Bugs and feature requests: [GitHub Issues](https://github.com/Kutluhankurt/career-agent/issues)
- 👋 Me: [@Kutluhankurt](https://github.com/Kutluhankurt) on GitHub

If Career Agent sounds useful to you, a ⭐ helps others find it.

## Project status

The full plan (Sprints 1–11) is implemented. Linux is tested end-to-end (291 Python + 62 UI tests,
platform smoke tests, standalone binary). Windows and macOS collectors are written and covered by CI unit
tests, but haven't had real-world use yet. See [ROADMAP.md](ROADMAP.md) for the honest checklist.

<details>
<summary><b>Development</b></summary>

```bash
uv sync --extra claude
uv run pytest                    # unit + integration
uv run pytest -m platform        # smoke tests against your real desktop
cd dashboard && npm install && npm run dev:mock    # UI against mock data
cd dashboard && npm run build    # builds into src/career/server/static
uv run --with pyinstaller python scripts/build_binary.py   # standalone binary for this OS
```

```
src/career/
├── cli/          Typer commands
├── collector/    Linux / Windows / macOS / Mock collectors, files, Git
├── events/       event model, app-name normalizer, privacy filters
├── analysis/     signals, Session Engine, context builder, classifier
├── ai/           provider interface: Claude, OpenAI, Gemini, Local; keychain
├── career/       Career Memory: projects, skills, achievements, review, CV, CV record, job feeds
├── server/       FastAPI local API + built dashboard
└── …             database, config, profile, agent, autostart, data
dashboard/        React + Vite + TypeScript UI (src/engine matches a posting and prepares the CV)
```
</details>

## License

[MIT](LICENSE) © Kutluhan Kurt
