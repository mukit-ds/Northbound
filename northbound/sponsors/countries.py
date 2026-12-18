import re
from collections import Counter

COUNTRY_ALIASES = {
    "DE": ["germany", "deutschland"],
    "NL": ["netherlands", "nederland", "holland"],
    "GB": ["united kingdom", "uk", "england", "scotland", "wales",
           "northern ireland", "great britain"],
    "FR": ["france"],
    "CH": ["switzerland", "schweiz", "suisse", "svizzera"],
    "AT": ["austria", "österreich"],
    "BE": ["belgium", "belgië", "belgique"],
    "IE": ["ireland"],
    "ES": ["spain", "españa"],
    "IT": ["italy", "italia"],
    "PL": ["poland", "polska"],
    "SE": ["sweden", "sverige"],
    "DK": ["denmark"],
    "NO": ["norway"],
    "FI": ["finland"],
    "PT": ["portugal"],
    "AE": ["united arab emirates", "uae"],
    "SG": ["singapore"],
    "JP": ["japan"],
    "KR": ["south korea", "korea"],
    "AU": ["australia"],
    "NZ": ["new zealand"],
    "CN": ["china"],
    "US": ["united states", "usa", "us"],
    "CA": ["canada"],
    "IN": ["india"],
}

CITIES = {
    "DE": ["berlin", "munich", "münchen", "hamburg", "frankfurt", "cologne", "köln",
           "stuttgart", "düsseldorf", "dusseldorf", "leipzig", "dresden", "hannover",
           "nuremberg", "nürnberg", "bremen", "essen", "dortmund", "bonn", "karlsruhe",
            "mannheim", "heidelberg", "regensburg", "darmstadt", "potsdam", "jena",
           "siegburg", "rostock", "molbergen"],
    "NL": ["amsterdam", "rotterdam", "the hague", "den haag", "utrecht", "eindhoven",
           "delft", "leiden", "groningen", "tilburg", "breda", "nijmegen", "haarlem",
           "maastricht", "enschede", "almere", "amersfoort", "wageningen"],
    "GB": ["london", "manchester", "edinburgh", "glasgow", "bristol", "cambridge",
           "oxford", "leeds", "birmingham", "liverpool", "cardiff", "belfast"],
    "FR": ["paris", "lyon", "marseille", "toulouse", "nantes", "lille", "bordeaux",
           "orly"],
    "CH": ["zurich", "zürich", "lausanne", "geneva", "genève", "bern", "basel",
           "lugano", "zug", "nyon"],
    "AT": ["vienna", "wien", "graz", "linz", "salzburg"],
    "BE": ["brussels", "antwerp", "ghent", "leuven"],
    "IE": ["dublin", "cork", "galway"],
    "ES": ["madrid", "barcelona", "valencia"],
    "SE": ["stockholm", "gothenburg", "malmö"],
    "DK": ["copenhagen", "aarhus"],
    "AE": ["dubai", "abu dhabi", "sharjah"],
    "SG": [],
    "US": ["new york", "san francisco", "seattle", "boston", "austin", "chicago"],
}


def _compile(table: dict[str, list[str]]):
    rules = []
    for code, names in table.items():
        for name in names:
            rules.append((len(name), code, re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")))
    rules.sort(key=lambda r: -r[0])  # longest names first ("northern ireland" before "ireland")
    return rules


_COUNTRY_RULES = _compile(COUNTRY_ALIASES)
_CITY_RULES = _compile(CITIES)


def detect_country(location: str | None) -> str | None:
    """Return a 2-letter country code from a location string, or None if unknown."""
    text = (location or "").lower().strip()
    if not text:
        return None
    for rules in (_COUNTRY_RULES, _CITY_RULES):
        for _, code, rx in rules:
            if rx.search(text):
                return code
    return None


if __name__ == "__main__":
    from northbound.db.database import get_connection

    with get_connection() as conn:
        rows = conn.execute("SELECT location FROM jobs").fetchall()
    tally = Counter(detect_country(r["location"]) for r in rows)
    print("Jobs per country:", dict(tally.most_common()))
    missed = Counter(r["location"] for r in rows if detect_country(r["location"]) is None)
    print("Most common undetected locations:")
    for loc, n in missed.most_common(10):
        print(f"  {n:>3}  {loc!r}")