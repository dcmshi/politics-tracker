"""Keeps private people out of the site's files.

Registers and expense reports name whoever gave a gift or was paid: companies and public bodies, and
also private people. The site may name the first, never the second (DESIGN.md, section 3.5). A name is let
through when one of these holds, and withheld otherwise. So a mistake hides an organization and does not
publish a person.

1. It says that it is an organization: "Inc.", "University", "Hotel" (the patterns below).
2. It is a well-known company of ingest/seeds/known_organizations.csv, such as Amazon or Rogers.
3. It is a vendor in the governments' own lists of contracts and suppliers, has a trade word in it, and no
   initial or common first name: "Nova Networks", not "Jane Roe Photography".
4. Every word of it is one that companies use and people are not called, and one is a trade word.

A trade word is one that many different companies end their names with, and hardly any person has as a name.
What people are called comes from Ontario's salary list, and what companies are from the lists of vendors:
known_names() reads both. Without it only 1 and 2 are used.
"""

import csv
import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache

from export.common import ROOT

SEED = ROOT / "ingest" / "seeds" / "known_organizations.csv"
# People on the salary list with a word as first name before it counts as one: below it are rare names, and
# words such as "The" that a few people are listed with.
COMMON_NAME = 5
# Companies that use a word before it says anything about a name, and for each person who has it as a name:
# "Star" and "Home" are also last names.
COMPANIES, FOR_EACH_PERSON = 10, 10

# Words an organization has in its name and a person does not. Words that are also surnames or first
# names, such as Church, Bell or Grant, are left out on purpose.
ORGANIZATION = re.compile(
    r"\b(?:inc|incorporated|ltd|ltée|ltee|limited|limitée|corp|corporation|llp|llc|s\.?e\.?n\.?c\.?r?\.?l?|company|compagnie|co-?op(?:erative)?|"
    r"association|associations|society|société|societe|foundation|foundations|fondation|institute|institut|university|université|universite|"
    r"college|collège|academy|académie|school|école|council|conseil d(?:e|es|u)|centre|center|ministry|ministère|government|gouvernement|governments|"
    r"embassy|ambassade|consulate|consulat|high commission|authority|agency|agence|assembly|parliament|parlement|parliamentary|bundestag|senate|"
    r"city of|ville de|town of|municipality|municipalité|republic of|kingdom of|state of|federations?|fédération|confederation|union|league|"
    r"alliance|coalition|congress|committee|comité|commission|network|réseau|board of|bureau|chamber of|chambre de|festival|museum|musée|"
    r"library|bibliothèque|hospital|hôpital|orchestra|theatre|théâtre|first nation|nation|national|nationale|international|internationale|"
    r"united nations|european union|forces|police|legion|airport|airlines|railway|bank|banque|media|média|press|news|newspapers?|radio|"
    r"television|publishing|publications|printing|imprimerie|communications?|consulting|services|solutions|enterprises|entreprises|industries|"
    r"holdings|properties|immobilier|realty|group|groupe|partnership|telecom|mobility|wireless|systems|technologies|stiftung|forum|"
    r"organi[sz]ations?|charity|trust|club|olympics?|games|gmbh|office|internship programme?|initiative|conference|strategy|"
    r"parliamentarians|relief|fund|delegation|workers|employees|department|directorate|consortium|secretariat|embassies|ngo|house of commons|chambre des communes|canada post|postes canada)\b"
    # "Diabetes Canada". A place alone, or after a comma, is an address.
    r"|^(?!.*\b(?:in|to|of|a)\b)\S+(?:\s\S+){0,3}\sCanada$",
    re.IGNORECASE,
)
# How a registered company's name ends: "Roe Family Holdings Inc.". The comma before it is not a cut.
COMPANY = re.compile(
    r",?\s(inc|incorporated|ltd|ltée|ltee|limited|limitée|corp|corporation|llp|llc|l\.l\.c|ulc|l\.?p|s\.?e\.?n\.?c(?:\.?r)?(?:\.?l)?|s\.?e\.?c)\.?(?=$|[,;:()/|]|\s[-–—])",
    re.IGNORECASE,
)
# "Example Foods (Canada) Ltd.": the brackets are inside the name of a company.
WITH_BRACKETS = re.compile(
    r"^[^,;:/|()]+\([^()]*\)\s(?:inc|ltd|ltée|ltee|limited|limitée|corp|corporation|llp|llc|ulc)\.?$",
    re.IGNORECASE,
)
# "Jane Roe, Director, Example Society" and "Jane Roe o/a Example Services": what follows is looked at by itself.
PARTS = re.compile(
    r"\s*(?:[,;:()/|]|\s[-–—]\s|\bo/a\b|\bc/o\b|\bdba\b|\s(?:from|at|on behalf of|representing|via|de la part d[eu])\s)\s*",
    re.IGNORECASE,
)
SHORT_FORMS = re.compile(r"\b(o/a|c/o)\b", re.IGNORECASE)
# A courtesy or family title: the part is about a person, whatever else is in it.
PERSON = re.compile(
    r"\b(?:mr|mrs|ms|miss|mx|dr|prof|professor|hon|honourable|sir|madam|mme|mlle|monsieur|madame|rev|reverend|father|sister|brother|imam|rabbi|"
    r"friend|friends|wife|husband|spouse|family|constituents?|acquaintances?|citizen|estate of)\b\.?",
    re.IGNORECASE,
)
# Two or three capitalized words before "and": more likely a person beside an organization than one name,
# unless the last one is a word such as in "Taipei Economic and Cultural Office".
PAIR = re.compile(
    r"^(?!The\b)(?:[A-ZÀ-Ý][\w'’.-]+\s+){1,2}(?!(?:Economic|Cultural|Political|Social|Medical|Public|Policy|Science|Arts|Tourism|Trade)\b)"
    r"[A-ZÀ-Ý][\w'’.-]+\s+(?:and|et|&)\s+"
)

# "... Association Board of Directors and Jane Roe": a name at the end, unless it is a field of work.
TAIL = re.compile(
    r"\s(?:and|et|&)\s+[A-ZÀ-Ý][\w'’-]+\s+(?!(?:Affairs|Studies|Sciences?|Arts|Culture|Trade|Commerce|Technology|Research|Development|Industry|"
    r"Industries|Services|Relations|Policy|Law|Health|Education|Rights|Security|Justice|Workers|Employees|Systems|Solutions)\b)"
    r"[A-ZÀ-Ý][\w'’-]+$"
)
# "Jane Roe Consulting": someone working under their own name.
OWN_NAME = re.compile(
    r"^[A-ZÀ-Ý][\w'’.-]+\s+[A-ZÀ-Ý][\w'’.-]+\s+(?i:consulting|communications?|services|solutions|enterprises|entreprises|media|média|"
    r"group|groupe|properties|realty|publishing|publications|printing)$"
)
# "Mayor Jane Roe City of Example": an office, then a name.
OFFICE = re.compile(
    r"\b(?i:chief|mayor|president|premier|minister|councillor|ambassador|commissioner|manager|director)\s+[A-ZÀ-Ý][\w'’-]+\s+[A-ZÀ-Ý][\w'’-]+"
)


def _names_person(part):
    """A part that names a person although it also has a word of an organization in it."""
    beside, office, tail = PAIR.match(part), OFFICE.search(part), TAIL.search(part)
    return bool(
        PERSON.search(part)
        or OWN_NAME.search(part)
        or (tail and not ORGANIZATION.search(tail[0]))
        or (beside and not ORGANIZATION.search(beside[0]))
        or (office and not ORGANIZATION.search(office[0]))
    )


# --- Names that do not say what they are ------------------------------------------------------------

# Left out before two names are compared, or a name is looked at word by word.
LEGAL = {
    "INC", "INCORPORATED", "LTD", "LIMITED", "LTEE", "LIMITEE", "CORP", "CORPORATION", "CO", "COMPANY", "LLP", "LLC",
    "LP", "ULC",
}  # fmt: skip
SMALL = {
    "THE", "OF", "AND", "FOR", "IN", "ON", "AT", "TO", "A", "BY", "WITH", "LE",
    "LA", "LES", "L", "DE", "DU", "DES", "D", "ET", "AU", "AUX", "EN", "THIS",
    "IS", "YOUR", "MY", "OUR", "ALL",
}  # fmt: skip
# "Flag Shop, The". Any other comma may stand between a last and a first name.
ARTICLE = re.compile(r",\s*(?:the|le|la|les|l['’])\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Known:
    vendors: frozenset  # names, as _words() leaves them
    first_names: frozenset
    names: frozenset  # words that are anyone's first or last name
    trade_words: frozenset
    company_words: frozenset  # those, and other words companies use that are nobody's name


def known_names(db):
    """What tells a company's name from a person's, or None where the lists are not loaded. Use db.once(known_names)."""
    if not db.has("core.public_salaries") or not db.has("core.contracts") or not db.has("core.payments"):
        return None
    people = {row["word"]: row for row in db.rows("names_people")}
    rows = [(_words(row["name"]), row["is_company"]) for row in db.rows("names_vendors")]
    used, beginnings = Counter(), defaultdict(set)
    for name in {name for name, is_company in rows if is_company}:
        words = [word for word in name if word not in SMALL and not word.isdigit()]
        used.update(set(words))
        for word in words[1:]:
            beginnings[word].add(words[0])

    def carried(word):
        """People who have it as a name. A common first name is never a word of companies."""
        row = people.get(word, {"as_first": 0, "as_last": 0})
        return math.inf if row["as_first"] >= COMMON_NAME else row["as_first"] + row["as_last"]

    trade = {
        word
        for word, found in beginnings.items()
        if len(found) >= max(COMPANIES, FOR_EACH_PERSON * carried(word))
    }
    return Known(
        vendors=frozenset(name for name, _ in rows),
        first_names=frozenset(word for word, row in people.items() if row["as_first"] >= COMMON_NAME),
        names=frozenset(people),
        trade_words=frozenset(trade),
        company_words=frozenset(
            trade | {word for word, count in used.items() if count >= COMPANIES and word not in people}
        ),
    )


def _words(text, possessive=""):
    """The words of a name in capitals without accents, punctuation or legal form: ("LOWE",) for "Lowe's Inc.",
    or ("LOWES",) with ``possessive="S"``."""
    plain = unicodedata.normalize("NFD", text.upper().replace("’", "'").replace("`", "'"))
    ascii_only = re.sub(r"'S\b", possessive, plain.encode("ascii", "ignore").decode())
    return tuple(word for word in re.split(r"[^A-Z0-9]+", ascii_only) if word and word not in LEGAL)


@cache
def _well_known():
    """{words of a name: (the name, whether more may follow it)} of the seed."""
    with SEED.open(encoding="utf-8", newline="") as file:
        return {
            _words(row["name"], "S"): (row["name"], row["match"] == "start") for row in csv.DictReader(file)
        }


def _company(text):
    """A well-known company, by its own name when the text has more in it than that. None for any other text."""
    words = _words(text, "S")
    # "Amazon.ca", "Staples Canada #12"
    ends = {"CA", "COM", "CANADA"}
    for size in range(len(words), 0, -1):
        found = _well_known().get(words[:size])
        if not found and size > 1:  # "Globe and Mail"
            found = _well_known().get(("THE", *words[:size]))
        if found:
            name, more = found
            rest = [word for word in words[size:] if word not in ends and not word.isdigit()]
            if not rest:
                return text
            return name if more else None
    return None


def _sold_to_government(text, known):
    """Rules 3 and 4 above."""
    if "," in ARTICLE.sub("", text) or PERSON.search(text):
        return False
    every = _words(text)
    words = [word for word in every if word not in SMALL and not word.isdigit()]
    # An initial or a common first name: it may be someone working under their own name.
    if not words or any((len(word) == 1 or word in known.first_names) for word in words):
        return False
    if every in known.vendors or (every[-1] == "THE" and every[:-1] in known.vendors):
        if len(words) == 1:
            return len(words[0]) > 2 and words[0] not in known.names
        return any(word in known.trade_words for word in words)
    return all(word in known.company_words for word in words) and any(
        word in known.trade_words for word in words[1:]
    )


def organization(text, known=None):
    """The organizations in a published name, without the people named beside them. None when there is none.

    ``known`` is what known_names() found; without it fewer organizations are recognized."""
    text = " ".join((text or "").split())
    if not text:
        return None
    if WITH_BRACKETS.match(text):
        return text
    return (
        _said_by_name(text)
        or _company(text)
        or (text if known and _sold_to_government(text, known) else None)
    )


def _said_by_name(text):
    """Rule 1, for each part of the text."""
    kept = []
    # "o/a" and "c/o" hold a slash, which would cut them in two.
    text = SHORT_FORMS.sub(",", text)
    for part in PARTS.split(COMPANY.sub(r" \1", text)):
        part = part.strip(" .-–")
        named = COMPANY.search(part) or (ORGANIZATION.search(part) and not _names_person(part))
        # One word is what is left of an address or of a cut name.
        if named and re.search(r"[\s-]", part) and part not in kept:
            kept.append(part)
    return ", ".join(kept) or None
