import html
import re
from datetime import datetime, timezone

import requests

from northbound.fetchers.base import Job, save_jobs

URL = "https://www.arbeitnow.com/api/job-board-api"


def _clean(text: str | None) -> str | None:
    """Turn the HTML description into plain text."""
    if not text:
        return None
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _to_iso(value) -> str | None:
    """Arbeitnow sends created_at as a Unix timestamp. Convert it to ISO text."""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
    return value


def fetch_arbeitnow(pages: int = 1) -> list[Job]:
    jobs: list[Job] = []
    for page in range(1, pages + 1):
        r = requests.get(URL, params={"page": page}, timeout=30)
        r.raise_for_status()
        for item in r.json()["data"]:
            jobs.append(Job(
                source="arbeitnow",
                external_id=item["slug"],
                title=item["title"],
                company=item["company_name"],
                location=item.get("location"),
                remote=bool(item.get("remote")),
                url=item.get("url"),
                description=_clean(item.get("description")),
                posted_at=_to_iso(item.get("created_at")),
            ))
    return jobs


if __name__ == "__main__":
    fetched = fetch_arbeitnow()
    new = save_jobs(fetched)
    print(f"Fetched {len(fetched)} jobs, {new} new")