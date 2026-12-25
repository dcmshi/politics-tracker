"""Published names: ones that name nobody, and ones with a web page's markup left in them.

Publishers write "REDACTED", "Name withheld", "NULL" or "Local Supplier" where a name belongs. Taken
as a name, such a word becomes one large supplier that does not exist. Loaders pass every such column
through stated_name(): core tables then hold NULL, which the site shows as "not stated" and counts
apart, and the raw tables keep what was published.

The list is a module and not a file in seeds/, so that a change to it reloads the loaders that use it
(see code_files in ingest/__main__.py).
"""

import html
import re

# Written as name_words() leaves them: small letters without accents, digits or punctuation. The
# whole name has to be one of these. "Shoppers Confidential" and "Classified Media" are companies.
NOT_STATED = (
    # The publisher keeps the name back.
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
    "withheld retenu",
    "retenu",
    "name withheld",
    "name whithheld",
    "name s withheld",
    "names withheld",
    "names withheld payees",
    "names withheld recipient",
    "names withheld recipients",
    "name withheld recipient",
    "transfer payments greater than recipients names withheld",
    "nom retenu",
    "noms retenus",
    "nom non divulgue",
    "noms non divulgues",
    "non divulgue",
    "not disclosed",
    "undisclosed",
    "information withheld",
    "information protected",
    "access information",
    "access information protected",
    "renseignements retenus",
    "renseignements proteges",
    "protected",
    "protege",
    "confidential",
    "confidentiel",
    "classified",
    # Nothing was filled in.
    "null",
    "none",
    "n a",
    "na",
    "name",  # "#NAME?", an error of the spreadsheet
    "nom du beneficiaire",
    "not stated",
    "not available",
    "unknown",
    "inconnu",
    # A kind of supplier or recipient, not which one.
    "individual",
    "individual x",
    "individual recipient",
    "payment made to individual paiement emis a un individu",
    "local supplier",
    "multiple suppliers",
    "multiple suppliers gatineau que",
    "other vendor autre fournisseur",
    "other ac vendor autre fournisseur c",
    "various",
    "various see comments",
)


def name_words(column):
    """SQL for a name in small letters without accents, digits or punctuation."""
    return f"trim(regexp_replace(lower(strip_accents({column})), '[^a-z]+', ' ', 'g'))"


def stated_name(column):
    """SQL for a published name, or NULL where the words in its place name nobody."""
    words = ", ".join(f"'{words}'" for words in NOT_STATED)
    return f"CASE WHEN {name_words(column)} NOT IN ({words}) THEN {column} END"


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
