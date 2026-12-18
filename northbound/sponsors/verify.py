import json
import sqlite3

from northbound.db.database import get_connection
from northbound.fetchers.base import Job
from northbound.sponsors import netherlands, signals, uk  # noqa: F401 (importing registers the checkers)
from northbound.sponsors.base import Verdict, check_job, supported_countries
from northbound.sponsors.countries import detect_country
from northbound.sponsors.signals import analyse

UPSERT = """
INSERT INTO verdicts (job_id, country, verdict, source, matched_name, match_score, signals)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(job_id) DO UPDATE SET
    country = excluded.country,
    verdict = excluded.verdict,
    source = excluded.source,
    matched_name = excluded.matched_name,
    match_score = excluded.match_score,
    signals = excluded.signals,
    checked_at = CURRENT_TIMESTAMP
"""


def verify_job(job: Job) -> Verdict:
    country = detect_country(job.location)
    if country is None:
        return Verdict(country="UNKNOWN", verdict="unknown",
                       source="country not detected from location")
    if country in supported_countries():
        return check_job(country, job.company, job)
    return analyse(country, job)  # no checker for this country yet: signals only


def _row_to_job(row: sqlite3.Row) -> Job:
    return Job(
        source=row["source"], external_id=row["external_id"], title=row["title"],
        company=row["company"], location=row["location"], remote=bool(row["remote"]),
        url=row["url"], description=row["description"], posted_at=row["posted_at"],
    )


def verify_pending(limit: int | None = None) -> int:
    """Verify every stored job that has no verdict yet. Returns how many were checked."""
    sql = "SELECT * FROM jobs WHERE id NOT IN (SELECT job_id FROM verdicts)"
    if limit:
        sql += f" LIMIT {int(limit)}"
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
        for row in rows:
            v = verify_job(_row_to_job(row))
            conn.execute(UPSERT, (row["id"], v.country, v.verdict, v.source,
                                  v.matched_name, v.match_score, json.dumps(v.signals)))
    return len(rows)


if __name__ == "__main__":
    n = verify_pending()
    print(f"Verified {n} jobs")
    with get_connection() as conn:
        for r in conn.execute(
            "SELECT country, verdict, COUNT(*) n FROM verdicts "
            "GROUP BY country, verdict ORDER BY country, verdict"
        ):
            print(f"  {r['country']:<8} {r['verdict']:<11} {r['n']}")