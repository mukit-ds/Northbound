import re

from northbound.fetchers.base import Job
from northbound.sponsors.base import Verdict, register_checker

# (label, regex, weight). Matched against the lowercased title + description.
POSITIVE = [
    ("visa sponsorship wording",
     r"visa[\s-]*sponsor|sponsor\w*\s+(?:your\s+|a\s+)?(?:work\s+)?visa|visumsponsoring",
     2),
    ("work permit or visa support wording",
     r"(?:visa|work[\s-]*permit)[\s-]*(?:support|assistance)|work[\s-]*permit[\s-]*sponsor"
     r"|(?:support|assist|help)\w*\s+(?:you\s+)?(?:with\s+)?(?:your\s+)?(?:work\s+)?(?:permit|visa)\b",
     2),
    ("relocation support wording",
     r"relocation[\s-]*(?:support|assistance|package|bonus|budget|allowance|help)"
     r"|(?:support|assist|help)\w*\s+(?:you\s+)?(?:with\s+)?(?:your\s+)?relocat",
     2),
    ("relocation mentioned", r"relocat", 1),
    ("blue card mentioned", r"blue[\s-]*card", 1),
    ("international team wording",
     r"international (?:team|environment|colleagues|candidates|applicants)|global team|multicultural"
     r"|english[\s-]speaking|(?:working|company) language is english"
     r"|english is (?:our|the) (?:working|company) language",
     1),
]

# Any match here means the post probably does NOT offer sponsorship.
NEGATIVE = [
    ("no sponsorship or right-to-work required",
     r"(?:no|without)\s+(?:visa\s+)?sponsorship"
     r"|(?:not|unable to|cannot|can't|won't|unfortunately)\s+(?:be able to\s+)?(?:provide\s+|offer\s+)?(?:visa\s+)?sponsor"
     r"|(?:must|need to|have to)\s+(?:already\s+)?(?:have|hold|possess)\s+(?:the\s+)?(?:legal\s+|existing\s+)?right to work"
     r"|requires?\s+(?:an?\s+|the\s+)?(?:existing\s+|legal\s+)?right to work"
     r"|(?:eu|eea)\s+(?:citizens?|citizenship|work permit)\s+(?:only|required)"
     r"|ohne\s+sponsoring"),
    ("relocation not offered",
     r"(?:no|without)\s+relocation"
     r"|relocation\s+(?:assistance|support|package|help|allowance)?\s*(?:will\s+)?(?:is\s+|are\s+)?(?:not|isn't)\s+(?:be\s+)?(?:provided|offered|available|included)"),
]

# In these countries most job posts are in English anyway, so it says nothing.
ENGLISH_IS_DEFAULT = {"AE", "SG", "AU", "GB", "IE", "US", "CA", "NZ", "IN"}
COUNTRIES = ["DE", "AE", "SG", "JP", "KR", "AU", "CN"]

_EN = {"the", "and", "with", "you", "our", "we", "will", "for", "are", "your"}
_DE = {"und", "der", "die", "das", "mit", "wir", "für", "sie", "ihre", "bei", "von", "eine"}


def looks_english(text: str) -> bool:
    words = re.findall(r"[a-zäöüß]+", text)[:400]
    en = sum(w in _EN for w in words)
    de = sum(w in _DE for w in words)
    return en >= 8 and en > 2 * de


def analyse(country: str, job: Job) -> Verdict:
    text = f"{job.title} {job.description or ''}".lower().replace("’", "'")
    found = {label: w for label, rx, w in POSITIVE if re.search(rx, text)}
    if "relocation support wording" in found:
        found.pop("relocation mentioned", None)
    if country not in ENGLISH_IS_DEFAULT and looks_english(text):
        found["English-language posting"] = 1
    negative = [label for label, rx in NEGATIVE if re.search(rx, text)]

    signals = list(found) + [f"NEGATIVE: {n}" for n in negative]
    has_strong = any(w >= 2 for w in found.values())  # visa or relocation-support wording
    verdict = "likely" if has_strong and not negative else "unknown"
    return Verdict(country=country, verdict=verdict, source="job-post signals", signals=signals)


def _make_checker(country: str):
    def check(company: str, job: Job) -> Verdict:
        return analyse(country, job)
    return check


for _code in COUNTRIES:
    register_checker(_code)(_make_checker(_code))


if __name__ == "__main__":
    samples = {
        "offers sponsorship": "We offer visa sponsorship and a relocation package. "
                              "Join our international team. You will work with the team and our data.",
        "German, no signals": "Wir suchen einen Entwickler mit Erfahrung. "
                              "Sie arbeiten mit unserem Team und der Cloud.",
        "says no sponsorship": "We are unable to provide visa sponsorship. "
                               "You must have the right to work in Germany.",
    }
    for label, desc in samples.items():
        v = analyse("DE", Job("test", "1", "ML Engineer", "Acme", description=desc))
        print(f"{label}: {v.verdict} {v.signals}")