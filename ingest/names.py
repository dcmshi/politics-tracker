"""Published names: ones that name nobody, and ones with a web page's markup left in them.

Publishers write "REDACTED", "Names withheld (71,331 recipients)", "NULL" or "Local Supplier" where a
name belongs. Taken as a name, such a word becomes one large supplier that does not exist. Loaders pass
every such column through stated_name() and keep what stood there with name_kind(): core tables then hold
no name and one of four kinds in the column beside it. The site gives each kind its own label
(NAME_KINDS in export/config.py) and counts it apart; the raw tables keep what was published.

The list is a module and not a file in seeds/, so that a change to it reloads the loaders that use it
(see code_files in ingest/__main__.py).
"""

import html
import re

WITHHELD = "withheld"  # the publisher keeps the name back and says so
BLANK = "blank"  # nothing was filled in, or a filler or a number stands in the field
CATEGORY = "category"  # a kind of supplier or recipient, not which one
MANY = "many"  # one entry that adds up what many recipients got, such as a "batch report"

# Written as name_words() leaves them: small letters without accents, digits or punctuation. The
# whole name has to be one of these. "Shoppers Confidential" and "Media Classified" are companies, and
# so is "Access Information Protected", which stores records. Numbers are dropped, so a word that is a
# name with one ("The 519", "Local 2041") cannot be listed.
NOT_STATED = {
    **dict.fromkeys(
        (
            "redacted",
            "redacted caviarde",
            "caviarde",
            "caviardee",
            "name redacted",
            "names redacted",
            "vendor redacted",
            "supplier redacted",
            "recipient redacted",
            "nom caviarde",
            "noms caviardes",
            "withheld",
            "witheld",
            "withheld retenu",
            "retenu",
            "name whithheld",
            "nom retenu",
            "noms retenus",
            "nom non divulgue",
            "noms non divulgues",
            "non divulgue",
            "not disclosed",
            "undisclosed",
            "information withheld",
            "renseignements retenus",
            "renseignements proteges",
            "protected",
            "protege",
            "confidential",
            "confidentiel",
            "classified",
        ),
        WITHHELD,
    ),
    **dict.fromkeys(
        (
            "null",
            "none",
            "n a",
            "na",
            "name",  # "#NAME?", an error of the spreadsheet
            "nom du beneficiaire",
            "not stated",
            "not available",
            "not applicable",
            "unknown",
            "inconnu",
            "test",
            "contract",
            "no invoice",
            "not a valid employee",
        ),
        BLANK,
    ),
    **dict.fromkeys(
        (
            "individual",
            "individual x",
            "individual recipient",
            "payment made to individual paiement emis a un individu",
            "local supplier",
            "multiple suppliers",
            "multiple suppliers gatineau que",
            "multiple vendor numbers for fhbg payment",
            "other vendor autre fournisseur",
            "other ac vendor autre fournisseur c",
            "other accounts",
            "other accounts autres comptes",
            "various",
            "various see comments",
            "various recipients administered by human resources and skills development canada",
        ),
        CATEGORY,
    ),
    **dict.fromkeys(("batch", "contracts for other government departments"), MANY),
}

# Forms that no list of words can hold, tried in this order on the published text (RE2, any case).
PATTERNS = (
    # Also inside a longer text: "Province of Ontario (Names withheld - 241 recipients)".
    (r"\bname(s|\(s\))? withheld\b", WITHHELD),
    # "Batch report", "batch report / rapport en lots", "BATCH REPORT VICTIMS OF CRIME (PAROLE COMPONENT)".
    (r"^\s*batch (report|rapport)\b", MANY),
    # One line for several. Not every name with such a number is one: "Justice, Ottawa, Ontario (1 payee)"
    # is a department, and "Recoveries (9 recipients)" is money paid back, which says more than a label.
    (
        r"^(contributions in support of|(transfer|service) payments? (over|greater than))\b.*\([\d,]+ (recipients?|payees?)\)\s*$",
        MANY,
    ),
    # Punctuation or one letter alone; a number alone, unless it can be a numbered company's (7 or 8 digits)
    # or a year used as a name; a date, a business number or a Defence contract number.
    (
        r"^\s*([^\p{L}\d]*|\pL\.?|\d{1,3}|\d{5,6}|\d{9,}|0\d*|\d{4}-\d\d-\d\d[ \d:]*|\d{9} ?[A-Z]{2} ?\d{4}|W\d{3}[A-Z\d] ?- ?[A-Z\d/-]+)\s*$",
        BLANK,
    ),
)


def name_words(column):
    """SQL for a name in small letters without accents, digits or punctuation."""
    return f"trim(regexp_replace(lower(strip_accents({column})), '[^a-z]+', ' ', 'g'))"


def name_kind(column):
    """SQL for what stands in the place of a name: withheld, blank, category or many. NULL for a name."""
    listed = {}
    for words, kind in NOT_STATED.items():
        listed.setdefault(kind, []).append(f"'{words}'")
    tests = [
        f"WHEN {name_words(column)} IN ({', '.join(words)}) THEN '{kind}'" for kind, words in listed.items()
    ]
    tests += [f"WHEN regexp_matches({column}, '{pattern}', 'i') THEN '{kind}'" for pattern, kind in PATTERNS]
    return f"CASE WHEN {column} IS NULL THEN '{BLANK}' {' '.join(tests)} END"


def stated_name(column):
    """SQL for a published name, or NULL where the words in its place name nobody."""
    return f"CASE WHEN {name_kind(column)} IS NULL THEN {column} END"


# An abbreviation after a name: "(PICFI)", "(AFS / NIFA)". "(Grant)" is none: it tells two programs apart.
ABBREVIATION = r"\s*\([A-Z0-9&/. -]{2,15}\)\s*$"
# What stands before the name in "Contributions under the ...", "Canada's assessed contribution to the ...",
# as name_key() writes it.
OPENING_WORDS = (
    r"^(payments? of )?(canada s )?((the|an?|annual|assessed) )*(grants?|contributions?|funding) "
    r"(under|to|for)( support| the support of)? (the )?"
)
# A longer text, or one with a full stop in it, tells what something is about and does not name it.
NAME_MAX_WORDS = 12


def one_line(column):
    """SQL for a text without line breaks or repeated spaces."""
    return f"trim(regexp_replace({column}, '\\s+', ' ', 'g'))"


def name_key(column, opening=False):
    """SQL for what two spellings of one name share: no case, accents, punctuation or abbreviation at the end.

    With ``opening`` the words of OPENING_WORDS are left out too. NULL if nothing is left.
    """
    plain = f"lower(strip_accents(regexp_replace({column}, '{ABBREVIATION}', '')))"
    key = f"trim(regexp_replace({plain}, '[^\\pL\\d]+', ' ', 'g'))"
    if opening:
        key = f"regexp_replace({key}, '{OPENING_WORDS}', '')"
    return f"nullif({key}, '')"


def short_name(column):
    """SQL for a text on one line if it reads as a name, or NULL: see NAME_MAX_WORDS and stated_name()."""
    text = one_line(column)
    return (
        f"CASE WHEN len(string_split({text}, ' ')) <= {NAME_MAX_WORDS} "
        f"AND NOT regexp_matches({text}, '[.!?]( |$)') THEN {stated_name(text)} END"
    )


# "the <em>Patent Act</em>", and a typesetter's "<MI>Sechelt Indian Band Act<D>".
TAG = re.compile(r"</?[A-Za-z]{1,6}>")
# "&amp;", "& amp;" and "&#299;". Without the ";" it may be a name: "Johnson &Sons".
ENTITY = re.compile(r"& ?(#\d+|[A-Za-z]+);")


def without_markup(text):
    """A name without tags and with its "&amp;" and "&#299;" as characters.

    Some years of a file have them and others do not, so one program would be two.
    """

    def character(found):
        # "&Amp;" is one the publisher put in title case.
        for name in (found[1], found[1].lower()):
            if len(sign := html.unescape(f"&{name};")) == 1:
                return sign
        return found[0]

    return ENTITY.sub(character, TAG.sub("", text))
