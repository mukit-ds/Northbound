import csv
import re
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from rapidfuzz import fuzz, process

from northbound.fetchers.base import Job
from northbound.sponsors.base import Verdict, register_checker
from northbound.sponsors.signals import analyse

# Official IND register for the "Work" purpose (includes highly skilled migrants).
# Check this page is still current before relying on it.
URL = "https://ind.nl/en/public-register-recognised-sponsors/public-register-work"
CACHE = Path(__file__).resolve().parents[2] / "data" / "raw" / "ind_work.csv"
MAX_AGE_DAYS = 30  # the IND updates the register once a month
HEADERS = {"User-Agent": "Northbound-job-agent/0.1 (personal project)"}

MATCH_THRESHOLD = 90  # 0-100. Higher = stricter, fewer false matches.
SHORT_NAME_LEN = 9  # shorter names must match exactly: one wrong letter means a different company
SOURCE = "IND public register (Work)"

# Words that carry no identity and differ between job posts and the register.
NOISE_WORDS = {
    "bv", "nv", "cv", "gmbh", "ag", "se", "sa", "sarl", "ltd", "limited",
    "inc", "llc", "plc", "corp", "corporation", "co", "the",
    "holding", "holdings", "netherlands", "nederland",
}


def download_register() -> list[tuple[str, str]]:
    """Download the IND page and return a list of (organisation, kvk_number)."""
    r = requests.get(URL, headers=HEADERS, timeout=60)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    rows = []
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
        if len(cells) >= 2 and cells[0] and cells[0] != "Organisation":
            rows.append((cells[0], cells[1]))
    if len(rows) < 1000:
        raise RuntimeError(
            f"Only {len(rows)} rows found. The IND page layout may have changed."
        )
    return rows


def load_register(force: bool = False) -> list[tuple[str, str]]:
    """Use the cached copy if it is fresh, otherwise download again."""
    if not force and CACHE.exists():
        age_days = (time.time() - CACHE.stat().st_mtime) / 86400
        if age_days < MAX_AGE_DAYS:
            with open(CACHE, newline="", encoding="utf-8") as f:
                return [tuple(row) for row in csv.reader(f)]
    rows = download_register()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    return rows


def normalize(name: str) -> str:
    """Lowercase, remove accents and punctuation, drop legal-form words."""
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower().replace("&", " and ").replace(".", "")
    name = re.sub(r"[^a-z0-9]+", " ", name)
    words = [w for w in name.split() if w not in NOISE_WORDS]
    return " ".join(words)


@lru_cache(maxsize=1)
def _index() -> tuple[list[str], list[tuple[str, str]]]:
    rows = load_register()
    return [normalize(org) for org, _ in rows], rows


@register_checker("NL")
def check(company: str, job: Job) -> Verdict:
    names, rows = _index()
    query = normalize(company)
    if query:
        cutoff = 100 if len(query) < SHORT_NAME_LEN else MATCH_THRESHOLD
        hit = process.extractOne(
            query, names, scorer=fuzz.token_sort_ratio, score_cutoff=cutoff
        )
        if hit is not None:
            _, score, i = hit
            org, kvk = rows[i]
            return Verdict(
                country="NL",
                verdict="registered",
                source=SOURCE,
                matched_name=org,
                match_score=round(score, 1),
                signals=[f"KVK {kvk}"],
            )
    extra = analyse("NL", job)
    return Verdict(
        country="NL",
        verdict="unknown",
        source=f"{SOURCE}: no match",
        signals=extra.signals,
    )

if __name__ == "__main__":
    print(f"Register size: {len(load_register())}")
    for company in ["ASML", "Adyen", "Booking.com", "Acme Imaginary Startup"]:
        print(company, "->", check(company, Job("test", "1", "Dev", company)))