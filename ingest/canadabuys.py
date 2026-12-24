"""CanadaBuys, the federal tendering site: contracts and award notices of the central buying department.

Kept in raw only. Public Services and Procurement Canada awards these contracts, mostly for other
departments, and those departments also report them in the proactive disclosure that fills
core.contracts. The two lists share no dependable contract number, so nobody can say which rows
are new: about half can be found in the disclosure (ACCESS_LOG.md has the comparison). Adding
them there would count money twice.
"""

import re

from ingest.common import raw_files, sql_path

PORTAL = "canada_open_data"

# Each dataset is published twice, as one file a year and as two files that hold all of it.
WHOLE = re.compile(r"Historical-|Complete-")


def _columns(header):
    """{published column: name in the table}. 'contractAwardDate-dateAttributionContrat' -> 'contract_award_date'.

    Left out are the French copy of each text and the buyer's contact details.
    """
    return {
        column: re.sub(r"(?<=[a-z])(?=[A-Z])", "_", column.split("-")[0]).lower()
        for column in header
        if not column.endswith("-fra") and not column.startswith("contactInfo")
    }


def _value(column, name):
    text = f"nullif(trim(\"{column}\"), '')"
    if name.endswith("_date"):
        return f"try_cast({text} AS DATE)"
    if name in ("contract_amount", "total_contract_value"):
        return f"try_cast({text} AS DECIMAL(18, 2))"
    return text


def _load(con, dataset):
    """Load one dataset into raw.<dataset>, a row for each contract, amendment or notice."""
    files = [path for path in raw_files(PORTAL, dataset, "*.csv") if WHOLE.search(path.name)]
    if not files:
        print(f"note    canadabuys.{dataset}: no files, skipped")
        return
    source = (
        f"read_csv([{', '.join(map(sql_path, files))}], header = true, all_varchar = true, union_by_name = true, "
        "filename = true, quote = '\"', escape = '\"', max_line_size = 20000000, parallel = false)"
    )
    header = [row[0] for row in con.execute(f"DESCRIBE SELECT * EXCLUDE filename FROM {source}").fetchall()]
    values = ", ".join(f"{_value(column, name)} AS {name}" for column, name in _columns(header).items())
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.{dataset} AS
        SELECT {values}, parse_filename(filename) AS source_file FROM {source}
    """)


def load_contract_history(con):
    """Contracts awarded since January 2009, with a row for the contract and one for each amendment."""
    _load(con, "canadabuys_contract_history")


def load_award_notices(con):
    """Notices of awards published since February 2012. One contract can have several."""
    _load(con, "canadabuys_award_notices")


LOADERS = {"contract_history": load_contract_history, "award_notices": load_award_notices}
