"""What a language model read in published documents, from data/extracted/documents/.

The package analysis/ writes those files, and has checked that every quote is on its page. The
records go to tables of their own and are never part of a spending total: see schema.sql.
"""

import json
import tempfile
from decimal import Decimal
from pathlib import Path

from ingest.common import EXTRACTED, raw_files, replace_source, sql_path
from tracker_scrapers.held import is_held

BASIS = "model_read"
# The other units (positions, count, percent) are not dollars, so they give no amount in dollars.
UNITS = {"dollars": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}

# A row of a variance report holds three amounts.
ROW_KINDS = {"budget": "planned", "actual": "actual", "variance": "change"}

ROW_CATEGORIES = {
    "gross_expenditure": "spending",
    "net_expenditure": "spending",
    "capital_expenditure": "spending",
    "revenue": "revenue",
}

DOCUMENTS = {
    "level": "VARCHAR",
    "document_id": "VARCHAR",
    "family": "VARCHAR",
    "document_type": "VARCHAR",
    "publisher": "VARCHAR",
    "title": "VARCHAR",
    "published": "VARCHAR",
    "url": "VARCHAR",
    "pages": "INTEGER",
    "pages_not_read": "INTEGER",
    "pages_in_doubt": "INTEGER",
    "pages_repeated": "INTEGER",
    "audit_type": "VARCHAR",
    "period_audited": "VARCHAR",
    "rating": "VARCHAR",
    "about": "VARCHAR",
    "sign_convention": "VARCHAR",
    "summary": "VARCHAR",
    "money_effect": "VARCHAR",
    "sections": "INTEGER",
    "records": "INTEGER",
    "rejected": "INTEGER",
    "amounts_printed": "INTEGER",
    "amounts_missing": "INTEGER",
    "models": "VARCHAR",
    "prompt_version": "VARCHAR",
    "format": "VARCHAR",
    "read_at": "TIMESTAMP",
    "source_file": "VARCHAR",
}
SECTIONS = {
    "level": "VARCHAR",
    "document_id": "VARCHAR",
    "position": "INTEGER",
    "heading": "VARCHAR",
    "heading_from": "VARCHAR",
    "first_page": "INTEGER",
    "last_page": "INTEGER",
    "summary": "VARCHAR",
    "model": "VARCHAR",
    "basis": "VARCHAR",
    "source_file": "VARCHAR",
}
RECORD = {
    "level": "VARCHAR",
    "document_id": "VARCHAR",
    "organization": "VARCHAR",
    "program": "VARCHAR",
    "kind": "VARCHAR",
    "period": "VARCHAR",
    "amount": "DECIMAL(18, 2)",
    "amount_printed": "DOUBLE",
    "unit": "VARCHAR",
    "page": "INTEGER",
    "quote": "VARCHAR",
    "model": "VARCHAR",
    "in_doubt": "BOOLEAN",
    "basis": "VARCHAR",
    "source_file": "VARCHAR",
}
FINDINGS = {
    **RECORD,
    "number": "VARCHAR",
    "finding": "VARCHAR",
    "sector": "VARCHAR",
    "seriousness": "VARCHAR",
    "seriousness_from": "VARCHAR",
    "seriousness_basis": "VARCHAR",
    "answer": "VARCHAR",
    "response": "VARCHAR",
    "target_date": "VARCHAR",
    "status": "VARCHAR",
    "status_from": "VARCHAR",
    "follows_up": "VARCHAR",
    "amount_kind": "VARCHAR",
}
FIGURES = {
    **RECORD,
    "person": "VARCHAR",
    "district": "VARCHAR",
    "section": "VARCHAR",
    "label": "VARCHAR",
    "measure": "VARCHAR",
    "note": "VARCHAR",
    "category": "VARCHAR",
    "is_total": "BOOLEAN",
    "reference": "VARCHAR",
    "direction": "VARCHAR",
    "event": "VARCHAR",
    "paid_by": "VARCHAR",
}
# The amounts of a capital project, in dollars; the quote has them as printed.
PROJECT_AMOUNTS = ("year_budget", "year_spent", "year_projected", "total_budget", "total_spent")
PROJECTS = {
    **{
        name: kind
        for name, kind in RECORD.items()
        if name not in ("kind", "period", "amount", "amount_printed")
    },
    "project": "VARCHAR",
    "reference": "VARCHAR",
    "category": "VARCHAR",
    "is_total": "BOOLEAN",
    **dict.fromkeys(PROJECT_AMOUNTS, "DECIMAL(18, 2)"),
    "status": "VARCHAR",
    "delay_reason": "VARCHAR",
    "period_end": "VARCHAR",
}


def results():
    """Every finished result, as (document id, content). Documents in review are not among them,
    nor those of a publisher that has withdrawn its consent."""
    for path in raw_files(EXTRACTED, "documents", "*/*.json"):
        content = json.loads(path.read_text(encoding="utf-8"))
        if is_held(*content["source_file"].split("/")[:2]):
            continue
        yield f"{content['family']}/{path.stem}", content


def in_dollars(printed, unit):
    """The amount in dollars, or None if the document did not say what the number counts."""
    if printed is None or unit not in UNITS:
        return None
    return (Decimal(str(printed)) * UNITS[unit]).quantize(Decimal("0.01"))


def record(document_id, content, item, **values):
    printed = values.pop("amount_printed", item.get("amount"))
    return {
        **{name: item.get(name) for name in ("organization", "program", "kind", "period", "unit")},
        **{name: item[name] for name in ("page", "quote", "model", "in_doubt")},
        "level": content["level"],
        "document_id": document_id,
        "amount": in_dollars(printed, item.get("unit")),
        "amount_printed": printed,
        "basis": BASIS,
        "source_file": content["source_file"],
        **values,
    }


def figures_of_row(document_id, content, row):
    """The budget, actual and variance of one row, as figures of their own."""
    kinds = dict(ROW_KINDS)
    if row["basis"] == "year_end_projection":
        kinds["actual"] = "forecast"
    for name, kind in kinds.items():
        if row[name] is None:
            continue
        figure = record(
            document_id,
            content,
            row,
            amount_printed=row[name],
            kind=kind,
            label=row["measure"].replace("_", " "),
            measure=" ".join(filter(None, [name, row["basis"]])).replace("_", " "),
            period=row["period_end"] or content["period_end"],
            note=row["explanation"],
            category=ROW_CATEGORIES.get(row["measure"], "other"),
            is_total=row["is_total"],
            direction=row["direction"],
        )
        if row["measure"] == "positions":  # a number of jobs, not dollars
            figure["amount"] = None
        yield figure


def store(con, table, source, rows, columns):
    """Replace a table's rows, by way of a file: DuckDB reads many rows far faster than it takes them."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "rows.jsonl")
        with open(path, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        kinds = ", ".join(f"{name}: '{kind}'" for name, kind in columns.items())
        replace_source(
            con,
            table,
            source,
            f"SELECT * FROM read_json({sql_path(path)}, format = 'newline_delimited', columns = {{{kinds}}})",
        )


def load_documents(con):
    rows = [
        {
            "level": content["level"],
            "document_id": document_id,
            "family": content["family"],
            "document_type": content["type"],
            "publisher": content["publisher"],
            "title": content["title"],
            "published": content["date"],
            "url": content["url"],
            "pages": content["pages"],
            "pages_not_read": len(content["pages_not_read"]),
            "pages_in_doubt": len(content["numbers_in_doubt"]),
            "pages_repeated": len(content["pages_repeated"]),
            **content["facts"],
            "summary": content["summary"],
            "money_effect": content.get("money_effect"),
            "sections": len(content["sections"]),
            "records": sum(
                len(content.get(name, [])) for name in ("figures", "findings", "rows", "projects")
            ),
            "rejected": len(content["rejected"]),
            "amounts_printed": content["amounts_printed"],
            "amounts_missing": content["amounts_missing"],
            "models": ", ".join(content["usage"]["models"]),
            "prompt_version": content["recipe"]["prompt"],
            "format": content["format"],
            "read_at": content["made_at"],
            "source_file": content["source_file"],
        }
        for document_id, content in results()
    ]
    store(con, "core.document_reads", "analysis.documents", rows, DOCUMENTS)


def load_sections(con):
    rows = [
        {
            **section,
            "position": position,
            "level": content["level"],
            "document_id": document_id,
            "basis": BASIS,
            "source_file": content["source_file"],
        }
        for document_id, content in results()
        for position, section in enumerate(content["sections"], 1)
    ]
    store(con, "core.document_sections", "analysis.sections", rows, SECTIONS)


def load_findings(con):
    rows = [
        record(
            document_id,
            content,
            item,
            **{name: item[name] for name in FINDINGS if name not in RECORD},
        )
        for document_id, content in results()
        for item in content.get("findings", [])
    ]
    store(con, "core.document_findings", "analysis.findings", rows, FINDINGS)


def load_figures(con):
    rows = []
    for document_id, content in results():
        for item in content.get("figures", []):
            own = {name: item.get(name) for name in FIGURES if name not in RECORD}
            for entry in item["amounts"]:
                rows.append(
                    record(document_id, content, {**item, **entry}, **{**own, "measure": entry["measure"]})
                )
        for row in content.get("rows", []):
            rows += figures_of_row(document_id, content, row)
    store(con, "core.document_figures", "analysis.figures", rows, FIGURES)


def load_projects(con):
    rows = []
    for document_id, content in results():
        for item in content.get("projects", []):
            row = record(document_id, content, item)
            own = {name: item.get(name) for name in PROJECTS if name not in RECORD}
            own.update({name: in_dollars(item[name], item["unit"]) for name in PROJECT_AMOUNTS})
            own["period_end"] = content["period_end"]
            rows.append({name: value for name, value in {**row, **own}.items() if name in PROJECTS})
    store(con, "core.document_projects", "analysis.projects", rows, PROJECTS)


LOADERS = {
    "documents": load_documents,
    "sections": load_sections,
    "findings": load_findings,
    "figures": load_figures,
    "projects": load_projects,
}
