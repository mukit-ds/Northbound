import csv
import io
import re
import time
from functools import lru_cache
from pathlib import Path

import requests
from rapidfuzz import fuzz, process

from northbound.fetchers.base import Job
from northbound.sponsors.base import Verdict, register_checker
from northbound.sponsors.netherlands import normalize
from northbound.sponsors.signals import analyse

# Official Home Office register. The CSV address changes with every update,
# so we read the current link from this page. Check the page is still current.
PAGE = "https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers"
CACHE = Path(__file__).resolve().parents[2] / "data" / "raw" / "uk_sponsors.csv"
MAX_AGE_DAYS = 7
HEADERS = {"User-Agent": "Northbound-job-agent/0.1 (personal project)"}

MATCH_THRESHOLD = 90
SHORT_NAME_LEN = 9  # shorter names must match exactly: one wrong letter means a different company
SOURCE = "UK Home Office register of licensed sponsors"
ROUTES = {"Skilled Worker", "Scale-up"}  # routes that apply to a new hire from abroad


_CSV_LINK = re.compile(r"https://assets\.publishing\.service\.gov\.uk/media/[^\"\s<>]+\.csv")
_TRADING_AS = re.compile(r"\s+(?:t/a|trading\s+as)\s+", re.I)
_UK_NOISE = {"uk", "llp"}


def download_register() -> list[tuple[str, str, bool, str]]:
    """Return unique (name, town, is_a_rating, rating_text) rows for the relevant routes."""
    page = requests.get(PAGE, headers=HEADERS, timeout=60)
    page.raise_for_status()
    links = _CSV_LINK.findall(page.text)
    if not links:
        raise RuntimeError("No CSV link found. The gov.uk page layout may have changed.")
    r = requests.get(links[0], headers=HEADERS, timeout=180)
    r.raise_for_status()
    text = r.content.decode("utf-8-sig")

    best: dict[str, tuple[str, str, bool, str]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        rating = row["Type & Rating"]
        if row["Route"] not in ROUTES or not rating.startswith("Worker ("):
            continue
        name = row["Organisation Name"].strip()
        is_a = rating.startswith("Worker (A")
        old = best.get(name)
        if old is None or (is_a and not old[2]):  # keep the best rating per company
            best[name] = (name, row["Town/City"].strip(), is_a, rating)
    rows = list(best.values())
    if len(rows) < 10000:
        raise RuntimeError(f"Only {len(rows)} rows kept. The CSV format may have changed.")
    return rows


def load_register(force: bool = False) -> list[tuple[str, str, bool, str]]:
    if not force and CACHE.exists():
        age_days = (time.time() - CACHE.stat().st_mtime) / 86400
        if age_days < MAX_AGE_DAYS:
            with open(CACHE, newline="", encoding="utf-8") as f:
                return [(n, t, a == "1", r) for n, t, a, r in csv.reader(f)]
    rows = download_register()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows((n, t, "1" if a else "0", r) for n, t, a, r in rows)
    return rows


def _norm(name: str) -> str:
    return " ".join(w for w in normalize(name).split() if w not in _UK_NOISE)


@lru_cache(maxsize=1)
def _index():
    rows = load_register()
    keys: list[str] = []
    owners: list[int] = []
    for i, row in enumerate(rows):
        for part in _TRADING_AS.split(row[0]):  # "Roofoods Ltd t/a Deliveroo" -> both names
            key = _norm(part)
            if key:
                keys.append(key)
                owners.append(i)
    return keys, owners, rows


@register_checker("GB")
def check(company: str, job: Job) -> Verdict:
    keys, owners, rows = _index()
    query = _norm(company)
    if query:
        cutoff = 100 if len(query) < SHORT_NAME_LEN else MATCH_THRESHOLD
        hit = process.extractOne(
            query, keys, scorer=fuzz.token_sort_ratio, score_cutoff=cutoff
        )
        if hit is not None:
            _, score, k = hit
            name, town, is_a, rating = rows[owners[k]]
            signals = [rating] + ([f"register town: {town}"] if town else [])
            if is_a:
                return Verdict(country="GB", verdict="registered", source=SOURCE,
                               matched_name=name, match_score=round(score, 1), signals=signals)
            return Verdict(country="GB", verdict="unknown",
                           source=f"{SOURCE}: found, but not A-rated",
                           matched_name=name, match_score=round(score, 1),
                           signals=signals + ["B-rated: may not be able to sponsor new workers"])
    extra = analyse("GB", job)
    return Verdict(country="GB", verdict="unknown", source=f"{SOURCE}: no match",
                   signals=extra.signals)


if __name__ == "__main__":
    data = load_register()
    print(f"Register: {len(data)} unique sponsors (A-rated: {sum(r[2] for r in data)})")
    for company in ["Google", "Revolut", "Deliveroo", "Revolution", "Acme Imaginary Startup"]:
        v = check(company, Job("test", "1", "Dev", company))
        print(company, "->", v.verdict, "|", v.matched_name, "|", v.match_score)