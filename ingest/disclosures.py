"""What office-holders disclose: declarations to the federal ethics commissioner, and the travel,
meal and hospitality expenses of Ontario's ministers, their staff and senior public servants.
"""

import json
import re
from datetime import date, datetime

from ingest.common import raw_files, replace_source
from ingest.legislatures import _as_parquet, _html, _save_raw
from ingest.parsed import parsed_dicts

ETHICS, ONTARIO_EXPENSES = "disclosures.federal_ethics", "disclosures.ontario_expenses"

# Kinds of declaration as the registry labels them -> kind in core.ethics_disclosures. The others
# (assets, debts, outside activities, summaries of them) are about private finances and families and
# stay in raw.federal_ethics_declarations.
ETHICS_KINDS = {
    "Gifts (Act)": "gift",
    "Gifts (Code)": "gift",
    "Forfeited Gifts (Act)": "gift",
    "Sponsored Travel": "sponsored_travel",
    "Travel": "travel",
    "Recusal": "recusal",
    "Agreed Compliance Measures": "agreed_measure",
    "Compliance Measures": "agreed_measure",
    "Compliance Order": "order",
    "Public Notice of Administrative Monetary Penalty": "penalty",
    "Examination Report": "report",
    "Exemptions, Reductions, Waivers": "exemption",
}
LONG_DATE = re.compile(r"[A-Z][a-z]+ \d{1,2}, \d{4}")
# Office-holders' flights are described in one text: "Date: 2026/05/29 Accepted from: Rio Tinto Circumstances: ..."
FLIGHT_DATE = re.compile(r"Date:\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})")
FLIGHT_GIVER = re.compile(r"(?:Accepted from|Source|Offered by)\s*:?\s*(.+?)\s*Circumstances?:")
PENALTY = re.compile(r"Amount of the penalty\s*\$\s*([\d,]+(?:\.\d\d)?)")


def _clean(text):
    # The registry's text has zero-width spaces and soft hyphens in it.
    return " ".join(re.sub("[\u200b\u00ad]", "", text or "").split()) or None


def _spaced(element):
    """An element's text with a space where the page starts a new line, without its "Show more" button."""
    return (_clean(" ".join(element.itertext())) or "").removesuffix("Show more").strip() or None


def _dates(text):
    return [datetime.strptime(found, "%B %d, %Y").date() for found in LONG_DATE.findall(text or "")]


DECLARATION_COLUMNS = {
    **dict.fromkeys(
        ("declaration_id", "title", "label", "status", "person_name", "role", "rules", "fields"), str
    ),
    "disclosed_date": date,
    "source_file": str,
}


def declarations(path):
    """The declarations on one saved page of the registry's search."""
    page = _html(path)
    for card in page.xpath("//div[contains(concat(' ', @class, ' '), ' card ')]"):
        link = card.xpath(".//a[contains(@href, 'declarationId=')]")
        if not link:
            continue
        fields = {
            _clean(term.text_content()): _spaced(term.getnext())
            for term in card.xpath(".//dt")
            if term.getnext() is not None
        }
        who = card.xpath(".//div[contains(@class, 'card-body-title')]")
        name, _, role = (_clean(who[0].text_content()) or "").partition(" · ") if who else ("", "", "")
        foot = card.xpath(".//div[contains(@class, 'card-footer')]")
        # The last badge is the kind. One before it says that a later declaration replaced this one.
        badges = [_clean(badge.text_content()) for badge in card.xpath(".//span[contains(@class, 'badge')]")]
        rules = "Code" if "Conflict of Interest Code" in card.text_content() else "Act"
        yield {
            "declaration_id": link[0].get("href").partition("declarationId=")[2],
            "title": _clean(link[0].text_content()),
            "label": badges[-1] if badges else None,
            "status": badges[0] if len(badges) > 1 else None,
            "person_name": name or None,
            "role": role or None,
            "rules": rules,
            "fields": json.dumps(fields, ensure_ascii=False),
            "disclosed_date": next(iter(_dates(foot[0].text_content())), None) if foot else None,
            "source_file": f"{path.parent.name}/{path.name}",
        }


def _field(fields, *beginnings):
    return next((v for k, v in fields.items() if k and k.lower().startswith(beginnings)), None)


def disclosure(row):
    """A row of core.ethics_disclosures from a declaration, or None for a kind that stays in raw."""
    kind = ETHICS_KINDS.get(row["label"])
    if not kind:
        return None
    fields = json.loads(row["fields"])
    text = _field(fields, "description", "nature", "purpose")
    circumstance = _field(fields, "circumstance")
    dates = _dates(_field(fields, "gift received", "dates"))
    giver = _field(fields, "source", "sponsor")
    if kind == "travel":
        dates = [date(*map(int, found)) for found in FLIGHT_DATE.findall(text or "")]
        giver = next(iter(FLIGHT_GIVER.findall(text or "")), None)
    penalty = PENALTY.search(text or "") if kind == "penalty" else None
    return {
        **{
            key: row[key]
            for key in ("declaration_id", "person_name", "role", "rules", "status", "disclosed_date")
        },
        "level": "federal",
        "kind": kind,
        "counterpart": giver,
        "description": "; ".join(filter(None, (text, circumstance))) or None,
        "place": _field(fields, "destination"),
        "value": penalty and penalty[1].replace(",", ""),
        "forfeited": row["label"].startswith("Forfeited") if kind == "gift" else None,
        "start_date": min(dates, default=None),
        "end_date": max(dates, default=None),
        "source_file": row["source_file"],
    }


def load_federal_ethics(con):
    """Gifts, sponsored travel, recusals, orders and penalties in the federal ethics registry."""
    rows = parsed_dicts(raw_files("ethics_registry", ".", "*/*.html"), declarations, DECLARATION_COLUMNS)
    # By kind, then page: which of two copies of a declaration is kept depends on it.
    rows.sort(key=lambda row: row["source_file"].split("/"))
    if not rows:
        print("note    disclosures.federal_ethics: no files, skipped")
        return
    # A declaration can be on two pages, if one was added while they were read, and a forfeited
    # gift is also listed among all gifts. The forfeited listing says more, so it is kept.
    rows.sort(key=lambda row: not (row["label"] or "").startswith("Forfeited"))
    rows = list({row["declaration_id"]: row for row in reversed(rows)}.values())
    unlabelled = sum(1 for row in rows if not row["label"])
    if unlabelled:
        raise ValueError(f"{unlabelled} declarations without a kind: the page layout has changed")
    _save_raw(con, "federal_ethics_declarations", sorted(rows, key=lambda row: row["declaration_id"]))
    with _as_parquet([item for row in rows if (item := disclosure(row))]) as parquet:
        replace_source(
            con,
            "core.ethics_disclosures",
            ETHICS,
            f"SELECT * REPLACE (CAST(value AS DECIMAL(18, 2)) AS value) FROM {parquet}",
        )


# The columns of the table on ontario.ca, in order (its script names them).
CLAIM_COLUMNS = [
    "person_name", "title", "staff_type", "ministry", "purpose", "start_date", "end_date", "destination",
    "attendees", "other_attendees", "air_fare", "other_transport", "accommodation", "meals", "incidentals",
    "travel_subtotal", "hospitality", "other_expenses", "total", "month",
]  # fmt: skip


def load_ontario_expenses(con):
    """Travel, meal and hospitality claims of Ontario ministers, their staff and senior officials."""
    files = raw_files("ontario_expenses", "claims", "*.json")
    if not files:
        print("note    disclosures.ontario_expenses: no files, skipped")
        return
    rows = []
    for path in files:
        for claim in json.loads(path.read_text(encoding="utf-8-sig"))["aaData"]:
            named = dict(zip(CLAIM_COLUMNS, claim, strict=True))
            rows.append({**named, "fiscal_year": int(path.stem), "source_file": path.name})
    money = CLAIM_COLUMNS[10:19]
    amounts = ", ".join(
        f"coalesce(try_cast(replace({column}, ',', '') AS DECIMAL(18, 2)), 0) AS {column}" for column in money
    )
    with _as_parquet(rows) as parquet:
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.ontario_expense_claims AS
            SELECT * REPLACE (try_cast(start_date AS DATE) AS start_date,
                try_cast(end_date AS DATE) AS end_date, {amounts})
            FROM {parquet}
        """)
    replace_source(
        con,
        "core.expenses",
        ONTARIO_EXPENSES,
        """
        WITH parts AS (
            UNPIVOT raw.ontario_expense_claims ON travel_subtotal, hospitality, other_expenses
            INTO NAME part VALUE amount
        )
        SELECT 'ontario' AS level, person_name,
            -- The Premier's title is "Minister" too.
            CASE WHEN title = 'Parliamentary Assistant' THEN 'parliamentary_assistant'
                WHEN staff_type = 'Public servants' THEN 'official'
                WHEN title = 'Staff to Minister' THEN 'staff'
                WHEN title = 'Minister' THEN 'minister' ELSE 'other' END AS role,
            title, ministry AS organization, start_date AS period_start,
            -- A few claims have an end years after the start, or before it: typing errors at the source.
            CASE WHEN end_date BETWEEN start_date AND start_date + INTERVAL 1 YEAR THEN end_date
                ELSE start_date END AS period_end,
            CASE part WHEN 'travel_subtotal' THEN 'travel' WHEN 'hospitality' THEN 'hospitality'
                ELSE 'other' END AS category,
            purpose AS description, amount, source_file
        FROM parts WHERE amount <> 0
        """,
    )


LOADERS = {"federal_ethics": load_federal_ethics, "ontario_expenses": load_ontario_expenses}
