"""The gate that keeps held data off the site.

A publisher whose terms ask for written consent is listed in CONSENT_NEEDED (export/sources.py), and
what of its data is held in sources.yaml and consents.yaml (see tracker_scrapers/held.py). Held data
is loaded into the database's schema ``held``. Nothing written to web/static may come from it, and
this module sees to that in three places, all of them in Database (export/common.py):

    opening the database   an error if a held source has rows in the published tables, or if a
                           publisher in CONSENT_NEEDED is neither held nor has agreed
    every query            an error if it reads schema held (Guarded)
    every source named     an error if a chart or a note cites a held source (refuse)

The About page alone names what is held (about_held): the publishers, never a figure.
"""

import re
from functools import cache

from export.sources import CONSENT_NEEDED, LICENCES
from tracker_scrapers import held

COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.S)
# Schema held, named or made the default. A column or a CTE of that name is no match: "held" alone.
READS_HELD = re.compile(r"""["']?\bheld\b["']?\s*\.|\b(use|search_path|schema)\b[^;]*\bheld\b""", re.I)


class HeldDataError(Exception):
    """Something that would be published asked for data that may not be."""


@cache
def held_sources():
    """The ``source`` values of data that may not be published now."""
    return frozenset(source for entry in CONSENT_NEEDED if entry_is_held(entry) for source in entry.sources)


def entry_is_held(entry):
    return any(held.is_held(*dataset.split("/")) for dataset in entry.datasets)


def unsettled(needed=CONSENT_NEEDED, datasets=None, consents=None):
    """What is wrong between CONSENT_NEEDED, sources.yaml and consents.yaml, in words. Empty if nothing."""
    datasets = held.held_datasets() if datasets is None else datasets
    agreed = {
        dataset
        for consent in (held.consents() if consents is None else consents)
        for dataset in consent["datasets"]
    }
    listed = {dataset for entry in needed for dataset in entry.datasets}
    return [
        f"{dataset} needs its publisher's consent, but is not marked held and no consent is on record"
        for dataset in sorted(listed - datasets - agreed)
    ] + [f"{dataset} is held, but not in CONSENT_NEEDED" for dataset in sorted(datasets - listed)]


def check(con, tables):
    """Stop before anything is written if data that is held could get out."""
    problems = unsettled()
    if "core.load_log" in tables:
        loaded = con.execute("SELECT DISTINCT source FROM core.load_log ORDER BY source").fetchall()
        problems += [
            f"{source} is held, but was loaded into the published tables: run its loader again"
            for (source,) in loaded
            if source in held_sources()
        ]
    if problems:
        raise SystemExit("Nothing was exported.\n" + "\n".join(problems))


def refuse(source):
    """An error if a source is held, for whoever is about to cite it."""
    if source in held_sources():
        raise HeldDataError(f"{source} is held until its publisher agrees: it cannot be shown")


class Guarded:
    """A database connection that runs any query but one on schema held."""

    def __init__(self, con):
        self._con = con

    def execute(self, query, parameters=None):
        if READS_HELD.search(COMMENTS.sub(" ", query)):
            raise HeldDataError(f"this query reads held data: {' '.join(query.split())[:200]}")
        return self._con.execute(query, parameters)

    def close(self):
        self._con.close()


def about_held():
    """What is held, for the About page: whose it is, and what we wait for. No figure, and nothing from the data."""
    return [
        {
            "name": entry.what,
            "publisher": entry.publisher,
            "level": entry.level,
            "needs": entry.needs,
            "terms_url": LICENCES[entry.licence].url,
        }
        for entry in CONSENT_NEEDED
        if entry_is_held(entry)
    ] or None


def about_consents():
    """The consents on record, for the About page to cite."""
    return [
        {
            "publisher": consent["publisher"],
            "date": consent["date"].isoformat(),
            "given_by": consent["given_by"],
            "covers": consent["covers"],
            "url": consent["record"] if str(consent["record"]).startswith("http") else None,
        }
        for consent in held.consents()
    ] or None
