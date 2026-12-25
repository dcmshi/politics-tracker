"""Ontario bills and recorded votes, on made-up pages in the older and newer layouts."""

from collections import defaultdict
from datetime import date

import pytest

from ingest import legislatures

BASE = "https://www.ola.org/en/legislative-business/house-documents"


@pytest.fixture
def members():
    """A stand-in for the member pages, with two MPPs who share a last name."""

    def row(name, riding, party):
        return {
            "slug": name,
            "person_name": name,
            "parliament": 41,
            "riding": riding,
            "party": party,
            "start_date": date(2014, 6, 12),
            "end_date": None,
        }

    found = legislatures._Members.__new__(legislatures._Members)
    found.by_slug = defaultdict(list)
    found.by_slug |= {
        name: [row(name, riding, party)]
        for name, riding, party in (
            ("Ann Miller", "Parry Sound—Muskoka", "Blue"),
            ("Paul Miller", "Hamilton East—Stoney Creek", "Orange"),
            ("Bill O’Toole", "Durham", "Blue"),
            ("Teresa Del Duca", "Vaughan", "Red"),
        )
    }
    return found


@pytest.fixture
def divisions(tmp_path, monkeypatch, members):
    """The votes read from the table rows of an older sitting-day page."""
    monkeypatch.setattr(legislatures, "ROOT", tmp_path)

    def read(rows, session="parliament-41/session-1", day="2014-12-09"):
        path = tmp_path / f"{day}--votes-proceedings.html"
        path.write_text(
            f'<html><head><link rel="canonical" href="{BASE}/{session}/{day}/votes-proceedings"></head>'
            f"<body><table>{rows}</table></body></html>",
            encoding="utf-8",
        )
        return list(legislatures._votes(legislatures._printed_divisions(path), members))

    return read


def text_row(english, french="En français"):
    return f"<tr><td colspan=2><p>{english}</p></td><td colspan=2><p>{french}</p></td></tr>"


def side(heading, *cells):
    names = "".join(f"<td>{''.join(f'<p>{name}</p>' for name in cell)}</td>" for cell in cells)
    return f"<tr><td colspan=4><p>{heading}</p></td></tr><tr>{names}</tr>"


def test_older_votes_name_the_members(divisions):
    page = (
        text_row("INTRODUCTION OF BILLS")
        + text_row("Bill 7, An Act respecting something else.")
        + text_row("DEFERRED VOTES")
        + text_row("Third Reading of Bill 55, An Act to implement Budget measures.")
        + text_row("Carried on the following division:-")
        + side("AYES / POUR - 3", ["Miller (Parry Sound-Muskoka)", "Del Duca"], ["O'Toole"])
        + side("NAYS / CONTRE – 1", ["Miller (Hamilton East–Stoney Creek)"])
        + text_row("The Bill passed.")
    )
    ((vote, ballots),) = divisions(page)
    assert vote["vote_id"] == "41-1/2014-12-09/1"
    assert (vote["session"], vote["vote_date"]) == ("41-1", date(2014, 12, 9))
    assert vote["subject"] == "Third Reading of Bill 55, An Act to implement Budget measures."
    assert (vote["bill_number"], vote["result"], vote["yeas"], vote["nays"]) == ("55", "Carried", 3, 1)
    assert [(b["person_name"], b["party"], b["ballot"]) for b in ballots] == [
        ("Ann Miller", "Blue", "yes"),
        ("Teresa Del Duca", "Red", "yes"),
        ("Bill O’Toole", "Blue", "yes"),
        ("Paul Miller", "Orange", "no"),
    ]


@pytest.mark.parametrize(
    ("line", "subject", "result"),
    [
        (
            "The deferred vote on the motion for Second Reading of Bill 9, An Act to amend the Act, 1998, "
            "was carried on the following division:-",
            "Second Reading of Bill 9, An Act to amend the Act, 1998",
            "Carried",
        ),
        (
            "The question having been put on the motion for Second Reading of Bill 9, An Act to tax, "
            "it was lost on the following division:-",
            "Second Reading of Bill 9, An Act to tax",
            "Lost",
        ),
        (
            "The question having been put on Mr. Example's Resolution Number 16, it was lost on the "
            "following division.",
            "Mr. Example's Resolution Number 16",
            "Lost",
        ),
        (
            # A vote to end the debate is not a vote on the bill.
            "The deferred vote on the motion for closure on the motion for Third Reading of Bill 9, "
            "An Act to tax, was carried on the following division:-",
            "Motion for closure on the motion for Third Reading of Bill 9, An Act to tax",
            "Carried",
        ),
    ],
)
def test_subject_printed_in_the_result_line(divisions, line, subject, result):
    ((vote, _),) = divisions(text_row(line) + side("AYES / POUR - 1", ["Del Duca"]))
    assert (vote["subject"], vote["result"]) == (subject, result)


def test_votes_to_adjourn_have_totals_only_and_the_debate_goes_on(divisions):
    page = (
        text_row("Second Reading of Bill 4, An Act to try.")
        + text_row(
            "Mr. Miller moved adjournment of the debate, which motion was lost on the following division:-"
        )
        + text_row("Ayes - 5 Nays - 29", "Pour - 5 Contre - 29")
        + text_row("Carried on the following division:-")
        + side("AYES / POUR - 1", ["Del Duca"])
    )
    (adjourn, no_ballots), (reading, ballots) = divisions(page)
    assert (adjourn["yeas"], adjourn["nays"], adjourn["result"], no_ballots) == (5, 29, "Lost", [])
    assert reading["subject"].startswith("Second Reading of Bill 4")
    assert len(ballots) == 1


def test_riding_printed_below_the_name_and_headings_repeated_on_a_new_page(divisions):
    def line(*cells):
        return f"<tr>{''.join(f'<td>{cell}</td>' for cell in cells)}</tr>"

    page = (
        line("", "AYES / POUR - 3", "")
        + line("Del Duca", "Miller", "")
        + line("O'Toole", "(Parry Sound-Muskoka)", "")
        + line("AYES / POUR - Continued")
        + line("NAYS / CONTRE - 1")
        + line("NAYS")
        + line("", "Miller", "")
        + line("", "(Hamilton East-Stoney Creek)", "")
        + text_row("And the Bill was accordingly read the second time.")
    )
    ((vote, ballots),) = divisions(page)
    assert (vote["yeas"], vote["nays"]) == (3, 1)
    assert [(b["person_name"], b["ballot"]) for b in ballots] == [
        ("Teresa Del Duca", "yes"),
        ("Ann Miller", "yes"),
        ("Bill O’Toole", "yes"),
        ("Paul Miller", "no"),
    ]


def test_names_printed_twice_are_not_two_votes(divisions):
    # The page of 2019-04-04 prints two of four columns twice, so the other names are missing.
    page = side("AYES / POUR - 4", ["Del Duca"], ["O'Toole"], ["Del Duca"], ["O'Toole"])
    page += side("NAYS / CONTRE - 1", ["Miller (Parry Sound-Muskoka)"])
    ((vote, ballots),) = divisions(page)
    assert (vote["yeas"], vote["nays"]) == (4, 1)
    assert [(b["person_name"], b["ballot"]) for b in ballots] == [
        ("Teresa Del Duca", "yes"),
        ("Bill O’Toole", "yes"),
        ("Ann Miller", "no"),
    ]
    longer = page.replace("POUR - 4", "POUR - 9")
    assert divisions(longer)[0][1] == []  # too many missing to show who voted


def test_two_names_in_one_place_and_marks_for_nobody(divisions):
    page = side("AYES / POUR - 4", ["Del Duca O'Toole", "_____________"], ["miller (Parry Sound-Muskoka)"])
    ((_, ballots),) = divisions(page)
    assert [b["person_name"] for b in ballots] == ["Teresa Del Duca", "Bill O’Toole", "Ann Miller"]


def test_names_run_together_are_not_guessed_at(divisions):
    names = "".join(f"<p>Arnott Guzzo Example{n}</p>" for n in range(20))
    page = f"<tr><td><p>AYES / POUR - 60</p></td></tr><tr><td>{names}</td></tr>"
    ((vote, ballots),) = divisions(page, "parliament-36/session-1", "1997-12-16")
    assert (vote["session"], vote["yeas"], ballots) == ("36-1", 60, [])


@pytest.mark.parametrize(
    ("rows", "status"),
    [
        (
            [
                ["June 24, 2004", "-", "Ordered referred to Standing Committee", "Justice Policy"],
                ["June 24, 2004", "Second Reading", "Carried", "-"],
                ["May 11, 2004", "First Reading", "Carried", "-"],
            ],
            "Second Reading: Carried",
        ),
        (
            [
                ["June 24, 2004", "Second Reading", "Vote", "Carried on division", "-"],
                ["May 11, 2004", "First Reading", "Vote", "Carried", "-"],
            ],
            "Second Reading: Vote - Carried on division",
        ),
    ],
)
def test_bill_steps_in_both_layouts(tmp_path, monkeypatch, rows, status):
    monkeypatch.setattr(legislatures, "ROOT", tmp_path)
    path = tmp_path / "parliament-38--session-1--bill-80.html"
    table = "".join(f"<tr>{''.join(f'<td>{cell}</td>' for cell in row)}</tr>" for row in rows)
    path.write_text(
        '<h1 class="bill-title">Bill 80, Gasoline Act, 2004</h1>'
        '<div class="bill-sponsors"><p>Crozier, Bruce</p></div>'
        f'<div class="bill-status-tab"><table><tr></tr>{table}</table></div>',
        encoding="utf-8",
    )
    bill = legislatures._bill_record(path)
    assert (bill["bill_id"], bill["sponsor"], bill["status"]) == ("38-1/80", "Bruce Crozier", status)
    assert (bill["introduced_date"], bill["latest_date"]) == (date(2004, 5, 11), date(2004, 6, 24))


def test_senate_line_items_in_the_layouts_before_and_after_april_2020(con, raw_dir, rows, monkeypatch):
    monkeypatch.setattr(legislatures, "ROOT", raw_dir.parents[1])
    folder = raw_dir / "senate_expenses" / "details"
    folder.mkdir(parents=True)
    pages = {
        "2019-Q3-Travel-Senators-1.html": (
            ["Traveller", "Start Week of", "End Week of", "Total Amount (before tax)"],
            [["Doe, Ann", "2019-05-12", "2019-05-18", "$20.50"], ["", "2019-06-02", "2019-06-08", "$1.00"]],
        ),
        "2019-Q3-Hospitality-Senators-1.html": (
            ["Date (Month of)", "Provider", "Amount (before tax)"],
            [["2019-05", "Café", "$3.00"], ["Grand Total", "$3.00"]],
        ),
        "2024-Q3-Contract-Senators-1.html": (
            ["Subject", "Original Contract Value", "Current Contract Value", "Comment"],
            [["Training", "$10.00", "$12.00", "amended"]],
        ),
    }
    for name, (header, body) in pages.items():
        lines = "".join(f"<tr>{''.join(f'<td>{cell}</td>' for cell in row)}</tr>" for row in [header, *body])
        (folder / name).write_text(
            f'<div class="proactive-profile"><h2>Doe, Ann</h2></div><table>{lines}</table>', encoding="utf-8"
        )
    legislatures.load_senate_expense_details(con)
    found = rows(con, "SELECT * FROM raw.senate_expense_details ORDER BY quarter, kind DESC, start_date")
    assert [(r["kind"], r["start_date"], r["date_precision"], r["amount"]) for r in found] == [
        ("travel", "2019-05-12", "week", 20.5),
        ("travel", "2019-06-02", "week", 1.0),
        ("hospitality", "2019-05", "month", 3.0),
        ("contract", None, None, None),
    ]
    assert {r["person_name"] for r in found} == {"Ann Doe"}
    assert found[1]["traveller"] == "Doe, Ann"  # printed on the first trip only
    assert found[3]["current_contract_value"] == 12
