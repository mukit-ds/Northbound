from dataclasses import dataclass, field
from typing import Callable, Literal

from northbound.fetchers.base import Job

VerdictLabel = Literal["registered", "likely", "unknown"]


@dataclass
class Verdict:
    country: str
    verdict: VerdictLabel
    source: str
    matched_name: str | None = None
    match_score: float | None = None
    signals: list[str] = field(default_factory=list)


CheckFn = Callable[[str, Job], Verdict]

_CHECKERS: dict[str, CheckFn] = {}


def register_checker(country: str):
    """Decorator. Each country module registers its check(company, job) function."""
    def wrap(fn: CheckFn) -> CheckFn:
        _CHECKERS[country.upper()] = fn
        return fn
    return wrap


def supported_countries() -> list[str]:
    return sorted(_CHECKERS)


def check_job(country: str, company: str, job: Job) -> Verdict:
    """Run the checker for a country. Countries with no module return 'unknown'."""
    fn = _CHECKERS.get(country.upper())
    if fn is None:
        return Verdict(country=country.upper(), verdict="unknown", source="no checker for this country")
    return fn(company, job)