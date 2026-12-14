import html
import re

import requests

from northbound.fetchers.base import Job, save_jobs

URL = "https://remotive.com/api/remote-jobs"


def _clean(text: str | None) -> str | None:
    """Turn the HTML description into plain text."""
    if not text:
        return None
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_remotive(category: str | None = None) -> list[Job]:
    params = {"category": category} if category else {}
    r = requests.get(URL, params=params, timeout=30)
    r.raise_for_status()
    jobs: list[Job] = []
    for item in r.json()["jobs"]:
        jobs.append(Job(
            source="remotive",
            external_id=str(item["id"]),
            title=item["title"].strip(),
            company=item["company_name"].strip(),
            location=item.get("candidate_required_location"),
            remote=True,
            url=item.get("url"),
            description=_clean(item.get("description")),
            posted_at=item.get("publication_date"),
        ))
    return jobs


if __name__ == "__main__":
    fetched = fetch_remotive()
    new = save_jobs(fetched)
    print(f"Fetched {len(fetched)} jobs, {new} new")