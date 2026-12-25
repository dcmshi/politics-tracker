"""Public Accounts of Canada as data: who was paid, and spending by type since 2002-03.

Yearly CSV files from the Open Government portal. The columns change over the
years (2010, 2019, 2022 and 2026), but a column keeps its name, so the files are
read by column name. From 2022 on, most files hold both languages.
"""

import csv
import re
from decimal import Decimal

from ingest.common import first_match, raw_files, replace_source
from ingest.legislatures import _save_raw
from ingest.names import name_kind, stated_name, without_markup

PORTAL = "canada_open_data"

FISCAL_YEAR = "Fscl-yr_Ex-fin"
PORTFOLIO = "Min-portfolio_Portefeuille-min_eng"
DEPARTMENT = "Dept-name_Nom-min_eng"
AMOUNT = "Aggregate-payments_Versements-totalisant"

# In the 2026 files some Windows punctuation was saved as unprintable characters.
PUNCTUATION = {code: bytes([code]).decode("cp1252", "ignore") for code in range(0x80, 0xA0)}

# Payees under $100,000 are not named. Their total is one line, worded in many
# ways, some misspelled: "Transfer payments under $100,000 (12 recipients)", "Service paymentsunder
# $100,000 (5 payees)", "Service paiements under 100,000 $".
UNNAMED = re.compile(r"pa[iy]e?ments? ?(und?er|less than) \$?\W?\d", re.I)
UNNAMED_PAYEES = "Accounts under $100,000"  # as in Ontario's payments

# Government-wide standard objects, in their official order: columns 1 to 12.
STANDARD_OBJECTS = [
    "Personnel",
    "Transportation and communications",
    "Information",
    "Professional and special services",
    "Rentals",
    "Repair and maintenance",
    "Utilities, materials and supplies",
    "Acquisition of land, buildings and works",
    "Acquisition of machinery and equipment",
    "Transfer payments",
    "Public debt charges",
    "Other subsidies and payments",
]
REVENUES = {
    "External revenues": "External-revenues_Revenus-externes",
    "Internal revenues": "Internal-revenues_Revenus-internes",
}

INFOBASE_START = 2011  # the first fiscal year of federal.infobase_object

PERIOD = """'federal' AS level, fiscal_year,
    make_date(left(fiscal_year, 4)::INTEGER, 4, 1) AS period_start,
    make_date(left(fiscal_year, 4)::INTEGER + 1, 3, 31) AS period_end"""


def _files(name):
    """[(file name, rows as dicts)] of one dataset, a file per year."""
    files = raw_files(PORTAL, f"public_accounts_{name}", "*.csv")
    if not files:
        print(f"note    public_accounts.{name}: no files, skipped")
    for path in files:
        text = path.read_text(encoding="utf-8-sig").translate(PUNCTUATION)
        yield path.name, list(csv.DictReader(text.splitlines(keepends=True)))


def _text(row, column):
    return " ".join(without_markup(row.get(column) or "").split()) or None


def _number(text):
    """A printed amount in exact cents; most are whole dollars. Blank is 0."""
    return Decimal((text or "").replace(",", "").strip() or 0).quantize(Decimal("0.01"))


def _year_label(published):
    """'2002/2003' -> '2002-03'."""
    start, end = published.split("/")
    return f"{start}-{end[2:]}"


def _load_payees(con, name, payment_type, type_column, payee_column, place_columns):
    """Load one of the two datasets that name payees into raw.* and core.payments.

    Since 2009-10 each type also has a line without a payee or a payment, holding
    the type's total. Those are left out: the payments add up to them. A few
    payments have no payee, or only a French one.
    """
    french_column = payee_column.replace("_eng", "_fra")
    rows = [
        {
            "fiscal_year": _year_label(row[FISCAL_YEAR]),
            "portfolio": _text(row, PORTFOLIO),
            "organization": _text(row, DEPARTMENT),
            "program": _text(row, type_column),
            "payee": payee,
            "is_unnamed_total": bool(UNNAMED.search(payee or "")),
            **{place: _text(row, column) for place, column in place_columns.items()},
            "amount": _number(row[AMOUNT]),
            "source_file": file_name,
        }
        for file_name, year_rows in _files(name)
        for row in year_rows
        if (payee := _text(row, payee_column) or _text(row, french_column)) or _number(row[AMOUNT])
    ]
    if not rows:
        return
    _save_raw(con, f"federal_{name}", rows)
    replace_source(
        con,
        "core.payments",
        f"public_accounts.{name}",
        f"""
        SELECT {PERIOD}, organization, program,
            CASE WHEN is_unnamed_total THEN '{UNNAMED_PAYEES}' ELSE {stated_name("payee")} END AS payee,
            {name_kind("payee")} AS payee_name_kind,
            '{payment_type}' AS payment_type, amount, source_file
        FROM raw.federal_{name}
    """,
    )


def load_transfer_payments(con):
    """Grants, contributions and transfers, by program and recipient, 2002-03 on.

    Amounts are what was paid in the year (core.grants holds what was agreed to,
    over several years). Until 2008-09 only recipients of $100,000 or more are
    listed, so those years are short of the total; since 2009-10 each program also
    has a line for all smaller payments. Until 2017-18 the place is part of the name.
    """
    _load_payees(
        con,
        "transfer_payments",
        "transfer",
        "Rcpt-class_Cat-bnfcrs_eng",
        "Rcpt-nm-locn_Nm-lieu-bnfcrs_eng",
        {"city": "City_Ville_eng", "province": "Prov-Terr_eng", "country": "Country_Pays_eng"},
    )


def load_professional_services(con):
    """Payments for professional and special services, by type and supplier, 2002-03 on.

    The same limits by year as load_transfer_payments. Some suppliers are other
    departments. The place is part of the name until 2024-25.
    """
    _load_payees(
        con,
        "professional_services",
        "vendor",
        "Rpt-obj_Art-rppt_eng",
        "Contractor-details_Details-entrepr_eng",
        {
            "city": "Contractor-city_Ville-entrepr_eng",
            "province": "Contractor-province_Province-entrepr_eng",
            "country": "Contractor-country_Pays-entrepr_eng",
        },
    )


def load_standard_objects(con):
    """Spending of each department by type (standard object), 2002-03 on.

    From 2011-12 these are the figures of federal.infobase_object, to the thousand
    dollars, so core takes only the years before that. As there, the revenues a
    department earns are negative; the files print them as positive from 2016-17.
    """
    rows = []
    for file_name, year_rows in _files("standard_objects"):
        printed = sum(_number(row[column]) for row in year_rows for column in REVENUES.values())
        signs = dict.fromkeys(REVENUES.values(), -1 if printed > 0 else 1)
        columns = {
            **{name: f"Std-obj{n}_Art-crnt{n}" for n, name in enumerate(STANDARD_OBJECTS, 1)},
            **REVENUES,
        }
        rows += [
            {
                "fiscal_year": _year_label(row[FISCAL_YEAR]),
                "portfolio": _text(row, PORTFOLIO),
                "organization": _text(row, DEPARTMENT),
                "category": category,
                "amount": _number(row[column]) * signs.get(column, 1) * _unit(row),
                "source_file": file_name,
            }
            for row in year_rows
            for category, column in columns.items()
            if _number(row[column])
        ]
    if not rows:
        return
    _save_raw(con, "federal_standard_objects", rows)
    replace_source(
        con,
        "core.spending",
        "public_accounts.standard_objects",
        f"""
        SELECT {PERIOD}, 'year' AS grain, organization, category, 'actual' AS measure, amount, source_file
        FROM raw.federal_standard_objects WHERE left(fiscal_year, 4)::INTEGER < {INFOBASE_START}
    """,
    )


def _unit(row):
    """What the figures are multiplied by, published as 'x1000'."""
    return int(first_match(r"(?<=x)\d+", row["Amt-units_Mnt-unite"]))


def load_transfers_by_province(con):
    """Major transfers by province, 2004-05 on, kept in raw only.

    The same dollars as the large programs in transfer_payments, plus benefits paid
    through Employment Insurance and the tax system, which no other federal source
    in core.spending has; adding them there would mix two ways of counting. Lines
    without a province are adjustments. Each file repeats the year before for
    comparison, sometimes restated; that column is left out.
    """
    rows = []
    for file_name, year_rows in _files("transfers_by_province"):
        year = next(column for column in year_rows[0] if re.fullmatch(r"\d{4}/\d{4}", column))
        rows += [
            {
                "fiscal_year": _year_label(year),
                "province": _text(row, "Prov-Terr_eng"),
                "adjustment": _text(row, "Adjusts_Rajusts_eng"),
                "transfer": _text(row, "Type-detail_eng"),
                "amount": _number(row[year]) * _unit(row),
                "source_file": file_name,
            }
            for row in year_rows
            if row[year]
        ]
    if rows:
        _save_raw(con, "federal_transfers_by_province", rows)


LOADERS = {
    "transfer_payments": load_transfer_payments,
    "professional_services": load_professional_services,
    "standard_objects": load_standard_objects,
    "transfers_by_province": load_transfers_by_province,
}
