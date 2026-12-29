"""Job feeds and links, without the network."""

import json
import time

import pytest

from career.career import jobs


def test_text_keeps_bullets():
    html = "<p>Intro &amp; more</p><ul><li><p>Python</p></li><li>Docker <b>daily</b></li></ul><script>x()</script>"
    assert jobs.to_text(html) == "Intro & more\n- Python\n- Docker daily"


@pytest.mark.parametrize("url", ["https://www.linkedin.com/jobs/view/1", "https://tr.indeed.com/viewjob?jk=1"])
def test_closed_sites_are_never_fetched(url, monkeypatch):
    monkeypatch.setattr(jobs, "_fetch", lambda _u: pytest.fail("fetched"))
    with pytest.raises(jobs.JobError, match="does not let"):
        jobs.from_link(url)


@pytest.mark.parametrize("url", ["http://127.0.0.1:7342/api/cv", "http://localhost/", "http://192.168.1.1/", "http://[::1]/", "file:///etc/passwd", "https://u:p@example.com/"])
def test_links_cannot_reach_this_computer(url):
    with pytest.raises(jobs.JobError):
        jobs._check_public(url)


def test_reads_the_posting_embedded_in_a_page(monkeypatch):
    posting = {"@type": "JobPosting", "title": "Dev", "hiringOrganization": {"name": "Acme"}, "datePosted": "2026-12-01",
               "description": "<ul><li>Python</li></ul>" + "<p>word</p>" * 60}
    page = f'<script type="application/ld+json">{json.dumps({"@graph": [{"@type": "Organization"}, posting]})}</script>'
    monkeypatch.setattr(jobs, "_fetch", lambda _u: page)
    job = jobs.from_link("https://example.com/j")
    assert (job["title"], job["company"], job["posted"]) == ("Dev", "Acme", "2026-12-01") and job["text"].startswith("- Python")
    monkeypatch.setattr(jobs, "_fetch", lambda _u: "<html>nothing</html>")
    with pytest.raises(jobs.JobError, match="paste"):
        jobs.from_link("https://example.com/j")


def test_search_filters_merges_and_survives_a_broken_feed(monkeypatch, tmp_path):
    now = str(int(time.time()))
    ok = lambda title, url, epoch=now: {"position": title, "company": "A", "url": url, "epoch": epoch, "description": "<p>x</p>", "location": "Worldwide"}  # noqa: E731

    def cached(url, _cache):
        if "remoteok" in url:
            return [{"legal": "x"}, ok("Python Developer", "https://r/1"), ok("Python Developer", "https://r/2"),
                    ok("Nurse", "https://r/3"), ok("Python Tester", "https://r/4", "1500000000"), ok("Python Hacker", "javascript:1")]
        if "remotive" in url:
            raise ValueError("broken")
        return {"jobs": [], "data": []}

    monkeypatch.setattr(jobs, "_cached", cached)
    found, failed = jobs.search("python", tmp_path, "TR", "Turkey")
    assert [j["url"] for j in found] == ["https://r/1"] and found[0]["open_here"]
    assert failed == ["Remotive"]


def test_long_country_lists_are_shortened():
    assert jobs._countries([]) == "Worldwide" and jobs._countries(["Spain", "Turkey"]) == "Spain, Turkey"
    assert jobs._countries(["Albania", "Spain", "Turkey", "Italy"]) == "Albania +3"


@pytest.mark.parametrize(("country", "name", "location", "expected"), [
    ("TR", "Turkey", "Worldwide", True), ("TR", "Türkiye", "Turkey", True), ("TR", "Turkey", "EMEA", True), ("TR", "Turkey", "US Only", False),
    ("US", "United States", "US Only", True), ("US", "United States", "Austria", False), ("DE", "Germany", "Europe", True),
    ("BR", "Brazil", "Brazil", True), ("BR", "Brazil", "Europe", False), ("BR", "Brazil", "", False),
])
def test_who_may_apply(country, name, location, expected):
    assert jobs._open_to(country, name)(location) is expected


def test_messages_come_in_both_languages():
    with pytest.raises(jobs.JobError) as exc:
        jobs.from_link("https://www.linkedin.com/jobs/view/1")
    assert "Prepare CV" in exc.value.text("en") and "CV hazırla" in exc.value.text("tr")


def test_cards_say_how_the_job_is_done():
    base = {"applicationLink": "https://h/1", "title": "QA", "companyName": "A", "locationRestrictions": [], "pubDate": 1, "description": "<p>x</p>"}
    [h] = jobs._himalayas({"jobs": [{**base, "employmentType": "Full Time", "seniority": ["Mid-level", "Senior"], "minSalary": 60000,
                                     "maxSalary": 80000, "currency": "USD", "salaryPeriod": "annual"}]}, None)
    assert (h["mode"], h["types"], h["levels"]) == ("remote", ["full_time"], ["mid", "senior"])
    assert h["pay"] == {"min": 60000, "max": 80000, "currency": "USD", "period": "year"}
    many = {**base, "locationRestrictions": ["Albania", "Spain", "Italy", "Turkey"]}
    assert jobs._himalayas({"jobs": [many]}, jobs._open_to("TR", "Turkey"))[0]["location"] == "Turkey +3"
    [plain] = jobs._himalayas({"jobs": [base]}, None)
    assert (plain["types"], plain["levels"], plain["pay"]) == ([], [], None)
    row = {"url": "https://a/1", "title": "QA", "company_name": "A", "location": "Berlin", "created_at": 1, "remote": False, "job_types": ["Full Time"]}
    modes = [jobs._arbeitnow({"data": [{**row, "description": text}]}, lambda _l: True)[0]["mode"]
             for text in ("<p>x</p>", "<p>Hybrid work, 2 days</p>", "<p>hybrid cloud</p>", "<p>#LI-Onsite</p>")]
    assert modes == ["not_remote", "hybrid", "not_remote", "onsite"]


def test_a_page_says_how_the_job_is_done(monkeypatch):
    posting = {"@type": "JobPosting", "title": "Dev", "jobLocationType": "TELECOMMUTE", "employmentType": ["FULL_TIME"], "description": "word " * 60,
               "baseSalary": {"currency": "EUR", "value": {"minValue": 20, "maxValue": 30, "unitText": "HOUR"}}}
    monkeypatch.setattr(jobs, "_fetch", lambda _u: f'<script type="application/ld+json">{json.dumps(posting)}</script>')
    job = jobs.from_link("https://example.com/j")
    assert (job["mode"], job["types"], job["pay"]["period"]) == ("remote", ["full_time"], "hour")
    posting.update(baseSalary="secret", jobLocationType=None, employmentType=None)
    job = jobs.from_link("https://example.com/j")
    assert (job["mode"], job["types"], job["pay"]) == (None, [], None)
