"""Job suggestions from open feeds, and reading one posting from a link.

Every feed here is public and needs no key, so all users share the same setup. LinkedIn and Indeed offer
no job search API to new developers and do not allow automated reading, so their links are never fetched.
Only the search words and the country go out, and only to Himalayas; the other feeds are filtered on this computer.
The feeds ask for a link back and a visible source name, and for few requests: answers are kept for hours.
"""

import hashlib
import ipaddress
import json
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit

import httpx

AGENT = {"User-Agent": "career-agent/0.1 (local job reader)"}
CACHE_SECONDS = 6 * 3600
MAX_BYTES = 5_000_000
MAX_TEXT = 60_000
MAX_AGE_DAYS = 60
CLOSED = {"linkedin.com": "LinkedIn", "indeed.com": "Indeed", "glassdoor.com": "Glassdoor"}
EUROPE = set("AL AD AT BE BA BG HR CY CZ DK EE FI FR DE GR HU IS IE IT LV LI LT LU MT MD MC ME NL MK NO PL PT RO RS SK SI ES SE CH TR UA GB".split())
OTHER_NAMES = {"TR": "turkey|türkiye|turkiye", "US": "usa|us|united states|north america", "GB": "uk|united kingdom|great britain",
               "CA": "canada|north america", "AE": "uae|united arab emirates"}


class JobError(RuntimeError):
    """A message fit to show, in Turkish and English."""

    def __init__(self, tr: str, en: str) -> None:
        super().__init__(en)
        self.tr, self.en = tr, en

    def text(self, lang: str) -> str:
        return self.tr if lang == "tr" else self.en


# --- text -------------------------------------------------------------------------------
class _Text(HTMLParser):
    BLOCKS = {"p", "div", "br", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in self.BLOCKS:
            self.out.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCKS:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def to_text(html: str) -> str:
    """Plain text that keeps list items as `- ` lines, which is how requirements are recognised."""
    if "<" not in html and "&lt;" in html:
        html = unescape(html)
    parser = _Text()
    parser.feed(html)
    text = re.sub(r"\n- *\n+ *", "\n- ", "".join(parser.out))
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line and line != "-")[:MAX_TEXT]


# --- feeds ------------------------------------------------------------------------------
def _day(value: Any) -> str | None:
    try:
        when = datetime.fromtimestamp(float(value), UTC) if str(value).isdigit() else datetime.fromisoformat(str(value))
        return when.date().isoformat()
    except (ValueError, OSError, OverflowError):
        return None


def _job(source: str, url: str, title: str, company: str, location: str, posted: Any, html: str, open_here: bool) -> dict:
    return {"id": hashlib.sha1(url.encode()).hexdigest()[:16], "source": source, "url": url, "title": unescape(title).strip(),
            "company": unescape(company).strip(), "location": location, "posted": _day(posted), "text": to_text(html),
            "open_here": open_here}


def _countries(names: list[str]) -> str:
    if len(names) <= 3:
        return ", ".join(names) or "Worldwide"
    return f"{names[0]} +{len(names) - 1}"


def _open_to(country: str, name: str):
    """Whether a location text admits applicants from the country. Unclear texts count as no."""
    words = ["worldwide", "anywhere", "global", *(re.escape(n) for n in [name.lower()] if n), OTHER_NAMES.get(country, "")]
    if country in EUROPE:
        words += ["europe", "emea", "eu"]
    pattern = re.compile(r"\b(?:" + "|".join(w for w in words if w) + r")\b", re.I)
    return lambda location: bool(pattern.search(location))


# What a posting says about the work itself. Only what the site states is kept; nothing is guessed.
_TYPES = {"fulltime": "full_time", "parttime": "part_time", "contract": "contract", "contractor": "contract", "freelance": "freelance",
          "internship": "internship", "intern": "internship", "temporary": "temporary", "fulltimepermanent": "full_time"}
_LEVELS = {"entrylevel": "entry", "junior": "entry", "midlevel": "mid", "midweight": "mid", "senior": "senior", "manager": "manager",
           "director": "director", "executive": "executive"}
_PERIODS = {"annual": "year", "yearly": "year", "year": "year", "monthly": "month", "month": "month", "weekly": "week", "week": "week",
            "daily": "day", "day": "day", "hourly": "hour", "hour": "hour"}
_HYBRID = re.compile(r"#li-hybrid|\bhybrid(?:es|er|en|e)?[ -](?:work\w*|role|position|model\w*|schedule|set-?up|office|arbeit\w*)|\bhibrit çalış", re.I)
_ONSITE = re.compile(r"#li-onsite", re.I)


def _known(table: dict[str, str], values: Any) -> list[str]:
    values = values if isinstance(values, list) else [values]
    return list(dict.fromkeys(table[k] for v in values if (k := re.sub(r"[^a-z]", "", str(v or "").lower())) in table))


def _pay(low: Any, high: Any, currency: Any, period: Any) -> dict | None:
    try:
        low, high = float(low or 0), float(high or 0)
    except (TypeError, ValueError):
        return None
    span = _PERIODS.get(str(period or "").lower())
    if max(low, high) <= 0 or not span or not re.fullmatch(r"[A-Z]{3}", str(currency or "")):
        return None
    return {"min": low or high, "max": high or low, "currency": currency, "period": span}


def _about(job: dict, mode: str | None, kind: Any = None, level: Any = None, pay: dict | str | None = None) -> dict:
    """Adds `mode` (remote, hybrid, onsite, not_remote), `types`, `levels` and `pay` to a posting."""
    said = f"{job['location']}\n{job['text']}"
    if _HYBRID.search(said) or re.search(r"\bhybrid\b", job["location"], re.I):
        mode = "hybrid"
    elif _ONSITE.search(said):
        mode = "onsite"
    elif mode is None and re.search(r"\bremote\b", job["location"], re.I):
        mode = "remote"
    return {**job, "mode": mode, "types": _known(_TYPES, kind), "levels": _known(_LEVELS, level), "pay": pay or None}


def _himalayas(d: dict, open_) -> list[dict]:
    # Asked per country, so every result accepts applicants from it; that country is named first. Remote jobs only, like the next three.
    return [_about(_job("Himalayas", j["applicationLink"], j["title"], j["companyName"], _countries(sorted(j["locationRestrictions"], key=lambda n: not open_(n))),
                        j["pubDate"], j["description"], True),
                   "remote", j.get("employmentType"), j.get("seniority"),
                   _pay(j.get("minSalary"), j.get("maxSalary"), j.get("currency"), j.get("salaryPeriod"))) for j in d["jobs"]]


def _remotive(d: dict, open_) -> list[dict]:
    return [_about(_job("Remotive", j["url"], j["title"], j["company_name"], j["candidate_required_location"], j["publication_date"], j["description"],
                        open_(j["candidate_required_location"])),
                   "remote", j.get("job_type"), None, str(j.get("salary") or "").strip()[:60]) for j in d["jobs"]]


def _jobicy(d: dict, open_) -> list[dict]:
    return [_about(_job("Jobicy", j["url"], j["jobTitle"], j["companyName"], j["jobGeo"], j["pubDate"], j["jobDescription"], open_(j["jobGeo"])),
                   "remote", j.get("jobType"), j.get("jobLevel"),
                   _pay(j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency"), j.get("salaryPeriod"))) for j in d["jobs"]]


def _remoteok(d: list, open_) -> list[dict]:
    return [_about(_job("Remote OK", j["url"], j["position"], j["company"], j.get("location") or "", j["epoch"], j["description"],
                        open_(j.get("location") or "")),
                   "remote", None, None, _pay(j.get("salary_min"), j.get("salary_max"), "USD", "year")) for j in d if "position" in j]


def _arbeitnow(d: dict, open_) -> list[dict]:
    # A German job board that names cities only, and says no more than "remote" or not.
    return [_about(_job("Arbeitnow", j["url"], j["title"], j["company_name"], j["location"], j["created_at"], j["description"], open_("Germany")),
                   "remote" if j["remote"] else "not_remote", j.get("job_types")) for j in d["data"]]


def feeds(query: str, country: str) -> list[tuple[str, str, Any]]:
    search = "https://himalayas.app/jobs/api/search?"
    return [
        ("Himalayas", search + urlencode({"q": query, "country": country, "page": 1}), _himalayas),
        ("Himalayas", search + urlencode({"q": query, "country": country, "page": 2}), _himalayas),
        ("Remotive", "https://remotive.com/api/remote-jobs", _remotive),
        ("Jobicy", "https://jobicy.com/api/jobs?count=100", _jobicy),
        ("Remote OK", "https://remoteok.com/api", _remoteok),
        ("Arbeitnow", "https://www.arbeitnow.com/api/job-board-api", _arbeitnow),
    ]


def _cached(url: str, cache: Path) -> Any:
    file = cache / f"{hashlib.sha1(url.encode()).hexdigest()}.json"
    if file.exists() and time.time() - file.stat().st_mtime < CACHE_SECONDS:
        return json.loads(file.read_text(encoding="utf-8"))
    r = httpx.get(url, headers=AGENT, timeout=20, follow_redirects=True)
    r.raise_for_status()
    data = r.json()
    cache.mkdir(parents=True, exist_ok=True)
    for old in cache.glob("*.json"):
        if time.time() - old.stat().st_mtime > CACHE_SECONDS:
            old.unlink(missing_ok=True)
    file.write_text(json.dumps(data), encoding="utf-8")
    return data


def search(query: str, cache: Path, country: str, country_name: str) -> tuple[list[dict], list[str]]:
    """Postings whose title fits the words, newest first, and the names of feeds that failed."""
    words = [w for w in re.findall(r"[\w+#.]+", query.lower()) if len(w) > 1]

    def read(feed) -> list[dict] | None:
        _, url, parse = feed
        try:
            return parse(_cached(url, cache), open_)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError):
            return None

    open_ = _open_to(country, country_name)
    all_feeds = feeds(query, country)
    with ThreadPoolExecutor(len(all_feeds)) as pool:
        results = list(pool.map(read, all_feeds))
    failed = sorted({f[0] for f, r in zip(all_feeds, results, strict=True) if r is None})
    jobs: dict[tuple[str, str], dict] = {}
    for job in (j for r in results if r for j in r):
        title = set(re.findall(r"[\w+#.]+", job["title"].lower()))
        fits = all(w in title for w in words) or job["source"] == "Himalayas"
        fresh = not job["posted"] or (datetime.now(UTC).date() - datetime.fromisoformat(job["posted"]).date()).days <= MAX_AGE_DAYS
        if fits and fresh and job["text"] and job["url"].startswith("https://"):
            jobs.setdefault((job["title"].lower(), job["company"].lower()), job)
    return sorted(jobs.values(), key=lambda j: j["posted"] or "", reverse=True), failed


# --- one posting from a link --------------------------------------------------------------
def _check_public(url: str) -> None:
    """The link comes from outside, so it must not reach this computer or the local network."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        raise JobError("Bu bir ilan linkine benzemiyor. https:// ile başlayan linki yapıştır.",
                       "This does not look like a posting link. Paste one that starts with https://.")
    try:
        found = {info[4][0] for info in socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)}
    except (OSError, ValueError) as exc:
        raise JobError("Bu adres bulunamadı. Linki kontrol et.",
                       "This address was not found. Check the link.") from exc
    if not all(ipaddress.ip_address(ip.split("%")[0]).is_global for ip in found):
        raise JobError("Bu adres internette değil, okunamaz.",
                       "This address is not on the internet, so it cannot be read.")


def _fetch(url: str) -> str:
    try:
        with httpx.Client(headers=AGENT, timeout=20) as client:
            for _ in range(5):
                refuse_closed(url)
                _check_public(url)
                with client.stream("GET", url) as r:
                    if r.is_redirect:
                        url = urljoin(url, r.headers["location"])
                        continue
                    r.raise_for_status()
                    body = b""
                    for chunk in r.iter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            raise JobError("Bu sayfa çok büyük. İlan metnini yapıştır.",
                       "This page is too large. Paste the posting text.")
                    return body.decode(r.encoding or "utf-8", "replace")
    except httpx.HTTPError as exc:
        raise JobError("Site bu ilanı okumaya izin vermedi. İlan metnini kopyalayıp yapıştır.",
                       "The site did not let this posting be read. Copy and paste its text.") from exc
    raise JobError("Bu link sürekli başka yere yönleniyor. İlan metnini yapıştır.",
                       "This link keeps redirecting. Paste the posting text.")


def refuse_closed(url: str) -> None:
    host = urlsplit(url).hostname or ""
    for domain, name in CLOSED.items():
        if host == domain or host.endswith("." + domain):
            raise JobError(f"{name} linkinin programlarca okunmasına izin vermiyor. İlanı tarayıcında aç, yer imlerindeki “CV hazırla” düğmesine bas.",
                           f"{name} does not let programs read its links. Open the posting in your browser and press the “Prepare CV” bookmark.")


def _postings(node: Any):
    if isinstance(node, list):
        for n in node:
            yield from _postings(n)
    elif isinstance(node, dict):
        kind = node.get("@type")
        if kind == "JobPosting" or (isinstance(kind, list) and "JobPosting" in kind):
            yield node
        yield from _postings(node.get("@graph"))


def from_link(url: str) -> dict:
    url = url.strip()
    refuse_closed(url)
    board = re.match(r"https://(?:job-)?boards\.(?:eu\.)?greenhouse\.io/([\w-]+)/jobs/(\d+)", url)
    if board:
        j = json.loads(_fetch(f"https://boards-api.greenhouse.io/v1/boards/{board[1]}/jobs/{board[2]}"))
        return _about(_job("Greenhouse", url, j["title"], j.get("company_name") or board[1], (j.get("location") or {}).get("name", ""),
                           j.get("updated_at"), unescape(j["content"]), True), None)
    page = _fetch(url)
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            found = next(_postings(json.loads(block, strict=False)), None)
        except ValueError:
            continue
        if found and found.get("description"):
            org = found.get("hiringOrganization")
            job = _job(urlsplit(url).hostname or "", url, str(found.get("title") or ""), str(org.get("name") or "") if isinstance(org, dict) else str(org or ""),
                       "", found.get("datePosted"), str(found["description"]), True)
            if len(job["text"]) > 200:
                salary = found.get("baseSalary") if isinstance(found.get("baseSalary"), dict) else {}
                value = salary.get("value") if isinstance(salary.get("value"), dict) else {}
                return _about(job, "remote" if found.get("jobLocationType") == "TELECOMMUTE" else None, found.get("employmentType"), None,
                              _pay(value.get("minValue") or value.get("value"), value.get("maxValue"), salary.get("currency"), value.get("unitText")))
    raise JobError("Bu sayfada ilan metnini bulamadım. Metni kopyalayıp yapıştır.",
                       "No posting text was found on this page. Copy and paste it.")
