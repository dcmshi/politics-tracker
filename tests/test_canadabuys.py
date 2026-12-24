"""The CanadaBuys loaders, on tiny made-up files with some of the published columns."""

from datetime import date
from decimal import Decimal

import pytest

from ingest import canadabuys

HEADER = (
    '"title-titre-eng","title-titre-fra","contractNumber-numeroContrat","amendmentNumber-numeroModification",'
    '"contractAwardDate-dateAttributionContrat","contractAmount-montantContrat","contactInfoName-informationsContactNom"'
)


@pytest.fixture
def add_file(raw_dir):
    def add(file_name, *lines, dataset="canadabuys_contract_history"):
        path = raw_dir / "canada_open_data" / dataset / file_name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join([HEADER, *lines]), encoding="utf-8-sig")

    return add


def test_whole_files_are_read_once_without_contacts_or_french(con, rows, add_file):
    old = '"Paving, ""north""","Pavage","A-1/001/X","000","2012-05-01","1000.50","Pat Buyer"'
    new = '"Desks","Bureaux","B-2","001","","-20","Pat Buyer"'
    add_file("2009-2023-contractHistoryHistorical-contratsOctroyesHistorique.csv", old)
    add_file("contractHistoryComplete-contratsOctroyesComplet.csv", new)
    add_file("2012-2013-contractHistory-contratsOctroyes.csv", old)  # the same contract again
    canadabuys.load_contract_history(con)
    found = rows(
        con, "SELECT * EXCLUDE source_file FROM raw.canadabuys_contract_history ORDER BY contract_number"
    )
    assert found == [
        {
            "title": 'Paving, "north"',
            "contract_number": "A-1/001/X",
            "amendment_number": "000",
            "contract_award_date": date(2012, 5, 1),
            "contract_amount": Decimal("1000.50"),
        },
        {
            "title": "Desks",
            "contract_number": "B-2",
            "amendment_number": "001",
            "contract_award_date": None,
            "contract_amount": Decimal("-20.00"),
        },
    ]
    # Departments disclose many of the same contracts, so none is added to the standard table.
    assert con.execute("SELECT count(*) FROM core.contracts").fetchone() == (0,)


def test_missing_files_are_skipped(con, raw_dir, capsys):
    for load in canadabuys.LOADERS.values():
        load(con)
    assert capsys.readouterr().out.count("no files, skipped") == 2
