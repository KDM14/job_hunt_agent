import logging
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from rapidfuzz import fuzz

from config import config

logger = logging.getLogger(__name__)

@dataclass
class JobListing:
    title: str
    company: str
    location: str
    source: str
    url: str
    jd_text: str
    apply_url: Optional[str] = None


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def _role_relevance(title: str, roles: List[str]) -> int:
    """
    Returns a 0-100 similarity score of title vs any target role.
    """
    title_n = _normalize(title).lower()
    if not title_n:
        return 0
    return max((fuzz.partial_ratio(title_n, _normalize(r).lower()) for r in roles), default=0)


def _run_jobspy_subprocess(role: str, location: str, results_wanted: int) -> List[Dict]:
    """
    jobspy currently segfaults on some macOS environments due to a native dependency.
    To keep the agent stable, we run jobspy in a separate Python process and parse JSON.
    If the subprocess crashes, we log and return [].
    """
    code = r"""
import json
from jobspy import scrape_jobs

jobs_df = scrape_jobs(
    site_name=["linkedin", "indeed", "glassdoor"],
    search_term=%(role)s,
    location=%(location)s,
    results_wanted=%(results_wanted)s,
    country_linkedin="worldwide",
)

out = []
if jobs_df is not None and not jobs_df.empty:
    out = jobs_df.to_dict(orient="records")
print(json.dumps(out))
""" % {
        "role": json.dumps(role),
        "location": json.dumps(location),
        "results_wanted": int(results_wanted),
    }

    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        logger.warning("jobspy subprocess timed out for %s in %s", role, location)
        return []

    if proc.returncode != 0:
        logger.warning(
            "jobspy subprocess failed (rc=%s) for %s in %s. stderr=%s",
            proc.returncode,
            role,
            location,
            (proc.stderr or "").strip()[:500],
        )
        return []

    try:
        return json.loads(proc.stdout or "[]")
    except Exception:
        logger.warning("jobspy subprocess returned non-JSON output for %s in %s", role, location)
        return []


def _scrape_remoteok(results_wanted: int = 50) -> List[JobListing]:
    # RemoteOK has an API endpoint for jobs.
    # Docs/observed: https://remoteok.com/api (returns JSON, first element is metadata)
    url = "https://remoteok.com/api"
    headers = {"User-Agent": "job-agent/1.0 (+https://github.com/)"}
    try:
        r = requests.get(url, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        logger.warning("RemoteOK fetch failed: %s", e)
        return []

    jobs = []
    for item in data[1:]:
        if not isinstance(item, dict):
            continue
        jobs.append(
            JobListing(
                title=_normalize(item.get("position") or item.get("title") or ""),
                company=_normalize(item.get("company") or ""),
                location=_normalize(item.get("location") or "Remote"),
                source="remoteok",
                url=_normalize(item.get("url") or item.get("apply_url") or ""),
                apply_url=_normalize(item.get("apply_url") or item.get("url") or ""),
                jd_text=_normalize(item.get("description") or ""),
            )
        )
        if len(jobs) >= results_wanted:
            break
    return [j for j in jobs if j.url]


def _scrape_weworkremotely(results_wanted: int = 50) -> List[JobListing]:
    # Public RSS feed is stable and lightweight.
    feed = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
    headers = {"User-Agent": "job-agent/1.0 (+https://github.com/)"}
    try:
        r = requests.get(feed, headers=headers, timeout=30)
        r.raise_for_status()
    except Exception as e:
        logger.warning("WWR fetch failed: %s", e)
        return []

    soup = BeautifulSoup(r.text, "xml")
    items = soup.find_all("item")
    out: List[JobListing] = []
    for it in items[:results_wanted]:
        title_tag = it.find("title")
        link_tag = it.find("link")
        desc_tag = it.find("description")

        title = _normalize(title_tag.get_text() if title_tag else "")
        link = _normalize(link_tag.get_text() if link_tag else "")
        desc = _normalize(desc_tag.get_text() if desc_tag else "")
        # Title often "Company: Role"
        company = ""
        if ":" in title:
            parts = title.split(":", 1)
            company = _normalize(parts[0])
            title = _normalize(parts[1])
        out.append(
            JobListing(
                title=title,
                company=company or "Unknown",
                location="Remote",
                source="weworkremotely",
                url=link,
                apply_url=link,
                jd_text=desc,
            )
        )
    return [j for j in out if j.url]


def search_jobs(roles: list, locations: list, results_wanted: int = 20) -> list:
    """
    Searches jobs from:
    - jobspy (LinkedIn/Indeed/Glassdoor) in a subprocess for stability
    - RemoteOK API
    - WeWorkRemotely RSS

    Returns list of dicts with keys: title, company, location, source, url, jd_text, apply_url
    """
    logger.info(f"Searching jobs for roles: {roles} in locations: {locations}")

    listings: List[JobListing] = []

    # 1) jobspy (subprocess) - optional, because it is unstable on some macOS setups.
    if getattr(config, "enable_jobspy", False):
        for role in roles[:5]:
            for location in locations[:2]:
                logger.info("jobspy search for: %s in %s", role, location)
                rows = _run_jobspy_subprocess(role=role, location=location, results_wanted=results_wanted)
                for job in rows:
                    title = _normalize(str(job.get("title", "") or ""))
                    company = _normalize(str(job.get("company", "") or ""))
                    if company.lower().strip() in config.blocklist_list:
                        continue
                    url = _normalize(str(job.get("job_url", "") or ""))
                    desc = job.get("description", "") or ""
                    listings.append(
                        JobListing(
                            title=title or "Unknown Title",
                            company=company or "Unknown Company",
                            location=_normalize(str(job.get("location", "") or "")),
                            source=_normalize(str(job.get("site", "") or "jobspy")),
                            url=url,
                            apply_url=url,
                            jd_text=_normalize(str(desc)),
                        )
                    )

    # 2) RemoteOK / WWR (global sources)
    listings.extend(_scrape_remoteok(results_wanted=max(50, results_wanted * 3)))
    listings.extend(_scrape_weworkremotely(results_wanted=max(50, results_wanted * 3)))

    # De-dupe + relevance filtering
    seen = set()
    cleaned: List[Dict] = []
    for j in listings:
        if not j.url:
            continue
        if j.url in seen:
            continue
        seen.add(j.url)

        if j.company.lower().strip() in config.blocklist_list:
            continue

        # basic relevance gate by title
        score = _role_relevance(j.title, roles)
        if score < 55:
            continue

        cleaned.append(
            {
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "source": j.source,
                "url": j.url,
                "apply_url": j.apply_url or j.url,
                "jd_text": j.jd_text,
                "_rel": score,
            }
        )

    # Best matches first (e.g. Software Engineer ahead of weak matches) — helps APPLY_LIMIT_PER_DAY=1 runs.
    cleaned.sort(key=lambda row: row.get("_rel", 0), reverse=True)
    for row in cleaned:
        row.pop("_rel", None)

    logger.info("Total unique jobs found after filtering: %s", len(cleaned))
    return cleaned
