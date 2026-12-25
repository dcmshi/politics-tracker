"""Reading documents: text, parts, checks, budget, incremental runs and loading. Nothing is sent."""

import io
import json
import sys
from datetime import timedelta
from pathlib import Path

import pypdfium2
import pytest
import requests
from PIL import Image

import analysis.__main__ as command
from analysis import client, estimate, evaluate, extract, inventory, ocr, settings, text
from ingest import __main__ as runner
from ingest import analysis as loader
from ingest.sectors import SECTORS

PROSE = "The program cost $8.1 million in 2025-26, which was more than the ministry had planned to spend."


def write_pdf(path, pages, bookmarks=()):
    """A small PDF with one string per page; None is a page holding only a picture, "" an empty one.

    ``bookmarks`` are (title, index of the page).
    """
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    objects.append(
        "<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 "
        "/Length 1 >>\nstream\n0\nendstream"
    )
    kids = []
    for words in pages:
        if isinstance(words, list):  # a table: each cell at its place
            cells = [
                f"1 0 0 1 {40 + 120 * column} {740 - 14 * number} Tm ({cell}) Tj"
                for number, row in enumerate(words)
                for column, cell in enumerate(row)
            ]
            stream = f"BT /F1 10 Tf {' '.join(cells)} ET"
        elif words is None:
            stream = "q 600 0 0 780 0 0 cm /Im1 Do Q"
        else:
            lines = " ".join(f"({line}) Tj 0 -14 Td" for line in words.split("\n") if line)
            stream = f"BT /F1 10 Tf 40 740 Td {lines} ET" if words else ""
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 780] "
            f"/Resources << /Font << /F1 3 0 R >> /XObject << /Im1 4 0 R >> >> /Contents {len(objects)} 0 R >>"
        )
        kids.append(f"{len(objects)} 0 R")
    if bookmarks:
        first = len(objects) + 2
        last = first + len(bookmarks) - 1
        objects[0] = f"<< /Type /Catalog /Pages 2 0 R /Outlines {first - 1} 0 R >>"
        objects.append(f"<< /Type /Outlines /First {first} 0 R /Last {last} 0 R /Count {len(bookmarks)} >>")
        for number, (title, page) in enumerate(bookmarks, first):
            onward = f"/Next {number + 1} 0 R" if number < last else ""
            back = f"/Prev {number - 1} 0 R" if number > first else ""
            objects.append(
                f"<< /Title ({title}) /Parent {first - 1} 0 R {onward} {back} /Dest [{kids[page]} /Fit] >>"
            )
    objects[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(kids)}] >>"
    body, offsets = "%PDF-1.4\n", []
    for number, content in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{content}\nendobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    end = f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(body)}\n%%EOF"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"{body}xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}{end}".encode("latin-1"))
    return path


@pytest.fixture
def config(raw_dir):
    """The real settings, on empty folders."""
    return settings.load(raw_dir.parent)


@pytest.fixture
def report_pdf(raw_dir):
    path = raw_dir / "reports" / "auditor_general_ontario" / "ar2024--roads_en24.pdf"
    return write_pdf(path, [PROSE, "Second page.\nThe ministry did not check 14 of 20 road contracts."])


@pytest.fixture
def document(config, report_pdf):
    [found] = inventory.documents(config, ["auditor_general_ontario"])
    return found


def finding(page=1, quote="The program cost $8.1 million in 2025-26", amount: float | None = 8.1, **values):
    return {
        "organization": "Ministry of Roads",
        "program": None,
        "kind": "finding",
        "number": None,
        "sector": "Transportation and infrastructure",
        "finding": "The program cost more than planned.",
        "seriousness": "not_stated",
        "seriousness_from": None,
        "seriousness_basis": None,
        "answer": None,
        "response": None,
        "target_date": None,
        "status": None,
        "status_from": None,
        "follows_up": None,
        "amount": amount,
        "unit": "millions",
        "amount_kind": "cost_overrun",
        "period": "2025-26",
        "page": page,
        "quote": quote,
        **values,
    }


def section(heading="Roads", first=1, last=2, summary="Roads cost more than planned."):
    return {"heading": heading, "first_page": first, "last_page": last, "summary": summary}


def amount(number, unit="millions", **values):
    return {"measure": None, "kind": "actual", "period": None, "amount": number, "unit": unit, **values}


def figure(quote, *amounts, page=1):
    names = {"organization": None, "program": None, "label": "Roads", "category": "spending"}
    return {
        **names,
        "is_total": False,
        "reference": None,
        "amounts": list(amounts),
        "page": page,
        "quote": quote,
    }


FACTS = {"audit_type": None, "period_audited": None, "rating": None}


def audit(*findings, sections=None, figures=(), **facts):
    sections = [section()] if sections is None else sections
    return json.dumps(
        {
            "document": {**FACTS, **facts},
            "sections": sections,
            "findings": list(findings),
            "figures": list(figures),
        }
    )


JOINED = json.dumps({"summary": "All of it."})


class FakeClient:
    """Answers in turn with the texts given; an exception is raised instead."""

    def __init__(self, *answers, cost=0.001):
        self.answers, self.cost, self.asked = list(answers), cost, []

    def ask(self, model, messages, max_tokens, input_tokens, schema=None, plugins=None, fee=0.0):
        self.asked.append((model.id, messages))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        words, finish = answer if isinstance(answer, tuple) else (answer, "stop")
        return client.Reply(words, finish, model.id, 1000, 100, self.cost, 1.0, [])


# --- Text ---


def test_text_and_kind_of_each_page(tmp_path):
    shifted = "\n".join(["7KLV SDJH FDQQRW EH UHDG".lower().replace("e", "x").replace("u", "q")] * 8)
    path = write_pdf(
        tmp_path / "a.pdf", [PROSE, None, "", shifted, "Total ........................ 5,000,000 dollars"]
    )
    pages = text.read_pdf(path)
    assert [page.status for page in pages] == ["text", "no_text", "blank", "junk", "text"]
    assert pages[0].text == PROSE
    assert pages[4].text == "Total ... 5,000,000 dollars"
    assert pages[0].tokens > 15


def test_another_alphabet_is_not_junk():
    assert not text.is_junk("ᐅᓂᒃᑳᓕᐊᖓ ᑲᓇᑕᒥ ᑕᒻᒪᖅᓯᒪᔪᖅᓯᐅᖅᑎᐅᑉ ᓄᓇᕗᒥ 2025 " * 10)


def test_a_scan_with_a_stamp_is_not_text_but_a_cover_is():
    stamp = "Attachment 2 to report EX14.5, page 3"
    assert text.page_status(stamp, image_share=0.9) == "no_text"
    assert text.page_status(stamp, image_share=0.9, is_cover=True) == "text"
    assert text.page_status(stamp, image_share=0.1) == "text"


def test_words_broken_over_lines_are_joined():
    assert text.tidy("expendi\ufffe\r\ntures  of\u00a0$5\r\n\r\n\r\nnext") == "expenditures of $5\nnext"


def test_text_is_kept_and_read_again_only_if_the_file_changes(config, report_pdf, monkeypatch):
    reads = []
    real = text.read_pdf
    monkeypatch.setattr(text, "read_pdf", lambda path: reads.append(path) or real(path))
    first = inventory.documents(config, ["auditor_general_ontario"])
    assert inventory.documents(config, ["auditor_general_ontario"]) == first
    assert len(reads) == 1
    write_pdf(report_pdf, [PROSE, "Changed."])
    [changed] = inventory.documents(config, ["auditor_general_ontario"])
    assert len(reads) == 2
    assert changed.sha256 != first[0].sha256


def test_a_table_keeps_its_columns(tmp_path):
    """Without them nobody could tell that the second row has no family travel."""
    rows = [("Member", "Riding", "Family", "Total"), ("Arnott", "1,205", "330", "1,535")]
    rows += [
        ("Bailey", "2,410", "", "2,410"),
        ("Crack", "3,015", "47", "3,062"),
        ("Dong", "455", "", "455"),
        ("Fife", "518", "", "518"),
    ]
    path = write_pdf(tmp_path / "a.pdf", [rows])
    lines = text.read_pdf(path)[0].text.split("\n")
    assert [line.split() for line in lines[1:3]] == [
        ["Arnott", "1,205", "330", "1,535"],
        ["Bailey", "2,410", "2,410"],
    ]
    assert lines[2].index("2,410", 30) == lines[1].index("1,535")


def test_columns_of_prose_are_not_run_together():
    beside = "the ministry did not check these   roads were repaired without a contract"
    assert text.has_columns_of_prose("\n".join([beside] * 6))
    assert not text.has_columns_of_prose("\n".join(["Roads and bridges repair   1,205   330   1,535"] * 6))


def test_a_page_in_two_files_is_read_in_the_shorter_one(config, raw_dir):
    folder = raw_dir / "reports" / "auditor_general_ontario"
    chapter, other = ("\n".join([f"{word} {PROSE}"] * 9) for word in ("Roads", "Schools"))
    write_pdf(folder / "ar2024--whole.pdf", [other, chapter, "Index of the topics in this report"])
    write_pdf(folder / "ar2024--chapter.pdf", [chapter])
    write_pdf(folder / "ar2024--copy-of-chapter.pdf", [chapter, ""])
    found = inventory.documents(config, ["auditor_general_ontario"])
    assert [(item.path.name, item.repeated) for item in found] == [
        ("ar2024--whole.pdf", {2: "reports/auditor_general_ontario/ar2024--chapter.pdf"}),
        ("ar2024--chapter.pdf", {}),
    ]
    fake = FakeClient(audit(finding()))
    result = extract.analyze(fake, config, found[0])
    assert "Schools" in fake.asked[0][1][1]["content"]
    assert "Roads" not in fake.asked[0][1][1]["content"].split("<pages>")[1]
    assert list(result["pages_repeated"]) == ["2"]


def test_a_damaged_file_is_reported_not_fatal(config, raw_dir):
    path = raw_dir / "pbo" / "publications" / "broken.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"%PDF-1.4 nothing more")
    [broken] = inventory.documents(config, ["pbo"])
    assert (broken.pages, broken.error) == (0, "the file could not be opened")


def test_web_page_is_one_page_of_its_main_content(config, raw_dir):
    path = raw_dir / "reports" / "ola_bills" / "session-1--bill-1.html"
    path.parent.mkdir(parents=True)
    path.write_text(
        "<body><nav>Menu</nav><div role='main'><p>Bill 1, An Act respecting roads</p>"
        "<script>x()</script><p>pays $5.</p></div></body>",
        encoding="utf-8",
    )
    [bill] = inventory.documents(config, ["ontario_bills"])
    [page] = text.pages_of(bill.path, bill.sha256, config.texts)
    assert page.text == "Bill 1, An Act respecting roads\npays $5."


# --- Inventory and settings ---


def test_details_come_from_the_newest_pull_log(config, raw_dir, report_pdf):
    pulls = raw_dir / "_pulls"
    pulls.mkdir()
    item = {"source": "reports", "subdir": "auditor_general_ontario", "filename": report_pdf.name}
    for day, title in (("01", "Old"), ("02", "Roads")):
        line = {**item, "url": "https://example.org/r.pdf", "title": title, "date": "June 5, 2024"}
        (pulls / f"reports-2026-12-{day}.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
    [found] = inventory.documents(config, ["auditor_general_ontario"])
    assert (found.title, found.date, found.url) == ("Roads", "2024-06-05", "https://example.org/r.pdf")


@pytest.mark.parametrize(
    ("name", "date"),
    [("ar1997--308en97.pdf", "1997"), ("AR_OAPC_en25.pdf", "2025"), ("LIBARC-1415-246.pdf", None)],
)
def test_year_from_a_file_name(name, date):
    assert inventory.date_from_name(name) == date


def test_newest_first_and_the_limit_is_per_family(config, raw_dir):
    for name in ("2019-ontario-budget-en.pdf", "2026-ontario-budget-en.pdf"):
        write_pdf(raw_dir / "reports" / "ontario_budget" / name, [PROSE + name])
    write_pdf(raw_dir / "pbo" / "publications" / "RP-1.pdf", [PROSE])
    found = inventory.documents(config, limit=1)
    assert [document.path.name for document in found] == ["RP-1.pdf", "2026-ontario-budget-en.pdf"]


def test_only_takes_families_and_file_names(config, report_pdf, raw_dir):
    write_pdf(raw_dir / "pbo" / "publications" / "RP-1.pdf", [PROSE])
    assert list(inventory.chosen(config, ["pbo"])) == ["pbo"]
    assert list(inventory.chosen(config, ["roads_en24.pdf"])) == ["auditor_general_ontario"]
    assert inventory.chosen(config, ["toronto"]) == {}


def test_every_family_has_a_prompt_and_a_strict_schema(config):
    def objects(schema):
        if isinstance(schema, dict):
            if schema.get("type") == "object":
                yield schema
            for value in schema.values():
                yield from objects(value)

    for family in config.families.values():
        schema = family.type.schema
        assert family.type.prompt
        assert "summary" in schema["properties"]["sections"]["items"]["properties"]
        # Strict mode: every field is required and nothing else is allowed; unknown is null.
        for item in objects(schema):
            assert item["required"] == list(item["properties"])
            assert item["additionalProperties"] is False
        for name in set(extract.LISTS) & set(schema["properties"]):
            assert {"page", "quote"} <= set(schema["properties"][name]["items"]["properties"])


# --- Parts and checks ---


def pages(*tokens):
    return [text.Page(n, "word " * count, "text", count) for n, count in enumerate(tokens, 1)]


def test_parts_hold_whole_pages_up_to_the_limit():
    parts = extract.parts_of([*pages(40, 40, 40), text.Page(4, "", "blank", 0)], extract.Limits(100))
    assert [part.span for part in parts] == ["1-2", "3-3"]
    assert extract.parts_of([text.Page(1, "", "no_text", 0)], extract.Limits(100)) == []


def test_a_page_over_the_limit_is_cut_at_line_ends():
    long = text.Page(7, "\n".join(["one two three four"] * 50), "text", 250)
    parts = extract.parts_of([long], extract.Limits(60))
    assert len(parts) > 3
    assert {part.span for part in parts} == {"7-7"}
    assert "\n".join(part.pages[0][1] for part in parts) == long.text


def test_pages_of_figures_make_smaller_parts_than_prose():
    row = "Transit 10.5 12.0 1.5"  # three numbers on a line: an answer of 3 x 10 + 20
    table = [text.Page(number, "\n".join([row] * 10), "text", 0) for number in (1, 2, 3)]
    parts = extract.parts_of(table, extract.Limits(10_000, 1000, 10, 20))
    assert [part.span for part in parts] == ["1-2", "3-3"]
    assert [part.span for part in extract.parts_of(table, extract.Limits(10_000, 250, 10, 20))] == [
        "1-1",
        "1-1",
        "2-2",
        "2-2",
        "3-3",
        "3-3",
    ]


PART = extract.Part([(1, PROSE), (2, "Roads 1,250.5 (300)\nBridges cost “one million dollars”.")])


@pytest.mark.parametrize(
    ("record", "reason"),
    [
        (finding(), None),
        (finding(quote="The  program cost\n$8.1 million"), None),
        (finding(amount=None), None),
        (finding(quote="The program cost $8.2 million"), "the quote is not in the text"),
        (finding(quote=""), "it has no quote"),
        (finding(amount=9.0), "the amount is not in the quote"),
        (finding(2, "Roads 1,250.5 (300)", -300), None),
        (finding(2, "Roads 1,250.5 (300)", 1250.5), None),
        (finding(2, 'Bridges cost "one million dollars"', 1), None),
    ],
)
def test_a_record_holds_only_with_its_quote_and_number(record, reason):
    assert extract.check_record(record, PART) == reason


def test_amounts_of_a_row_are_checked_one_by_one(document):
    row = figure("Roads 1,250.5 (300)", amount(1250.5), amount(-300), amount(950.5), page=2)
    checked = extract.check(audit(figures=[row]), document.family.type.schema, PART)
    assert [entry["amount"] for entry in checked.value["figures"][0]["amounts"]] == [1250.5, -300]
    [rejected] = checked.rejected
    assert [entry["amount"] for entry in rejected["record"]["amounts"]] == [950.5]
    empty = extract.check(audit(figures=[figure("Roads", page=2)]), document.family.type.schema, PART)
    assert empty.rejected[0]["reason"] == "it has no amount"


def test_amounts_that_look_like_money():
    words = "In 2025 it cost $8.1 million, or 12.5% of 1,234,567 and $300; 1.5 billion on page 12. $300 again"
    assert text.amounts_in(words) == {8.1: "8.1", 1234567.0: "1,234,567", 300.0: "300", 1.5: "1.5"}


def test_numbers_are_counted_for_the_estimate():
    lines = [
        "It cost $8.1 million in 2025, 12 months late.",  # one: a sentence
        "Transit 10.5 12.0 (1.5) 14.3% 2025",  # three: a row, without the percentage and the year
        "Report 5 | Page 19 of 21",
        "June 4, 2025",
    ]
    assert text.count_amounts("\n".join(lines)) == (4, 2)


def test_what_was_left_out_is_counted(document):
    schema = document.family.type.schema
    checked = extract.check(audit(finding()), schema, PART)
    assert (checked.printed, checked.missing, checked.coverage) == (2, [(2, "1,250.5")], 0.5)


@pytest.mark.parametrize(
    ("rating", "kept"),
    [
        (("high", "auditor_rating", "more than the ministry had planned"), "high"),
        (("high", "stated_facts", "it was a scandal"), "not_stated"),  # not in the report
        (("medium", "stated_facts", None), "not_stated"),
        (("not_stated", None, None), "not_stated"),
    ],
)
def test_seriousness_needs_words_of_the_document(document, rating, kept):
    level, source, basis = rating
    given = finding(seriousness=level, seriousness_from=source, seriousness_basis=basis)
    checked = extract.check(audit(given), document.family.type.schema, PART)
    [found] = checked.value["findings"]
    assert found["seriousness"] == kept
    assert (found["seriousness_basis"] is None) == (kept == "not_stated")
    assert checked.rejected == []


def test_sectors_come_from_the_projects_own_list(config):
    kind = config.families["auditor_general_canada"].type
    allowed = kind.schema["properties"]["findings"]["items"]["properties"]["sector"]["enum"]
    assert allowed == [name for name, *_ in SECTORS] + [None]
    assert all(f"- {name}: " in kind.prompt for name, *_ in SECTORS)
    assert "{{" not in kind.prompt


def test_facts_about_the_document_must_be_printed(config, document):
    config.config["chunk_tokens"] = 25  # a part per page
    first = audit(finding(), sections=[section(last=1)], rating="excellent", period_audited="2025-26")
    second = audit(sections=[section("B", 2, 2)], audit_type="follow_up", period_audited="road contracts")
    result = extract.analyze(FakeClient(first, second, JOINED), config, document)
    assert result["facts"] == {"audit_type": "follow_up", "period_audited": "2025-26", "rating": None}


def test_a_wrong_page_is_corrected_from_the_quote():
    record = finding(page=2)
    assert extract.check_record(record, PART) is None
    assert record["page"] == 1


def test_answers_must_fit_the_schema(document):
    schema = document.family.type.schema
    assert extract.check(f"```json\n{audit(finding())}\n```", schema, PART).accepted == 1
    assert "not JSON" in extract.check("Here it is:", schema, PART).problems[0]
    bad = finding()
    del bad["unit"]
    assert extract.check(audit(bad), schema, PART).value is None


def test_a_bad_answer_is_asked_for_again_then_escalated(config, document):
    fake = FakeClient("no", audit(finding(quote="Made up $8.1")), audit(finding()))
    result = extract.analyze(fake, config, document)
    models = [name for name, _ in fake.asked]
    assert models == [config.model("extract").id] * 2 + [config.model("escalate").id]
    assert "it is not JSON" in fake.asked[1][1][1]["content"]
    assert "the quote is not in the text" in fake.asked[2][1][1]["content"]
    assert [(item["page"], item["model"]) for item in result["findings"]] == [
        (1, config.model("escalate").id)
    ]
    assert result["usage"]["cost_usd"] == 0.003
    assert result["usage"]["requests"] == 3


def test_what_never_fits_goes_to_review_and_can_be_retried(config, document):
    result = extract.analyze(FakeClient("no", "no", "no"), config, document)
    assert result["failed_parts"][0]["pages"] == "1-2"
    assert extract.result_path(config, document, review=True).exists()
    assert not extract.result_path(config, document).exists()
    assert extract.is_done(config, document)
    assert not extract.is_done(config, document, review_counts=False)
    extract.analyze(FakeClient(audit(finding())), config, document)
    assert extract.result_path(config, document).exists()
    assert not extract.result_path(config, document, review=True).exists()


def test_records_that_do_not_hold_are_left_out_and_listed(config, document):
    answer = audit(finding(), finding(quote="Not in the report"))
    result = extract.analyze(FakeClient(answer, answer, answer), config, document)
    assert len(result["findings"]) == 1
    assert [item["reason"] for item in result["rejected"]] == ["the quote is not in the text"]


def test_an_answer_that_is_cut_off_is_asked_for_in_halves(config, document):
    second = finding(2, "The ministry did not check 14 of 20 road contracts", None)
    fake = FakeClient(('{"summary": "Ro', "length"), audit(finding()), audit(second), JOINED)
    result = extract.analyze(fake, config, document)
    assert [item["page"] for item in result["findings"]] == [1, 2]
    assert result["failed_parts"] == []


def test_parts_already_paid_for_are_not_asked_for_again(config, document):
    config.config["chunk_tokens"] = 25  # a part per page
    first = audit(finding(), sections=[section(last=1)])
    stopped = FakeClient(first, client.BudgetReached("the budget is used up"))
    with pytest.raises(client.Stop):
        extract.analyze(stopped, config, document)
    assert not extract.is_done(config, document)
    other = section("Contracts", 2, 2, "Contracts were not checked.")
    rest = FakeClient(audit(sections=[other]), JOINED)
    result = extract.analyze(rest, config, document)
    assert len(rest.asked) == 2
    assert len(result["findings"]) == 1
    assert result["summary"] == "All of it."


def test_a_section_over_several_parts_gets_one_summary(config, document):
    config.config["chunk_tokens"] = 25  # a part per page
    answers = [
        audit(finding(), sections=[section(last=1, summary="Costs rose.")]),
        audit(sections=[section("ROADS", 0, 2, "Contracts."), section("Appendix", 2, 9, "A list.")]),
    ]
    fake = FakeClient(*answers, json.dumps({"summary": "Costs rose; contracts."}), JOINED)
    result = extract.analyze(fake, config, document)
    assert "Section the pages before ended in: Roads" in fake.asked[1][1][1]["content"]
    found = [
        (item["heading"], item["first_page"], item["last_page"], item["summary"])
        for item in result["sections"]
    ]
    assert found == [("Roads", 1, 2, "Costs rose; contracts."), ("Appendix", 2, 2, "A list.")]
    assert result["summary"] == "All of it."
    assert result["sections"][1]["heading_from"] is None  # not printed on the page
    assert result["usage"]["requests"] == 4


def test_pages_without_headings_keep_a_summary_each(config, document):
    config.config["chunk_tokens"] = 25
    parts = [audit(finding(), sections=[section(None, 1, 1)]), audit(sections=[section(None, 2, 2)])]
    result = extract.analyze(FakeClient(*parts, JOINED), config, document)
    assert [(item["heading"], item["first_page"]) for item in result["sections"]] == [(None, 1), (None, 2)]


def test_bookmarks_give_the_headings(config, document, monkeypatch):
    monkeypatch.setattr(text, "outline", lambda path, levels: [("1.0 Costs", 1), ("2.0 Contracts", 2)])
    answer = audit(finding(), sections=[section("1.0 Costs", 1, 1), section("2.0 Contracts", 2, 2)])
    fake = FakeClient(answer, JOINED)
    result = extract.analyze(fake, config, document)
    assert "- 2.0 Contracts (page 2)" in fake.asked[0][1][1]["content"]
    assert {item["heading_from"] for item in result["sections"]} == {"bookmarks"}


def test_bookmarks_are_read_from_a_pdf(tmp_path):
    path = write_pdf(tmp_path / "a.pdf", [PROSE, PROSE], bookmarks=[("Costs", 0), ("Contracts", 1)])
    assert text.outline(path, 2) == [("Costs", 1), ("Contracts", 2)]
    assert text.outline(path, 0) == []
    assert text.outline(tmp_path / "page.html", 2) == []


def test_an_answer_that_leaves_out_amounts_is_asked_for_once_more_but_not_escalated(config, report_pdf):
    write_pdf(report_pdf, ["Roads $1,000 $2,000 $3,000 for repairs in the year"])
    [document] = inventory.documents(config, ["auditor_general_ontario"])
    quote = "Roads $1,000 $2,000 $3,000"
    short = audit(figures=[figure(quote, amount(1000, "dollars"))])
    fake = FakeClient(short, short)
    result = extract.analyze(fake, config, document)
    assert len(fake.asked) == 2
    assert "2,000 (page 1); 3,000 (page 1)" in fake.asked[1][1][1]["content"]
    assert (result["amounts_printed"], result["amounts_missing"]) == (3, 2)
    assert extract.is_done(config, document)


def test_done_until_the_file_prompt_or_model_changes(config, document, monkeypatch):
    extract.analyze(FakeClient(audit(finding())), config, document)
    assert extract.is_done(config, document)
    monkeypatch.setitem(config.config["jobs"], "extract", {"model": "openai/gpt-6-luna", "max_tokens": 9})
    assert not extract.is_done(config, document)
    monkeypatch.undo()
    monkeypatch.setitem(vars(document.family.type), "version", "other prompt")
    assert not extract.is_done(config, document)


# --- Scanned pages ---


@pytest.fixture
def scan(config, raw_dir):
    write_pdf(raw_dir / "pbo" / "publications" / "scan.pdf", [PROSE, None])
    [found] = inventory.documents(config, ["pbo"])
    return found


def test_only_pages_without_text_are_sent_as_images_and_once(config, scan):
    own = text.pages_of(scan.path, scan.sha256, config.texts)
    config.config["ocr_check"]["enabled"] = False
    fake = FakeClient("Rent | 1,200")
    assert ocr.read_pages(fake, config, scan, own) == ([], {})
    assert [page.text for page in own] == [PROSE, "Rent | 1,200"]
    [(_, [message])] = fake.asked
    assert message["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    again = text.pages_of(scan.path, scan.sha256, config.texts)
    assert ocr.read_pages(FakeClient(), config, scan, again) == ([], {})
    assert again[1].text == "Rent | 1,200"


def test_a_page_that_cannot_be_read_is_named(config, scan):
    own = text.pages_of(scan.path, scan.sha256, config.texts)
    assert ocr.read_pages(FakeClient(client.RequestFailed("busy")), config, scan, own) == ([2], {})


def test_a_second_reading_marks_the_numbers_that_differ(config, scan):
    config.config["ocr_check"]["enabled"] = True
    fake = FakeClient("Rent 1,200\nHeat 350", "Rent 1200\nHeat 850")
    own = text.pages_of(scan.path, scan.sha256, config.texts)
    assert ocr.read_pages(fake, config, scan, own) == ([], {2: ["350", "850"]})
    assert [name for name, _ in fake.asked] == [
        config.model("ocr").id,
        config.config["ocr_check"]["model"],
    ]
    again = text.pages_of(scan.path, scan.sha256, config.texts)
    assert ocr.read_pages(FakeClient(), config, scan, again)[1] == {2: ["350", "850"]}  # both are kept
    rent, heat = (figure(words, amount(n), page=2) for words, n in (("Rent 1,200", 1200), ("Heat 350", 350)))
    assert not extract.in_doubt(rent, {2: ["350", "850"]})
    assert extract.in_doubt(heat, {2: ["350", "850"]})


def test_scanned_pages_can_be_read_before_the_rest(analyze, scan):
    code, printed, made = analyze("ocr", "--budget", "1", answers=["Rent 1,200", "Rent 1,300"])
    assert code == 0
    assert "scan.pdf, page 2: only one reading has 1200, 1300" in printed
    assert "1 scanned pages: 0 not read, 1 on which the two readings differ" in printed
    assert len(made[0].asked) == 2


def test_the_second_reader_is_from_another_maker(config):
    config.config["ocr_check"] = {"enabled": True, "model": "mistral-ocr"}
    with pytest.raises(SystemExit, match="another maker"):
        settings.Settings(config.config, config.families, config.data)


def test_the_parsing_engine_can_be_used_instead(config, scan):
    config.config["ocr_method"] = "mistral-ocr"
    config.config["ocr_check"]["enabled"] = False

    class Engine(FakeClient):
        def ask(self, *arguments, plugins=None, fee=0.0, **options):
            assert plugins == [{"id": "file-parser", "pdf": {"engine": "mistral-ocr"}}]
            assert fee == 0.002
            reply = super().ask(*arguments, **options)
            reply.annotations = [{"type": "file", "file": {"content": [{"type": "text", "text": "Rent 5"}]}}]
            return reply

    own = text.pages_of(scan.path, scan.sha256, config.texts)
    ocr.read_pages(Engine("done"), config, scan, own)
    assert own[1].text == "Rent 5"


def test_page_as_image_and_as_pdf(scan):
    image = Image.open(io.BytesIO(text.page_image(scan.path, 1, 800)))
    assert max(image.size) == 800
    assert len(pypdfium2.PdfDocument(text.page_pdf(scan.path, 2))) == 1


# --- Requests and budget ---


class Session:
    """Stands in for requests: gives the responses in turn and keeps what was sent."""

    def __init__(self, *responses):
        self.responses, self.sent = list(responses), []

    def post(self, url, json, headers, timeout):
        self.sent.append((json, headers))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        status, body, *more = response
        made = requests.Response()
        made.status_code, made._content = status, __import__("json").dumps(body).encode()
        made.headers.update(more[0] if more else {})
        return made


def answered(cost=0.002, content="{}"):
    usage = {"prompt_tokens": 1000, "completion_tokens": 200}
    if cost is not None:
        usage["cost"] = cost
    return 200, {
        "model": "some/model-1",
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": usage,
    }


@pytest.fixture
def ask(config, tmp_path):
    """A client on canned responses. Returns (ask function, session, budget, waits)."""

    def build(*responses, per_run=1.0, total=5.0):
        session, waits = Session(*responses), []
        budget = client.Budget(per_run, total, tmp_path / "spend.jsonl")
        config.config["requests"]["per_minute"] = 10**9
        made = client.Client("secret-key", config, budget, session, waits.append)
        model = config.models["anthropic/claude-haiku-5.5"]
        return (
            lambda: made.ask(
                model, [{"role": "user", "content": "x"}], 1000, 1000, schema={"type": "object"}
            ),
            session,
            budget,
            waits,
        )

    return build


def test_request_and_ledger(ask, tmp_path):
    send, session, budget, _ = ask(answered())
    reply = send()
    assert (reply.cost, reply.input_tokens, reply.model) == (0.002, 1000, "some/model-1")
    [(body, headers)] = session.sent
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["provider"]["require_parameters"] is True
    assert body["provider"]["max_price"] == {"prompt": 0.1, "completion": 0.5}
    assert headers == {"Authorization": "Bearer secret-key", "X-OpenRouter-Title": "politics-tracker"}
    assert (budget.spent, budget.reserved) == (0.002, 0)
    ledger = (tmp_path / "spend.jsonl").read_text(encoding="utf-8")
    assert json.loads(ledger)["cost"] == 0.002
    assert "secret-key" not in ledger


def test_nothing_is_sent_that_could_go_over_the_budget(ask):
    # The request can cost up to 1500 x $0.10 + 1000 x $0.50 per million: $0.00065.
    send, session, _, _ = ask(answered(0.0006), answered(), per_run=0.001)
    send()
    with pytest.raises(client.BudgetReached):
        send()
    assert len(session.sent) == 1


def test_total_counts_earlier_runs(ask, tmp_path):
    (tmp_path / "spend.jsonl").write_text('{"cost": 4.9999}\n', encoding="utf-8")
    send, session, _, _ = ask(answered())
    with pytest.raises(client.BudgetReached):
        send()
    assert session.sent == []


def test_busy_providers_are_waited_for(ask):
    send, session, budget, waits = ask(
        (429, {"error": {"message": "slow down"}}, {"Retry-After": "7"}),
        (200, {"error": {"code": 502, "message": "provider failed"}}),
        requests.ConnectionError(),
        answered(None),
    )
    assert send().cost == pytest.approx(0.0002)  # not reported, so worked out from the tokens
    assert len(session.sent) == 4
    assert waits[0] == 7
    assert waits[2] > waits[1]
    assert budget.reserved == pytest.approx(0)


def test_refusals_stop_the_run_or_only_the_request(ask):
    for refusal in (
        (401, {"error": {"message": "bad key"}}),
        (402, {"error": {"message": "no credits"}}),
        (403, {"error": {"message": "limit", "metadata": {"limit_source": "openrouter_key_limit"}}}),
    ):
        with pytest.raises(client.Stop):
            ask(refusal)[0]()
    for refusal in ((400, {"error": {"message": "too long"}}), (403, {"error": {"message": "flagged"}})):
        send, _, budget, _ = ask(refusal)
        with pytest.raises(client.RequestFailed):
            send()
        assert budget.reserved == pytest.approx(0)


def test_many_failures_in_a_row_stop_the_run(ask):
    send, *_ = ask(*[(404, {"error": {"message": "no such model"}})] * client.MANY_FAILURES)
    for _ in range(client.MANY_FAILURES - 1):
        with pytest.raises(client.RequestFailed):
            send()
    with pytest.raises(client.Stop, match="in a row"):
        send()


def test_a_timeout_counts_as_spent(ask):
    send, _, budget, _ = ask(requests.ReadTimeout())
    with pytest.raises(client.RequestFailed):
        send()
    assert budget.spent == pytest.approx(0.00065)


def test_key_from_the_environment_or_the_file(tmp_path, monkeypatch):
    monkeypatch.delenv(client.KEY_NAME, raising=False)
    assert client.api_key(tmp_path) is None
    (tmp_path / ".env").write_text(f"OTHER=1\n{client.KEY_NAME}='abc'\n", encoding="utf-8")
    assert client.api_key(tmp_path) == "abc"
    monkeypatch.setenv(client.KEY_NAME, "def")
    assert client.api_key(tmp_path) == "def"


# --- Estimate ---


def test_cost_arithmetic(config, document):
    kind = document.family.type
    work = estimate.Work(
        kind,
        documents=1,
        pages=100,
        text_pages=90,
        ocr_pages=10,
        tokens=93_000,
        amounts=500,
        lines=200,
        parts=11,
    )
    model = settings.Model("m", "m", input=1.0, output=10.0, context=10**6, image_tokens=1800)
    # 10 images of 1800 tokens and a prompt of 200; 10 answers of 700.
    config.models["m"] = model
    assert estimate.ocr_cost(config, work, "m", "expected") == pytest.approx((20_000 * 1 + 7_000 * 10) / 1e6)
    read = 100_000 + 11 * estimate.overhead(kind)
    # 500 amounts on 200 lines, and a section summary per part.
    written = 100_000 * kind.output_share + 500 * 50 + 200 * 112 + 11 * 120
    assert estimate.extract_cost(config, work, model, "expected") == pytest.approx(
        (read + 10 * written) / 1e6
    )
    costs = [estimate.total_cost(config, work, case) for case in estimate.CASES]
    assert costs == sorted(costs)


def test_estimates_show_the_price_during_and_after_a_promotion(config, document):
    nano = config.models["mistralai/mistral-5-nano"]
    during = config.at_promotions(nano.promotion["until"]).models[nano.id]
    assert (during.input, during.output) == (nano.promotion["input"], nano.promotion["output"])
    assert config.models[nano.id].input > during.input
    assert config.at_promotions(nano.promotion["until"] + timedelta(days=1)) is None


def test_requests_are_counted_per_document(config, document):
    document.tokens = 2 * config.config["chunk_tokens"] + 1
    [work] = estimate.by_family(config, [document]).values()
    assert (work.parts, work.joins, work.requests) == (3, 2, 5)
    config.config["budget"]["total_usd"] = 0
    assert "more than total_usd" in estimate.report(config, [document])


# --- The command ---


@pytest.fixture
def analyze(config, monkeypatch, capsys):
    """Run the command; returns (exit code, what it printed, the clients it made)."""
    made = []
    monkeypatch.setattr(command.settings, "load", lambda: config)
    monkeypatch.setattr(command.evaluate, "was_run", lambda _: True)
    monkeypatch.setattr(command, "api_key", lambda root: "secret-key")

    def run(*arguments, answers=()):
        def build(key, *_):
            made.append(FakeClient(*answers))
            return made[-1]

        monkeypatch.setattr(command, "Client", build)
        monkeypatch.setattr(sys, "argv", ["analysis", *arguments])
        return command.main(), capsys.readouterr().out, made

    return run


@pytest.mark.parametrize("arguments", [(), ("ocr",), ("eval",), ("--force", "--skip-eval")])
def test_a_held_document_is_never_sent_even_if_named(analyze, raw_dir, monkeypatch, arguments):
    write_pdf(raw_dir / "reports" / "ttc_board" / "budget.pdf", [PROSE, None])
    monkeypatch.setattr(settings.Family, "held", property(lambda family: family.name == "ttc_board"))
    code, printed, made = analyze(*arguments, "--only", "ttc_board", "--budget", "5")
    assert (code, made) == (0, [])
    assert "held until their publisher agrees, so left out: 1" in printed
    # Reading its text and the estimate stay on this machine.
    assert "ttc_board" in analyze("text", "--only", "ttc_board")[1]


def test_nothing_is_sent_without_a_budget_or_key_or_in_a_dry_run(analyze, report_pdf, monkeypatch):
    code, printed, made = analyze()
    assert (code, made) == (0, [])
    assert "the budget is 0" in printed
    assert "auditor_general_ontario" in printed
    assert "Nothing was sent" not in analyze("--dry-run", "--budget", "5")[1]
    monkeypatch.setattr(command, "api_key", lambda root: None)
    assert "OPENROUTER_API_KEY is not set" in analyze("--budget", "5")[1]
    assert made == []


def test_models_are_compared_before_the_first_run(analyze, report_pdf, monkeypatch):
    monkeypatch.setattr(command.evaluate, "was_run", lambda _: False)
    code, printed, made = analyze("--budget", "1")
    assert (code, made) == (1, [])
    assert "compare the candidate models first" in printed
    assert analyze("--budget", "1", "--skip-eval", answers=[audit(finding())])[0] == 0


def test_finished_documents_are_skipped(analyze, report_pdf):
    code, printed, made = analyze("--budget", "1", answers=[audit(finding())])
    assert code == 0
    assert "1 records, 0 rejected" in printed
    assert "secret-key" not in printed
    assert "1 documents are done, 0 to do" in analyze("--budget", "1")[1]
    assert len(made) == 1
    analyze("--budget", "1", "--force", answers=[audit(finding())])
    assert len(made[1].asked) == 1


def test_a_run_stopped_by_the_budget_says_so(analyze, report_pdf):
    code, printed, _ = analyze("--budget", "1", answers=[client.BudgetReached("the budget is used up")])
    assert code == 1
    assert "Stopped: the budget is used up" in printed


def test_comparing_models(analyze, config, report_pdf):
    names = ["mistralai/mistral-5-nano", "deepseek/deepseek-v4.1-flash-1214"]
    config.config["eval"].update(extract=names, escalate=[], ocr_pages=0)
    config.scans = []
    code, printed, _ = analyze("eval", "--budget", "1", answers=[audit(finding()), "no"])
    assert code == 0
    lines = [line.split() for line in printed.splitlines() if line.startswith("all ")]
    assert [(line[1], line[3], line[5], line[6]) for line in lines] == [
        ("deepseek/deepseek-v4.1-flash-1214", "0%", "-", "0%"),
        ("mistralai/mistral-5-nano", "100%", "100%", "100%"),
    ]
    assert list(config.data.glob("eval/*/answers.json"))


def test_every_job_has_candidates_from_the_config(config, document, monkeypatch):
    config.config["eval"].update(
        extract=["openai/gpt-6-luna@high"],
        escalate=["google/gemini-helium"],
        ocr=["mistral-ocr"],
        ocr_pages=1,
    )
    config.scans = [
        {"file": "a.pdf", "page": 1, "numbers": ["8.1"]},
        {"file": "b.pdf", "page": 3, "numbers": []},
    ]
    engine = client.Reply(PROSE, "stop", "m", 1, 1, 0.002, 1.0, [])
    monkeypatch.setattr(ocr, "read_with_engine", lambda *_: engine)
    monkeypatch.setattr(evaluate, "ocr_sample", lambda *_: [(document, text.Page(1, PROSE, "text", 20))])
    fake = FakeClient(audit(finding()), audit(finding()))
    report = evaluate.run(fake, config, [document], client.Stop).read_text(encoding="utf-8")
    assert [name for name, _ in fake.asked] == ["openai/gpt-6-luna", "google/gemini-helium"]
    assert "by the stronger models" in report
    assert "openai/gpt-6-luna@high" in report
    assert "Real scans: 1 of 2 keyed" in report
    assert "not yet keyed: b.pdf, page 3" in report


def test_the_cost_of_comparing_is_shown_first(analyze, report_pdf):
    code, printed, made = analyze("eval", "--dry-run", "--budget", "5")
    assert (code, made) == (0, [])
    names = [line.split()[:2] for line in printed.splitlines()]
    assert ["extract", "mistralai/mistral-5-nano@high"] in names
    assert ["escalate", "openai/gpt-6.1-terra"] in names
    assert ["ocr", "mistral-ocr"] in names


def test_a_keyed_scan_is_compared_with_the_numbers_typed_in(config, scan):
    entry = {"file": "pbo/publications/scan.pdf", "page": 2, "numbers": ["$1,200", "(350)", "7"]}
    name = config.model("ocr").name
    found = evaluate.try_scan(FakeClient("Rent | 1,200 | 850 | 7"), config, name, entry)
    assert (found["typed"], found["found"], found["not_found"]) == (3, 2, ["350"])
    assert evaluate.scan_rows([found]) == [[name, "1 of 1", 3, "66.7%"]]


def test_typed_in_scans_are_well_formed(config):
    assert len(config.scans) == 12
    for scan in config.scans:
        assert scan["keyed_by"]
        assert len(scan["numbers"]) >= 4
        assert all(any(char.isdigit() for char in number) for number in scan["numbers"])


def test_a_model_can_be_named_with_an_effort(config):
    high = config.named("mistralai/mistral-5-nano@high")
    assert (high.id, high.reasoning) == ("mistralai/mistral-5-nano", "high")
    assert high.thinking_tokens > config.named("mistralai/mistral-5-nano").thinking_tokens
    for wrong in ("mistralai/mistral-5-nano@huge", "some/model"):
        with pytest.raises(SystemExit):
            config.named(wrong)


def test_models_can_be_replaced_for_one_run(analyze, config, report_pdf):
    chosen = "google/gemini-helium@medium"
    assert f"escalate: {chosen}" in analyze("--dry-run", "--model", f"escalate={chosen}")[1]
    with pytest.raises(SystemExit, match="not a job"):
        analyze("--dry-run", "--model", "read=x")


def test_price_warnings():
    model = settings.Model("m", "m", input=0.1, output=0.3, context=10**6)

    def seller(price, discount=0, tag="a"):
        pricing = {"prompt": str(price / 1e6), "completion": str(3 * price / 1e6), "discount": discount}
        return {"pricing": pricing, "tag": tag, "supported_parameters": ["structured_outputs"]}

    assert command.price_state(model, [seller(0.05, 0.5), seller(9)], None) == ""
    assert "ONLY A PROMOTION" in command.price_state(model, [seller(0.1, 0.5)], None)
    assert "NO PROVIDER" in command.price_state(model, [seller(0.2)], None)
    assert "NO PROVIDER" in command.price_state(model, [seller(0.1)], {"b"})  # it may keep prompts
    assert "NO PROVIDER" in command.price_state(model, [], None)


def test_a_reading_is_compared_word_by_word_and_number_by_number():
    words, numbers = evaluate.compare_reading("Rent 1,200 and 35", "Rent 1,200 and 45")
    assert (words, numbers) == (0.75, 0.5)
    assert evaluate.compare_reading("", "Rent") == (0, None)


# --- Loading ---


def write_result(raw_dir, name, **content):
    base = {
        "format": "v1",
        "sections": [{**section(), "heading_from": "text", "model": "m"}],
        "numbers_in_doubt": {"2": ["5"]},
        "pages_repeated": {},
        "facts": {"audit_type": "follow_up", "period_audited": None, "rating": None},
        "amounts_printed": 4,
        "amounts_missing": 1,
        "family": name,
        "type": "audit_report",
        "level": "ontario",
        "publisher": "Auditor General of Ontario",
        "title": "Roads",
        "date": "2024",
        "period_end": None,
        "url": None,
        "source_file": "reports/x/roads.pdf",
        "made_at": "2026-12-24T12:00:00+00:00",
        "recipe": {"prompt": "abc"},
        "pages": 2,
        "pages_not_read": [],
        "summary": "Roads cost more.",
        "rejected": [],
        "usage": {"models": ["m"]},
    }
    path = Path(raw_dir.parent, "extracted", "documents", name, "0123456789abcdef.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**base, **content}), encoding="utf-8")


ROW = {
    "organization": None,
    "program": "Transit",
    "measure": "net_expenditure",
    "period_end": "2025-09-30",
    "basis": "year_end_projection",
    "budget": 10.5,
    "actual": 12.0,
    "variance": None,
    "unit": "millions",
    "is_total": False,
    "direction": "unfavourable",
    "explanation": "Overtime.",
    "page": 3,
    "quote": "Transit 10.5 12.0",
    "model": "m",
    "in_doubt": True,
}


def test_results_are_loaded_apart_and_in_dollars(con, raw_dir, rows):
    both = [
        {**finding(), "model": "m", "in_doubt": False},
        {**finding(unit=None), "model": "m", "in_doubt": False},
    ]
    table = figure("Paving 5 7", amount(5.0, measure="2025"), amount(7.0, "positions"))
    write_result(raw_dir, "audits", findings=both, figures=[{**table, "model": "m", "in_doubt": False}])
    jobs = {**ROW, "measure": "positions", "actual": None}
    write_result(raw_dir, "variance", type="variance_report", level="toronto", rows=[ROW, jobs])
    for load in loader.LOADERS.values():
        load(con)
    documents = rows(
        con, "SELECT document_id, records, read_at::VARCHAR AS read_at FROM core.document_reads ORDER BY 1"
    )
    assert [(item["document_id"], item["records"]) for item in documents] == [
        ("audits/0123456789abcdef", 3),
        ("variance/0123456789abcdef", 2),
    ]
    sections = rows(con, "SELECT position, heading, last_page, source FROM core.document_sections")
    assert (
        sections == [{"position": 1, "heading": "Roads", "last_page": 2, "source": "analysis.sections"}] * 2
    )
    findings = rows(con, "SELECT amount::DOUBLE AS amount, amount_printed, basis FROM core.document_findings")
    # Without a unit nobody can say how many dollars 8.1 is.
    assert {item["read_at"] for item in documents} == {"2026-12-24 12:00:00"}
    assert sorted(findings, key=str) == [
        {"amount": 8100000.0, "amount_printed": 8.1, "basis": "model_read"},
        {"amount": None, "amount_printed": 8.1, "basis": "model_read"},
    ]
    figures = rows(
        con,
        "SELECT label, measure, kind, amount::DOUBLE AS amount, period FROM core.document_figures ORDER BY ALL",
    )
    assert [tuple(item.values()) for item in figures] == [
        ("Roads", "2025", "actual", 5000000.0, None),
        ("Roads", None, "actual", None, None),
        ("net expenditure", "actual year end projection", "forecast", 12000000.0, "2025-09-30"),
        ("net expenditure", "budget year end projection", "planned", 10500000.0, "2025-09-30"),
        ("positions", "budget year end projection", "planned", None, "2025-09-30"),
    ]
    assert con.execute("SELECT count(*) FROM core.spending").fetchone() == (0,)


def test_projects_are_loaded_in_dollars(con, raw_dir, rows):
    amounts = {"year_budget": 0.6, "year_spent": 0.023, "year_projected": None}
    project = {
        **{"organization": "Children's Services", "project": "Alexandra Park", "reference": None},
        **{"category": "Growth", "is_total": False, **amounts, "total_budget": 3.078, "total_spent": 2.06},
        **{"unit": "millions", "status": "Delayed < 6 mths", "delay_reason": "Site Conditions"},
        **{"page": 4, "quote": "Alexandra Park 0.600", "model": "m", "in_doubt": False},
    }
    write_result(raw_dir, "variance", type="variance_report", projects=[project], period_end="2025-06-30")
    loader.load_projects(con)
    [row] = rows(
        con,
        "SELECT project, year_spent::DOUBLE AS spent, year_projected, total_budget::DOUBLE AS total, status, "
        "period_end FROM core.document_projects",
    )
    assert list(row.values()) == [
        "Alexandra Park",
        23000.0,
        None,
        3078000.0,
        "Delayed < 6 mths",
        "2025-06-30",
    ]


def test_loading_without_results_and_again_when_one_is_added(con, raw_dir):
    name, module = "analysis.documents", Path(loader.__file__)
    runner.run_loader(con, name, loader.load_documents, module)
    assert runner.is_current(con, name, module)
    write_result(raw_dir, "audits", findings=[])
    assert not runner.is_current(con, name, module)
