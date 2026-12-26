"""Lobbying registers of Canada, Ontario and Toronto. The federal files are saved by hand (see ACCESS_LOG.md).

A registration says whom a lobbyist means to contact, and about what. The federal and Toronto's registries also
list the contacts that took place. Neither says anything about the outcome. The lobbyists' own names stay in
schema raw, and so do those of City staff; their addresses are not loaded. Elected members are named.
"""

import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl
from lxml import etree  # ty: ignore[missing-module-member]

from ingest.common import raw_files, replace_source, sql_path, table_from_rows
from ingest.legislatures import _as_parquet, _html, _save_raw
from ingest.parsed import parsed_dicts
from ingest.toronto_offices import COUNCILLORS, MAYOR, office

ONTARIO = "lobbying.ontario"

LOBBYIST_TYPES = {
    "Consultant Lobbyist": "consultant",
    "In-house Organization": "in_house_organization",
    "In-house Persons & Partnerships": "in_house_corporation",
}
# End of the id of each table cell that lists targets -> kind of target.
TARGET_CELLS = {
    "cellMinistersOfficesItems": "minister_office",
    "cellMinistriesItems": "ministry",
    "cellMPPItems": "member",
    "cellAgenciesItems": "agency",
}
# What is unknown about a registration that is on the list but has not been read in full.
NOT_READ = dict.fromkeys(("start_date", "goal", "subjects", "targets", "details_file"))
LIST_COLUMNS = ["lobbyist", "changed_date", "client", "organization", "lobbyist_type", "registration_id"]
REGISTRATION_COLUMNS = {
    "registration_id": str,
    "start_date": str,
    "goal": str,
    "subjects": pl.List(pl.String),
    "targets": pl.List(pl.Struct({"target_type": pl.String, "target": pl.String})),
    "details_file": str,
}


def _clean(text):
    return " ".join((text or "").split()) or None


def _ends(page, ending):
    """Every element whose id ends this way. Ids are the same on the three kinds of registration."""
    return page.xpath(f"//*[substring(@id, string-length(@id) - {len(ending) - 1}) = '{ending}']")


def _value(page, ending):
    for element in _ends(page, ending):
        if text := _clean(element.get("value") if element.tag == "input" else element.text_content()):
            return text
    return None


def _items(page, ending):
    """The lines of a list, which the site separates by line breaks or by semicolons."""
    lines = (part for cell in _ends(page, ending) for text in cell.itertext() for part in text.split(";"))
    # A dash stands for "none".
    return [line for line in dict.fromkeys(map(_clean, lines)) if line and line != "-"]


def list_rows(path):
    """Registrations on one saved page of results."""
    status = path.name.split("-")[0]
    for row in _html(path).xpath("//tr[@class='rgRow' or @class='rgAltRow']"):
        cells = [_clean(cell.text_content()) for cell in row.xpath("td")]
        yield {**dict(zip(LIST_COLUMNS, cells, strict=False)), "status": status, "source_file": path.name}


def registration(path):
    """One saved registration: its own fields, subjects and targets."""
    page = _html(path)
    number = _value(page, "lblRegistrationNumberValue")
    if number != path.stem:
        raise ValueError(f"{path.name} holds registration {number}")
    goals = [_clean(e.text_content()) for e in _ends(page, "txtGoalDescription")]
    return {
        "registration_id": number,
        "start_date": _value(page, "lblInitialFilingDateValue"),
        "goal": "\n".join(filter(None, dict.fromkeys(goals))) or None,
        "subjects": _items(page, "lblSubjectMatter"),
        "targets": [
            {"target_type": kind, "target": target}
            for ending, kind in TARGET_CELLS.items()
            for target in _items(page, ending)
        ],
        "details_file": path.name,
    }


def registration_rows(path):
    return [registration(path)]


def load_ontario(con):
    """Registrations in Ontario's lobbyists registry, with subjects and targets where read so far."""
    pages = raw_files("ontario_lobbyists", "list", "*.html")
    if not pages:
        print("note    lobbying.ontario: no files, skipped")
        return
    details = {
        row["registration_id"]: row
        for row in parsed_dicts(
            raw_files("ontario_lobbyists", "registrations", "*.html"), registration_rows, REGISTRATION_COLUMNS
        )
    }
    rows = [
        {**row, **details.get(row["registration_id"], NOT_READ)}
        for row in parsed_dicts(
            pages, list_rows, dict.fromkeys([*LIST_COLUMNS, "status", "source_file"], str)
        )
    ]
    unknown = {row["lobbyist_type"] for row in rows} - LOBBYIST_TYPES.keys()
    if unknown:
        raise ValueError(f"new types of lobbyist: {unknown}")
    # The list moves while it is read, so one registration can be on two pages.
    with _as_parquet(rows) as parquet:
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.ontario_lobbyist_registrations AS
            SELECT * REPLACE (strptime(changed_date, '%m-%d-%Y')::DATE AS changed_date,
                try_cast(start_date AS DATE) AS start_date, CAST(goal AS VARCHAR) AS goal,
                CAST(details_file AS VARCHAR) AS details_file, CAST(subjects AS VARCHAR[]) AS subjects,
                CAST(targets AS STRUCT(target_type VARCHAR, target VARCHAR)[]) AS targets)
            FROM {parquet}
            QUALIFY row_number() OVER (PARTITION BY registration_id ORDER BY changed_date DESC, source_file) = 1
        """)
    kinds = " ".join(f"WHEN '{name}' THEN '{kind}'" for name, kind in LOBBYIST_TYPES.items())
    replace_source(
        con,
        "core.lobbying_registrations",
        ONTARIO,
        f"""
        SELECT 'ontario' AS level, registration_id,
            -- In-house lobbyists act for the organization itself.
            coalesce(client, organization) AS client,
            CASE lobbyist_type WHEN 'Consultant Lobbyist' THEN organization END AS lobbyist_firm,
            CASE lobbyist_type {kinds} END AS lobbyist_type,
            nullif(status, 'any') AS status, start_date, changed_date, goal,
            coalesce(details_file, source_file) AS source_file
        FROM raw.ontario_lobbyist_registrations
        """,
    )
    replace_source(
        con,
        "core.lobbying_subjects",
        ONTARIO,
        """SELECT 'ontario' AS level, registration_id, unnest(subjects) AS subject, details_file AS source_file
           FROM raw.ontario_lobbyist_registrations""",
    )
    replace_source(
        con,
        "core.lobbying_targets",
        ONTARIO,
        """SELECT level, registration_id, t.target_type, t.target, source_file FROM (
               SELECT 'ontario' AS level, registration_id, unnest(targets) AS t, details_file AS source_file
               FROM raw.ontario_lobbyist_registrations)""",
    )
    total = re.search(r"([\d,]+)\s*items in", " ".join(_html(pages[0]).itertext()).replace("\xa0", " "))
    found = con.execute(
        "SELECT count(*), count(details_file) FROM raw.ontario_lobbyist_registrations"
    ).fetchone()
    print(
        f"note    lobbying.ontario: {found[0]} registrations ({found[1]} in full); the site says {total and total[1]}"
    )


# --- Toronto ---------------------------------------------------------------------------------

TORONTO = "lobbying.toronto"
STATUSES = {
    "Active": "active",
    "Closed": "inactive",
    "Closed by LRO": "inactive",
}  # LRO: the registrar's office
# What an organization with lobbyists on its own staff says it is. Those of a consultant do not say.
CLIENT_KINDS = {
    "Corporation": "corporation",
    "Partnership": "partnership",
    "Sole Proprietor": "sole_proprietor",
    "Business/ Industry/ Trade Association": "association",
    "Professional/ Labour Association": "association",
    "Not-for-profit grant applicant": "non_profit",
}
OFFICIALS = {
    "Member of Council": "member",
    "Staff of Member of Council": "member_staff",
    "Employee of the City": "employee",
    "Member of Local Board": "board_member",
    "Employee of Local Board": "board_staff",
    "Staff of Member of Local Board": "board_staff",
    "Member of Advisory Body": "adviser",
}
# Whose money a client says it got: the first that fits, in small letters.
FUNDERS = (
    ("toronto", r"toronto"),
    ("federal", r"canad|federal|\bcra\b|\bnrc\b|research council|conseils? (national )?de recherches"),
    ("ontario", r"ontari"),
)
# "The province" is Ontario to the City's lobbyists, and any of them to those of Canada.
CITY_FUNDERS = (*FUNDERS, ("ontario", r"provincial|province$|^province of on"))
FUNDING_COLUMNS = dict.fromkeys(
    ("registration_id", "government", "program", "funder", "source_file"), "VARCHAR"
)
# How long before the first and after the last contact on record a member may have been in office.
IN_OFFICE = timedelta(days=120)


def _field(element, path):
    return _clean(element.findtext(path))


def _name(element, prefix=""):
    return _clean(" ".join(element.findtext(prefix + part) or "" for part in ("FirstName", "LastName")))


def _iso(text):
    """A published day, or None for one that is not a day."""
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def _contacts(subject):
    """Every contact of one registration: what each lobbyist reported, and meetings of committees."""
    for row in subject.iterfind("Communications/Communication"):
        # A lobbyist who has contacted nobody yet is listed with the rest left empty.
        if _field(row, "POH_Type"):
            yield {
                "group_id": _field(row, "CommunicationGroupId"),
                "contact_date": _iso(_field(row, "CommunicationDate")),
                "official_type": _field(row, "POH_Type"),
                "office": _field(row, "POH_Office"),
                "title": _field(row, "POH_Position"),
                "official": _field(row, "POH_Name"),
                "method": _field(row, "CommunicationMethod"),
                "lobbyist_number": _field(row, "LobbyistNumber"),
                "lobbyist": _name(row, "Lobbyist"),
            }
    for meeting in subject.iterfind("Meetings/Meeting"):
        for row in meeting.iterfind("POHS/POH"):
            yield {
                "group_id": None,
                "contact_date": _iso(_field(meeting, "Date")),
                "official_type": _field(row, "Type"),
                "office": _field(row, "Office"),
                "title": _field(row, "Title"),
                "official": _field(row, "Name"),
                "method": "Committee meeting",
                "lobbyist_number": None,
                "lobbyist": None,
            }


def _organizations(subject):
    """Every organization a registration names, by what it is to the lobbyist. The first is the client."""
    for path in ("Beneficiaries/BENEFICIARY", "Firms/Firm"):
        for row in subject.iterfind(path):
            yield {
                "relation": _field(row, "Type"),
                "name": _field(row, "Name"),
                "trade_name": _field(row, "TradeName"),
                "kind": _field(row, "BusinessType"),
            }


def toronto_registry(path):
    """(registrations, contacts, organizations, funding) of the two XML files in the registry's archive."""
    registrations, contacts, organizations, funding = [], [], [], []
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            with archive.open(name) as file:
                for _, subject in etree.iterparse(file, tag="SM", resolve_entities=False, no_network=True):
                    number = _field(subject, "SMNumber")
                    key = {"registration_id": number, "source_file": name}
                    named, reported = list(_organizations(subject)), list(_contacts(subject))
                    lobbyist, lobbyist_type = _name(subject.find("Registrant")), _field(subject, "Type")
                    # In-house lobbyists act for their own organization, all others for a client.
                    wanted = "In-house" if lobbyist_type == "In-house" else "Client"
                    client = next((row for row in named if row["relation"] == wanted), {})
                    firm = next((row for row in named if row["relation"] == "Consultant"), {})
                    subjects = (_field(subject, "SubjectMatter") or "").split(";")
                    registrations.append(
                        {
                            **key,
                            "status": _field(subject, "Status"),
                            "lobbyist_type": lobbyist_type,
                            "lobbyist": lobbyist,
                            "client": client.get("name"),
                            "client_trade_name": client.get("trade_name"),
                            "client_kind": client.get("kind"),
                            # Someone who gives their own name for the organization, whatever kind it says it is.
                            "is_own_name": any(
                                len({*_words(client.get("name"))} & {*_words(name)}) > 1
                                for name in {lobbyist, *(row["lobbyist"] for row in reported)}
                            ),
                            "lobbyist_firm": firm.get("name"),
                            "subjects": [found for found in map(_clean, subjects) if found],
                            "goal": _field(subject, "Particulars"),
                            "first_approved": _iso(_field(subject, "InitialApprovalDate")),
                            "last_approved": _iso(_field(subject, "EffectiveDate")),
                            "planned_start": _iso(_field(subject, "ProposedStartDate")),
                            "planned_end": _iso(_field(subject, "ProposedEndDate")),
                        }
                    )
                    contacts += ({**key, **row} for row in reported)
                    organizations += ({**key, **row} for row in named)
                    # The list has one of two names, by the version of the form.
                    funding += (
                        {**key, "government": _field(row, "GMTName"), "program": _field(row, "Program")}
                        for part in ("GMTFUNDINGS/GMTFUNDING", "Gmtfundings/Gmtfunding")
                        for row in subject.iterfind(part)
                    )
                    subject.clear()
                    while subject.getprevious() is not None:
                        del subject.getparent()[0]
    return registrations, contacts, organizations, funding


def _words(text):
    """The words of a text in small letters without accents."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z]+", plain)


class Council:
    """Whose office an office of City Council is: a lobbyist types it, as "Councillor Roe" or "Ward 5".

    Members are known from the contacts with members themselves, where the registry offers a list of
    names, and so is the ward each had and from when to when.
    """

    def __init__(self, contacts):
        rows = [row for row in contacts if row["official_type"] == "Member of Council" and row["official"]]
        counts = Counter(row["official"] for row in rows)
        # "Norm Kelly" and "Norman Kelly" are one person: the form written most often stands for both.
        self.usual = {}
        for name in counts:
            first, last = _words(name)[0], _words(name)[-1]
            same = [n for n in counts if _words(n)[-1] == last and _words(n)[0].startswith(first[:4])]
            self.usual[name] = max(same, key=lambda n: (counts[n], n)) if len(first) > 3 else name
        found = defaultdict(list)
        for row in rows:
            # A name seen once is more likely a slip than a member.
            if row["contact_date"] and counts[row["official"]] > 1:
                found[self.usual[row["official"]], self.ward(row["office"])].append(row["contact_date"])
        # (member, ward) -> the days between which they may have been in office.
        self.offices = {key: (min(days) - IN_OFFICE, max(days) + IN_OFFICE) for key, days in found.items()}

    @staticmethod
    def ward(text):
        """The number of the ward in a text, 0 for the mayor's office, or None."""
        text = (text or "").lower()
        if re.search(r"(?<!deputy )mayor", text):
            return 0
        found = re.search(r"\bward (\d+)", text)
        return int(found[1]) if found else None

    def member(self, text, day):
        """The one member the text can mean on a day. None when it fits nobody, or more than one."""
        serving = {key for key, (first, last) in self.offices.items() if day is None or first <= day <= last}
        words, ward = set(_words(text)), self.ward(text)
        # All of the family name, and the longest that fits: "Minnan-Wong" is neither Wong-Tam nor Wong.
        family = {name: _words(name.partition(" ")[2]) for name, _ in serving}
        named = {name for name, parts in family.items() if words.issuperset(parts)}
        longest = max((len(family[name]) for name in named), default=0)
        named = {name for name in named if len(family[name]) == longest}
        if len(named) > 1:
            named = {name for name in named if _words(name)[0] in words}
        if not named and ward is not None:
            named = {name for name, number in serving if number == ward}
        return named.pop() if len(named) == 1 else None

    def place(self, row):
        """(office, member) of one contact, as the core table has them."""
        kind = OFFICIALS[row["official_type"]]
        if kind not in ("member", "member_staff"):
            return office(row["office"]), None
        member = (
            self.usual.get(row["official"])
            if kind == "member"
            else self.member(row["office"], row["contact_date"])
        )
        mayor = self.ward(row["office"]) == 0 or (
            member and {number for name, number in self.offices if name == member} == {0}
        )
        return MAYOR if mayor else COUNCILLORS, member


def funder(government, funders=FUNDERS):
    """Which of the three governments a client names, or 'other'."""
    text = (government or "").lower()
    return next((level for level, pattern in funders if re.search(pattern, text)), "other")


def load_toronto(con):
    """Registrations since 2008 and contacts in the City of Toronto's lobbyist registry.

    One row of core.lobbying_communications is one public office-holder contacted on one day about one
    registration, however many lobbyists reported it (``reports``). The registrar's yearly reports count
    each of them: 6,905 contacts for 2025, against 6,975 in this file, which has later corrections.
    """
    files = raw_files("toronto_open_data", "lobbyist_registry", "*.zip")
    if not files:
        print("note    lobbying.toronto: no files, skipped")
        return
    registrations, contacts, organizations, funding = toronto_registry(files[-1])
    for column, known in {"status": STATUSES, "client_kind": {**CLIENT_KINDS, None: None}}.items():
        if unknown := {row[column] for row in registrations} - known.keys():
            raise ValueError(f"new {column} in Toronto's registry: {unknown}")
    if unknown := {row["official_type"] for row in contacts} - OFFICIALS.keys():
        raise ValueError(f"new kinds of public office-holder: {unknown}")
    council = Council(contacts)
    for row in contacts:
        row["institution"], row["member"] = council.place(row)
    for row in funding:
        row["funder"] = funder(row["government"], CITY_FUNDERS)
    _save_raw(con, "toronto_lobbyist_registrations", registrations)
    _save_raw(con, "toronto_lobbyist_contacts", contacts)
    _save_raw(con, "toronto_lobbyist_organizations", organizations)
    table_from_rows(
        con,
        "raw.toronto_lobbyist_funding",
        FUNDING_COLUMNS,
        [[row[column] for column in FUNDING_COLUMNS] for row in funding],
    )

    def words(column, names):
        return (
            f"CASE {column} {' '.join(f"WHEN '{name}' THEN '{found}'" for name, found in names.items())} END"
        )

    replace_source(
        con,
        "core.lobbying_registrations",
        TORONTO,
        f"""
        SELECT 'toronto' AS level, registration_id, client,
            CASE WHEN is_own_name THEN 'own_name' ELSE {words("client_kind", CLIENT_KINDS)} END AS client_kind,
            lobbyist_firm,
            CASE lobbyist_type WHEN 'Consultant' THEN 'consultant' WHEN 'Voluntary' THEN 'voluntary'
                ELSE CASE WHEN client_kind IN ('Corporation', 'Partnership', 'Sole Proprietor')
                    THEN 'in_house_corporation' ELSE 'in_house_organization' END END AS lobbyist_type,
            {words("status", STATUSES)} AS status, first_approved AS start_date, last_approved AS changed_date,
            planned_end AS end_date, goal, source_file
        FROM raw.toronto_lobbyist_registrations
        """,
    )
    replace_source(
        con,
        "core.lobbying_subjects",
        TORONTO,
        """SELECT 'toronto' AS level, registration_id, unnest(subjects) AS subject, source_file
           FROM raw.toronto_lobbyist_registrations""",
    )
    replace_source(
        con,
        "core.lobbying_communications",
        TORONTO,
        f"""
        SELECT 'toronto' AS level,
            -- The registry numbers a lobbyist's contacts with one official, and not each contact.
            concat_ws('/', registration_id, group_id, contact_date, nullif(row_number() OVER (
                PARTITION BY registration_id, group_id, contact_date ORDER BY kind, institution, title, person, office), 1)
            ) AS communication_id,
            registration_id, r.client, institution, title AS official_title, contact_date, kind AS official_kind,
            member AS member_name, method, reports, c.source_file
        FROM (
            SELECT registration_id, {words("official_type", OFFICIALS)} AS kind, office, title, official AS person,
                contact_date, any_value(institution) AS institution, any_value(member) AS member,
                min(group_id::INTEGER) AS group_id, string_agg(DISTINCT method, ';' ORDER BY method) AS method,
                count(*) AS reports, any_value(source_file) AS source_file
            FROM raw.toronto_lobbyist_contacts GROUP BY registration_id, kind, office, title, person, contact_date
        ) c JOIN raw.toronto_lobbyist_registrations r USING (registration_id)
        """,
    )
    replace_source(
        con,
        "core.lobbying_funding",
        TORONTO,
        """SELECT DISTINCT 'toronto' AS level, registration_id, funder, government, program, source_file
           FROM raw.toronto_lobbyist_funding""",
    )


# --- Canada ----------------------------------------------------------------------------------

FEDERAL = "lobbying.federal"
FEDERAL_TYPES = {"1": "consultant", "2": "in_house_corporation", "3": "in_house_organization"}
# What is read of each archive: {table of schema raw: (file, {its column: ours})}, as the two data dictionaries in
# the folders describe them. The files also hold lobbyists' addresses, telephone numbers and past jobs, which are
# not loaded. Registrations since April 2024, and reports since October 2024, have their subjects in the files of
# details, several codes in one field.
SUBJECT_CODES = (
    "Codes_SubjectMatterTypesExport.csv",
    {"SUBJECT_CODE_OBJET": "code", "SMT_EN_DESC": "subject"},
)
FEDERAL_FILES = {
    "lobbying_registrations": {
        "federal_lobbying_registrations": (
            "Registration_PrimaryExport.csv",
            {
                "REG_ID_ENR": "registration_id",
                "PREV_REG_ID_ENR_PRECEDNT": "previous_id",
                "REG_NUM_ENR": "registration_number",
                "REG_TYPE_ENR": "lobbyist_type",
                "EN_CLIENT_ORG_CORP_NM_AN": "client",
                "FR_CLIENT_ORG_CORP_NM": "client_fr",
                "EN_FIRM_NM_FIRME_AN": "firm",
                "FR_FIRM_NM_FIRME": "firm_fr",
                "RGSTRNT_1ST_NM_PRENOM_DCLRNT": "registrant_first_name",
                "RGSTRNT_LAST_NM_DCLRNT": "registrant_last_name",
                "EFFECTIVE_DATE_VIGUEUR": "effective_date",
                "END_DATE_FIN": "end_date",
                "POSTED_DATE_PUBLICATION": "posted_date",
            },
        ),
        "federal_lobbying_subjects": (
            "Registration_SubjectMattersExport.csv",
            {"REG_ID_ENR": "registration_id", "SUBJECT_CODE_OBJET": "code"},
        ),
        "federal_lobbying_subject_details": (
            "Registration_SubjectMatterDetailsExport.csv",
            {"REG_ID_ENR": "registration_id", "ASSOC_SUBJECT_CODES_OBJET": "codes"},
        ),
        "federal_lobbying_institutions": (
            "Registration_GovernmentInstExport.csv",
            {"REG_ID_ENR": "registration_id", "INSTITUTION": "institution"},
        ),
        "federal_lobbying_typed_institutions": (
            "Registration_ManuallyEntered_GovernmentInstExport.csv",
            {"REG_ID_ENR": "registration_id", "OTHER_INSTITUTION_AUTRE": "institution"},
        ),
        "federal_lobbying_funding": (
            "Registration_GovtFundingExport.csv",
            {
                "REG_ID_ENR": "registration_id",
                "INSTITUTION": "institution",
                "AMOUNT_MONTANT": "amount",  # in the client's last full financial year
                "FUNDS_EXP_FIN_ATTENDU": "more_expected",  # Y or N; asked since July 2008
            },
        ),
        "federal_lobbying_subject_codes": SUBJECT_CODES,
    },
    "lobbying_communications": {
        "federal_lobbying_communications": (
            "Communication_PrimaryExport.csv",
            {
                "COMLOG_ID": "communication_id",
                "PREV_COMLOG_ID_PRECEDNT": "previous_id",
                "CLIENT_ORG_CORP_NUM": "client_number",
                "EN_CLIENT_ORG_CORP_NM_AN": "client",
                "FR_CLIENT_ORG_CORP_NM": "client_fr",
                "RGSTRNT_1ST_NM_PRENOM_DCLRNT": "registrant_first_name",
                "RGSTRNT_LAST_NM_DCLRNT": "registrant_last_name",
                "COMM_DATE": "contact_date",
                "SUBMISSION_DATE_SOUMISSION": "submitted_date",
            },
        ),
        "federal_lobbying_officials": (
            "Communication_DpohExport.csv",
            {
                "COMLOG_ID": "communication_id",
                "DPOH_FIRST_NM_PRENOM_TCPD": "first_name",
                "DPOH_LAST_NM_TCPD": "last_name",
                "DPOH_TITLE_TITRE_TCPD": "title",
                "INSTITUTION": "institution",
                "OTHER_INSTITUTION_AUTRE": "other_institution",
            },
        ),
        "federal_lobbying_communication_subjects": (
            "Communication_SubjectMattersExport.csv",
            {"COMLOG_ID": "communication_id", "SUBJECT_CODE_OBJET": "code"},
        ),
        "federal_lobbying_communication_subject_details": (
            "Communication_SubjectMatterDetailsExport.csv",
            {"COMLOG_ID": "communication_id", "SUBJECT_CODE_OBJET": "codes"},
        ),
        "federal_lobbying_communication_codes": SUBJECT_CODES,
    },
}
# Of the rows of all versions of a registration, those of the newest.
FEDERAL_NEWEST = (
    "SEMI JOIN (FROM core.lobbying_registrations WHERE level = 'federal') USING (registration_id)"
)
# The title of someone at the House of Commons who is a member, and not one of a member's staff. In small letters
# without accents. Titles are typed by hand: "Member of Parliment", "M.P.", "Député".
MEMBER_TITLE = r"^(member of (the )?(parl|house)|m\.? ?p\b|depute)"
STAFF_TITLE = r"assist|advis|staff|office|\baide\b|adjoint|conseil|chief|director|manager|\bintern\b|counsel"


def _decoded(content):
    """The text of a published CSV file: all of them are in the character set of Western Windows."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def _load_archive(con, folder):
    """Copy the files of one saved archive to schema raw. Returns its name, or None if it was not saved."""
    saved = raw_files("canada_open_data", folder, "*.zip")
    if not saved:
        print(f"note    {FEDERAL}: no archive in data/raw/canada_open_data/{folder}, skipped")
        return None
    if len(saved) > 1:
        raise ValueError(
            f"keep only the newest archive in {folder}: {', '.join(path.name for path in saved)}"
        )
    with zipfile.ZipFile(saved[0]) as archive, TemporaryDirectory() as temporary:
        # The data dictionaries have a space in one of the names, and capitals in others.
        names = {re.sub(r"\s", "", Path(name).name).lower(): name for name in archive.namelist()}
        for table, (file, columns) in FEDERAL_FILES[folder].items():
            if file.lower() not in names:
                raise ValueError(f"{saved[0].name} has no {file}, only {', '.join(sorted(names.values()))}")
            path = Path(temporary, "table.csv")
            path.write_text(_decoded(archive.read(names[file.lower()])), encoding="utf-8", newline="")
            # An empty field is written as null.
            fields = ", ".join(
                f"CASE WHEN lower(trim({theirs})) NOT IN ('', 'null') THEN trim({theirs}) END AS {ours}"
                for theirs, ours in columns.items()
            )
            con.execute(
                f"CREATE OR REPLACE TABLE raw.{table} AS SELECT {fields} FROM read_csv({sql_path(path)}, "
                "all_varchar = true, header = true, delim = ',', quote = '\"', escape = '\"')"
            )
    return saved[0].name


def load_federal(con):
    """Registrations since 1996 and monthly communication reports since 2008 of the federal registry.

    - A change to a registration is a new row that names the one before it. core.lobbying_registrations has the
      newest of each, with the day the first took effect. One without an end date is still active.
    - A corrected communication report names the first one, which is left out. Of two corrections of one report,
      only the last is kept.
    - One row of core.lobbying_communications is one official named in one report. A report has the number of the
      client, which is the middle part of the registration's number, and so leads to the registration.
    - Only members of Parliament are named, and only where the title says so plainly; ministers are listed under
      their departments, so what kind of official those are stays unknown. Lobbyists type names and titles by
      hand: a few of those called a member were never one, so a page has to check the names (DESIGN.md, 3.5).
    - Money that a client says it got or expects from governments is in core.lobbying_funding by whose money it
      is. The amounts are in raw.federal_lobbying_funding only, as are entries of $0 and those that name nobody.
    """
    archives = [_load_archive(con, folder) for folder in FEDERAL_FILES]
    if None not in archives:
        registrations, communications = archives
        _load_federal_registrations(con, registrations)
        _load_federal_funding(con, registrations)
        _load_federal_communications(con, communications)


def _federal_subjects(key, table, codes):
    """SQL for the subjects of registrations or reports: one code in a row, or since 2024 several in a field."""
    return f"""SELECT DISTINCT {key}, coalesce(c.subject, s.code) AS subject
        FROM (SELECT {key}, code FROM raw.{table}s WHERE code IS NOT NULL
            UNION SELECT {key}, trim(unnest(string_split(codes, ','))) FROM raw.{table}_details WHERE codes IS NOT NULL) s
        LEFT JOIN raw.{codes} c USING (code)"""


def _load_federal_registrations(con, archive):
    found = con.execute("SELECT DISTINCT lobbyist_type FROM raw.federal_lobbying_registrations").fetchall()
    if unknown := {kind for (kind,) in found} - FEDERAL_TYPES.keys():
        raise ValueError(f"new types of federal registration: {unknown}")
    kinds = " ".join(f"WHEN '{code}' THEN '{kind}'" for code, kind in FEDERAL_TYPES.items())
    client = "strip_accents(lower(client))"
    replace_source(
        con,
        "core.lobbying_registrations",
        FEDERAL,
        f"""
        WITH RECURSIVE published AS (
            SELECT * REPLACE (coalesce(client, client_fr) AS client, coalesce(firm, firm_fr) AS firm,
                TRY_CAST(effective_date AS DATE) AS effective_date, TRY_CAST(end_date AS DATE) AS end_date,
                TRY_CAST(posted_date AS DATE) AS posted_date)
            FROM raw.federal_lobbying_registrations
        ), newest AS (
            FROM published r WHERE NOT EXISTS (FROM published n WHERE n.previous_id = r.registration_id)
        ), versions AS (  -- UNION and not UNION ALL, so that a circle ends
            SELECT registration_id AS newest_id, registration_id, previous_id, effective_date FROM newest
            UNION SELECT v.newest_id, r.registration_id, r.previous_id, r.effective_date
            FROM versions v JOIN published r ON r.registration_id = v.previous_id
        ), started AS (
            SELECT newest_id AS registration_id, min(effective_date) AS start_date FROM versions GROUP BY 1
        )
        SELECT 'federal' AS level, registration_id, client,
            CASE WHEN contains({client}, strip_accents(lower(registrant_first_name)))
                    AND contains({client}, strip_accents(lower(registrant_last_name))) THEN 'own_name'
                WHEN lobbyist_type = '2' THEN 'corporation' END AS client_kind,
            CASE WHEN lobbyist_type = '1' THEN firm END AS lobbyist_firm,
            CASE lobbyist_type {kinds} END AS lobbyist_type,
            CASE WHEN end_date IS NULL THEN 'active' ELSE 'inactive' END AS status,
            start_date, coalesce(posted_date, effective_date) AS changed_date, end_date, '{archive}' AS source_file
        FROM newest JOIN started USING (registration_id)
        """,
    )
    replace_source(
        con,
        "core.lobbying_subjects",
        FEDERAL,
        f"""SELECT 'federal' AS level, registration_id, subject, '{archive}' AS source_file
            FROM ({_federal_subjects("registration_id", "federal_lobbying_subject", "federal_lobbying_subject_codes")}) {FEDERAL_NEWEST}""",
    )
    replace_source(
        con,
        "core.lobbying_targets",
        FEDERAL,
        f"""SELECT DISTINCT 'federal' AS level, registration_id, 'institution' AS target_type, institution AS target,
                '{archive}' AS source_file
            FROM (FROM raw.federal_lobbying_institutions UNION FROM raw.federal_lobbying_typed_institutions) {FEDERAL_NEWEST}
            WHERE institution IS NOT NULL""",
    )


def _load_federal_funding(con, archive):
    """Clients pick a federal institution from the registry's list or type a government's name by hand."""

    def plain(name):  # without the short name: "Health Canada (HC)"
        return re.sub(r"\s*\([^()]*\)\s*$", "", name).lower()

    def names(table):
        found = con.execute(
            f"SELECT DISTINCT institution FROM raw.{table} WHERE institution IS NOT NULL ORDER BY ALL"
        )
        return [name for (name,) in found.fetchall()]

    listed = {plain(name) for name in names("federal_lobbying_institutions")}
    table_from_rows(
        con,
        "raw.federal_lobbying_funders",
        {"institution": "VARCHAR", "funder": "VARCHAR"},
        [
            (name, "federal" if plain(name) in listed else funder(name))
            for name in names("federal_lobbying_funding")
        ],
    )
    replace_source(
        con,
        "core.lobbying_funding",
        FEDERAL,
        f"""SELECT DISTINCT 'federal' AS level, registration_id, funder, institution AS government, '{archive}' AS source_file
            FROM raw.federal_lobbying_funding JOIN raw.federal_lobbying_funders USING (institution) {FEDERAL_NEWEST}
            WHERE TRY_CAST(amount AS DECIMAL(18, 2)) IS DISTINCT FROM 0""",
    )


def _load_federal_communications(con, archive):
    replace_source(
        con,
        "core.lobbying_communications",
        FEDERAL,
        f"""
        WITH reports AS (
            FROM raw.federal_lobbying_communications r
            WHERE NOT EXISTS (FROM raw.federal_lobbying_communications n WHERE n.previous_id = r.communication_id)
            QUALIFY row_number() OVER (PARTITION BY coalesce(previous_id, communication_id)
                ORDER BY submitted_date DESC, communication_id::BIGINT DESC) = 1
        ), registrations AS (  -- a few old numbers were given to two registrations, one after the other
            SELECT split_part(p.registration_number, '-', 2) AS client_number, max_by(registration_id, r.start_date) AS registration_id
            FROM raw.federal_lobbying_registrations p JOIN core.lobbying_registrations r USING (registration_id)
            WHERE r.level = 'federal' GROUP BY 1
        ), subjects AS (
            SELECT communication_id, string_agg(subject, ';' ORDER BY subject) AS subject
            FROM ({_federal_subjects("communication_id", "federal_lobbying_communication_subject", "federal_lobbying_communication_codes")}) GROUP BY communication_id
        ), officials AS (
            SELECT *, strip_accents(lower(title)) AS plain_title,
                row_number() OVER (PARTITION BY communication_id
                    ORDER BY last_name, first_name, title, institution, other_institution) AS place
            FROM (SELECT DISTINCT * FROM raw.federal_lobbying_officials)
        ), placed AS (
            SELECT *, coalesce(regexp_matches(institution, '^(Members of the )?House of Commons') AND regexp_matches(plain_title, '{MEMBER_TITLE}')
                AND NOT regexp_matches(plain_title, '{STAFF_TITLE}'), false) AS is_member
            FROM officials
        )
        SELECT 'federal' AS level, communication_id || '/' || place AS communication_id,
            registration_id, coalesce(client, client_fr) AS client,
            CASE WHEN coalesce(institution, 'Other') LIKE 'Other%' THEN coalesce(other_institution, institution)
                ELSE institution END AS institution,
            title AS official_title, CASE WHEN is_member THEN 'member' END AS official_kind,
            CASE WHEN is_member THEN concat_ws(' ', first_name, last_name) END AS member_name,
            1 AS reports, subject, TRY_CAST(contact_date AS DATE) AS contact_date, '{archive}' AS source_file
        FROM placed JOIN reports USING (communication_id) LEFT JOIN subjects USING (communication_id)
        LEFT JOIN registrations USING (client_number)
        """,
    )


LOADERS = {"federal": load_federal, "ontario": load_ontario, "toronto": load_toronto}
