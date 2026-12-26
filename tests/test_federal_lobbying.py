"""The federal lobbying registry, whose files are saved by hand. The files here are made up."""

import csv
import io
import zipfile
from datetime import date

import pytest

from ingest.lobbying import FEDERAL_FILES, load_federal

CODES = [("SMT-1", "Health"), ("SMT-2", "Agriculture")]
# (id, the one before, number, type, client, firm, first name, last name, start, end, posted)
REGISTRATIONS = [
    (
        "1",
        "null",
        "9-1-1",
        "1",
        "Montréal Dairy Inc.",
        "Roe Ltd",
        "Ann",
        "Roe",
        "2020-01-05",
        "2021-01-01",
        "2020-01-06",
    ),
    (
        "2",
        "1",
        "9-1-2",
        "1",
        "Montréal Dairy Inc.",
        "Roe Ltd",
        "Ann",
        "Roe",
        "2021-01-01",
        "null",
        "2021-01-02",
    ),
    ("3", "null", "9-2-1", "2", "Jo Doe Farms", "", "Jo", "Doe", "2019-03-01", "2020-03-01", "2019-03-02"),
    ("4", "null", "9-3-1", "3", "Growers’ Association", "", "Al", "Poe", "2018-03-01", "", "2018-03-02"),
]
# (id, the one before, number of the client, client, first name, last name, day, day it was sent)
REPORTS = [
    ("50", "null", "1", "Montréal Dairy Inc.", "Ann", "Roe", "2024-05-01", "2024-06-01"),
    ("51", "50", "1", "Montréal Dairy Inc.", "Ann", "Roe", "2024-05-02", "2024-06-02"),
    # Both name report 49, which is not published any more. The last one sent stands.
    ("52", "49", "3", "Growers’ Association", "Al", "Poe", "2024-11-05", "2024-12-09"),
    ("53", "49", "3", "Growers’ Association", "Al", "Poe", "2024-11-05", "2024-12-08"),
]
OFFICIALS = [
    ("50", "Pat", "Moe", "Member of Parliament", "House of Commons", ""),
    ("51", "Pat", "Moe", "Member of Parliment", "House of Commons", ""),
    ("51", "Sam", "Low", "Assistant to the Member of Parliament", "House of Commons", ""),
    ("51", "Kim", "Fox", "Minister", "Health Canada (HC)", "null"),
    ("51", "Lee", "Day", "Adviser", "Other (specify)", "A new agency"),
    ("52", "Pat", "Moe", "MP, critic for international trade", "Members of the House of Commons", ""),
    ("52", "Pat", "Moe", "MP, critic for international trade", "Members of the House of Commons", ""),
    ("53", "Pat", "Moe", "MP", "House of Commons", ""),
]
ROWS = {
    "Registration_PrimaryExport.csv": (
        "REG_ID_ENR PREV_REG_ID_ENR_PRECEDNT REG_NUM_ENR REG_TYPE_ENR EN_CLIENT_ORG_CORP_NM_AN EN_FIRM_NM_FIRME_AN "
        "RGSTRNT_1ST_NM_PRENOM_DCLRNT RGSTRNT_LAST_NM_DCLRNT EFFECTIVE_DATE_VIGUEUR END_DATE_FIN POSTED_DATE_PUBLICATION",
        REGISTRATIONS,
    ),
    "Registration_SubjectMattersExport.csv": (
        "REG_ID_ENR SUBJECT_CODE_OBJET",
        [("1", "SMT-2"), ("2", "SMT-1"), ("2", "SMT-9")],
    ),
    "Registration_SubjectMatterDetailsExport.csv": (
        "REG_ID_ENR DESCRIPTION ASSOC_SUBJECT_CODES_OBJET",
        [("2", "Old, without codes", "null"), ("4", "One, two", "SMT-1, SMT-2"), ("4", "Three", "SMT-1")],
    ),
    "Registration_GovernmentInstExport.csv": (
        "REG_ID_ENR INSTITUTION",
        [("1", "Old"), ("2", "Health Canada (HC)"), ("4", "National Defence (DND)")],
    ),
    "Registration_ManuallyEntered_GovernmentInstExport.csv": (
        "REG_ID_ENR OTHER_INSTITUTION_AUTRE",
        [("3", "Grain office"), ("3", "null")],
    ),
    "Registration_GovtFundingExport.csv": (
        "REG_ID_ENR INSTITUTION AMOUNT_MONTANT FUNDS_EXP_FIN_ATTENDU",
        [
            ("1", "Old", "5.00", "N"),
            ("2", "National Defence", "100.00", "Y"),
            ("2", "National Defence", "250.00", "N"),
            ("2", "Provincial", "10.00", "N"),
            ("4", "Government of Ontario", "null", "Y"),
            ("4", "null", "7.00", "N"),
            ("3", "N/A", "0.00", "null"),
        ],
    ),
    "Communication_PrimaryExport.csv": (
        "COMLOG_ID PREV_COMLOG_ID_PRECEDNT CLIENT_ORG_CORP_NUM EN_CLIENT_ORG_CORP_NM_AN RGSTRNT_1ST_NM_PRENOM_DCLRNT "
        "RGSTRNT_LAST_NM_DCLRNT COMM_DATE SUBMISSION_DATE_SOUMISSION",
        REPORTS,
    ),
    "Communication_DpohExport.csv": (
        "COMLOG_ID DPOH_FIRST_NM_PRENOM_TCPD DPOH_LAST_NM_TCPD DPOH_TITLE_TITRE_TCPD INSTITUTION OTHER_INSTITUTION_AUTRE",
        OFFICIALS,
    ),
    "Communication_SubjectMattersExport.csv": (
        "COMLOG_ID SUBJECT_CODE_OBJET",
        [("51", "SMT-2"), ("51", "SMT-1")],
    ),
    "Communication_SubjectMatterDetailsExport.csv": (
        "COMLOG_ID SUBJECT_CODE_OBJET DESCRIPTION",
        [("52", "SMT-2, SMT-1", "One"), ("52", "SMT-1", "Two")],
    ),
    "Codes_SubjectMatterTypesExport.csv": ("SUBJECT_CODE_OBJET SMT_EN_DESC", CODES),
}


def table(columns, rows, wanted):
    """A CSV in the publisher's character set, with every column the loader reads and an address it must not."""
    names = columns.split()
    text = io.StringIO(newline="")
    writer = csv.DictWriter(
        text, [*names, *(set(wanted) - set(names)), "FIRM_ADDRESS_ADRESSE_FIRME"], restval="null"
    )
    writer.writeheader()
    writer.writerows(dict(zip(names, row, strict=True)) for row in rows)
    return text.getvalue().encode("cp1252")


@pytest.fixture
def save_archive(raw_dir):
    """Save one of the two archives where the owner is asked to put it."""

    def save(folder, name="saved.zip", leave_out=()):
        path = raw_dir / "canada_open_data" / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as archive:
            for file, columns in FEDERAL_FILES[folder].values():
                if file not in leave_out:
                    # The publisher is not strict about capitals in the names of the files.
                    archive.writestr(file.replace("Dpoh", "DPOH"), table(*ROWS[file], columns))

    return save


def test_a_registration_counts_once_at_its_newest_version(con, save_archive, rows):
    save_archive("lobbying_registrations")
    save_archive("lobbying_communications")
    load_federal(con)
    found = {row["registration_id"]: row for row in rows(con, "SELECT * FROM core.lobbying_registrations")}
    assert set(found) == {"2", "3", "4"}
    newest = found["2"]
    assert (newest["client"], newest["lobbyist_firm"], newest["lobbyist_type"], newest["status"]) == (
        "Montréal Dairy Inc.",
        "Roe Ltd",
        "consultant",
        "active",
    )
    assert (newest["start_date"], newest["changed_date"]) == (date(2020, 1, 5), date(2021, 1, 2))
    # A client that holds the lobbyist's own name is marked, so that no page shows it.
    assert [(found[key]["client_kind"], found[key]["status"]) for key in ("3", "4")] == [
        ("own_name", "inactive"),
        (None, "active"),
    ]
    assert con.execute(
        "SELECT registration_id, subject FROM core.lobbying_subjects ORDER BY ALL"
    ).fetchall() == [
        ("2", "Health"),
        ("2", "SMT-9"),
        ("4", "Agriculture"),  # since 2024: in the file of details, several codes in one field
        ("4", "Health"),
    ]
    assert con.execute(
        "SELECT registration_id, target_type, target FROM core.lobbying_targets ORDER BY ALL"
    ).fetchall() == [
        ("2", "institution", "Health Canada (HC)"),
        ("3", "institution", "Grain office"),
        ("4", "institution", "National Defence (DND)"),
    ]
    # Whose money: what the registry's own list has is federal, and "provincial" can be any province.
    assert con.execute(
        "SELECT registration_id, government, funder FROM core.lobbying_funding ORDER BY ALL"
    ).fetchall() == [
        ("2", "National Defence", "federal"),
        ("2", "Provincial", "other"),
        ("4", "Government of Ontario", "ontario"),
    ]
    assert "FIRM_ADDRESS" not in str(con.execute("DESCRIBE raw.federal_lobbying_registrations").fetchall())


def test_only_members_of_parliament_are_named_in_federal_contacts(con, save_archive, rows):
    save_archive("lobbying_registrations")
    save_archive("lobbying_communications")
    load_federal(con)
    found = {row["official_title"]: row for row in rows(con, "SELECT * FROM core.lobbying_communications")}
    # None of the reports that a later one replaced, and an official who is listed twice in one report counts once.
    assert con.execute("SELECT count(*) FROM core.lobbying_communications").fetchone() == (5,)
    assert len(found) == 5
    member = found["Member of Parliment"]
    assert (member["official_kind"], member["member_name"], member["contact_date"]) == (
        "member",
        "Pat Moe",
        date(2024, 5, 2),
    )
    assert member["subject"] == "Agriculture;Health"
    # "International" is no intern, and the registry has two names for the House.
    critic = found["MP, critic for international trade"]
    assert (critic["member_name"], critic["communication_id"]) == ("Pat Moe", "52/1")
    assert critic["subject"] == "Agriculture;Health"  # from the file of details
    # The number of the client leads to the newest version of the registration.
    assert (member["registration_id"], critic["registration_id"]) == ("2", "4")
    others = {"Assistant to the Member of Parliament", "Minister", "Adviser"}
    assert {found[title]["member_name"] for title in others} == {None}
    assert found["Minister"]["institution"] == "Health Canada (HC)"
    assert found["Adviser"]["institution"] == "A new agency"


def test_federal_archives_that_are_not_as_expected_are_told(con, save_archive, capsys):
    load_federal(con)
    assert capsys.readouterr().out.count("skipped") == 2
    save_archive("lobbying_registrations", leave_out=("Registration_SubjectMattersExport.csv",))
    with pytest.raises(ValueError, match=r"has no Registration_SubjectMattersExport\.csv, only Codes"):
        load_federal(con)
    save_archive("lobbying_registrations", "saved (1).zip")
    with pytest.raises(ValueError, match="keep only the newest archive"):
        load_federal(con)
