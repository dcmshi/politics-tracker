"""What reading a set of documents would cost, worked out without sending anything.

Pages, amounts and the lines they are on are counted, and tokens estimated from the text. What an
amount takes in an answer, and how often a model fails, is assumed in config.yaml ("estimate").
"""

import json
import math
from dataclasses import dataclass

from analysis import text
from analysis.settings import OCR_ENGINE

CASES = ("low", "expected", "high")


@dataclass
class Work:
    """What a set of documents of one type holds."""

    kind: object
    documents: int = 0
    pages: int = 0  # to read
    repeated: int = 0  # left out, as another file has them
    text_pages: int = 0
    ocr_pages: int = 0
    tokens: int = 0  # in the text layer
    amounts: int = 0
    lines: int = 0  # that hold amounts
    parts: int = 0  # requests for records
    joins: int = 0  # requests that join summaries

    def add(self, document, settings):
        self.documents += 1
        self.pages += document.pages - len(document.repeated)
        self.repeated += len(document.repeated)
        self.text_pages += document.page_counts.get(text.TEXT, 0)
        self.ocr_pages += document.ocr_pages
        self.tokens += document.tokens
        assumed = settings.config["estimate"]
        self.amounts += document.amounts + document.ocr_pages * assumed["ocr_page_amounts"]
        self.lines += document.amount_lines + document.ocr_pages * assumed["ocr_page_lines"]
        words = document.tokens + document.ocr_pages * assumed["ocr_page_tokens"]
        if words:
            answer = (
                document.amounts * assumed["amount_tokens"] + document.amount_lines * assumed["line_tokens"]
            )
            parts = math.ceil(
                max(words / settings.config["chunk_tokens"], answer / settings.config["chunk_answer_tokens"])
            )
            self.parts += parts
            # Half of the sections go on into the next part, and all of them make one summary.
            self.joins += math.ceil(parts / 2)

    @property
    def requests(self):
        return self.parts + self.joins


def by_family(settings, documents):
    work = {}
    for document in documents:
        family = document.family
        work.setdefault(family.name, Work(family.type)).add(document, settings)
    return work


def overhead(kind):
    """Tokens sent with every request besides the document: rules, prompt, format, title."""
    return text.estimate_tokens(kind.prompt + json.dumps(kind.schema)) + 150


def ocr_cost(settings, work, reader, case):
    """Dollars to read the pages without text, all of them, with one model or the engine by name."""
    factor = settings.config["estimate"][case]
    page_tokens = settings.config["estimate"]["ocr_page_tokens"]
    if reader == OCR_ENGINE:
        page = settings.config["ocr_engine_page_fee"] + settings.model("ocr").cost(page_tokens, 20)
    else:
        model = settings.named(reader)
        page = model.cost(
            model.image_tokens * factor["tokens"] + 200,
            page_tokens * factor["output"] + model.thinking_tokens,
        )
    return work.ocr_pages * page


def extract_cost(settings, work, model, case, share=1.0):
    """Dollars to extract from ``share`` of the text once, with one model."""
    factor = settings.config["estimate"][case]
    assumed = settings.config["estimate"]
    words = work.tokens + work.ocr_pages * assumed["ocr_page_tokens"]
    read = words * factor["tokens"] + work.parts * overhead(work.kind)
    records = work.amounts * assumed["amount_tokens"] + work.lines * assumed["line_tokens"]
    written = (records + words * work.kind.output_share) * factor["output"]
    written += work.parts * (model.thinking_tokens + assumed["section_tokens"])
    return share * model.cost(read, written)


def join_cost(settings, work, model):
    """Dollars to join the summaries of parts and sections: short requests with short answers."""
    summary = settings.config["estimate"]["section_tokens"]
    return work.joins * model.cost(4 * summary + 300, summary + model.thinking_tokens)


def total_cost(settings, work, case):
    """Dollars for everything: OCR, extraction, parts asked again and parts escalated, summaries."""
    factor = settings.config["estimate"][case]
    return (
        ocr_cost(settings, work, settings.ocr_reader, case)
        + (ocr_cost(settings, work, settings.ocr_check, case) if settings.ocr_check else 0)
        + extract_cost(settings, work, settings.model("extract"), case, 1 + factor["repeated"])
        + extract_cost(settings, work, settings.model("escalate"), case, factor["escalated"])
        + join_cost(settings, work, settings.model("combine"))
    )


def table(header, rows):
    """Rows as aligned text, the first column to the left and the others to the right."""
    cells = [[str(cell) for cell in row] for row in [header, *rows]]
    widths = [max(len(row[column]) for row in cells) for column in range(len(header))]
    lines = [
        "  ".join(cell.rjust(width) if at else cell.ljust(width) for at, (cell, width) in enumerate(pairs))
        for pairs in (list(zip(row, widths, strict=True)) for row in cells)
    ]
    return "\n".join([lines[0], "  ".join("-" * width for width in widths), *lines[1:]])


def dollars(value):
    return f"${value:,.2f}"


def merged(items):
    """The work of several families as one, for the last line of the table."""
    total = Work(None)
    for item in items:
        for name in ("documents", "pages", "repeated", "text_pages", "ocr_pages", "tokens", "amounts"):
            setattr(total, name, getattr(total, name) + getattr(item, name))
        total.parts += item.parts
        total.joins += item.joins
    return total


def report(settings, documents, unreadable=()):
    """The dry-run report, as text."""
    work = by_family(settings, documents)
    items = list(work.values())
    now = settings.at_promotions()
    prices = [(settings, case) for case in CASES] + ([(now, case) for case in CASES] if now else [])

    def row(name, item, parts):
        return [
            name,
            f"{item.documents:,}",
            f"{item.pages:,}",
            f"{item.repeated:,}",
            f"{item.text_pages / item.pages:.1%}" if item.pages else "-",
            f"{item.ocr_pages:,}",
            f"{item.tokens / 1e6:.2f}",
            f"{item.amounts / 1e3:,.0f}",
            f"{item.requests:,}",
            *(dollars(sum(total_cost(priced, part, case) for part in parts)) for priced, case in prices),
        ]

    header = ["family", "files", "pages", "repeated", "with text", "need OCR", "M tokens", "K amounts"]
    header += ["requests", *CASES, *([f"{case}*" for case in CASES] if now else [])]
    rows = [row(name, item, [item]) for name, item in work.items()]
    lines = [table(header, [*rows, row("all", merged(items), items)]), ""]
    if now:
        lines += [
            f"* at the promotional prices in force until {settings.promotion_end()}; the others after.",
            "",
        ]

    models = [
        [
            model.name,
            f"{model.input:g} / {model.output:g}",
            dollars(sum(ocr_cost(settings, item, model.name, "expected") for item in items)),
            dollars(sum(extract_cost(settings, item, model, "expected") for item in items)),
        ]
        for model in settings.models.values()
    ]
    header = ["model", "$ per M in / out", "OCR of all pages needing it", "extraction, once"]
    lines += [table(header, models), ""]
    check = settings.config["ocr_check"]
    extra = dollars(sum(ocr_cost(settings, item, check["model"], "expected") for item in items))
    state = "is counted above, and costs" if check["enabled"] else "is off, and would add"
    lines.append(f"A second reading of those pages by {check['model']} {state} {extra}.")
    jobs = ", ".join(f"{job}: {settings.model(job).name}" for job in settings.config["jobs"])
    lines.append(f"Low, expected and high are for the configured models ({jobs}).")
    lines.append("Pages and amounts are counted. Tokens are estimated, and what an amount takes is assumed.")
    left = settings.config["budget"]["total_usd"]
    if sum(total_cost(now or settings, item, "expected") for item in items) > left:
        lines.append(
            f"The expected cost is more than total_usd, ${left:g}: the runs will stop before the end."
        )
    if unreadable:
        lines.append(f"{len(unreadable)} files could not be opened: {', '.join(unreadable[:10])}")
    return "\n".join(lines)
