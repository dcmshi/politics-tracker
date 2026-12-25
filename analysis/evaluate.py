"""Candidate models side by side on the same pages, so that the choice rests on our documents.

Extraction: every candidate gets the same parts of a few documents of each family, once each, with
no second attempt. Compared are answers that fit the format, records whose quote is on the page (what a model
makes up), the share of the amounts printed on the pages that it recorded (what it leaves out),
cost and time. The candidates of each job are listed in config.yaml ("eval").

OCR: pages that have a text layer are drawn as images and read back, so the reading can be compared
with the text the publisher put there. Those are clean pages, so real scans are read too, and compared
with the numbers typed in for them in scans.yaml.
"""

import difflib
import random
from collections import Counter

from analysis import extract, ocr, text
from analysis.client import RequestFailed, now
from analysis.estimate import Work, extract_cost, ocr_cost, table


def middle_parts(settings, document, count):
    pages = extract.own_pages(settings, document)
    parts = extract.parts_of(pages, extract.limits(settings))
    start = max(0, (len(parts) - count) // 2)
    return parts[start : start + count]


def sample(documents, per_family, seed=1):
    """The same documents every time, whatever the order they come in."""
    families = {}
    for document in documents:
        if document.tokens:
            families.setdefault(document.family.name, []).append(document)
    chosen = []
    for name, group in families.items():
        group.sort(key=lambda document: document.sha256)
        chosen += random.Random(f"{seed}{name}").sample(group, min(per_family, len(group)))
    return chosen


def try_extract(client, settings, model, document, part, job="extract"):
    """One request to one candidate, as a flat record."""
    entry = {"job": job, "model": model.name, "family": document.family.name, "document": document.title}
    entry["pages"] = part.span
    try:
        reply, checked = extract.ask_part(client, settings, model, settings.max_tokens(job), document, part)
    except RequestFailed as error:
        return {**entry, "valid": False, "error": str(error)}
    return {
        **entry,
        "valid": checked.value is not None,
        "accepted": checked.accepted,
        "rejected": len(checked.rejected),
        "printed": checked.printed,
        "missing": len(checked.missing),
        "cut_off": extract.was_cut_off(reply, settings.max_tokens(job)),
        "cost": reply.cost,
        "seconds": reply.seconds,
        "output_tokens": reply.output_tokens,
        "input_tokens": reply.input_tokens,
        "problems": checked.problems,
        "answer": checked.value or reply.text,
    }


def compare_reading(read, truth):
    """How much of a page's own text a reading holds: (share of words in order, share of numbers)."""
    ours, theirs = read.split(), truth.split()
    words = difflib.SequenceMatcher(None, theirs, ours, autojunk=False).get_matching_blocks()
    printed, found = Counter(text.NUMBER.findall(truth)), Counter(text.NUMBER.findall(read))
    return (
        sum(block.size for block in words) / (len(theirs) or 1),
        sum((printed & found).values()) / printed.total() if printed else None,
    )


def try_ocr(client, settings, name, document, page):
    """One page read by one candidate: a vision model, or the parsing engine under its own name."""
    entry = {"model": name, "document": document.title, "page": page.number}
    try:
        reply = ocr.read_page(client, settings, name, document.path, page.number)
    except RequestFailed as error:
        return {**entry, "error": str(error)}
    words, numbers = compare_reading(ocr.clean(reply.text), page.text)
    return {
        **entry,
        "words": words,
        "numbers": numbers,
        "cost": reply.cost,
        "seconds": reply.seconds,
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "answer": reply.text,
    }


def try_scan(client, settings, name, scan):
    """One keyed scan read by one candidate: which of the numbers typed in does the reading hold?"""
    entry = {"model": name, "file": scan["file"], "page": scan["page"]}
    try:
        reply = ocr.read_page(client, settings, name, settings.raw / scan["file"], scan["page"])
    except RequestFailed as error:
        return {**entry, "error": str(error)}
    typed = Counter(plain(number) for number in scan["numbers"])
    read = Counter(plain(number) for number in text.NUMBER.findall(ocr.clean(reply.text)))
    return {
        **entry,
        "typed": typed.total(),
        "found": (typed & read).total(),
        "not_found": sorted((typed - read).elements()),
        "cost": reply.cost,
        "seconds": reply.seconds,
        "answer": reply.text,
    }


def plain(number):
    """The digits of a number as printed, so that $1,200 and (1,200) are the same."""
    return "".join(char for char in str(number) if char.isdigit() or char == ".").rstrip(".")


def scan_rows(entries):
    groups = {}
    for entry in entries:
        groups.setdefault(entry["model"], []).append(entry)
    rows = []
    for model, group in groups.items():
        typed, found = (sum(entry.get(key, 0) for entry in group) for key in ("typed", "found"))
        share = f"{found / typed:.1%}" if typed else "-"
        rows.append([model, f"{sum('error' not in entry for entry in group)} of {len(group)}", typed, share])
    return rows


def average(entries, key):
    values = [entry[key] for entry in entries if entry.get(key) is not None]
    return sum(values) / len(values) if values else None


def show(value, form):
    return "-" if value is None else format(value, form)


def extract_rows(entries):
    rows = []
    groups = {}
    for entry in entries:
        groups.setdefault((entry["family"], entry["model"]), []).append(entry)
        groups.setdefault(("all", entry["model"]), []).append(entry)
    for (family, model), group in sorted(groups.items(), key=lambda pair: (pair[0][0] == "all", pair[0])):
        accepted, rejected = (sum(entry.get(key, 0) for entry in group) for key in ("accepted", "rejected"))
        printed, missing = (sum(entry.get(key, 0) for entry in group) for key in ("printed", "missing"))
        cost, read = (sum(entry.get(key, 0) for entry in group) for key in ("cost", "input_tokens"))
        rows.append(
            [
                family,
                model,
                len(group),
                f"{sum(entry['valid'] for entry in group) / len(group):.0%}",
                accepted + rejected,
                f"{accepted / (accepted + rejected):.0%}" if accepted + rejected else "-",
                f"{1 - missing / printed:.0%}" if printed else "-",
                sum(entry.get("cut_off", False) for entry in group),
                f"{sum(entry.get('output_tokens', 0) for entry in group) / read:.2f}" if read else "-",
                f"{cost:.4f}",
                show(average(group, "seconds"), ".1f"),
            ]
        )
    return rows


def ocr_rows(entries):
    groups = {}
    for entry in entries:
        groups.setdefault(entry["model"], []).append(entry)
    return [
        [
            model,
            f"{sum('error' not in entry for entry in group)} of {len(group)}",
            show(average(group, "words"), ".1%"),
            show(average(group, "numbers"), ".1%"),
            show(average(group, "input_tokens"), ".0f"),
            show(average(group, "cost") and 1000 * average(group, "cost"), ".3f"),
            show(average(group, "seconds"), ".1f"),
        ]
        for model, group in groups.items()
    ]


def write_report(settings, extracted, read, scanned, stopped=None):
    """Save the answers and the comparison under data/eval/; returns the report's path."""
    folder = settings.data / "eval" / now().replace(":", "")[:17]
    text.write_json(folder / "answers.json", {"extract": extracted, "ocr": read, "scans": scanned})
    header = ["family", "model", "parts", "valid", "records", "quote holds", "amounts found", "cut off"]
    header += ["out/in", "cost $", "seconds"]
    lines = ["# Models compared on our documents", ""]
    if stopped:
        lines += [f"Stopped early, so the models may not have had the same pages: {stopped}", ""]
    for job, title in (("extract", "Extraction"), ("escalate", "Extraction by the stronger models")):
        if group := [entry for entry in extracted if entry["job"] == job]:
            lines += [f"## {title}", "", "```", table(header, extract_rows(group)), "```", ""]
    if read:
        header = ["model", "pages read", "words", "numbers", "tokens per image", "$ per 1,000", "seconds"]
        lines += ["## Reading pages from images", "", "```", table(header, ocr_rows(read)), "```", ""]
        lines += ["Words and numbers: the share of the page's own text that the reading holds.", ""]
    scans = settings.scans
    if scans:
        waiting = [
            f"- not yet keyed: {scan['file']}, page {scan['page']}" for scan in scans if not scan["numbers"]
        ]
        lines += [f"## Real scans: {len(scans) - len(waiting)} of {len(scans)} keyed", "", *waiting, ""]
        if scanned:
            header = ["model", "pages read", "numbers typed in", "found"]
            lines += ["```", table(header, scan_rows(scanned)), "```", ""]
    lines += [
        "Quote holds: records whose quote and numbers are on the page. Amounts found: the share of the numbers",
        "that look like money on the pages that are in a record; tables also hold smaller ones, not counted here.",
        "The answers are in answers.json. Read some before choosing: no count shows whether a sentence was",
        "understood.",
    ]
    path = folder / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def plan(settings, documents):
    """What eval sends: ([(job, model name, document, part)], [(document, page)] for ocr)."""
    options = settings.config["eval"]
    chosen = sample(documents, options["documents"])
    extracts, seen = [], {}
    for document in chosen:
        order = seen[document.family.name] = seen.get(document.family.name, 0) + 1
        for number, part in enumerate(middle_parts(settings, document, options["parts"])):
            extracts += [("extract", name, document, part) for name in options.get("extract", [])]
            # The stronger models cost ten times as much, so they get one part of each family.
            if order == 1 and number == 0:
                extracts += [("escalate", name, document, part) for name in options.get("escalate", [])]
    return extracts, ocr_sample(settings, chosen, options["ocr_pages"])


def run(client, settings, documents, stop_type):
    """Ask every candidate about every sampled part and page. Returns the report's path."""
    options = settings.config["eval"]
    extracts, pages = plan(settings, documents)
    extracted, read, scanned, stopped = [], [], [], None
    try:
        for job, name, document, part in extracts:
            extracted.append(try_extract(client, settings, settings.named(name), document, part, job))
        for document, page in pages:
            for name in options.get("ocr", []):
                read.append(try_ocr(client, settings, name, document, page))
        for scan in settings.scans:
            for name in options.get("ocr", []) if scan["numbers"] else []:
                scanned.append(try_scan(client, settings, name, scan))
    except stop_type as error:
        stopped = str(error)
    return write_report(settings, extracted, read, scanned, stopped)


def cost_report(settings, documents):
    """What eval would cost, by job and candidate, as text. Nothing is sent."""
    extracts, pages = plan(settings, documents)
    totals = {}
    for job, name, document, part in extracts:
        amounts, lines = text.count_amounts("\n".join(words for _, words in part.pages))
        work = Work(document.family.type, tokens=part.tokens, amounts=amounts, lines=lines, parts=1)
        cost = extract_cost(settings, work, settings.named(name), "expected")
        count, total = totals.get((job, name), (0, 0.0))
        totals[job, name] = (count + 1, total + cost)
    keyed = sum(bool(scan["numbers"]) for scan in settings.scans)
    for name in settings.config["eval"].get("ocr", []):
        images = Work(None, ocr_pages=len(pages) + keyed)
        totals["ocr", name] = (images.ocr_pages, ocr_cost(settings, images, name, "expected"))
    totals["all", ""] = (
        sum(count for count, _ in totals.values()),
        sum(cost for _, cost in totals.values()),
    )
    rows = [[job, name, count, f"${cost:.2f}"] for (job, name), (count, cost) in totals.items()]
    lines = [table(["job", "model", "requests", "expected cost"], rows), ""]
    parts = {(document.sha256, part.span): (document, part) for _, _, document, part in extracts}
    lines.append(f"Pages for extraction, {len(parts)} parts:")
    lines += [f"  {doc.family.name}/{doc.path.name}, pages {part.span}" for doc, part in parts.values()]
    lines.append(f"Pages with text, read back from an image, {len(pages)}:")
    lines += [f"  {doc.family.name}/{doc.path.name}, page {page.number}" for doc, page in pages]
    lines.append(f"Real scans, {len(settings.scans)}:")
    for scan in settings.scans:
        checked = "" if scan.get("checked_by_owner") else ", not yet checked by the owner"
        state = f"{len(scan['numbers'])} numbers typed in{checked}" if scan["numbers"] else "not yet keyed"
        lines.append(f"  {scan['file']}, page {scan['page']}: {state}")
    return "\n".join(lines)


def was_run(settings):
    """Whether candidate models have been compared before."""
    return any((settings.data / "eval").glob("*/report.md"))


def ocr_sample(settings, documents, count):
    """Pages with a good text layer, a few from each PDF."""
    pages = []
    for document in documents:
        if document.path.suffix.lower() == ".pdf":
            own = text.pages_of(document.path, document.sha256, settings.texts, document.family.content)
            full = [page for page in own if page.status == text.TEXT and page.tokens > 200]
            pages += [(document, page) for page in random.Random(1).sample(full, min(3, len(full)))]
    return random.Random(1).sample(pages, min(count, len(pages)))
