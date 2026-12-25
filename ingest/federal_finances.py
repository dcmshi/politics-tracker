"""Federal money outside the departments' own spending: tax breaks, votes asked of Parliament since
1994, Crown corporations, money written off or lost, and accounts of their own.

From the Public Accounts of Canada and the Estimates as data tables (Open Government portal), and
Finance Canada's report on tax expenditures. Everything goes to core.finances: each table counts in
its own way, so no two are added together, and none to core.spending.

Claims, court awards and goodwill payments name the people who were paid. Their names are not
loaded, not even into schema raw: only what was paid, by which organization and why.
"""

import csv
import re

import openpyxl

from ingest.common import first_match, input_folder, note_input, raw_files, replace_source, sql_path
from ingest.government_finances import FISCAL_PERIOD
from ingest.legislatures import _save_raw
from ingest.names import name_kind, stated_name
from ingest.public_accounts import DEPARTMENT, FISCAL_YEAR, PORTAL, _files, _number, _text, _year_label

# --- Tax expenditures -----------------------------------------------------------------

TAX_YEARS = re.compile(r"(?:19|20)\d\d")
# A dash is nothing; S is less than $500,000. X (withheld) and n.a. are unknown.
NO_AMOUNT = {"–": 0.0, "-": 0.0, "—": 0.0, "0": 0.0}


def tax_expenditure_rows(path):
    """One line per measure, tax and year of an edition, in millions of dollars.

    The last three years of each edition are projections: a report printed in 2026 has data for the
    tax years to 2023 at best.
    """
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for sheet in book:
        rows = sheet.iter_rows(values_only=True)
        header = next((row for row in rows if row and str(row[0]).strip().upper() == "MEASURE"), None)
        if header is None:
            continue
        names = [str(cell or "").strip().upper() for cell in header]
        years = {place: int(name) for place, name in enumerate(names) if TAX_YEARS.fullmatch(name)}
        for row in rows:
            record = {
                name.lower(): " ".join(str(cell or "").split())
                for name, cell in zip(names, row, strict=False)
                if name
            }
            if not record.get("measure"):
                continue
            for place, year in years.items():
                printed = str(row[place] if row[place] is not None else "").strip()
                number = re.fullmatch(r"-?[\d,.]+", printed.replace("–", "-")) and printed not in NO_AMOUNT
                yield {
                    "edition": 2000 + int(first_match(r"\d\d(?=-eng)", path.name)),
                    "measure": record["measure"],
                    "measure_group": record.get("group"),
                    "subject": record.get("subject"),
                    "category": record.get("category"),
                    "tax": record.get("tax"),
                    "details": record.get("details") or None,
                    "tax_year": year,
                    "is_projection": year >= max(years.values()) - 2,
                    "printed": printed or None,
                    "millions": float(printed.replace("–", "-").replace(",", ""))
                    if number
                    else NO_AMOUNT.get(printed),
                    "source_file": path.name,
                }


def load_tax_expenditures(con):
    """What each federal tax measure costs the government, by tax year, from the newest edition of each year.

    Each figure is worked out on its own, as if nothing else changed, so Finance Canada warns that they
    cannot be added up. That is why every row is an 'estimate', and the site must not total them. A
    measure with several taxes has a line for each, and one for their total: is_total marks that line,
    or the only one, so there is at most one per measure and year. (The total is the shortest of the
    lines that begin with "Total": the longer ones are for one tax.) A few measures have no total.
    """
    rows = [
        row
        for path in raw_files("reports", "federal_tax_expenditures", "*.xlsx")
        for row in tax_expenditure_rows(path)
    ]
    if not rows:
        print("note    federal_finances.tax_expenditures: no spreadsheets, skipped")
        return
    _save_raw(con, "federal_tax_expenditures", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.tax_expenditures",
        """
        WITH newest AS (
            SELECT *, count(*) OVER (PARTITION BY edition, tax_year, measure) AS lines,
                min_by(details, length(details)) FILTER (details ILIKE 'total%')
                    OVER (PARTITION BY edition, tax_year, measure) AS total_line
            FROM raw.federal_tax_expenditures QUALIFY edition = max(edition) OVER (PARTITION BY tax_year)
        )
        SELECT 'federal' AS level, tax_year::VARCHAR AS fiscal_year, make_date(tax_year, 1, 1) AS period_start,
            make_date(tax_year, 12, 31) AS period_end, 'year' AS grain, NULL AS organization,
            coalesce(measure_group, 'Tax expenditure') AS statement, measure AS item, details AS detail, 'flow' AS kind,
            CASE WHEN is_projection THEN 'planned' ELSE 'estimate' END AS measure,
            lines = 1 OR coalesce(details = total_line, false) AS is_total,
            millions * 1e6 AS amount, 'tax_expenditures' AS basis, source_file
        FROM newest WHERE millions IS NOT NULL
    """,
    )


# --- Tables of the Public Accounts ------------------------------------------------------


def _year_rows(name, labels):
    """Rows of a table that has a column per year, as one row per line and year.

    ``labels`` maps our column names to the file's.
    """
    for file_name, table in _files(name):
        for row in table:
            unit = int(first_match(r"\d+", row.get("Amt-units_Mnt-unite") or "x1"))
            for column, printed in row.items():
                if column and re.fullmatch(r"\d{4}/\d{4}", column) and (printed or "").strip():
                    yield {
                        "fiscal_year": _year_label(column),
                        **{ours: _text(row, theirs) for ours, theirs in labels.items()},
                        "amount": _number(printed) * unit,
                        "source_file": file_name,
                    }


CROWN_LABELS = {
    "organization": "Entity_Entite_eng",
    "line": "Section-lvl1_niv1_eng",
    "part": "Section-lvl2_niv2_eng",
    "sub_part": "Section-lvl3_niv3_eng",
}


def load_crown_corporations(con):
    """Results and balance sheets of every federal Crown corporation, 2005-06 on.

    "Enterprises" pay their own way (Canada Post, the Bank of Canada, port authorities); the others
    live mostly on money from Parliament (CBC, VIA Rail) and are already inside the government's own
    accounts. "Equity adjustments" and "Elimination adjustments" are the publisher's own lines.
    """
    rows = [
        {"kind_of_body": body, "statement": statement, **row}
        for body in ("enterprise", "crown")
        for statement, part in (("Results", "results"), ("Financial position", "position"))
        for row in _year_rows(f"{body}_{part}", CROWN_LABELS)
    ]
    if not rows:
        return
    _save_raw(con, "federal_crown_corporations", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.crown_corporations",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization,
            CASE kind_of_body WHEN 'enterprise' THEN 'Self-supporting Crown corporations: '
                ELSE 'Crown corporations that depend on Parliament: ' END || lower(statement) AS statement,
            line AS item, nullif(concat_ws(', ', part, sub_part), '') AS detail,
            CASE WHEN statement = 'Results' AND line <> 'Equity beginning of year' THEN 'flow' ELSE 'balance' END AS kind,
            'actual' AS measure, line IN ('Net income (loss)', 'Equity beginning of year') AS is_total, amount,
            'enterprise_results' AS basis, source_file
        FROM raw.federal_crown_corporations WHERE amount <> 0
    """,
    )


def load_employment_insurance(con):
    """The Employment Insurance account, 2006-07 on: premiums, benefits, administration, balance."""
    labels = {"line": "Type-detail_eng", "part": "Type-detail2_eng", "sub_part": "Type-detail3_eng"}
    rows = list(_year_rows("employment_insurance", labels))
    if not rows:
        return
    _save_raw(con, "federal_employment_insurance", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.employment_insurance",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, 'Employment Insurance Operating Account' AS statement,
            line AS item, part AS detail, CASE WHEN line LIKE 'Balance%' THEN 'balance' ELSE 'flow' END AS kind,
            'actual' AS measure, line LIKE 'Balance%' AS is_total, amount, 'employment_insurance' AS basis, source_file
        FROM raw.federal_employment_insurance
    """,
    )


def load_taxes_receivable(con):
    """Taxes owed to the government on 31 March and how long they have been owed, 2008-09 on.

    The allowance is what the government does not expect to collect; it is taken off the rest.
    """
    labels = {
        "category": "Category_Categorie_eng",
        "part": "Section-lvl1_niv1_eng",
        "age": "Section-lvl2_niv2_eng",
    }
    rows = list(_year_rows("taxes_receivable", labels))
    if not rows:
        return
    _save_raw(con, "federal_taxes_receivable", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.taxes_receivable",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, category AS statement, coalesce(age, part) AS item,
            part AS detail, 'balance' AS kind, 'actual' AS measure, false AS is_total,
            CASE WHEN age = 'Allowance' THEN -abs(amount) ELSE amount END AS amount, 'taxes_receivable' AS basis, source_file
        FROM raw.federal_taxes_receivable WHERE category = 'Taxes receivable'
    """,
    )


def load_debt_charges(con):
    """Interest and principal of every federal bond and other debt, 2015-16 on.

    core.finances has the interest by kind of debt. The principal of each bond stays in raw.
    """
    rows = [
        {
            "fiscal_year": f"{row[FISCAL_YEAR][:5]}{row[FISCAL_YEAR][7:]}",
            "debt_type": _text(row, "Debt-type1_Type1-dette_eng"),
            "debt_part": _text(row, "Debt-type2_Type2-dette_eng"),
            "debt": _text(row, "Debt_Dette_eng"),
            "adjustment": _text(row, "Adjustments_Redressments_eng"),
            "currency": _text(row, "Currency_Devise"),
            "interest_rate": _text(row, "Interest-rate_Taux-interet"),
            "principal": _number(row["Principal-amt_Mnt-capital"]),
            "interest": _number(row["Interest-amt_Mnt-interet"]),
            "source_file": file_name,
        }
        for file_name, table in _files("debt_charges")
        for row in table
    ]
    if not rows:
        return
    _save_raw(con, "federal_debt_charges", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.debt_charges",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, 'Public debt charges by kind of debt' AS statement,
            -- one kind was renamed when swaps were added to it
            CASE WHEN debt_type LIKE 'Unmatured%' THEN 'Unmatured debt' ELSE debt_type END AS item, debt_part AS detail,
            'flow' AS kind, 'actual' AS measure, false AS is_total, sum(interest) AS amount,
            'audited_accounts' AS basis, source_file
        FROM raw.federal_debt_charges GROUP BY ALL
    """,
    )


def load_money_given_up(con):
    """Debts written off, forgiven or waived, 2008-09 on, by organization and law.

    An amount is approved by the minister, by Parliament or by the Governor in Council; a row holds one
    of the three. A write-off ends the effort to collect, not the debt. The largest part is taxes.
    Remissions of taxes and fees by order (raw.federal_remissions, 2012-13 on) overlap with the
    "Remission" rows here and hold tariff relief besides, so they stay in raw.
    """
    rows = [
        {
            "fiscal_year": _year_label(row[FISCAL_YEAR]),
            "organization": _text(row, DEPARTMENT),
            "legislation": _text(row, "Legislation_eng"),
            "action": re.sub(r"^[A-D] - ", "", _text(row, "Approv-code_Code-approb_eng") or ""),
            "number": sum(
                int(_number(row[column])) for column in row if column and column.startswith("Nbr-")
            ),
            "amount": sum(_number(row[column]) for column in row if column and column.startswith("Amt-")),
            "source_file": file_name,
        }
        for file_name, table in _files("debts_written_off")
        for row in table
    ]
    if rows:
        _save_raw(con, "federal_debts_written_off", rows)
        replace_source(
            con,
            "core.finances",
            "federal_finances.debts_written_off",
            f"""
            SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization, 'Debts written off or forgiven' AS statement,
                action AS item, legislation AS detail, 'flow' AS kind, 'actual' AS measure, false AS is_total,
                sum(amount) AS amount, 'money_given_up' AS basis, source_file
            FROM raw.federal_debts_written_off GROUP BY ALL
        """,
        )
    remissions = [
        {
            "fiscal_year": _year_label(row[FISCAL_YEAR]),
            "organization": _text(row, DEPARTMENT),
            "legislation": _text(row, "Legislation_eng"),
            "order_number": _text(row, "PC-nbr_No-CP_eng"),
            "order_date": _text(row, "Order-date_Date-decret"),
            "description": _text(row, "Remission-order_Ordonnance-remise_eng"),
            "amount": _number(row["Amt-grnt-remission_Mnt-accorde-remise"]),
            "source_file": file_name,
        }
        for file_name, table in _files("remissions")
        for row in table
    ]
    if remissions:
        _save_raw(con, "federal_remissions", remissions)


LOSS_AMOUNTS = {
    "Loss": "Loss-amt_Mnt-pertes",
    "Recovered in the year": "Loss-amt-recvrd_Mnt-pertes-recouvre",
    "Not expected to be recovered": "Loss-recvry-not-expctd_Perte-recvrmt-non-prevu",
    "Expected to be recovered": "Loss-recvry-expctd_Perte-recvrmt-prevu",
}


def load_losses(con):
    """Public money and property lost to theft, fraud, damage and accident, 2005-06 on, by organization.

    A loss is listed again every year until it is settled. core.finances has each loss in the year it
    was reported only, or the same loss would count many times; raw.federal_losses has all rows. The
    Canada Revenue Agency's rows for cases before the courts are its estimate, not a proven loss.
    """
    rows = [
        {
            "fiscal_year": _year_label(row[FISCAL_YEAR]),
            "reported_in": _year_label(earlier)
            if (earlier := _text(row, "Yr-loss-rptd_Ex-fin-perte-rppt"))
            else None,
            "loss_id": _text(row, "Loss-ID_ID-perte"),
            "organization": _text(row, DEPARTMENT),
            "loss_type": _text(row, "Loss-type_Type-perte_eng"),
            "incident_type": _text(row, "Incdt-type_Type-incdt_eng"),
            "description": _text(row, "Incdnt-desc_Desc-incdnt_eng"),
            "number": int(_number(row["Loss-nbr_No-pertes"])),
            **{name: _number(row[column]) for name, column in LOSS_AMOUNTS.items()},
            "source_file": file_name,
        }
        for file_name, table in _files("losses")
        for row in table
    ]
    if not rows:
        return
    _save_raw(con, "federal_losses", rows)
    columns = ", ".join(f'"{name}"' for name in LOSS_AMOUNTS)
    replace_source(
        con,
        "core.finances",
        "federal_finances.losses",
        f"""
        WITH lost AS (
            UNPIVOT (SELECT * FROM raw.federal_losses WHERE reported_in IS NULL OR reported_in = fiscal_year)
            ON {columns} INTO NAME item VALUE amount
        )
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization, loss_type AS statement, item,
            incident_type AS detail, 'flow' AS kind, 'actual' AS measure,
            item = 'Loss' AS is_total,  -- the other three say what became of it
            sum(amount) AS amount, 'losses' AS basis, source_file
        FROM lost GROUP BY ALL HAVING sum(amount) <> 0
    """,
    )


def load_settlements(con):
    """Claims settled, court awards and goodwill ("ex gratia") payments, by organization and reason.

    Without the names of those paid: most are private people, and many are withheld at the source.
    """
    rows = []
    for name, statement, reason in (
        ("claims", "Claims settled", "Claim-type_Type-reclamation_eng"),
        ("court_awards", "Court awards", "Award-desc_Desc-attribution_eng"),
        ("ex_gratia", "Goodwill payments", "Claim-type_Type-reclamation_eng"),
    ):
        rows += [
            {
                "fiscal_year": _year_label(row[FISCAL_YEAR]),
                "statement": statement,
                "organization": _text(row, DEPARTMENT),
                "reason": _text(row, reason),
                "court": _text(row, "Court_Cours_eng"),
                # a few say "Amount withheld"
                "amount": _number(row["Amount_Montant"])
                if re.search(r"\d", row["Amount_Montant"] or "")
                else None,
                "source_file": file_name,
            }
            for file_name, table in _files(name)
            for row in table
        ]
    if not rows:
        return
    _save_raw(con, "federal_settlements", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.settlements",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization, statement, statement AS item,
            'flow' AS kind, 'actual' AS measure, false AS is_total, sum(amount) AS amount, 'settlements' AS basis,
            any_value(source_file) AS source_file
        FROM raw.federal_settlements GROUP BY ALL HAVING sum(amount) <> 0
    """,
    )


def load_property_and_equipment(con):
    """Who was paid for land, buildings and works since 2002-03, and what machinery and equipment since
    2004-05 was: two more parts of the spending by type, beside the services and transfers that
    ingest.public_accounts loads.

    Land and buildings go to core.payments, by contractor. raw.federal_land_and_buildings also has each
    project, its place, the contract's value and what has been paid so far. Two kinds of line are totals and
    not contractors: contracts under $250,000, and work done for other departments (loaded without a payee). Only payments above a limit are
    named before 2009-10; since then the table adds up to the spending by type. The equipment table
    names no supplier, only the kind, so it goes to core.finances.
    """
    projects = [
        {
            "fiscal_year": _year_label(row[FISCAL_YEAR]),
            "organization": _text(row, DEPARTMENT),
            "contractor": _text(row, "Contractor-details_Details-entrepr_eng"),
            "project": _text(row, "Proj-desc_eng"),
            "project_city": _text(row, "Proj-city_Ville-proj_eng"),
            "project_province": _text(row, "Proj-province_Province-proj_eng"),
            "contract_value": _number(row["Contract-amt_Mnt-contrat"]),
            "paid_in_year": _number(row["Xpnd-current-yr_Dep-ex-courant"]),
            "paid_to_date": _number(row["Xpnd-to-date_Dep-a-jour"]),
            "source_file": file_name,
        }
        for file_name, table in _files("land_and_buildings")
        for row in table
    ]
    if projects:
        _save_raw(con, "federal_land_and_buildings", projects)
        replace_source(
            con,
            "core.payments",
            "federal_finances.land_and_buildings",
            f"""
            SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD.removesuffix(", 'year' AS grain")}, organization,
                'Acquisition of land, buildings and works' AS program,
                CASE WHEN contractor LIKE 'Contracts under %' THEN 'Accounts under $250,000' ELSE {stated_name("contractor")} END AS payee,
                {name_kind("contractor")} AS payee_name_kind, 'vendor' AS payment_type,
                sum(paid_in_year) AS amount, source_file
            FROM raw.federal_land_and_buildings
            GROUP BY fiscal_year, organization, contractor, source_file HAVING sum(paid_in_year) <> 0
        """,
        )
    equipment = [
        {
            "fiscal_year": _year_label(row[FISCAL_YEAR]),
            "organization": _text(row, DEPARTMENT),
            "equipment_type": _text(row, "Eqpmt-type_Type-eqpmt_eng"),
            "description": _text(row, "Object-desc_Desc-article_eng"),
            "amount": _number(row["Aggregate-payments_Versements-totalisant"]),
            "source_file": file_name,
        }
        for file_name, table in _files("machinery_and_equipment")
        for row in table
    ]
    if equipment:
        _save_raw(con, "federal_machinery_and_equipment", equipment)
        replace_source(
            con,
            "core.finances",
            "federal_finances.machinery_and_equipment",
            f"""
            SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization, 'Machinery and equipment' AS statement,
                coalesce(equipment_type, 'Not stated') AS item, description AS detail, 'flow' AS kind, 'actual' AS measure,
                false AS is_total, sum(amount) AS amount, 'federal_departments' AS basis, source_file
            FROM raw.federal_machinery_and_equipment GROUP BY ALL HAVING sum(amount) <> 0
        """,
        )


# --- Estimates ------------------------------------------------------------------------

INFOBASE = "gc_infobase"
ESTIMATES_START = 2013  # the first fiscal year of the Estimates in federal.infobase_org


def _table(path):
    """All rows of a Treasury Board CSV; the older ones are Windows-1252."""
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
    return list(csv.reader(text.splitlines(keepends=True)))


def load_votes_before_2013(con):
    """What each department asked Parliament for by vote, 1994-95 to 2012-13: Main and Supplementary Estimates.

    Money that needs a vote only. Spending set by law (pensions, health transfers, interest) is not in it,
    and is more than half of all spending. Later years are in core.spending (federal.infobase_org, measure
    budget), with the law-based money, from a better file: this one lists the 2013-14 votes of three
    organizations twice, under an old and a new number ($4.5 billion too much).
    """
    tables = {}
    for name in ("organizations", "organizations_voted_authorities", "reference_values"):
        files = raw_files(PORTAL, INFOBASE, f"{name}.csv")
        if not files:
            print(f"note    federal_finances.votes_before_2013: no {name}.csv, skipped")
            return
        tables[name] = f"read_csv({sql_path(files[0])}, header = true, all_varchar = true)"
    replace_source(
        con,
        "core.finances",
        "federal_finances.votes_before_2013",
        f"""
        WITH names AS (
            SELECT id, max_by(legal_title_en, year) AS organization
            FROM {tables["organizations"]} GROUP BY id
        ), kinds AS (
            SELECT id, name_en FROM {tables["reference_values"]} WHERE type = 'vote_type'
        ), votes AS (
            SELECT year || '-' || lpad(((year::INTEGER + 1) % 100)::VARCHAR, 2, '0') AS fiscal_year, organization, dept_code,
                CASE source_fund_id WHEN 'ME' THEN 'Main Estimates' WHEN 'SEA' THEN 'Supplementary Estimates A'
                    WHEN 'SEB' THEN 'Supplementary Estimates B' WHEN 'SEC' THEN 'Supplementary Estimates C'
                    WHEN 'MULTI' THEN 'Voted in an earlier year' ELSE source_fund_id END AS statement,
                coalesce(name_en, 'Not stated') AS item, vote_number, authority::DOUBLE AS amount
            FROM {tables["organizations_voted_authorities"]} v
            LEFT JOIN names n ON n.id = v.organization_id LEFT JOIN kinds k ON k.id = v.vote_type_id
            WHERE year::INTEGER < {ESTIMATES_START}
        )
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, coalesce(organization, dept_code) AS organization, statement,
            item, 'Vote ' || vote_number AS detail, 'flow' AS kind, 'budget' AS measure, false AS is_total,
            sum(amount) AS amount, 'parliament_votes' AS basis, 'organizations_voted_authorities.csv' AS source_file
        FROM votes GROUP BY ALL HAVING sum(amount) <> 0
    """,
    )


# Column of the table by purpose -> our name. The first word is a year.
PURPOSE_COLUMNS = {"operating": "Operating", "capital": "Capital", "transfer payments": "Transfer payments"}


def _amount(printed):
    text = printed.replace(",", "").strip()
    return float(text) if re.fullmatch(r"-?\d+(\.\d+)?", text) else None


def main_estimates_rows(path, year):
    """Lines of one of the two tables, each checked against the totals the table prints."""
    rows, statement = _table(path), None
    if "standard-object" in path.name:
        top = next(place for place, row in enumerate(rows) if row and row[0].strip() == "Organization")
        header, printed, added = [" ".join(cell.split()) for cell in rows[top]], None, 0.0
        for row in rows[top + 1 :]:
            organization, total = row[0].strip(), _amount(row[-1])
            if not organization or total is None:
                continue
            if organization == "Total":
                printed = total
                continue
            added += total
            for item, cell in zip(header[1:-1], row[1:-1], strict=True):
                amount = _amount(cell) or 0.0
                if amount:
                    less = item.startswith("Less:")
                    yield {
                        "fiscal_year": year,
                        "statement": "Main Estimates by type of spending",
                        "organization": organization,
                        "item": item,
                        "detail": None,
                        "amount": -abs(amount) if less else amount,
                        "source_file": path.name,
                    }
        if printed is not None and abs(printed - added) >= 1:
            raise ValueError(f"{path}: organizations add up to {added:,.0f}, not {printed:,.0f}")
        return
    header, organization = [], None
    for row in rows:
        first, cells = " ".join(row[0].split()), row[1:]
        if first.startswith("Table 2"):
            return  # loans and investments, which are not spending
        if any("Main Estimates" in cell for cell in cells):
            header, statement = (
                [" ".join(cell.split()).lower() for cell in cells],
                "Main Estimates by purpose",
            )
        elif statement and first and not any(cell.strip() for cell in cells):
            organization = first
        elif organization and first and first != "Total":
            for name, cell in zip(header, cells, strict=False):
                column = next(
                    (ours for end, ours in PURPOSE_COLUMNS.items() if name.endswith(f"main estimates {end}")),
                    None,
                )
                if name.endswith("revenues and other reductions"):
                    column = "Revenues and other reductions"
                amount = _amount(cell)
                if column and amount:
                    yield {
                        "fiscal_year": year,
                        "statement": statement,
                        "organization": organization,
                        "item": first,
                        "detail": column,
                        "amount": amount,
                        "source_file": path.name,
                    }


def load_main_estimates(con):
    """The Main Estimates by type of spending and by purpose, 2022-23 on, law-based spending included.

    The two tables hold the same money, sorted in two ways. By type, a plan can be set beside what was
    spent (federal.infobase_object), but Supplementary Estimates come on top of it.
    """
    rows = []
    for path in sorted(input_folder(PORTAL, "").glob("main_estimates_*/*.csv")):
        note_input(PORTAL, path.parent.name)
        year = path.parent.name.removeprefix("main_estimates_").replace("_", "-")
        rows += main_estimates_rows(path, year)
    if not rows:
        print("note    federal_finances.main_estimates: no files, skipped")
        return
    _save_raw(con, "federal_main_estimates", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.main_estimates",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization, statement, item, detail, 'flow' AS kind,
            'budget' AS measure, false AS is_total, sum(amount) AS amount, 'parliament_votes' AS basis, source_file
        FROM raw.federal_main_estimates GROUP BY ALL
    """,
    )


# --- Disclosed by each organization -----------------------------------------------------

# Column -> (item, detail). Travel was sorted in another way until 2016-17.
TRAVEL_COLUMNS = {
    "operational_activities_kdollars": ("Travel", "Operational activities"),
    "key_stakeholders_kdollars": ("Travel", "Key stakeholders"),
    "training_kdollars": ("Travel", "Training"),
    "other_kdollars": ("Travel", "Other"),
    "internal_governance_kdollars": ("Travel", "Internal governance"),
    "public_servants_kdollars": ("Travel", "Public servants"),
    "non_public_servants_kdollars": ("Travel", "Others than public servants"),
    "hospitality_kdollars": ("Hospitality", None),
    "conference_fees_kdollars": ("Conference fees", None),
}


def _disclosed(folder, name):
    for path in raw_files(PORTAL, folder, name):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                yield path.name, row, row["owner_org_title"].split(" | ")[0].strip()


def load_travel_hospitality(con):
    """Each organization's yearly total for travel, hospitality and conferences, 2010-11 on.

    The "year" is the one the fiscal year ends in. Not every organization files here (9 in the first
    year, about 80 now), so there is no government total and no trend. The claims of ministers and senior
    officials in core.expenses are a small part of this money.
    """
    rows = [
        {
            "fiscal_year": f"{int(row['year']) - 1}-{row['year'][2:]}",
            "organization": organization,
            "item": item,
            "detail": detail,
            "thousands": float(printed),
            "source_file": file_name,
        }
        for file_name, row, organization in _disclosed("travel_hospitality_conferences", "travela.csv")
        for column, (item, detail) in TRAVEL_COLUMNS.items()
        if re.fullmatch(r"-?\d+(\.\d+)?", printed := (row[column] or "").replace(",", "").strip())
    ]
    if not rows:
        return
    _save_raw(con, "federal_travel_hospitality", rows)
    replace_source(
        con,
        "core.finances",
        "federal_finances.travel_hospitality",
        f"""
        SELECT 'federal' AS level, fiscal_year, {FISCAL_PERIOD}, organization,
            'Travel, hospitality and conferences' AS statement, item, detail, 'flow' AS kind, 'actual' AS measure,
            false AS is_total, sum(thousands) * 1000 AS amount, 'travel_totals' AS basis, source_file
        FROM raw.federal_travel_hospitality GROUP BY ALL HAVING sum(thousands) <> 0
    """,
    )


def load_reclassifications(con):
    """Federal positions given another group or level, by organization and calendar year: core.counts.

    No person is named and the change in pay is mostly blank. Few organizations filed before 2012.
    """
    rows = [
        {
            "date": row["date"],
            "organization": organization,
            "old_class": f"{row['old_class_group_code']}-{row['old_class_level']}",
            "new_class": f"{row['new_class_group_code']}-{row['new_class_level']}",
            "reason": " ".join((row["reason_en"] or "").split()) or None,
            "source_file": file_name,
        }
        for file_name, row, organization in _disclosed("position_reclassifications", "reclassification.csv")
    ]
    if not rows:
        return
    _save_raw(con, "federal_position_reclassifications", rows)
    replace_source(
        con,
        "core.counts",
        "federal_finances.position_reclassifications",
        """
        SELECT 'federal' AS level, year(day)::VARCHAR AS fiscal_year, make_date(year(day), 1, 1) AS period_start,
            make_date(year(day), 12, 31) AS period_end, 'year' AS grain, organization, 'Positions reclassified' AS item,
            'positions' AS unit, false AS is_total, count(*) AS value, any_value(source_file) AS source_file
        FROM (SELECT try_cast(date AS DATE) AS day, * FROM raw.federal_position_reclassifications)
        WHERE day IS NOT NULL GROUP BY ALL
    """,
    )


LOADERS = {
    "tax_expenditures": load_tax_expenditures,
    "crown_corporations": load_crown_corporations,
    "employment_insurance": load_employment_insurance,
    "taxes_receivable": load_taxes_receivable,
    "debt_charges": load_debt_charges,
    "money_given_up": load_money_given_up,
    "losses": load_losses,
    "settlements": load_settlements,
    "property_and_equipment": load_property_and_equipment,
    "votes_before_2013": load_votes_before_2013,
    "main_estimates": load_main_estimates,
    "travel_hospitality": load_travel_hospitality,
    "position_reclassifications": load_reclassifications,
}
