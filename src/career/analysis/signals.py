"""Cheap, deterministic context signals pulled from window titles.

These are what the session engine needs to tell "same work" from "different work":
workspace (repo/project folder), ticket IDs and file names. Sprint 4's context
builder extends this with Git, filesystem and browser data.

The application only helps parse a title; the meaning comes from its content. Any
window (a mail subject, a chat channel, a file manager folder, a terminal tab) that
names one of the person's known projects or repositories counts as that work, and
work words in the title ("test results", "hata", "rapor") hint at what kind of work.
"""

import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath, PureWindowsPath

TICKET_RE = re.compile(r"\b([A-Z][A-Z0-9]{1,9}-\d{1,6})\b")
_TICKET_STOPLIST = {"UTF", "ISO", "SHA", "RFC", "CVE", "COVID", "MP", "GPT", "X11", "I2C", "IP"}

FILE_EXTENSIONS = (
    "py|ipynb|js|jsx|ts|tsx|vue|java|kt|go|rs|c|cc|cpp|h|hpp|cs|rb|php|swift|sh|ps1|bat|"
    "sql|html|css|scss|json|yaml|yml|toml|ini|cfg|xml|md|rst|txt|csv|tsv|log|tm|"
    "xlsx|xls|docx|doc|pptx|ppt|pdf"
)
FILE_RE = re.compile(rf"(?<![\w/\\])([\w][\w.\-]*\.(?:{FILE_EXTENSIONS}))\b", re.IGNORECASE)

# "file.py — folder — Visual Studio Code" (macOS/Linux) or "file.py - folder - Visual Studio Code" (Windows)
_TITLE_SPLIT_RE = re.compile(r"\s+[—–-]\s+")
_EDITOR_SUFFIXES = {"visual studio code", "code - insiders", "cursor", "vscodium"}
_JETBRAINS_APPS = {"PyCharm", "IntelliJ IDEA", "WebStorm", "CLion", "GoLand", "Rider"}
# "user@host: ~/projects/supervisor"  or  "~/projects/supervisor — zsh"
_TERMINAL_PATH_RE = re.compile(r"(?:^|[:\s])((?:~|/|[A-Za-z]:\\)[^\s:]*)")
# "user@host: <path>" puts the whole rest of the title in the path, spaces included
_PROMPT_PATH_RE = re.compile(r"^[\w.-]+@[\w.-]+:\s*((?:~|/|[A-Za-z]:\\)[^:]*?)\s*$")
_REMOTE_SUFFIX_RE = re.compile(r"\s*\[(?:SSH|WSL|Dev Container|Codespaces)[^\]]*\]\s*$", re.IGNORECASE)


BROWSERS = {"Chrome", "Chromium", "Firefox", "Edge", "Safari", "Brave", "Opera", "Vivaldi", "Arc"}

# Recognisable sites from the end of browser titles ("AI-1842 Temperature Test - Jira - Google Chrome").
_SITE_SUFFIXES = {
    "jira": "Jira", "confluence": "Confluence", "github": "GitHub", "gitlab": "GitLab", "bitbucket": "Bitbucket",
    "stack overflow": "Stack Overflow", "google docs": "Google Docs", "google sheets": "Google Sheets",
    "google slides": "Google Slides", "google drive": "Google Drive", "gmail": "Gmail", "outlook": "Outlook",
    "youtube": "YouTube", "chatgpt": "ChatGPT", "claude": "Claude", "notion": "Notion", "linear": "Linear",
    "figma": "Figma", "grafana": "Grafana", "kibana": "Kibana", "sentry": "Sentry", "tailscale": "Tailscale",
    "aws management console": "AWS", "azure devops": "Azure DevOps", "microsoft teams": "Teams", "slack": "Slack",
    "medium": "Medium", "wikipedia": "Wikipedia", "linkedin": "LinkedIn", "trello": "Trello", "asana": "Asana",
    "netflix": "Netflix", "instagram": "Instagram", "facebook": "Facebook", "twitter": "Twitter", "reddit": "Reddit",
    "tiktok": "TikTok", "twitch": "Twitch", "spotify": "Spotify", "prime video": "Prime Video", "disney+": "Disney+",
}
# Entertainment and social sites/apps: personal time unless the title says it's for work or learning
_LEISURE_SITES = {"YouTube", "Netflix", "Instagram", "Facebook", "Twitter", "Reddit", "TikTok", "Twitch", "Spotify",
                  "Prime Video", "Disney+"}
_LEISURE_APPS = {"spotify", "vlc", "mpv", "totem", "rhythmbox", "steam", "netflix", "discord"}
_BROWSER_SUFFIX_RE = re.compile(
    r"\s+[—–-]\s+(?:Google Chrome|Chromium|Mozilla Firefox|Firefox|Microsoft Edge|Edge|Safari|Brave|Opera|Vivaldi)$",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$")
# A device reached by address: its web UI ("100.64.0.10/home.html"), an SFTP folder ("root on 10.0.0.4"),
# an SSH tab ("admin@100.64.0.11: ~"); or the VPN console that lists them
_IP_RE = re.compile(r"(?<![\d.])(?!127\.)(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
_DEVICE_SITES = {"Tailscale"}
REMOTE_DEVICES = "Remote devices"
_DOMAIN_RE = re.compile(r"\b((?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|ai|app|co|tr|de|pl|eu|gov|edu))\b", re.IGNORECASE)

# Commands recognisable from terminal titles ("pytest tests/", "python3 main.py", "ssh root@10.0.0.4")
_COMMANDS = {
    "pytest": "pytest", "python": "python", "python3": "python", "pip": "pip", "uv": "uv", "npm": "npm",
    "npx": "npm", "yarn": "yarn", "pnpm": "pnpm", "node": "node", "git": "git", "make": "make", "cmake": "cmake",
    "docker": "docker", "docker-compose": "docker", "kubectl": "kubectl", "ssh": "ssh", "scp": "scp", "rsync": "rsync",
    "cargo": "cargo", "go": "go", "gradle": "gradle", "mvn": "maven", "terraform": "terraform", "ansible": "ansible",
    "ansible-playbook": "ansible", "vim": "vim", "nvim": "vim", "htop": "htop", "journalctl": "journalctl",
    "systemctl": "systemctl", "gcc": "gcc", "g++": "gcc", "tail": "tail", "grep": "grep", "psql": "psql",
    "mysql": "mysql", "sqlite3": "sqlite", "adb": "adb", "minicom": "minicom", "picocom": "minicom", "tmux": "tmux",
    "claude": "claude", "career": "career", "tailscale": "tailscale", "ffmpeg": "ffmpeg", "gst-launch-1.0": "gstreamer",
}
_SHELLS = {"bash", "zsh", "fish", "sh", "pwsh", "powershell", "cmd"}


# Titles of dialogs, start pages and folders that say nothing about the work
_GENERIC_TITLES = {
    "open file", "open folder", "open workspace", "save as", "save file", "untitled", "new tab", "new folder", "home",
    "history", "downloads", "desktop", "documents", "recent", "starred", "trash", "other locations", "settings",
    "preferences", "welcome", "extensions", "search", "inbox", "gelen kutusu", "drafts", "sent", "claude code",
    "terminal", "files", "slack", "web", "chat", "chats", "sohbet", "activity", "calendar", "takvim", "meet", "google meet", "zoom", "zoom workplace",
    "microsoft teams", "untitled document", "blank page", "about:blank", "loading",
    # page names every site has ("Homepage - Google Chrome" on a device's web UI)
    "homepage", "home page", "ana sayfa", "anasayfa", "login", "log in", "sign in", "giris", "giris yap", "oturum ac",
}
# Names too common to point at one project when they appear in a title
_GENERIC_NAMES = _GENERIC_TITLES | {
    "html", "src", "app", "apps", "test", "tests", "scripts", "data", "docs", "code", "work", "projects", "repos",
    "git", "tmp", "build", "dist", "main", "master", "dev", "lib", "bin", "config",
}

_VOCABULARY_STOPWORDS = {"and", "for", "the", "with", "from", "into", "that", "this", "work", "app", "apps", "ve", "ile",
                         "icin", "olan"}

# Work words in a title (English and Turkish, ASCII-folded prefixes) → the kind of work they suggest
_TOPIC_WORDS = {
    "Testing": ("test", "qa", "validat", "dogrula", "verif", "result", "sonuc", "benchmark", "fps", "kalibr", "calibrat"),
    "Investigation": ("bug", "hata", "fix", "debug", "crash", "issue", "sorun", "ariza", "incident", "root cause",
                      "troubleshoot", "incele"),
    "Development": ("review", "refactor", "implement", "feature", "gelistir", "pull request", "merge", "commit"),
    "Documentation": ("doc", "readme", "rapor", "report", "sunum", "presentation", "dokuman", "wiki", "guide",
                      "kilavuz", "manual", "spec"),
    "Operations": ("deploy", "update", "guncelle", "rollout", "install", "kurulum", "firmware", "saha", "field",
                   "sevkiyat", "shipment", "inventory", "envanter", "server", "sunucu", "router", "ssh"),
    "Analysis": ("analiz", "analys", "log", "dashboard", "metric", "grafana", "istatistik", "statistic"),
    "Planning": ("plan", "roadmap", "sprint", "backlog", "takvim", "schedule", "estimate"),
    "Communication": ("meeting", "toplanti", "standup", "call", "gorusme"),
    "Learning": ("tutorial", "course", "egitim", "learn", "documentation", "ders", "kurs", "how to", "nasil",
                 "lecture", "konferans", "conference", "workshop", "explained", "crash course", "webinar"),
}
_ASCII = str.maketrans("ıİşŞğĞüÜöÖçÇâÂîÎ", "iissgguuoocCaAiI")
_WORD_RE = re.compile(r"[a-z0-9]+")
_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")

# Decorations that wrap the useful part of a title
_NOISE_PART_RE = re.compile(
    r"^(?:\d+ new items?|\d+ yeni öğe|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|google chrome|mozilla firefox|firefox|chromium|"
    r"microsoft edge|brave|visual studio code|slack|gmail|outlook|microsoft teams|teams|.*\bposta|.*\bmail)$",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(?:on\s+)?(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}"
    r"(?:,\s*\d{4})?|\d{4}-\d{2}-\d{2})\b",
    re.IGNORECASE,
)
_SUBJECT_SPLIT_RE = re.compile(r"\s+[—–|-]\s+")
_COUNT_RE = re.compile(r"\s*\(\d+\)|\s*\((?:channel|kanal)\)", re.IGNORECASE)


def fold(text: str) -> str:
    """Lowercase ASCII form for matching Turkish and English the same way."""
    return text.translate(_ASCII).casefold()


def words(text: str) -> list[str]:
    """'saha-testleri' → ['saha', 'testleri'], 'BluePlan' → ['good', 'plan']."""
    return _WORD_RE.findall(fold(_CAMEL_RE.sub(" ", text)))


def compact(text: str) -> str:
    return "".join(words(text))


def is_generic(value: str) -> bool:
    v = fold(value).strip(" .:-#")
    return not v or v in _GENERIC_TITLES or v.startswith(("search for", "ara:"))


class Lexicon:
    """Names that mean "this is one of my projects" wherever they appear in a title.

    Built from the person's repositories, setup answers and known projects. Each
    term maps to the name the rest of the system uses for that work (a workspace).
    The vocabulary (words of the job title, focus and project descriptions) only
    says how close a title is to the person's work; it never names a workspace.
    """

    def __init__(self, terms: dict[str, str] | None = None):
        self._terms: dict[str, str] = {}  # compact form → canonical name
        self._vocabulary: set[str] = set()  # 5-letter stems
        for term, canonical in (terms or {}).items():
            self.add(term, canonical)

    def add_vocabulary(self, text: str) -> None:
        self._vocabulary |= {w[:5] for w in words(text) if len(w) >= 4 and w not in _VOCABULARY_STOPWORDS}

    def relevance(self, text: str) -> int:
        """How many of the title's words are words of the person's own work."""
        return sum(1 for w in set(words(text)) if len(w) >= 4 and w[:5] in self._vocabulary)

    def add(self, term: str, canonical: str | None = None) -> None:
        term = re.sub(r"\s*\(copy\)$", "", term.strip())
        key = compact(term)
        if len(key) < 3 or fold(term) in _GENERIC_NAMES or key in self._terms:
            return
        self._terms[key] = canonical or term

    def __len__(self) -> int:
        return len(self._terms)

    def match(self, text: str) -> set[str]:
        """Known names in `text`; a longer name wins over a shorter one it contains."""
        tokens = words(text)
        flat = "".join(tokens)
        found = {k for k in self._terms if (k in flat if len(k) >= 6 else k in tokens)}
        found = {k for k in found if not any(k != o and k in o for o in found)}
        return {self._terms[k] for k in found}

    def canonical(self, workspace: str) -> str:
        key = compact(workspace)
        if key in self._terms:
            return self._terms[key]
        matches = self.match(workspace)
        return next(iter(matches)) if len(matches) == 1 else workspace


@dataclass
class Signals:
    workspaces: set[str] = field(default_factory=set)
    tickets: set[str] = field(default_factory=set)
    files: set[str] = field(default_factory=set)
    sites: set[str] = field(default_factory=set)
    commands: set[str] = field(default_factory=set)
    topics: set[str] = field(default_factory=set)   # kinds of work the title's words suggest
    subject: str | None = None                      # what the window is about, in its own words
    meeting: str | None = None                      # in a call: its name, or "Meeting" when it has none
    personal: bool = False                          # entertainment or social media, not work
    device: bool = False                            # on a device by its address (web UI, SSH, SFTP, VPN console)

    @property
    def apart(self) -> str | None:
        """Activities that are never part of the work around them: a call, personal time."""
        return self.meeting or ("Personal" if self.personal else None)

    @property
    def keyed(self) -> bool:
        """True when the span says *which* work it is (workspace, ticket, meeting or personal time)."""
        return bool(self.workspaces or self.tickets or self.apart)


def extract_tickets(text: str) -> set[str]:
    return {t for t in TICKET_RE.findall(text) if t.split("-")[0] not in _TICKET_STOPLIST}


def extract_files(text: str) -> set[str]:
    return {f for f in FILE_RE.findall(text) if not f.lower().startswith(("www.", "http"))}


def extract_workspace(application: str | None, title: str) -> str | None:
    parts = [p for p in _TITLE_SPLIT_RE.split(title) if p]
    if application in ("VS Code", "Cursor") or (len(parts) > 1 and parts[-1].lower() in _EDITOR_SUFFIXES):
        parts = [p for p in _TITLE_SPLIT_RE.split(title) if p]
        if parts and parts[-1].lower() in _EDITOR_SUFFIXES:
            parts = parts[:-1]
        if len(parts) >= 2:
            return _clean_workspace(parts[-1])
        if len(parts) == 1 and not FILE_RE.fullmatch(parts[0].lstrip("● ")):
            return _clean_workspace(parts[0])
        return None
    if application in _JETBRAINS_APPS:
        parts = [p for p in _TITLE_SPLIT_RE.split(title) if p]
        return _clean_workspace(parts[0]) if len(parts) >= 2 else None
    prompt = _PROMPT_PATH_RE.match(title)
    if application == "Terminal" or prompt:
        match = prompt or _TERMINAL_PATH_RE.search(title)
        if match:
            raw = match.group(1).rstrip("/\\")
            path = PureWindowsPath(raw) if "\\" in raw else PurePosixPath(raw)
            name = path.name
            if name and name not in ("~", ""):
                return name
    return None


def _clean_workspace(value: str) -> str | None:
    value = _REMOTE_SUFFIX_RE.sub("", value).strip().lstrip("● ").strip()
    return None if is_generic(value) else value


def extract_site(application: str | None, title: str) -> str | None:
    if application not in BROWSERS and not _BROWSER_SUFFIX_RE.search(title):
        return None
    page = _BROWSER_SUFFIX_RE.sub("", title)
    parts = [p.strip() for p in _TITLE_SPLIT_RE.split(page) if p.strip()]
    for part in reversed(parts[1:] or parts):
        site = _SITE_SUFFIXES.get(part.lower())
        if site:
            return site
    # Google Workspace mail replaces "Gmail" with the company's name ("Inbox - me@acme.com - Acme Mail")
    if any(_EMAIL_RE.match(p) for p in parts[1:]):
        return "Gmail"
    domain = _DOMAIN_RE.search(" ".join(p for p in parts if "@" not in p))
    return domain.group(1).lower() if domain else None


# Calls: "Meet - Sprint review", "Zoom Meeting", "Weekly sync (Meeting) | Microsoft Teams", "Huddle in #qa"
_MEET_CODE_RE = re.compile(r"^[a-z]{3}-[a-z]{4}-[a-z]{3}$")
_MEETING_RE = re.compile(r"\b(?:meeting|toplantı|toplanti|huddle|webinar)\b", re.IGNORECASE)
_MEETING_APPS = {"zoom", "zoom.us", "zoom workplace", "webex", "cisco webex meetings", "skype"}


def extract_meeting(application: str | None, title: str) -> tuple[str | None, str | None]:
    """(meeting key, site) when the window is a call. The key is the call's name, or "Meeting"."""
    page = _BROWSER_SUFFIX_RE.sub("", title)
    parts = [p.strip() for p in _SUBJECT_SPLIT_RE.split(page) if p.strip()]
    if len(parts) >= 2 and parts[0].lower() in ("meet", "google meet"):
        name = parts[1]
        return ("Meeting" if _MEET_CODE_RE.match(name) or is_generic(name) else name), "Google Meet"
    if (application or "").lower() in _MEETING_APPS or re.match(r"^zoom (?:meeting|webinar)\b", page, re.IGNORECASE):
        return "Meeting", "Zoom" if "zoom" in (application or page).lower() else None
    if _MEETING_RE.search(page) and re.search(r"microsoft teams|slack", title, re.IGNORECASE):
        name = re.sub(r"\s*\((?:meeting|toplantı)\)|^(?:meeting|huddle)(?: (?:with|in))?\s*:?\s*", "", parts[0],
                      flags=re.IGNORECASE).strip()
        return (name if name and not is_generic(name) and not _MEETING_RE.fullmatch(name) else "Meeting"), None
    return None, None


def extract_topics(title: str) -> set[str]:
    tokens = words(title)
    text = " ".join(tokens)
    found = set()
    for topic, stems in _TOPIC_WORDS.items():
        for stem in stems:
            if (" " in stem and stem in text) or any(t.startswith(stem) for t in tokens):
                found.add(topic)
                break
    return found


def extract_subject(application: str | None, title: str) -> str | None:
    """The part of a title that says what the window is about, without app, mailbox or counters.

    'saha-testleri (Channel) - Acme - 33 new items - Slack' → 'saha-testleri'
    'Weekly Results - me@acme.com - Acme Mail - Google Chrome' → 'Weekly Results'
    """
    page = _BROWSER_SUFFIX_RE.sub("", title)
    parts = []
    for part in _SUBJECT_SPLIT_RE.split(page):
        part = _COUNT_RE.sub("", part).strip(" ●*•|#")
        if not part or _NOISE_PART_RE.match(part) or part.lower() in _SITE_SUFFIXES or part.lower() in _EDITOR_SUFFIXES:
            continue
        if re.search(r"\((?:DM|özel mesaj)\)", part, re.IGNORECASE):
            return None  # a direct message names a person, not the work
        parts.append(part)
    if application == "Terminal" and _PROMPT_PATH_RE.match(title):
        return None  # a bare prompt; its folder is already the workspace
    for part in parts:
        subject = re.sub(r"\s{2,}", " ", _DATE_RE.sub("", part)).strip(" ,-–—:")
        if len(subject) >= 3 and not is_generic(subject) and re.search(r"[^\W\d_]{2}", subject):
            return subject[:80]
    return None


def is_device(application: str | None, title: str, site: str | None = None) -> bool:
    return bool(_IP_RE.search(title)) or site in _DEVICE_SITES


def is_bare_page(application: str | None, title: str) -> bool:
    """A browser page with only a short name of its own ("Setup", "Live Cam"): a web UI's page
    that doesn't say whose it is, so it belongs to whatever the tab showed just before."""
    if application not in BROWSERS and not _BROWSER_SUFFIX_RE.search(title):
        return False
    page = _BROWSER_SUFFIX_RE.sub("", title).strip()
    return bool(page) and not _SUBJECT_SPLIT_RE.search(page) and len(page.split()) <= 2


def extract_commands(application: str | None, title: str) -> set[str]:
    if application != "Terminal":
        return set()
    found = set()
    # the running command usually leads the title, or follows "user@host: path" / "—"
    for chunk in re.split(r"\s+[—–]\s+|:\s|;|&&|\|", title):
        words = chunk.strip().split()
        if not words:
            continue
        first = words[0].rsplit("/", 1)[-1].lower()
        if first == "sudo" and len(words) > 1:
            first = words[1].rsplit("/", 1)[-1].lower()
        if first in _COMMANDS:
            found.add(_COMMANDS[first])
        elif first in ("python", "python3") or first.startswith("python3."):
            found.add("python")
    return found - _SHELLS


def extract(application: str | None, title: str | None, lexicon: Lexicon | None = None,
            folder: str | None = None) -> Signals:
    """`folder`: the workspace the window's program runs in, when the collector knows it (terminal tabs)."""
    if not title:
        return Signals(workspaces={folder} if folder else set())
    workspace = extract_workspace(application, title) or folder
    site = extract_site(application, title)
    workspaces = {workspace} if workspace else set()
    if lexicon:
        workspaces = {lexicon.canonical(w) for w in workspaces} | lexicon.match(_BROWSER_SUFFIX_RE.sub("", title))
    meeting, meeting_site = extract_meeting(application, title)
    if meeting_site:
        site = meeting_site
    topics = extract_topics(_BROWSER_SUFFIX_RE.sub("", title))
    # a video or feed is personal time, unless it is a tutorial/talk or names the person's own work
    personal = (site in _LEISURE_SITES or (application or "").lower() in _LEISURE_APPS) and not (
        meeting or workspaces or "Learning" in topics)
    if personal:
        return Signals(sites={site} if site else set(), topics={"Personal"}, personal=True)
    if not meeting and is_device(application, title, site):
        # which device doesn't matter, only that the work is on the devices themselves
        return Signals(workspaces=workspaces, tickets=extract_tickets(title), sites={site} if site else set(),
                       commands=extract_commands(application, title), topics=topics | {"Operations"},
                       subject=REMOTE_DEVICES, device=True)
    return Signals(
        workspaces=workspaces,
        tickets=extract_tickets(title),
        files=extract_files(title),
        sites={site} if site else set(),
        commands=extract_commands(application, title),
        # a call is a meeting whatever its name says ("Duplicate Page Fixer" is not a fix)
        topics={"Meeting"} if meeting else topics,
        subject=(meeting if meeting != "Meeting" else None) if meeting else extract_subject(application, title),
        meeting=meeting,
    )
