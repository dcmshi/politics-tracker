"""Keeps private people out of the site's files.

Registers and expense reports name whoever gave a gift or was paid: companies and public bodies, and
also private people. The site may name the first, never the second (DESIGN.md, section 3.5). Only a name
that says it is an organization is let through; everything else is withheld, also a company whose name
does not show what it is. So a mistake hides an organization and does not publish a person.
"""

import re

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
    r",?\s(inc|incorporated|ltd|ltée|ltee|limited|limitée|corp|corporation|llp|llc|l\.?p|s\.?e\.?n\.?c(?:\.?r)?(?:\.?l)?|s\.?e\.?c)\.?(?=$|[,;:()/|]|\s[-–—])",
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


def organization(text):
    """The organizations in a published name, without the people named beside them. None when there is none."""
    kept = []
    # "o/a" and "c/o" hold a slash, which would cut them in two.
    text = SHORT_FORMS.sub(",", " ".join((text or "").split()))
    for part in PARTS.split(COMPANY.sub(r" \1", text)):
        part = part.strip(" .-–")
        named = COMPANY.search(part) or (ORGANIZATION.search(part) and not _names_person(part))
        # One word is what is left of an address or of a cut name.
        if named and re.search(r"[\s-]", part) and part not in kept:
            kept.append(part)
    return ", ".join(kept) or None
