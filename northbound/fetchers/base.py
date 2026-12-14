from dataclasses import dataclass

from northbound.db.database import get_connection


@dataclass
class Job:
    source: str
    external_id: str
    title: str
    company: str
    location: str | None = None
    remote: bool = False
    url: str | None = None
    description: str | None = None
    posted_at: str | None = None


INSERT_SQL = """
INSERT OR IGNORE INTO jobs
    (source, external_id, title, company, location, remote, url, description, posted_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def save_jobs(jobs: list[Job]) -> int:
    """Save jobs to SQLite. Jobs already stored are skipped. Returns the number of new jobs."""
    rows = [
        (j.source, j.external_id, j.title, j.company, j.location,
         int(j.remote), j.url, j.description, j.posted_at)
        for j in jobs
    ]
    with get_connection() as conn:
        before = conn.total_changes
        conn.executemany(INSERT_SQL, rows)
        return conn.total_changes - before