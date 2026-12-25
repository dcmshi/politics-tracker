"""Which reports an auditor general has published, by title and date: a list, not their contents.

The PDFs hold findings, which are read by the analysis step and loaded by ingest/analysis.py. Until a
report is read, the site can still say that it exists. Titles and dates are those the auditor's own
page gives, as noted by the spider that saved the file.
"""

import re
from datetime import date

from analysis.inventory import pull_records, standard_date
from ingest import common
from ingest.common import raw_files
from ingest.toronto import table_from_rows

# Folder under data/raw/reports -> (government, who wrote it). One whose list a page shows; describe
# another in export/sources.py when it is added here.
AUDITORS = {"toronto_auditor_general": ("toronto", "Auditor General of Toronto")}
COLUMNS = {
    "level": "VARCHAR",
    "publisher": "VARCHAR",
    "title": "VARCHAR",
    "part": "VARCHAR",
    "is_main": "BOOLEAN",
    "published": "DATE",
    "url": "VARCHAR",
    "source_file": "VARCHAR",
}


def plain(text):
    return re.sub(r"\s+", " ", text or "").strip() or None


def load_auditor_reports(con):
    """raw.auditor_reports: one row per saved file of an auditor general.

    ``part`` is the words of the link, such as "Attachment 1" or a covering letter. ``is_main`` marks
    the report itself. ``published`` is NULL where the page gives no day.
    """
    records = pull_records(common.RAW_DIR, ["reports"])
    rows = []
    for folder, (level, publisher) in AUDITORS.items():
        for path in raw_files("reports", folder):
            record = records.get(path.relative_to(common.RAW_DIR).as_posix())
            if not record or not plain(record.get("title")):
                continue
            part = plain(record.get("link_text"))
            day = standard_date(record.get("date"))
            rows.append(
                [
                    level,
                    publisher,
                    plain(record["title"]),
                    part,
                    part is None or bool(re.search(r"full report", part, re.I)),
                    date.fromisoformat(day) if day else None,
                    record["url"],
                    path.name,
                ]
            )
    if not rows:
        print("note    reports.auditor_reports: no saved reports, skipped")
        return
    table_from_rows(con, "raw.auditor_reports", COLUMNS, rows)


LOADERS = {"auditor_reports": load_auditor_reports}
