"""One page of the site as Markdown, for a reader or program that does not want the charts.

Everything comes from the page's exported JSON, never from the database, so a summary cannot say
something the page does not. export/site.py lists the sections; the shape of a block decides its
table. A figure is printed with how it is counted, its period and its source, as on the site.
"""

import re
from dataclasses import dataclass

from export.config import LEVEL_LABEL, NAMED_ITEMS, SUMMARY_LIMIT
from export.headlines import lower_first, money, period
from export.site import GROUPS, PAGES, RULES, setting
from export.sources import SOURCES, attribution, licence_rows

NO_VALUE = "—"
# Periods shown of a line, newest last: enough for a change over ten years, or one year of parts.
NEWEST = {"month": 12, "quarter": 8, "year": 11}
LARGEST = 15


# --- Words --------------------------------------------------------------------------


def shown(value, unit="text"):
    """A value as text. Dollars in full, so that nothing is lost to rounding."""
    if value is None or value == "":
        return NO_VALUE
    if unit == "level":
        return LEVEL_LABEL.get(value, value)
    if unit == "text":
        return re.sub(r"\s+", " ", str(value)).strip()
    sign = "-" if value < 0 else ""
    if unit == "cad":
        return f"{sign}${abs(value):,.0f}"
    if unit == "cad_each":
        return f"{sign}${abs(value):,.2f}"
    if unit == "minutes":
        minutes, seconds = divmod(round(value * 60), 60)
        return f"{minutes} min {seconds} s"
    if unit == "percent":
        return f"{value:.1%}"
    if unit == "points":
        return f"{value * 100:.1f} points"
    if unit == "times":
        return f"{value:,.1f} times"
    if unit == "yes_no":
        return "Yes" if value else "No"
    return f"{value:,}"


def table(columns, rows):
    """A Markdown table from column names and rows of text."""
    lines = [columns, ["---"] * len(columns), *rows]
    return "\n".join("| " + " | ".join(cell.replace("|", "\\|") for cell in line) + " |" for line in lines)


def sentence(text):
    return text if text.endswith((".", "?", "!")) else f"{text}."


def link(name, url):
    return f"[{name}]({url})" if url.startswith("http") else name


def counted(bases, wholes=()):
    """The line the site prints as CountedAs, or nothing for figures that are not dollars."""
    labels = list(dict.fromkeys(basis["label"] for basis in bases if basis))
    if not labels:
        return []
    text = f"Counted as: {'; '.join(labels)}."
    if wholes:
        named = [
            f"{money(whole['amount'])} ({', '.join(filter(None, [LEVEL_LABEL.get(whole['level']) if len(wholes) > 1 else None, whole['period_label']]))})"
            for whole in wholes
        ]
        text += f" Total: {'; '.join(named)}."
    return [text]


def source_line(ref):
    parts = [f"Source: {link(ref['name'], ref['url'])}"]
    if ref["covers"]:
        parts.append(f"covers {ref['covers']}")
    if ref["as_of"]:
        parts.append(f"data as of {ref['as_of']}")
    return f"{', '.join(parts)}." + (f" {ref['caveat']}" if ref["caveat"] else "")


def citation(statement):
    """After a note or a break: the official page it rests on, if it names one."""
    source = statement.get("source")
    return f" See {link(source['name'], source['url'])}." if source else ""


def source_key(ref):
    """The key in export/sources.py of a source as the JSON names it. None when a block names it otherwise."""
    return next((key for key, info in SOURCES.items() if info["name"] == ref["name"]), None)


def licence(ref):
    """Its licence: that of the dataset at the same address, for a source a block names otherwise."""
    if key := source_key(ref):
        return SOURCES[key]["licence"]
    return next((info["licence"] for info in SOURCES.values() if info["url"] == ref["url"]), None)


def refs_in(value):
    """Every source named anywhere in a file, in order."""
    if isinstance(value, dict):
        if {"name", "url", "as_of", "covers", "basis"} <= value.keys():
            return [value]
        value = value.values()
    elif not isinstance(value, list):
        return []
    return [ref for part in value if isinstance(part, dict | list) for ref in refs_in(part)]


# --- A table for each shape of block ---------------------------------------------------


def lines(block, series, unit, caption=None):
    """Lines over time, or parts of a whole: a row for each of the newest periods.

    Governments whose years start in different months get a table each, so that no row mixes them.
    """
    starts = {}
    for line in series:
        month = line["points"][0][0][5:7] if block["grain"] == "year" and line["points"] else ""
        starts.setdefault(month, []).append(line)
    return [part for group in starts.values() for part in period_table(block, group, unit, caption)]


def period_table(block, series, unit, caption):
    grain = block["grain"]
    days = sorted({day for line in series for day, _ in line["points"]})
    kept = days[-NEWEST[grain] :]
    values = [dict(line["points"]) for line in series]

    def label(day):
        text = period(day, grain)
        if block.get("partial_after") and day >= block["partial_after"]:
            return f"{text} ({block['partial_label'].lower()})"
        about = block.get("incomplete_series")
        concerned = about is None or any(line["key"] == about for line in series)
        if concerned and block.get("incomplete_before") and day < block["incomplete_before"]:
            return f"{text} (incomplete)"
        return text

    rows = [[label(day), *(shown(points.get(day), unit) for points in values)] for day in kept]
    heading = [caption] if caption else []
    if len(kept) < len(days):
        heading.append(f"Newest {len(kept)} of {len(days)} periods.")
    return [
        *([" ".join(heading)] if heading else []),
        table(["Period", *(line["label"] for line in series)], rows),
        *breaks(block, series, days),
    ]


def breaks(block, series, days):
    """Changes in how a line is counted, also before the periods shown: the data file goes back further."""
    names = {line["key"]: line["label"] for line in series}
    found = []
    for event in block["events"]:
        if (
            event["kind"] == "break"
            and event.get("series_key", series[0]["key"]) in names
            and days[0] < event["date"] <= days[-1]
        ):
            line = f", {names.get(event['series_key'], event['series_key'])}" if "series_key" in event else ""
            found.append(
                f"Break at {period(event['date'], block['grain'])}{line} ({event['label'].lower()}): {event['text']}{citation(event)}"
            )
    return list(dict.fromkeys(found))


def over_time(block):
    real = block["real_per_capita"]
    published = "Dollars of each year, not adjusted for inflation." if block["unit"] == "cad" else None
    found = lines(block, block["nominal"], block["unit"], published)
    if real:
        caption = f"Dollars per person, after inflation, in {block['real_base_year']} dollars."
        # The breaks are the same ones.
        found += [part for part in lines(block, real, "cad", caption) if part not in found]
    return found


def bars(block):
    apart = [*([block["apart"]] if block["apart"] else []), *block.get("not_named", [])]
    rows = [*apart, *block["rows"]]
    noted = any(row["note"] for row in rows)
    amount = {"cad": "Amount", "cad_each": "Amount for one", "percent": "Share", "count": "Number"}[
        block["unit"]
    ]
    return [
        f"Period: {block['period_label']}.",
        table(
            ["Name", amount, *(["Note"] if noted else [])],
            [
                [
                    shown(row["label"])
                    + (" (set apart, not compared)" if any(row is found for found in apart) else ""),
                    shown(row["value"], block["unit"]),
                    *([shown(row["note"])] if noted else []),
                ]
                for row in rows
            ],
        ),
    ]


def hundred(block):
    parts = []
    for panel in block["panels"]:
        parts += [
            f"### {LEVEL_LABEL[panel['level']]}, {panel['period_label']}",
            table(
                ["Sector", "Of every $100", "Amount"],
                [
                    [row["label"], f"${row['value'] * 100:.2f}", shown(row["amount"], "cad")]
                    for row in panel["rows"]
                ],
            ),
        ]
    return parts


def year_end(block):
    parts = [f"An even spread would be {shown(block['even_share'], 'percent')} a month."]
    for panel in block["panels"]:
        by = "by number" if panel["measure"] == "count" else "by value"
        parts += [
            f"### {panel['label'][:1].upper()}{panel['label'][1:]}, {by}, {panel['period_label']}",
            table(
                ["Month", "Share of the year"],
                [[row["month_name"], shown(row["share"], "percent")] for row in panel["months"]],
            ),
        ]
    return parts


def flow(block):
    names = {node["id"]: node["label"] for node in block["nodes"]}
    return [
        f"Period: {block['fiscal_year']}.",
        table(
            ["From", "To", "Amount"],
            [
                [names[row["source"]], names[row["target"]], shown(row["value"], "cad")]
                for row in block["links"]
            ],
        ),
    ]


def organizations(block):
    total = sum(whole["amount"] for whole in block["wholes"][:1])
    nodes = block["nodes"][:LARGEST]
    of = f"The {len(nodes)} largest of {len(block['nodes'])}." if len(nodes) < len(block["nodes"]) else ""
    return [
        f"Period: {block['fiscal_year']}. {of}".strip(),
        table(
            ["Organization", "Approved budget" if block["measure"] == "budget" else "Spent", "Share"],
            [
                [
                    shown(node["label"]),
                    shown(node["value"], "cad"),
                    shown(node["value"] / total if total else None, "percent"),
                ]
                for node in nodes
            ],
        ),
    ]


def budgets(block):
    scope = f" {block['scope']} only." if block["scope"] else ""
    return [
        f"Period: {block['fiscal_year']}. The largest by budget.{scope}",
        table(
            ["Organization", block["budget_label"], "Spent"],
            [
                [shown(row["label"]), shown(row["budget"], "cad"), shown(row["actual"], "cad")]
                for row in block["rows"]
            ],
        ),
    ]


def grown(block):
    return [
        table(
            ["Name", "Note", block["start_label"], block["end_label"]],
            [
                [
                    shown(row["label"]),
                    shown(row["note"]),
                    shown(row["start"], "cad"),
                    shown(row["end"], "cad"),
                ]
                for row in block["rows"]
            ],
        )
    ]


def spread(block):
    return [
        f"### {block['label']}, {block['period_label']}",
        table(
            ["Expense", "Members", "Half were above", "The middle 80% lie between", "and"],
            [
                [
                    row["label"],
                    shown(row["members"], "count"),
                    *(shown(row[key], "cad") for key in ("median", "low", "high")),
                ]
                for row in block["measures"]
            ],
        ),
    ]


def agreement(block):
    names = {party["key"]: party["name"] for party in block["parties"]}
    # Each pair is in the file twice, once from each side.
    pairs = {frozenset((pair["a"], pair["b"])): pair for pair in block["pairs"]}.values()
    return [
        f"### {LEVEL_LABEL[block['level']]}, {block['period_label']}",
        table(
            ["Party", "Party", "Votes on the same side", "Votes compared"],
            [
                [
                    names[pair["a"]],
                    names[pair["b"]],
                    shown(pair["share"], "percent"),
                    shown(pair["votes"], "count"),
                ]
                for pair in sorted(pairs, key=lambda pair: -pair["share"])
            ],
        ),
    ]


def voting(block):
    """One government's votes on money: the newest period whose ballots are known, then the count by period."""
    parts = [f"### {LEVEL_LABEL[block['level']]}"]
    known = next((each for each in block["periods"] if each["by_party"]), None)
    if known:
        found = known["by_party"]
        parts += [
            *([sentence(found["headline"])] if found["headline"] else []),
            table(
                [f"Party, {known['label']}", "Yes", "No", "Paired, absent or abstained"],
                [
                    [row["party"], *(shown(row[key], "count") for key in ("yes", "no", "other"))]
                    for row in found["rows"]
                ],
            ),
            *(source_line(ref) for ref in found["sources"]),
        ]
    kept = block["periods"][: NEWEST["year"]]
    if kept:
        parts.append(
            table(
                ["Period", "Votes on public money", "Votes that decided a measure"],
                [
                    [each["label"], shown(each["votes"], "count"), shown(each["deciding"], "count")]
                    for each in kept
                ],
            )
        )
    return [*parts, "\n".join(f"- {caution}" for caution in block["cautions"])]


def ways(group):
    """Every way one government's money is counted, from the About page."""
    parts = [f"### {LEVEL_LABEL.get(group['level'], 'All governments together')}"]
    for caption, rows in (
        ("Its spending, each way of counting it. These are never added.", group["ways"]),
        ("Other measures, never added to spending.", group["other_measures"]),
    ):
        if rows:
            parts += [
                caption,
                table(
                    ["Counted as", "Newest amount", "Period", "What that means"],
                    [
                        [
                            row["basis"]["label"],
                            shown(row["amount"], "cad"),
                            row["period_label"],
                            row["basis"]["definition"],
                        ]
                        for row in rows
                    ],
                ),
            ]
    return parts


def raising(signal, initiatives):
    """What raises a signal, in the order the page lists it: see CloserLook.svelte."""

    def place(row):
        years = row["block"]["years"] if signal["order"] == "years" else []
        return -len(years), -(row["amount"] or 0), -row["block"]["metric"]

    rows = [
        {**row, "block": block, "amount": total(block)}
        for row in initiatives or []
        for block in row["signals"]
        if block["signal"] == signal["id"]
    ]
    return sorted(rows, key=place)


def total(block):
    """The amount of a signal as the page adds it up, over the years listed."""
    amounts = [year["amount"] for year in block["years"] if year["amount"] is not None]
    return sum(amounts) if amounts else None


def named_items(signal, limit, marked):
    """The first programs or organizations that raise a signal, with the figures the page gives."""
    rows = signal["raised"][:limit]
    unit = signal["metric_unit"]

    def years(block):
        labels = [year["fiscal_year"] for year in block["years"]]
        count = sum(label in marked["years"] for label in labels)
        note = (
            f" ({'only' if count == len(labels) else f'{count} of them'} in {marked['label']})"
            if count
            else ""
        )
        return ", ".join(labels) + note

    def metric(block):
        several = signal["metric_over"] == "highest" and len(block["years"]) > 1
        return ("up to " if several else "") + shown(block["metric"], unit)

    with_other = any(row["block"]["other"] for row in rows)
    with_program = any(row["program"] for row in rows)
    matched = len(signal["raised"])
    first = "most years, then " if signal["order"] == "years" else ""
    first += "most dollars" if signal["amount_label"] else "largest share"
    return [
        (f"The first {len(rows)} of {matched:,}" if len(rows) < matched else "Every one that matches")
        + (f", in order of {first}" if matched > 1 else "")
        + ". Worth a closer look; not proof of waste.",
        table(
            [
                *(["Program", "Organization"] if with_program else ["Organization"]),
                "Government",
                "Years raised",
                "Which years",
                signal["metric_label"],
                *([signal["other_reading"]] if with_other else []),
                *([signal["amount_label"]] if signal["amount_label"] else []),
            ],
            [
                [
                    *([shown(row["program"])] if with_program else []),
                    shown(row["organization"]),
                    shown(row["level"], "level"),
                    shown(len(row["block"]["years"]), "count"),
                    years(row["block"]),
                    metric(row["block"]),
                    *([shown((row["block"]["other"] or {}).get("metric"), unit)] if with_other else []),
                    *([shown(row["amount"], "cad")] if signal["amount_label"] else []),
                ]
                for row in rows
            ],
        ),
        *named_cases(signal, limit),
    ]


def named_cases(signal, limit):
    """The largest contracts or projects behind a signal that measures each one by itself."""
    cases = [
        (case, row["organization"])
        for row in signal["raised"]
        for case in row["block"]["cases"]
        if case["metric"] is not None
    ]
    if not cases:
        return []
    cases.sort(key=lambda pair: -(pair[0]["amount"] or 0))
    months = signal["metric_unit"] == "count"
    return [
        "The largest single records behind it:",
        table(
            [
                "Name",
                "Detail",
                "Organization",
                "Years",
                "Months late" if months else "Growth",
                signal["amount_label"],
            ],
            [
                [
                    shown(case["name"]),
                    shown(case["detail"]),
                    shown(organization),
                    ", ".join(year["fiscal_year"] for year in case["years"]),
                    shown(case["metric"], signal["metric_unit"]),
                    shown(case["amount"], "cad"),
                ]
                for case, organization in cases[:limit]
            ],
        ),
    ]


def rule(signal):
    return [
        f"### {signal['label']}",
        f"{signal['measure']} {signal['rule']}",
        f"Ordinary reason: {signal['ordinary_reason']}{citation({'source': signal.get('reason_source')})}",
        *(f"{note['title']}: {note['text']}{citation(note)}" for note in signal.get("period_notes", [])),
        f"Programs or organizations that match: {shown(signal['initiatives'], 'count')}.",
        *signal["named"],
    ]


# A field that only one shape has -> its table. The first that fits is used.
SHAPES = (
    ("real_per_capita", over_time),
    ("series", lambda block: lines(block, block["series"], block["unit"])),
    ("even_share", year_end),
    ("panels", hundred),
    ("links", flow),
    ("nodes", organizations),
    ("budget_label", budgets),
    ("start_label", grown),
    ("measures", spread),
    ("pairs", agreement),
    ("periods", voting),
    ("ways", ways),
    ("ordinary_reason", rule),
    ("apart", bars),
)


def plain_rows(section, rows):
    def cell(row, key, unit):
        return link(shown(row[key]), row["url"]) if unit == "link" else shown(row[key], unit)

    return [
        table(
            [label for _, label, _ in section.columns],
            [[cell(row, key, unit) for key, _, unit in section.columns] for row in rows],
        )
    ]


def tables(section, block):
    if section.columns:
        rows = block if isinstance(block, list) else block["rows"]
        years = [f"Period: {block['fiscal_year']}."] if "fiscal_year" in block else []
        years += [f"Period: {block['period_label']}."] if "period_label" in block else []
        return years + plain_rows(section, rows)
    if "series" in block and isinstance(block["series"], dict):  # one sector of the sector page
        return [f"### {block['label']}", *described(section, block["series"])]
    if "level" in block and "apart" in block:  # one government's list of several
        return [f"### {LEVEL_LABEL[block['level']]}", *bars(block)]
    return next(build for key, build in SHAPES if key in block)(block)


def described(section, block, one_of_several=False):
    """A block with its finding, how it is counted and where it comes from."""
    if isinstance(block, list):
        return tables(section, block)
    refs = block.get("sources", [])
    rest = tables(section, block)
    # One of several starts with a heading that says which.
    heading = [rest.pop(0)] if one_of_several else []
    return [
        *heading,
        *([sentence(block["headline"])] if block.get("headline") else []),
        *counted([ref["basis"] for ref in refs], block.get("wholes", [])),
        *rest,
        *(source_line(ref) for ref in refs),
    ]


# --- A page ---------------------------------------------------------------------------


def find(data, field):
    """The block at "a.b" of a page, or None where a part is missing."""
    for part in field.split("."):
        data = (data or {}).get(part)
    return data


def newest_each(blocks):
    """The first block of each government: they are listed newest first."""
    seen = {}
    for block in blocks:
        seen.setdefault(block["level"], block)
    return list(seen.values())


def render_section(section, data, block=None):
    """A section's heading, note, findings, tables and sources. ``block`` is part of a list, in place of all of it."""
    block = find(data, section.field) if block is None else block
    if not block:
        return []
    if section.newest:
        block = newest_each(block)
    if section.named_in:
        found = [{**each, "raised": raising(each, data[section.named_in])} for each in block]
        block = [{**each, "named": named_items(each, NAMED_ITEMS, data["marked_years"])} for each in found]
    several = isinstance(block, list) and not section.columns
    parts = (
        [part for each in block for part in described(section, each, one_of_several=True)]
        if several
        else described(section, block)
    )
    return [f"## {section.title}", *([section.note] if section.note else []), *parts]


def beside(data, about):
    """What the site prints beside a block: its cautions, and the same subject counted other ways."""
    parts = [
        f"{note['title']}: {note['text']}{citation(note)}"
        for note in data.get("notes", [])
        if note["about"] == about
    ]
    for found in data.get("differences", []):
        if found["about"] == about:
            parts += [
                f"{found['subject']}, counted each way. These are the same subject, never to be added:",
                table(
                    ["Counted as", "Period", "Amount", "Share"],
                    [
                        [
                            row["basis"]["label"] + (" (used here)" if row["here"] else ""),
                            row["period_label"],
                            shown(row["amount"], "cad"),
                            shown(row["share"], "percent"),
                        ]
                        for row in found["rows"]
                    ],
                ),
                *steps(found),
            ]
    return parts


def steps(difference):
    """What takes one count to the other, and why."""
    found = difference.get("steps")
    if not found:
        return []
    parts = "; ".join(
        f"{lower_first(part['label'])} {'+' if part['amount'] > 0 else ''}{shown(part['amount'], 'cad')}"
        for part in found["parts"]
    )
    note = f" {found['note']}" if found["note"] else ""
    return [
        f"From {shown(found['from'], 'cad')} to {shown(found['to'], 'cad')}: {parts}.{note}",
        f"{difference['why']}{citation(difference)}",
    ]


def numbers(stats):
    rows = []
    for item in stats:
        before = f"{shown(item['prior_value'], item['unit'])} ({item['prior_label']})"
        ref = item["source"]
        rows.append(
            [
                item["label"],
                shown(item["value"], item["unit"]),
                item["period_label"],
                before if item["prior_value"] is not None else NO_VALUE,
                " ".join(counted([ref["basis"]], item["wholes"]))
                .removeprefix("Counted as: ")
                .removesuffix(".")
                or NO_VALUE,
                link(ref["name"], ref["url"]),
            ]
        )
    return ["## Main numbers", table(["", "Value", "Period", "Before", "Counted as", "Source"], rows)]


def licences(refs):
    rows = {}
    for ref in refs:
        rows[link(ref["name"], ref["url"])] = licence(ref) or "Not recorded here: see the publisher's page"
    words = [attribution(licence(ref), ref["name"], ref["as_of"]) for ref in refs]
    asked = list(dict.fromkeys(filter(None, words)))
    named = licence_rows(set(rows.values()))
    return [
        "## Licences",
        "Name the publisher's source when you repeat a figure, with a link to it and to this page.",
        table(["Source", "Licence"], [list(row) for row in rows.items()]),
        *(["\n".join(licence_line(row, asked=False) for row in named)] if named else []),
        *(["Attribution the publishers ask for:", "\n".join(f"- {text}" for text in asked)] if asked else []),
    ]


def licence_line(row, asked=True):
    """One licence in a list: its terms in short, and the words it asks for."""
    parts = [f"- {link(row['name'], row['url'])}: {row['conditions']}"]
    if asked and row["attribution"]:
        parts.append(f"Attribution: “{row['attribution']}”")
    if not row["read"]:
        parts.append("(Seen only as quoted by a search engine.)")
    return " ".join(parts)


def data_through(data, loaded):
    """Newest day of any source in a file, or None. A budget covers days still to come: not counted."""
    days = [ref["as_of"] for ref in refs_in(data)]
    days += [row["data_through"] for row in data.get("sources") or [] if "data_through" in row]
    return max((day for day in days if day and day <= loaded[:10]), default=None)


@dataclass(frozen=True)
class Part:
    """One section of a page, or all those under one field: a file of its own when the page's summary is split."""

    name: str  # of its file
    title: str
    finding: str | None  # in one sentence
    field: str  # in the page's data file
    body: tuple[str, ...]
    refs: tuple[dict, ...]


def finding(block):
    """The first headline in a block, or in the blocks it holds. None when it states nothing."""
    if isinstance(block, list):
        return None
    if block.get("headline"):
        return sentence(block["headline"])
    inner = (value for value in block.values() if isinstance(value, dict))
    return next((sentence(value["headline"]) for value in inner if value.get("headline")), None)


def divided(section, block):
    """A long list as {value of ``section.each``: (title of its part, its items)}."""
    found = {}
    for item in block["rows"] if isinstance(block, dict) else block:
        value = item[section.each]
        title = item.get("label") or f"{section.title}: {LEVEL_LABEL.get(value, value) or 'All governments'}"
        found.setdefault(value or "all", (title, []))[1].append(item)
    return found


def parts_of(page, data, split=False):
    """Every section that has data, in the order of the page. With ``split``, those under one field are one part, and a list
    with ``each`` is one part for each of its values."""
    found = []
    done = set()
    for section in page.sections:
        block = find(data, section.field)
        if not block:
            continue
        group = section.field.split(".")[0]
        extra = []
        # What is about a group of blocks is said under the first of them.
        for about in dict.fromkeys([group, section.field]):
            if about not in done:
                extra += beside(data, about)
                done.add(about)
        if split and section.each:
            for value, (title, items) in divided(section, block).items():
                body = render_section(
                    section, data, {**block, "rows": items} if isinstance(block, dict) else items
                )
                found.append(
                    Part(
                        f"{group}_{key_of(value)}",
                        title,
                        finding(items[0]) if len(items) == 1 else f"{len(items):,} listed.",
                        group,
                        (*body, *extra),
                        tuple(refs_in(items)),
                    )
                )
            continue
        found.append(
            Part(
                group,
                section.title,
                finding(block),
                section.field,
                (*render_section(section, data), *extra),
                tuple(refs_in(block)),
            )
        )
    return together(found) if split else found


def together(parts):
    """Parts of one name as one, under the heading of their group."""
    found = {}
    for part in parts:
        found.setdefault(part.name, []).append(part)
    return [
        same[0]
        if len(same) == 1
        else Part(
            name,
            GROUPS.get(name, same[0].title),
            next((part.finding for part in same if part.finding), None),
            name,
            tuple(text for part in same for text in part.body),
            tuple(ref for part in same for ref in part.refs),
        )
        for name, same in found.items()
    ]


def key_of(value):
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def before_use(data, general=()):
    return [
        "## Before you use these figures",
        "\n".join(
            [f"- {text}" for text in RULES]
            + [f"- {note['title']}. {note['text']}{citation(note)}" for note in general]
        ),
        f"“{NO_VALUE}” means not published or not known, never zero.",
    ]


def opening(name, page, data):
    """What a page's summary starts with: what it is, its files, its answer, the cautions and the main numbers."""
    site = setting("SITE_URL")
    through = data_through(data, data["meta"]["generated_at"])
    parts = [
        f"# {page.title}",
        f"> {page.about}",
        f"{setting('SITE_NAME')}. {setting('SITE_INDEPENDENCE')}",
        "\n".join(
            [
                f"- Page: {site}{page.path}",
                f"- Data (JSON): {site}/data/{name}.json",
                f"- Schema of the data: {site}/schema/{name}.schema.json",
                f"- Loaded from the publishers: {data['meta']['generated_at']}",
                *([f"- Data through: {through}. Each section gives its own date."] if through else []),
                *(
                    f"- See also: {link(PAGES[key].title, f'{site}/summaries/{key}.md')}. {PAGES[key].about}"
                    for key in page.see_also
                ),
            ]
        ),
        *answered(data),
    ]
    general = [note for note in data.get("notes", []) if not note["about"] or not find(data, note["about"])]
    parts += before_use(data, general)
    if data.get("stats"):
        parts += numbers(data["stats"])
    return parts


def answered(data):
    """The page's opening finding, with how its figures are counted."""
    if not data.get("answer"):
        return []
    how = data.get("answer_counted")
    return [f"**{sentence(data['answer'])}**", *(counted(how["bases"], how["wholes"]) if how else [])]


def also_held(page, data):
    """The lists of records in the page's data file, which are too long for a summary."""
    held = [
        f"- `{field}`: {len(rows):,}{f' of {total:,}' if total > len(rows) else ''} {what}"
        for field, what in page.lists
        if (block := find(data, field))
        for rows in [block if isinstance(block, list) else block.get("rows", block.get("years"))]
        for total in [len(rows) if isinstance(block, list) else block.get("total_rows", len(rows))]
    ]
    return ["## Also in the data file", "\n".join(held)] if held else []


def summary(name, page, data):
    """The Markdown of one page, whole, from its JSON."""
    parts = parts_of(page, data)
    refs = refs_in(data)
    return joined(
        [
            *opening(name, page, data),
            *(text for part in parts for text in part.body),
            *([] if parts else ["The data of this page is not loaded yet."]),
            *also_held(page, data),
            *(licences(refs) if refs else []),
        ]
    )


def joined(parts):
    return "\n\n".join(parts) + "\n"


def documents(name, page, data):
    """{path under summaries/, without ".md": text}, and the parts the page was split into.

    A page whose summary is within config.SUMMARY_LIMIT is one file. A longer one is an index, with its opening and main
    numbers, and a file for each section.
    """
    whole = summary(name, page, data)
    if len(whole.encode()) <= SUMMARY_LIMIT:
        return {name: whole}, []
    parts = parts_of(page, data, split=True)
    site = setting("SITE_URL")
    index = joined(
        [
            *opening(name, page, data),
            "## Sections",
            "This page is long, so each section has a file of its own.",
            "\n".join(part_line(name, part) for part in parts),
            *also_held(page, data),
        ]
    )
    files = {name: index}
    for part in parts:
        files[f"{name}/{part.name}"] = joined(
            [
                f"# {part.title}",
                f"> Part of “{page.title}”: {page.about}",
                f"{setting('SITE_NAME')}. {setting('SITE_INDEPENDENCE')}",
                "\n".join(
                    [
                        f"- Page: {site}{page.path}",
                        f"- Summary of the page and its other sections: {site}/summaries/{name}.md",
                        f"- Data (JSON): `{part.field}` in {site}/data/{name}.json",
                        f"- Loaded from the publishers: {data['meta']['generated_at']}",
                    ]
                ),
                *before_use(data),
                *part.body,
                *(licences(part.refs) if part.refs else []),
            ]
        )
    return files, parts


def part_line(name, part):
    """A section of a split page as one item of a list: its title, its file, its finding."""
    address = f"{setting('SITE_URL')}/summaries/{name}/{part.name}.md"
    return f"- {link(part.title, address)}{f': {part.finding}' if part.finding else ''}"


# --- One page in a few lines, for llms-full.txt --------------------------------------------------


def brief(name, page, data, parts):
    """What a page finds, without its tables: its answer, main numbers, and each section in a line.

    No list of items is in it, so its length follows the number of sections, not what is in them. ``parts`` are the
    files its summary was split into, if it was.
    """
    site = setting("SITE_URL")
    figures = []
    for item in data.get("stats") or []:
        ref = item["source"]
        how = f"counted as {ref['basis']['label']}; " if ref["basis"] else ""
        figures.append(
            f"- {item['label']}: {shown(item['value'], item['unit'])}, {item['period_label']} ({how}{ref['name']})"
        )

    opened = {basis["label"] for basis in (data.get("answer_counted") or {}).get("bases", [])}

    def how(part):
        """How a finding in dollars or shares of them is counted, unless that is how the page opens."""
        labels = dict.fromkeys(ref["basis"]["label"] for ref in part.refs if ref["basis"])
        if not re.search(r"[$%]", part.finding or "") or labels.keys() <= opened:
            return ""
        return f" (counted as {'; '.join(labels)})"

    sections = (
        [part_line(name, part) + how(part) for part in parts]
        if parts
        else [
            f"- {part.title}{f': {part.finding}' if part.finding else ''}{how(part)}"
            for part in parts_of(page, data)
        ]
    )
    where = f"{len(parts)} files, listed in it" if parts else "every figure with its source"
    return [
        f"## {page.title}",
        page.about,
        "\n".join(
            [
                f"- Page: {site}{page.path}",
                f"- Summary: {site}/summaries/{name}.md ({where})",
                f"- Data: {site}/data/{name}.json",
            ]
        ),
        *answered(data),
        *(["\n".join(figures)] if figures else []),
        *(["Sections, counted as above unless they say otherwise:", "\n".join(sections)] if sections else []),
    ]
