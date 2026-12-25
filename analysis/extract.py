"""From the text of a document to checked records: figures, findings and a summary.

A document is read in parts of a few pages. Each answer must fit the type's JSON schema, and each
record's quote must be found on a page of that part. An answer that fails is asked for again, then
put to the stronger model; what still fails goes to data/extracted/review/, never to the database.
An answer that is cut off is asked for in halves, and one that leaves out most of the amounts
printed on its pages is asked for once more.
"""

import json
import re
from dataclasses import dataclass, field

import jsonschema

from analysis import ocr, text
from analysis.client import RequestFailed, now
from analysis.settings import FORMAT, digest

LISTS = ("figures", "findings", "rows", "projects")  # the lists of records a format may have
NOT_QUOTED = "an amount is not in the quote"
# The numbers of a record itself, not in its "amounts".
AMOUNTS = (
    *("amount", "budget", "actual", "variance"),
    *("year_budget", "year_spent", "year_projected", "total_budget", "total_spent"),
)
# Facts about the document that must be printed on the pages as answered.
COPIED_FACTS = ("period_audited", "rating", "sign_convention", "about")
NUMBER = re.compile(r"\d[\d,\s]*(?:\.\d+)?|\.\d+")
IN_WORDS = re.compile(
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty"
    r"|seventy|eighty|ninety|hundred)[ -]+(?:\w+[ -]+){0,3}?(?:hundred|thousand|million|billion|dollars)\b",
    re.IGNORECASE,
)
SAME_MARKS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-", "‑": "-"})


@dataclass
class Part:
    """Consecutive pages, or a piece of one long page, sent in one request."""

    pages: list  # [(page number, text)]

    @property
    def tokens(self):
        return sum(text.estimate_tokens(words) for _, words in self.pages)

    @property
    def first(self):
        return self.pages[0][0]

    @property
    def last(self):
        return self.pages[-1][0]

    @property
    def span(self):
        return f"{self.first}-{self.last}"

    def halves(self):
        """The part in two, for when its answer does not fit; None if it cannot be divided."""
        if len(self.pages) > 1:
            middle = len(self.pages) // 2
            return [Part(self.pages[:middle]), Part(self.pages[middle:])]
        number, words = self.pages[0]
        lines = words.split("\n")
        if len(lines) < 2:
            return None
        middle = len(lines) // 2
        return [Part([(number, "\n".join(half))]) for half in (lines[:middle], lines[middle:])]


@dataclass
class Checked:
    """One answer after the checks."""

    value: dict | None = None  # None if it does not fit the format
    problems: list = field(default_factory=list)
    rejected: list = field(default_factory=list)  # records whose quote does not hold
    accepted: int = 0
    printed: int = 0  # numbers on the pages that look like money, each once a page
    missing: list = field(default_factory=list)  # those of them that are in no record

    @property
    def coverage(self):
        """The share of the amounts printed on the pages that are in a record."""
        return 1 - len(self.missing) / self.printed if self.printed else 1.0

    def good_enough(self, max_unverified):
        found = self.accepted + len(self.rejected)
        return self.value is not None and len(self.rejected) <= max_unverified * found


@dataclass(frozen=True)
class Limits:
    """How much one request may hold: tokens of text, and tokens its answer is expected to take."""

    text: int
    answer: float = float("inf")
    per_amount: int = 0
    per_line: int = 0

    def size(self, words):
        """How full a text makes a request; 1 is as full as it may be."""
        amounts, lines = text.count_amounts(words)
        answer = amounts * self.per_amount + lines * self.per_line
        return max(text.estimate_tokens(words) / self.text, answer / self.answer)


def limits(settings):
    assumed = settings.config["estimate"]
    return Limits(
        settings.config["chunk_tokens"],
        settings.config["chunk_answer_tokens"],
        assumed["amount_tokens"],
        assumed["line_tokens"],
    )


def filled(pieces, most):
    """Consecutive (page number, text) pieces put together in groups whose sizes add up to at most 1."""
    groups, group, total = [], [], 0.0
    for piece in pieces:
        size = most.size(piece[1])
        if group and total + size > 1:
            groups.append(group)
            group, total = [], 0.0
        group.append(piece)
        total += size
    return [*groups, group] if group else groups


def parts_of(pages, most):
    """The pages with text, in parts within the limits. A page over them is cut at line ends."""
    pieces = []
    for page in pages:
        if page.status != text.TEXT:
            continue
        if most.size(page.text) <= 1:
            pieces.append((page.number, page.text))
            continue
        lines = [(page.number, line) for line in page.text.split("\n")]
        pieces += [(page.number, "\n".join(line for _, line in group)) for group in filled(lines, most)]
    return [Part(group) for group in filled(pieces, most)]


def squeeze(words):
    """Text without anything that differs between a page and a faithful quote of it: spacing, marks."""
    words = re.sub(r"\.{2,}|…", "", words.translate(SAME_MARKS))
    return re.sub(r"[\s|]+", "", words)


def has_number(quote, amount):
    """Whether the amount is printed in the quote. An amount written in words cannot be checked."""
    if IN_WORDS.search(quote):
        return True
    printed = [re.sub(r"[,\s]", "", number) for number in NUMBER.findall(quote)]
    # "1,234 5,678" in a row of a table is two numbers, so also look at each on its own.
    printed += [number.replace(",", "") for number in re.findall(r"\d[\d,]*(?:\.\d+)?|\.\d+", quote)]
    return any(abs(float(number) - abs(amount)) < 1e-9 for number in printed)


def check_record(record, part):
    """What is wrong with a record, or None. A quote found on another page of the part corrects it."""
    quote = squeeze(record["quote"])
    if not quote:
        return "it has no quote"
    where = [number for number, words in part.pages if quote in squeeze(words)]
    if not where:
        return "the quote is not in the text"
    if record["page"] not in where:
        if len(where) > 1:
            return "the page is wrong"
        record["page"] = where[0]
    for name in AMOUNTS:
        amount = record.get(name)
        if amount is not None and not has_number(record["quote"], amount):
            return f"the {name} is not in the quote"
    if "amounts" in record and not record["amounts"]:
        return "it has no amount"
    return None


def split_amounts(record):
    """A record's amounts in two lists: those in its quote, and the others."""
    held = [has_number(record["quote"], entry["amount"]) for entry in record["amounts"]]
    pairs = list(zip(record["amounts"], held, strict=True))
    return [entry for entry, holds in pairs if holds], [entry for entry, holds in pairs if not holds]


def numbers_of(record):
    """Every number a record holds, without signs."""
    own = [record.get(name) for name in AMOUNTS]
    return {
        abs(n) for n in [*own, *(entry["amount"] for entry in record.get("amounts", []))] if n is not None
    }


def in_doubt(record, doubts):
    """Whether two readings of a scanned page differ on a number of this record."""
    return bool({float(number) for number in doubts.get(record["page"], [])} & numbers_of(record))


def missing_amounts(value, part):
    """(how many amounts the pages print, [(page, amount)] of those that no record holds)."""
    recorded = {}
    for name in LISTS:
        for record in value.get(name, []):
            recorded.setdefault(record["page"], set()).update(numbers_of(record))
    printed = {
        (number, amount): words
        for number, page in part.pages
        for amount, words in text.amounts_in(page).items()
    }
    missing = [
        (number, words)
        for (number, amount), words in printed.items()
        if amount not in recorded.get(number, ())
    ]
    return len(printed), missing


def settle_seriousness(finding, part):
    """Take back a rating whose basis is not on the pages. Returns what was wrong, or None."""
    if finding["seriousness"] != "not_stated":
        basis = squeeze(finding["seriousness_basis"] or "")
        if basis and finding["seriousness_from"] and any(basis in squeeze(words) for _, words in part.pages):
            return None
        problem = (
            f'the basis of the seriousness is not on the pages: "{(finding["seriousness_basis"] or "")[:80]}"'
        )
    else:
        problem = None
    finding.update(seriousness="not_stated", seriousness_from=None, seriousness_basis=None)
    return problem


def drop_uncopied(facts, part):
    """Forget the facts about the document that are not printed as answered."""
    pages = "".join(squeeze(words).casefold() for _, words in part.pages)
    for name in COPIED_FACTS:
        if facts.get(name) and squeeze(facts[name]).casefold() not in pages:
            facts[name] = None


def place_sections(value, part):
    """Keep every section's pages inside the part, whatever the model answered."""
    for section in value["sections"]:
        first, last = sorted((section["first_page"], section["last_page"]))
        section["first_page"] = min(max(first, part.first), part.last)
        section["last_page"] = min(max(last, part.first), part.last)


def check(answer, schema, part):
    """Whether an answer fits the format and which of its records hold."""
    printed, missing = missing_amounts({}, part)  # all of them, until records are found to hold some
    answer = answer.strip()
    if fenced := re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", answer, re.DOTALL):
        answer = fenced[1]
    try:
        value = json.loads(answer)
    except ValueError as error:
        return Checked(problems=[f"it is not JSON: {error}"], printed=printed, missing=missing)
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(value))
    if errors:
        problems = [f"{error.json_path}: {error.message}"[:200] for error in errors[:5]]
        return Checked(problems=problems, printed=printed, missing=missing)
    result = Checked(value)
    for name in LISTS:
        kept = []
        for record in value.get(name, []):
            reason = check_record(record, part)
            if not reason and "amounts" in record:
                record["amounts"], others = split_amounts(record)
                if others:
                    result.rejected.append(
                        {"list": name, "reason": NOT_QUOTED, "record": {**record, "amounts": others}}
                    )
                    result.problems.append(f'{NOT_QUOTED}: "{record["quote"][:80]}"')
                    if not record["amounts"]:
                        continue
            if reason:
                result.rejected.append({"list": name, "reason": reason, "record": record})
                result.problems.append(f'{reason}: "{record["quote"][:80]}"')
            else:
                kept.append(record)
        if name in value:
            value[name] = kept
        result.accepted += len(kept)
    for finding in value.get("findings", []):
        if problem := settle_seriousness(finding, part):
            result.problems.append(problem)
    drop_uncopied(value.get("document", {}), part)
    place_sections(value, part)
    result.printed, result.missing = missing_amounts(value, part)
    return result


def describe(document):
    """What is known about the document, for the model."""
    facts = {
        "Title": document.title,
        "Publisher": document.family.publisher,
        "Series": document.family.title,
        "Date": document.date,
        "Figures to": document.period_end,
        "Address": document.url,
        "Pages in the file": document.pages,
    }
    return "\n".join(f"{name}: {value}" for name, value in facts.items() if value)


def headings_for(part, outline, underway):
    """What is known of the sections on a part's pages, for the model."""
    before = [title for title, page in outline if page < part.first]
    here = [f"- {title} (page {page})" for title, page in outline if part.first <= page <= part.last]
    begun = before[-1] if before else underway
    lines = [f"Section the pages before ended in: {begun}"] if begun else []
    if here:
        lines += ["Headings of the document that begin on these pages:", *here]
    return "\n".join(lines)


def messages_for(document, part, headings=""):
    """The rules come first and never vary within a type, so that providers can reuse them."""
    pages = "\n\n".join(f"[Page {number}]\n{words}" for number, words in part.pages)
    return [
        {"role": "system", "content": document.family.type.prompt},
        {"role": "user", "content": f"{describe(document)}\n{headings}\n\n<pages>\n{pages}\n</pages>"},
    ]


def ask_part(client, settings, model, max_tokens, document, part, problems=(), headings=""):
    """One request for one part. Returns (Reply, Checked)."""
    kind = document.family.type
    messages = messages_for(document, part, headings)
    if problems:
        notes = "\n".join(f"- {problem}" for problem in problems[:20])
        messages[1]["content"] += (
            f"\n\nAn earlier answer was not accepted for these reasons. Answer afresh and avoid them.\n{notes}"
        )
    size = text.estimate_tokens(messages[0]["content"] + messages[1]["content"] + json.dumps(kind.schema))
    reply = client.ask(model, messages, max_tokens, size, schema=kind.schema)
    return reply, check(reply.text, kind.schema, part)


def was_cut_off(reply, max_tokens):
    return reply.finish == "length" or reply.output_tokens >= max_tokens


def unrecorded(checked):
    """The amounts an answer left out, as something to put right."""
    listed = "; ".join(f"{words} (page {number})" for number, words in checked.missing[:60])
    return f"{len(checked.missing)} amounts printed on the pages are in no record, among them: {listed}"


def call_of(reply):
    return {
        "model": reply.model,
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "cost": reply.cost,
        "seconds": round(reply.seconds, 1),
    }


def read_part(client, settings, document, part, headings=""):
    """The best answer for one part, as a plain dict; its "value" is None if none could be used."""
    plan = ["extract"] * settings.config["attempts"] + ["escalate"]
    best, best_model, best_holds, problems, calls = None, None, False, [], []
    for job in plan:
        if best_holds and job == "escalate":
            break  # only something was left out, which is not worth the dearer model
        model = settings.model(job)
        try:
            reply, checked = ask_part(
                client, settings, model, settings.max_tokens(job), document, part, problems, headings
            )
        except RequestFailed as error:
            problems = []
            calls.append({"model": model.id, "error": str(error), "cost": 0})
            continue
        calls.append(call_of(reply))
        if was_cut_off(reply, settings.max_tokens(job)) and (halves := part.halves()):
            answers = [read_part(client, settings, document, half, headings) for half in halves]
            return joined(answers, calls)
        holds = checked.good_enough(settings.config["max_unverified_share"])
        if checked.value is not None and (
            best is None or (holds, checked.accepted) > (best_holds, best.accepted)
        ):
            best, best_model, best_holds = checked, reply.model, holds
        problems = list(checked.problems)
        if holds:
            if checked.coverage >= settings.config["min_coverage"]:
                break
            problems.append(unrecorded(checked))
    return {
        "pages": part.span,
        "value": best and best.value,
        "model": best_model,
        "rejected": best.rejected if best else [],
        "problems": [] if best else problems,
        "printed": best.printed if best else 0,
        "missing": len(best.missing) if best else 0,
        "calls": calls,
    }


def first_facts(facts):
    """One set of facts about the document: for each, the first answer that is not null."""
    return {name: next((one[name] for one in facts if one[name] is not None), None) for name in facts[0]}


def joined(answers, calls):
    """The answers for the two halves of a part as one."""
    calls = calls + [call for answer in answers for call in answer["calls"]]
    bad = [answer for answer in answers if answer["value"] is None]
    value = None
    if not bad:
        first, second = (answer["value"] for answer in answers)
        value = {
            name: first_facts([first[name], second[name]])
            if name == "document"
            else first[name] + second[name]
            if name in (*LISTS, "sections")
            else " ".join(part[name] for part in (first, second) if part[name]) or None
            for name in first
        }
    return {
        "pages": f"{answers[0]['pages'].split('-')[0]}-{answers[1]['pages'].split('-')[1]}",
        "value": value,
        "model": answers[0]["model"],
        "rejected": [item for answer in answers for item in answer["rejected"]],
        "problems": [problem for answer in bad for problem in answer["problems"]],
        "printed": sum(answer["printed"] for answer in answers),
        "missing": sum(answer["missing"] for answer in answers),
        "calls": calls,
    }


def kept_or_new(path, make):
    """What was paid for before, or make() and keep it. None is not kept."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    made = make()
    if made is not None:
        text.write_json(path, made)
    return made


SUMMARY = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
    "additionalProperties": False,
}


def combine(client, settings, document, summaries, about=None):
    """One summary from several, as {"summary", "model", "call"}; None if the request failed."""
    prompt = (document.family.type.folder / "prompts" / "_combine.md").read_text(encoding="utf-8")
    body = "\n\n".join([describe(document), *([f"Section: {about}"] if about else []), *summaries])
    model = settings.model("combine")

    def ask():
        try:
            reply = client.ask(
                model,
                [{"role": "system", "content": prompt}, {"role": "user", "content": body}],
                settings.max_tokens("combine"),
                text.estimate_tokens(prompt + body),
                schema=SUMMARY,
            )
            summary = json.loads(reply.text)["summary"]
        except (RequestFailed, ValueError, KeyError, TypeError):
            return None
        return {"summary": summary, "model": reply.model, "call": call_of(reply)}

    name = digest("combine", json.dumps(recipe(settings, document), sort_keys=True), body)
    return kept_or_new(parts_folder(settings, document) / f"{name}.json", ask)


def same_heading(one, other):
    return bool(one and other) and squeeze(one).casefold() == squeeze(other).casefold()


def joined_sections(answers):
    """The sections of the whole document, in order, each with the summaries of its parts.

    A section that goes on into the next part was answered twice, under the same heading.
    """
    sections = []
    for answer in answers:
        for section in answer["value"]["sections"]:
            last = sections[-1] if sections else None
            if last and same_heading(last["heading"], section["heading"]):
                last["last_page"] = max(last["last_page"], section["last_page"])
                last["summaries"].append(section["summary"])
            else:
                sections.append(
                    {
                        **{key: section[key] for key in ("heading", "first_page", "last_page")},
                        "model": answer["model"],
                        "summaries": [section["summary"]],
                    }
                )
    return sections


def heading_from(heading, first_page, outline, pages):
    """Where a heading is found: "bookmarks", "text", or None if the model worded it itself."""
    if not heading:
        return None
    if any(same_heading(heading, title) for title, _ in outline):
        return "bookmarks"
    words = squeeze(heading).casefold()
    # Capitals are often only the layout's, and a heading underway began on an earlier page.
    found = any(words in squeeze(page.text).casefold() for page in pages if page.number <= first_page)
    return "text" if found else None


def finish_sections(client, settings, document, sections, outline, pages):
    """Give each section one summary. Returns the requests it took."""
    calls = []
    for section in sections:
        summaries = section.pop("summaries")
        section["summary"] = summaries[0]
        section["heading_from"] = heading_from(section["heading"], section["first_page"], outline, pages)
        if len(summaries) > 1:
            made = combine(client, settings, document, summaries, section["heading"])
            section["summary"] = made["summary"] if made else " ".join(summaries)
            if made:
                section["model"] = made["model"]
                calls.append(made["call"])
    return calls


def summary_of(client, settings, document, sections):
    """The document's summary, from its sections'. Returns (summary, requests)."""
    if len(sections) < 2:
        return (sections[0]["summary"] if sections else None), []
    named = [f"{section['heading'] or 'Untitled'}: {section['summary']}" for section in sections]
    made = combine(client, settings, document, named)
    return (made["summary"], [made["call"]]) if made else (None, [])


def recipe(settings, document):
    """Everything that decides a result. A document is done again when any of it changes."""
    kind = document.family.type
    return {
        "sha256": document.sha256,
        "left_out": digest(*map(str, document.repeated)) if document.repeated else None,
        "prompt": kind.version,
        "extract": settings.model("extract").name,
        "escalate": settings.model("escalate").name,
        "ocr": ocr.key_of(settings) if document.ocr_pages else None,
    }


def result_path(settings, document, review=False):
    folder = settings.extracted / ("review" if review else "documents")
    return folder / document.family.name / f"{document.sha256[:16]}.json"


def parts_folder(settings, document):
    return settings.extracted / "parts" / document.sha256[:16]


def is_done(settings, document, review_counts=True):
    """Whether this version of the document has a result, or is in review, under the same recipe."""
    for review in (False, True) if review_counts else (False,):
        path = result_path(settings, document, review)
        if path.exists() and json.loads(path.read_text(encoding="utf-8"))["recipe"] == recipe(
            settings, document
        ):
            return True
    return False


def own_pages(settings, document):
    """The document's pages, those that are read in another file marked as repeated."""
    pages = text.pages_of(document.path, document.sha256, settings.texts, document.family.content)
    for page in pages:
        if page.number in document.repeated:
            page.status = text.REPEATED
    return pages


def analyze(client, settings, document):
    """Read one document and write its result. Returns the result, or None if it has no text.

    Each part is kept as soon as it is answered, so a run stopped by the budget loses nothing.
    """
    pages = own_pages(settings, document)
    not_read, doubts = ocr.read_pages(client, settings, document, pages)
    parts = parts_of(pages, limits(settings))
    if not parts:
        return None
    outline = text.outline(document.path, settings.config["outline_levels"])
    wanted = recipe(settings, document)
    answers, underway = [], None
    for part in parts:
        name = digest(json.dumps(wanted, sort_keys=True), json.dumps(part.pages, ensure_ascii=False))
        kept = parts_folder(settings, document) / f"{name}.json"
        if kept.exists():
            answer = json.loads(kept.read_text(encoding="utf-8"))
        else:
            answer = read_part(client, settings, document, part, headings_for(part, outline, underway))
            if answer["value"] is not None:
                text.write_json(kept, answer)
        answers.append(answer)
        found = answer["value"]["sections"] if answer["value"] else []
        underway = found[-1]["heading"] if found else None

    good = [answer for answer in answers if answer["value"] is not None]
    sections = joined_sections(good)
    extra = finish_sections(client, settings, document, sections, outline, pages)
    summary, last = summary_of(client, settings, document, sections)
    calls = [call for answer in answers for call in answer["calls"]] + extra + last
    result = {
        "format": FORMAT,
        "family": document.family.name,
        "type": document.family.type.name,
        "level": document.family.level,
        "publisher": document.family.publisher,
        "title": document.title,
        "date": document.date,
        "period_end": document.period_end,
        "url": document.url,
        "source_file": document.path.relative_to(settings.raw).as_posix(),
        "made_at": now(),
        "recipe": wanted,
        "pages": document.pages,
        "pages_not_read": not_read,
        "pages_repeated": {str(number): file for number, file in document.repeated.items()},
        "numbers_in_doubt": {str(number): numbers for number, numbers in doubts.items()},
        "amounts_printed": sum(answer["printed"] for answer in good),
        "amounts_missing": sum(answer["missing"] for answer in good),
        "summary": summary,
        "sections": sections,
        "facts": first_facts([answer["value"]["document"] for answer in good])
        if good and "document" in good[0]["value"]
        else {},
    }
    if effects := [answer["value"]["money_effect"] for answer in good if answer["value"].get("money_effect")]:
        result["money_effect"] = " ".join(effects)
    for name in LISTS:
        if name in document.family.type.schema["properties"]:
            result[name] = [
                {**record, "model": answer["model"], "in_doubt": in_doubt(record, doubts)}
                for answer in good
                for record in answer["value"][name]
            ]
    result["rejected"] = [item for answer in answers for item in answer["rejected"]]
    result["failed_parts"] = [
        {"pages": answer["pages"], "problems": answer["problems"]}
        for answer in answers
        if answer["value"] is None
    ]
    result["usage"] = {
        "requests": len(calls),
        "input_tokens": sum(call.get("input_tokens", 0) for call in calls),
        "output_tokens": sum(call.get("output_tokens", 0) for call in calls),
        "cost_usd": round(sum(call["cost"] for call in calls), 6),
        "models": sorted({call["model"] for call in calls}),
    }
    review = bool(result["failed_parts"])
    text.write_json(result_path(settings, document, review), result)
    result_path(settings, document, not review).unlink(missing_ok=True)
    return result
