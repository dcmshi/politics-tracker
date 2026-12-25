"""Which data is held: fetched and loaded for our own analysis, and never published.

Some publishers' terms of use ask for written consent before their data is reused. Two files say
where each stands, and everything else asks this module:

    sources.yaml    ``held: true`` on a spider, or on one of its datasets or sites
    consents.yaml   the written consents on record

To publish data that was held, record the consent, then set ``held: false``. One without the other
changes nothing: ``held: false`` with no consent on record still means held.

A dataset is written "<spider>/<name>", or "<spider>" for all that a spider fetches.
"""

from datetime import date
from functools import cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

# What a record in consents.yaml must say. "given_by" is an office or a role, never a person's name.
CONSENT_FIELDS = {"publisher", "datasets", "date", "given_by", "record", "covers"}


def read(name):
    return yaml.safe_load((ROOT / name).read_text(encoding="utf-8")) or {}


def marks(sources):
    """{dataset: whether it is marked held}, for those of sources.yaml that carry the option."""
    found = {}
    for spider, section in sources.items():
        if "held" in section:
            found[spider] = section["held"]
        for entries in section.values():
            for entry in entries if isinstance(entries, list) else ():
                if isinstance(entry, dict) and "held" in entry:
                    found[f"{spider}/{entry['name']}"] = entry["held"]
    return found


def checked(consents):
    """The records of consents.yaml, or an error for one that does not say all it must."""
    for consent in consents:
        missing = CONSENT_FIELDS - {field for field, value in consent.items() if value}
        if missing or not isinstance(consent["date"], date):
            raise ValueError(f"consents.yaml: {consent} needs {', '.join(sorted(missing)) or 'a date'}")
    return consents


def held_in(sources, consents):
    """The datasets that may not be published."""
    allowed = {dataset for consent in checked(consents) for dataset in consent["datasets"]}
    return {dataset for dataset, held in marks(sources).items() if held or dataset not in allowed}


@cache
def consents():
    return checked(read("consents.yaml").get("consents") or [])


@cache
def held_datasets():
    return frozenset(held_in(read("sources.yaml"), consents()))


def is_held(spider, name=None):
    """Whether a dataset is held, by its own mark or its spider's. A yearly one has a folder per year."""
    return spider in held_datasets() or f"{spider}/{str(name).split('/')[0]}" in held_datasets()
