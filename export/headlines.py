"""Sentences that state a chart's finding, built from the chart's own figures.

Every function takes a finished block and returns one sentence, or None when the block has
too little data for its rule; the site then falls back to the topic title. Rules:

* subject, verb, number, period. Never a cause.
* a change is worked out only between complete periods on the same side of a break.
* the three governments are never added together, and never compared per contract dollar.
"""

from datetime import date
from statistics import median

from export.common import period_words
from export.config import GOVERNMENTS, LEVEL_LABEL
from ingest.toronto_offices import COUNCILLORS, MAYOR

SMALL_CHANGE = 0.01  # less than 1% either way is "about the same"
FULL_CHART = 15  # rows a bar chart is cut to
LOOK_BACK = 10  # years a long-run change covers, where the data reaches that far


# --- Words ----------------------------------------------------------------------


def money(amount):
    """1234567890 -> '$1.2 billion'; 187814 -> '$187,814'."""
    size = abs(amount)
    sign = "−" if amount < 0 else ""
    for unit, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if size >= unit * 0.9995:
            digits = 0 if size / unit >= 99.95 else 1
            return f"{sign}${size / unit:,.{digits}f}".removesuffix(".0") + f" {word}"
    return f"{sign}${size:,.0f}"


def and_list(words):
    """['A', 'B', 'C'] -> 'A, B and C'."""
    return " and ".join(filter(None, [", ".join(words[:-1]), *words[-1:]]))


def pct(fraction, digits=0):
    """0.2734 -> '27%'. Small shares keep a decimal, so they never read as nothing."""
    value = fraction * 100
    if digits == 0 and 0 < abs(value) < 1:
        digits = 1
    return f"{value:.{digits}f}%"


def change(new, old):
    """'rose 12%', 'fell 3%' or 'stayed about the same'."""
    ratio = new / old - 1
    if abs(ratio) < SMALL_CHANGE:
        return "stayed about the same"
    return f"{'rose' if ratio > 0 else 'fell'} {pct(abs(ratio))}"


def period(day, grain):
    return period_words(date.fromisoformat(day), grain)


def lower_first(text):
    return text[:1].lower() + text[1:]


# --- Reading a time series --------------------------------------------------------


def points_of(block, key, real=False):
    """[(day, value)] without gaps, and without years marked incomplete or unfinished."""
    series = (block["real_per_capita"] if real else block["nominal"]) or []
    incomplete = block["incomplete_before"] if block.get("incomplete_series") in (None, key) else None
    for line in series:
        if line["key"] == key:
            return [
                (day, value)
                for day, value in line["points"]
                if value is not None
                and (not incomplete or day >= incomplete)
                and (not block["partial_after"] or day < block["partial_after"])
            ]
    return []


def segments(block, key, points):
    """The points split where the way of counting changed."""
    cuts = sorted(
        event["date"]
        for event in block["events"]
        if event["kind"] == "break" and event.get("series_key") in (None, key)
    )
    parts = [[] for _ in range(len(cuts) + 1)]
    for day, value in points:
        parts[sum(day >= cut for cut in cuts)].append((day, value))
    return [part for part in parts if part]


def long_run(block, key, real=True, years=LOOK_BACK):
    """(first, last) points of the newest unbroken stretch of three or more, or None.

    ``first`` is ``years`` before ``last``, or the start of the stretch when it is shorter.
    """
    for part in reversed(segments(block, key, points_of(block, key, real))):
        if len(part) < 3:
            continue
        last = part[-1]
        oldest = f"{int(last[0][:4]) - years}{last[0][4:]}"
        first = next(point for point in part if point[0] >= oldest)
        if first[1] and first[1] > 0:
            return first, last
    return None


# --- Rules -------------------------------------------------------------------------


def per_person_trend(block, key, subject, years=LOOK_BACK):
    """'Federal spending per person rose 12% after inflation between 2015-16 and 2025-26, to $13,000'."""
    found = block and long_run(block, key, years=years)
    if not found:
        return None
    (start, before), (end, now) = found
    grain = block["grain"]
    verb = change(now, before)
    to = f"at {money(now)}" if verb.startswith("stayed") else f"to {money(now)}"
    return f"{subject} per person {verb} after inflation between {period(start, grain)} and {period(end, grain)}, {to}"


def year_on_year(block, key, text):
    """``text`` holds {value} and {period}; the change from the year before is added.

    'Federal contracts signed in 2025-26 were worth $18.3 billion, down 64% from 2024-25'
    """
    points = points_of(block, key) if block else []
    if not points:
        return None
    grain, (day, now) = block["grain"], points[-1]
    text = text.format(value=money(now), period=period(day, grain))
    part = segments(block, key, points)[-1]
    if len(part) < 2 or part[-2][1] <= 0 or int(day[:4]) - int(part[-2][0][:4]) != 1:
        return text
    ratio = now / part[-2][1] - 1
    before = period(part[-2][0], grain)
    if abs(ratio) < SMALL_CHANGE:
        return f"{text}, about the same as in {before}"
    return f"{text}, {'up' if ratio > 0 else 'down'} {pct(abs(ratio))} from {before}"


def latest_year_run(block, key, subject):
    """A monthly or quarterly line: its newest twelve months against the twelve before."""
    if not block:
        return None
    size = {"month": 12, "quarter": 4}[block["grain"]]
    points = segments(block, key, points_of(block, key))
    if not points or len(points[-1]) < size * 2:
        return None
    now, before = points[-1][-size:], points[-1][-2 * size : -size]
    total, old = sum(value for _, value in now), sum(value for _, value in before)
    end = date.fromisoformat(now[-1][0])
    last = end.replace(day=1, month=end.month + (2 if size == 4 else 0))
    return (
        f"{subject} {change(total, old)} in the 12 months to {last:%B} {last.year}, to {money(total)}"
        if abs(total / old - 1) >= SMALL_CHANGE
        else f"{subject} {change(total, old)} in the 12 months to {last:%B} {last.year}, at {money(total)}"
    )


def pay_trend(block):
    """'An MP's base pay fell 2% after inflation between 2016 and 2026, to $209,800'."""
    found = block and long_run(block, "constant", real=False)
    if not found:
        return None
    (start, before), (end, now) = found
    verb = change(now, before)
    word = "at" if verb.startswith("stayed") else "to"
    dollars = next(lower_first(line["label"]) for line in block["nominal"] if line["key"] == "constant")
    return f"An MP's base pay {verb} after inflation between {start[:4]} and {end[:4]}, {word} {money(now)} {dollars}"


def result(amount):
    """-39.3e9 -> 'a deficit of $39.3 billion'."""
    return f"a {'deficit' if amount < 0 else 'surplus'} of {money(abs(amount))}"


def balance(block):
    """The monthly count, and what became of it: 'By the monthly accounts, 2025-26 ended with a federal deficit of $55.3 billion; ...'."""
    rows = [row for row in block["rows"] if not row["partial_label"]] if block else []
    if not rows:
        return None
    last = rows[-1]
    gap, final = last["balance"], last["final_balance"]
    if final is not None:
        return (
            f"The federal government ended {last['fiscal_year']} with {result(final)} in its final accounts; the monthly accounts, before "
            f"year-end changes, had shown {result(gap)}"
        )
    words = "more than its revenue" if gap < 0 else "less than its revenue"
    return f"The federal government spent {money(abs(gap))} {words} in {last['fiscal_year']}, before year-end changes"


def balance_changes(block):
    """'The final accounts for 2025-26 put the federal deficit $16 billion smaller than the monthly ones; since 2017-18 the
    usual change is $6.8 billion, up or down'."""
    rows = [row for row in block["rows"] if not row["restated"]] if block else []
    if len(rows) < 3:
        return None
    last = rows[-1]
    middle = median(abs(row["change"]) for row in rows)
    way = "smaller" if last["change"] > 0 else "larger"
    # The words only fit when both counts are deficits; otherwise the result is said to be higher or lower.
    said = (
        f"put the federal deficit {money(abs(last['change']))} {way} than the monthly ones"
        if last["monthly"] < 0 and last["final"] < 0
        else f"put the federal result {money(abs(last['change']))} {'higher' if last['change'] > 0 else 'lower'} than the monthly ones"
    )
    return (
        f"The final accounts for {last['fiscal_year']} {said}; since {rows[0]['fiscal_year']} the usual change is {money(middle)}, up or "
        "down"
    )


def monthly_balance(block):
    if not block:
        return None
    spent, earned = dict(points_of(block, "expenses")), dict(points_of(block, "revenue"))
    days = sorted(spent.keys() & earned.keys())[-12:]
    if len(days) < 12:
        return None
    short = sum(spent[day] > earned[day] for day in days)
    return f"Spending was above revenue in {short} of the 12 months to {period(days[-1], 'month')}"


def levels_trend(block):
    """'After inflation, spending per person since 2015-16: up 8% federally, ...'."""
    parts = []
    for line in (block or {}).get("nominal", []):
        found = long_run(block, line["key"])
        if not found:
            continue
        (start, before), (end, now) = found
        ratio = now / before - 1
        words = (
            "about the same"
            if abs(ratio) < SMALL_CHANGE
            else f"{'up' if ratio > 0 else 'down'} {pct(abs(ratio))}"
        )
        parts.append((LEVEL_LABEL[line["key"]], words, period(start, "year"), period(end, "year")))
    if not parts:
        return None
    listed = "; ".join(f"{name} {words} ({start} to {end})" for name, words, start, end in parts)
    return f"Spending per person after inflation: {listed}"


def hundred(block):
    """'Of every $100 Ottawa spends, $39 goes to social services and housing; in Ontario $41 goes to health'."""
    parts = []
    for panel in (block or {}).get("panels", []):
        if not panel["rows"]:
            continue
        top = panel["rows"][0]
        goes = f"${100 * top['amount'] / panel['total']:.0f} goes to {lower_first(top['label'])}"
        spender = GOVERNMENTS[panel["level"]].spender
        parts.append(f"in {spender} {goes}" if parts else f"Of every $100 {spender} spends, {goes}")
    return "; ".join(parts) or None


def together(block, total):
    """'All governments in Canada together spent $1.2 trillion in 2025-26, 25% of it on health'."""
    if not block or not total:
        return None
    top = block["rows"][0]
    return (
        f"All governments in Canada together spent {money(total)} in {block['period_label']}, "
        f"{pct(top['value'] / total)} of it on {lower_first(top['label'])}"
    )


def flow(block):
    if not block:
        return None
    into = [link for link in block["links"] if link["target"] == "ontario"]
    out = [link for link in block["links"] if link["source"] == "ontario"]
    federal = next((link["value"] for link in into if link["source"] == "federal"), None)
    if not federal or not out:
        return None
    names = {node["id"]: node["label"] for node in block["nodes"]}
    top = max(out, key=lambda link: link["value"])
    return (
        f"Federal transfers were {pct(federal / sum(link['value'] for link in into))} of Ontario's money in "
        f"{block['fiscal_year']}; {lower_first(names[top['target']])} took {pct(top['value'] / sum(link['value'] for link in out))} of what it spent"
    )


def shares(block, subject):
    """A stacked chart: the largest part in the newest period."""
    if not block:
        return None
    newest = [(line["points"][-1][1] or 0, line["label"]) for line in block["series"] if line["points"]]
    total = sum(value for value, _ in newest)
    if not total:
        return None
    ordered = sorted(newest, key=lambda item: (-item[0], item[1]))
    day = block["series"][0]["points"][-1][0]
    text = (
        f"{ordered[0][1]} made up {pct(ordered[0][0] / total)} of {subject} in {period(day, block['grain'])}"
    )
    if len(ordered) > 1 and ordered[1][0] > 0:
        text += f", followed by {lower_first(ordered[1][1])} at {pct(ordered[1][0] / total)}"
    return text


def biggest_mover(block, subject):
    """Which line changed most per person over the long run."""
    best = None
    for line in (block or {}).get("nominal", []):
        found = long_run(block, line["key"])
        if found:
            (start, before), (end, now) = found
            if best is None or abs(now - before) > abs(best[2] - best[1]):
                best = (line["label"], before, now, start, end)
    if not best or abs(best[2] / best[1] - 1) < SMALL_CHANGE:
        return None
    name, before, now, start, end = best
    return (
        f"{name} changed most in {subject}: {money(before)} per person in {period(start, 'year')}, "
        f"{money(now)} in {period(end, 'year')}, after inflation"
    )


def under_budget(block, bodies):
    if not block or not block["rows"]:
        return None
    rows = block["rows"]
    under = sum(row["actual"] < row["budget"] for row in rows)
    count = f"All {len(rows)}" if under == len(rows) > 1 else f"{under} of the {len(rows)}"
    # A full chart is cut to the largest; a short one shows every body there is.
    size = " largest" if len(rows) >= FULL_CHART else ""
    words = lower_first(block["budget_label"])
    return f"{count}{size} {bodies} spent less than {words} in {block['fiscal_year']}"


def treemap(block):
    if not block:
        return None
    total = sum(node["value"] for node in block["nodes"])
    if not total or len(block["nodes"]) < 2:
        return None
    top = max(block["nodes"], key=lambda node: node["value"])
    noun = "the approved budget" if block["measure"] == "budget" else "spending"
    return f"{top['label']} accounts for {pct(top['value'] / total)} of {noun} in {block['fiscal_year']}"


def top_share(block, subject):
    """The first bar as part of all the bars: only for charts whose bars are the whole."""
    total = sum(row["value"] for row in block["rows"]) if block else 0
    if not total:
        return None
    top = block["rows"][0]
    return f"{top['label']} made up {pct(top['value'] / total)} of {subject} in {block['period_label']}"


def largest_part(nodes, kind, whole, year):
    """The largest of the parts that add up to something: 'Health took 38% of Ontario spending in ...'."""
    if len(nodes) < 2 or not nodes[0]["share"]:
        return None
    top = nodes[0]
    return (
        f"{top['name']} was the largest of {len(nodes)} {kind}, with {pct(top['share'])} of {whole} in {year}"
    )


def against_plan(amount, planned):
    """'$1.0 billion above plan', or None when the plan has not moved."""
    gap = amount - planned
    if abs(gap) < 0.5e6:
        return None
    return f"{money(abs(gap))} {'above' if gap > 0 else 'below'} plan"


def outlook(total, planned, year):
    """'Ontario expects to spend $244.3 billion in 2026-27, $140 million above plan'."""
    gap = against_plan(total, planned)
    return f"Ontario expects to spend {money(total)} in {year}, {gap or 'as planned'}"


def staff_trend(block, name):
    """'Full-time equivalents at X rose 12% between 2015-16 and 2025-26, to 9,138'."""
    found = long_run(block, "actual", real=False)
    if not found:
        return None
    (start, before), (end, now) = found
    verb = change(now, before)
    to = "at" if verb.startswith("stayed") else "to"
    return (
        f"Full-time equivalents at {name} {verb} between {period(start, 'year')} and {period(end, 'year')}, "
        f"{to} {now:,.0f}"
    )


def staff_cost(block, name, middle=None):
    """'Personnel spending at X was $132,068 for each full-time equivalent in 2025-26'.

    ``middle`` is the middle organization's, given where X is far above it.
    """
    points = points_of(block, "cost")
    if not points:
        return None
    day, value = points[-1]
    text = f"Personnel spending at {name} was ${value:,.0f} for each full-time equivalent in {period(day, 'year')}"
    return f"{text}, against ${middle:,.0f} at the middle organization" if middle else text


def top_bar(block, text):
    """``text`` holds {name}, {value} and {period}. For organizations, never for people."""
    if not block or not block["rows"]:
        return None
    top = block["rows"][0]
    value = money(top["value"]) if block["unit"] == "cad" else f"{top['value']:,}"
    return text.format(name=top["label"], value=value, period=block["period_label"])


def size_bands(block):
    if not block or not block["rows"][-1]["contracts"]:
        return None
    top, small = block["rows"][-1], block["rows"][0]
    part = top["value_share"]
    amount = "half the money" if 0.48 <= part <= 0.52 else f"{pct(part)} of the money"
    total = sum(row["contracts"] for row in block["rows"])
    return (
        f"{top['contracts']:,} of {total:,} federal contracts hold {amount} signed for in {block['period_label']}; "
        f"the smallest {pct(small['contract_share'])} hold {pct(small['value_share'])}"
    )


def share_range(block, key, subject, beside=None):
    """A share over the years: newest value, and whether it is the highest or lowest so far.

    ``beside`` is (words, fraction) of the same whole, for a part that is close but counted apart.
    """
    points = points_of(block, key) if block else []
    if len(points) < 3:
        return None
    values = [value for _, value in points]
    day, now = points[-1]
    apart = f", with another {pct(beside[1])} {beside[0]}" if beside and beside[1] else ""
    record = "highest" if now == max(values) else "lowest" if now == min(values) else None
    since = f", the {record} since {period(points[0][0], block['grain'])}" if record else ""
    return f"{subject} was {pct(now)} in {period(day, block['grain'])}{since}{apart}"


def bids(block):
    if not block or not block["rows"]:
        return None
    stated = sum(row["value"] for row in block["rows"])
    apart = block["apart"]["value"] if block["apart"] else 0
    one = block["rows"][0]["value"]
    if not stated:
        return None
    text = f"{pct(one / stated)} of competitive contracts with a stated number of bids had one bid"
    return f"{text}; {pct(apart / (stated + apart))} do not state the number" if apart else text


def growth(block, total):
    if not block or not total:
        return None
    top = block["rows"][0]
    return (
        f"{total:,} federal contracts at least doubled after award; the largest increase was from "
        f"{money(top['start'])} to {money(top['end'])}"
    )


def year_end(block):
    panels = (block or {}).get("panels", [])
    if not panels:
        return None
    parts = [
        f"{panel['months'][-1]['month_name']} holds {pct(panel['months'][-1]['share'], 1)} of "
        f"{panel['label']}"
        for panel in panels
    ]
    return f"{'; '.join(parts)}. An even month would hold {pct(block['even_share'], 1)}"


def _initiatives(rows):
    """'12 programs', '3 organizations', '15 organizations and programs' or '1 government'."""
    programs = sum(row["program"] is not None for row in rows)
    one = len(rows) == 1
    if all(row["id"] == row["level"] for row in rows):
        noun = "government" if one else "governments"
    elif programs == len(rows):
        noun = "program" if one else "programs"
    elif programs:
        noun = "organizations and programs"
    else:
        noun = "organization" if one else "organizations"
    return f"{len(rows):,} {noun}"


def closer_look(found, signals):
    if not found:
        return None
    return (
        f"{_initiatives(found)} match at least one of {len(signals)} fixed rules. Each is worth a closer look; "
        "none is proof of waste"
    )


def signal(definition, raised, marked):
    """How many initiatives raise a signal, how often it recurs, and how much is the pandemic."""
    years = [
        {year["fiscal_year"] for year in block["years"]}
        for row in raised
        for block in row["signals"]
        if block["signal"] == definition.id
    ]
    text = f"{_initiatives(raised)} {'raises' if len(raised) == 1 else 'raise'} this signal"
    if definition.metric_of == "case":
        return text
    often = sum(len(found) >= 3 for found in years)
    only = sum(found <= set(marked["years"]) for found in years)
    parts = []
    if often:
        parts.append(f"{'all' if 1 < often == len(raised) else f'{often:,}'} in three or more years")
    if only:
        parts.append(f"{only:,} only in {marked['label']}")
    return f"{text}: {' and '.join(parts)}" if parts else text


def spread(measure, label, period_label):
    return (
        f"Half of {label} had {measure['label'].lower()} above {money(measure['median'])} in {period_label}; "
        f"the middle 80% ranged from {money(measure['low'])} to {money(measure['high'])}"
    )


def pay_distribution(block):
    if not block or not block["years"]:
        return None
    row = block["years"][-1]
    return (
        f"{row['headcount']:,} people were paid {money(block['bin_start'])} or more in {row['year']}; "
        f"{row['indexed']:,} were above {money(row['indexed_threshold'])}, the same line after inflation"
    )


def listed(block):
    """How often the list grew past what prices explain."""
    if not block:
        return None
    everyone, indexed = points_of(block, "listed"), points_of(block, "indexed")
    if len(everyone) < 2 or not indexed:
        return None
    (first, before), (last, now) = everyone[0], everyone[-1]
    return (
        f"The list grew from {before:,} people in {first[:4]} to {now:,} in {last[:4]}; counting only pay above the "
        f"original line after inflation, it went from {indexed[0][1]:,} to {indexed[-1][1]:,}"
    )


def largest_line(block, where):
    """The line with the highest newest value, for counts."""
    found = [
        (points[-1], line["label"])
        for line in (block or {}).get("nominal", [])
        if (points := points_of(block, line["key"]))
    ]
    if not found:
        return None
    (day, value), name = max(found, key=lambda item: (item[0][1], item[1]))
    return f"{name} had the most people {where} in {period(day, block['grain'])}: {value:,}"


def party_grid(block):
    pairs = [pair for pair in block["pairs"] if pair["a"] < pair["b"]] if block else []
    if not pairs:
        return None
    name = {party["key"]: party["name"] for party in block["parties"]}
    high = max(pairs, key=lambda pair: (pair["share"], pair["a"], pair["b"]))
    low = min(pairs, key=lambda pair: (pair["share"], pair["a"], pair["b"]))
    if len(pairs) == 1:
        return f"{name[high['a']]} and {name[high['b']]} voted the same way in {pct(high['share'])} of votes"
    return (
        f"{name[high['a']]} and {name[high['b']]} voted the same way most often ({pct(high['share'])} of votes); "
        f"{name[low['a']]} and {name[low['b']]} least often ({pct(low['share'])})"
    )


def council(block):
    if not block or not block["rows"]:
        return None
    row = max(block["rows"], key=lambda item: (item["votes"] >= 100, item["term"]))
    return f"{pct(row['unanimous'])} of Toronto council votes in the {row['term']} term were unanimous"


def targets_by_year(block):
    if not block or not block["rows"]:
        return None
    row = block["rows"][-1]
    total = row["met"] + row["not_met"] + row["not_available"] + row["to_be_achieved"]
    return (
        f"Federal departments met {pct(row['met'] / total)} of their {total:,} published targets in {row['fiscal_year']}; "
        f"{pct(row['not_met'] / total)} were not met and the rest have no result yet"
    )


def targets_by_department(block):
    if not block or not block["rows"]:
        return None
    half = sum(row["share_met"] >= 0.5 for row in block["rows"])
    return (
        f"{half} of {len(block['rows'])} departments met at least half of their targets that had a result in "
        f"{block['fiscal_year']}; together they met {pct(block['overall'])}"
    )


def top_projects(block):
    if not block or not block["rows"]:
        return None
    top = block["rows"][0]
    return (
        f"The costliest {GOVERNMENTS[block['level']].mid_name} project listed is {top['label']}, "
        f"at {money(top['value'])}"
    )


def costliest_projects(blocks):
    """The first project of each government's list. Stated side by side, not added."""
    if not blocks or len(blocks) == 1:
        return blocks[0]["headline"] if blocks else None
    parts = [
        f"{LEVEL_LABEL[block['level']]}, {block['rows'][0]['label']} ({money(block['rows'][0]['value'])})"
        for block in blocks
    ]
    return f"Costliest project on each list: {'; '.join(parts)}"


def _of_projects(totals, key):
    return "; ".join(
        f"{LEVEL_LABEL[row['level']]}, {pct(row[key] / row['projects']) if row[key] else 'none'}"
        for row in totals["rows"]
    )


def project_status(totals):
    return f"Projects marked complete: {_of_projects(totals, 'complete')}" if totals else None


def project_locations(totals):
    return f"Projects with a published location: {_of_projects(totals, 'located')}" if totals else None


def wards(block):
    if not block or not block["apart"]:
        return None
    apart = block["apart"]["value"]
    total = apart + sum(row["value"] for row in block["rows"])
    return f"{pct(apart / total)} of Toronto's capital plan is not tied to a ward" if total else None


def sectors(block):
    """The largest sector per person in each government. Stated side by side, not added."""
    parts = []
    for level, label in LEVEL_LABEL.items():
        found = [row for row in (block or {}).get("rows", []) if row[f"{level}_per_capita"]]
        if found:
            top = max(found, key=lambda row: (row[f"{level}_per_capita"], row["sector"]))
            parts.append(f"{label}, {lower_first(top['label'])} ({money(top[f'{level}_per_capita'])})")
    return f"Largest sector per person: {'; '.join(parts)}" if parts else None


# --- Votes and ridings ----------------------------------------------------------------


def party_votes(block, period):
    """How often the two largest parties voted for the money measures that came to a vote."""
    rows = (block or {}).get("rows", [])
    if not rows:
        return None
    # Of all ballots, paired and absent ones too, as in the chart.
    shares = [(row["party"], pct(row["yes"] / (row["yes"] + row["no"] + row["other"]))) for row in rows[:2]]
    count = block["votes"]
    text = (
        f"In {count:,} deciding {'vote' if count == 1 else 'votes'} on public money in {period}, "
        f"{shares[0][1]} of {shares[0][0]} ballots were yes"
    )
    return f"{text}, and {shares[1][1]} of {shares[1][0]} ballots" if len(shares) > 1 else text


def linked_grants(years):
    """How much of the newest complete year can be tied to a riding at all."""
    full = [row for row in years or [] if row["complete"] and row["grants"]]
    if not full:
        return None
    row = full[-1]
    return (
        f"{pct(row['linked_share'])} of the {row['grants']:,} federal grants agreed in {row['fiscal_year']} can be "
        "tied to a riding; the rest are in no riding's total"
    )


# --- Whole governments' finances ---------------------------------------------------------


def inside(label):
    """A label inside a sentence. One that starts with an abbreviation or a name of several capitals keeps it."""
    return label if sum(letter.isupper() for letter in label.split(" ")[0]) > 1 else lower_first(label)


def run_of(block, key):
    """The newest stretch of a line that is counted one way throughout, without gaps."""
    parts = segments(block, key, points_of(block, key)) if block else []
    return parts[-1] if parts else []


def years_before(points, years=LOOK_BACK):
    """The point ``years`` before the last, or the oldest when the stretch is shorter. None for one point."""
    day = points[-1][0]
    oldest = f"{int(day[:4]) - years}{day[4:]}"
    return next(point for point in points if point[0] >= oldest) if len(points) > 1 else None


def share_and_peak(block, key, subject):
    """'Interest took 10% of federal revenue in 2025-26, against 7% in 2015-16. The highest since 1983-84 was
    38%, in 1990-91'. Only years counted as the newest one is. ``subject`` holds {} for the share."""
    points = run_of(block, key)
    if len(points) < 3:
        return None
    grain, (day, now) = block["grain"], points[-1]
    before, high = years_before(points), max(points, key=lambda point: (point[1], point[0]))
    text = f"{subject.format(pct(now))} in {period(day, grain)}, against {pct(before[1])} in {period(before[0], grain)}"
    if high[0] == day:
        return f"{text}, the highest since {period(points[0][0], grain)}"
    if high[0] == before[0]:
        return f"{text}, the highest of those years"
    return f"{text}. The highest since {period(points[0][0], grain)} was {pct(high[1])}, in {period(high[0], grain)}"


def surplus_or_gap(block, subject):
    """'The federal government took in $526.4 billion in 2025-26 and spent $565.7 billion, $39.3 billion more'."""
    revenue, spending = (points_of(block, key) if block else [] for key in ("revenue", "spending"))
    if not revenue or not spending or revenue[-1][0] != spending[-1][0]:
        return None
    (day, earned), (_, spent) = revenue[-1], spending[-1]
    gap = spent - earned
    return (
        f"{subject} took in {money(earned)} in {period(day, block['grain'])} and spent {money(spent)}, "
        f"{money(abs(gap))} {'more' if gap > 0 else 'less'}"
    )


def main_shares(block, whole):
    """The two largest shares now, each beside its own ten years earlier.

    'Personal income tax made up 47% of federal revenue in 2025-26, against 49% in 2015-16; ...'
    """
    found = [
        (points, line["label"])
        for line in (block or {}).get("nominal", [])
        if (points := run_of(block, line["key"]))
    ]
    newest = max((points[-1][0] for points, _ in found), default=None)
    found = sorted(
        (row for row in found if row[0][-1][0] == newest), key=lambda row: (-row[0][-1][1], row[1])
    )
    if len(found) < 2:
        return None
    grain, parts = block["grain"], []
    for points, label in found[:2]:
        before = years_before(points)
        of = f" of {whole} in {period(newest, grain)}" if not parts else ""
        then = f", against {pct(before[1])} in {period(before[0], grain)}" if before else ""
        parts.append(f"{label if not parts else inside(label)} made up {pct(points[-1][1])}{of}{then}")
    return "; ".join(parts)


def flow_shares(block, pot, name):
    """The largest link into one pot and out of it, each as a share of its side. Borrowing is not income."""
    if not block:
        return None
    names = {node["id"]: node["label"] for node in block["nodes"]}
    into = [link for link in block["links"] if link["target"] == pot and link["source"] != "gap"]
    out = [link for link in block["links"] if link["source"] == pot and link["target"] != "gap"]
    if not into or not out:
        return None
    first, last = (max(side, key=lambda link: link["value"]) for side in (into, out))
    return (
        f"{names[first['source']]} brought in {pct(first['value'] / sum(link['value'] for link in into))} of {name}'s revenue in "
        f"{block['fiscal_year']}; {inside(names[last['target']])} took {pct(last['value'] / sum(link['value'] for link in out))} of its spending"
    )


def newest_total(block):
    """(day, sum of the parts, {key: part}) of the newest period of a stacked block."""
    parts = {line["key"]: line["points"][-1][1] for line in block["series"]}
    return block["series"][0]["points"][-1][0], sum(parts.values()), parts


def total_with_part(block, key, text):
    """``text`` holds {total}, {part}, {share} and {period} of the newest period of a stacked block."""
    if not block:
        return None
    day, total, parts = newest_total(block)
    if not total:
        return None
    return text.format(
        total=money(total),
        part=money(parts[key]),
        share=pct(parts[key] / total),
        period=period(day, block["grain"]),
    )


def total_change(block, text):
    """``text`` holds {value} and {period}: all the parts of a stacked block together, beside the year before."""
    if not block:
        return None
    days = [day for day, _ in block["series"][0]["points"]]
    sums = [
        [day, sum(line["points"][place][1] for line in block["series"])] for place, day in enumerate(days)
    ]
    lines = {
        **block,
        "nominal": [{"key": "all", "label": "", "points": sums}],
        "incomplete_before": None,
        "partial_after": None,
    }
    return year_on_year(lines, "all", text)


def largest_rise(block):
    """'X rose most: from $12.8 billion in 2015 to $41.7 billion in 2024, before inflation'."""
    best = None
    for line in (block or {}).get("nominal", []):
        points = run_of(block, line["key"])
        before = years_before(points) if points else None
        if before and (best is None or points[-1][1] - before[1] > best[2][1] - best[1][1]):
            best = (line["label"], before, points[-1])
    if not best or best[2][1] <= best[1][1]:
        return None
    label, (start, before), (end, now) = best
    grain = block["grain"]
    return (
        f"Of the largest, {label} rose most: from {money(before)} in {period(start, grain)} to {money(now)} in "
        f"{period(end, grain)}, not adjusted for inflation"
    )


def losses_of(rows, noun, year):
    """How many organizations ended a year with a loss, from [(name, result)]. Names the largest loss."""
    known = [row for row in rows if row[1] is not None]
    below = sorted((row for row in known if row[1] < 0), key=lambda row: (row[1], row[0]))
    if not known:
        return None
    text = f"{len(below)} of {len(known)} {noun} ended {year} with a loss"
    return f"{text}; the largest was {money(-below[0][1])}, at {below[0][0]}" if below else text


def over_plan(block, bodies):
    """'12 of the 15 largest school boards spent more than planned in 2024-25'. Counts, without a verdict."""
    rows = block["rows"] if block else []
    if not rows:
        return None
    over = sum(row["actual"] > row["budget"] for row in rows)
    count = f"All {len(rows)}" if over == len(rows) > 1 else f"{over} of the {len(rows)}"
    return f"{count} {bodies} came in above the plan for {block['fiscal_year']}"


def funded(block):
    """'School boards were furthest over plan in 2023-24: they spent $4.7 billion more than planned and took in $4.8 billion more'."""
    spent, earned = (dict(points_of(block, key)) if block else {} for key in ("spending", "revenue"))
    days = [day for day in spent if day in earned]
    if not days:
        return None
    most = max(days, key=lambda day: spent[day])
    if spent[most] <= 0:
        return None
    more = f"{money(abs(earned[most]))} {'more' if earned[most] >= 0 else 'less'}"
    return (
        f"School boards were furthest over plan in {period(most, block['grain'])}: they spent {money(spent[most])} more than planned and took in "
        f"{more}"
    )


def spent_and_planned(block, subject):
    """'Ontario's 72 school boards spent $33.4 billion in 2024-25, 4% more than they had planned'."""
    spent, planned = (points_of(block, key) if block else [] for key in ("spent", "budget"))
    if not spent or not planned or spent[-1][0] != planned[-1][0] or not planned[-1][1]:
        return None
    (day, now), plan = spent[-1], planned[-1][1]
    ratio = now / plan - 1
    gap = (
        "about as planned"
        if abs(ratio) < SMALL_CHANGE
        else f"{pct(abs(ratio))} {'more' if ratio > 0 else 'less'} than planned"
    )
    return f"{subject} spent {money(now)} in {period(day, block['grain'])}, {gap}"


def count_trend(block, key, text):
    """``text`` holds {value} and {period} of a count; the change over ten years is added."""
    points = run_of(block, key)
    if not points:
        return None
    grain, (day, now) = block["grain"], points[-1]
    text = text.format(value=f"{now:,.0f}", period=period(day, grain))
    before = years_before(points)
    if not before or not before[1]:
        return text
    ratio = now / before[1] - 1
    then = period(before[0], grain)
    if abs(ratio) < SMALL_CHANGE:
        return f"{text}, about the same as in {then}"
    return f"{text}, {'up' if ratio > 0 else 'down'} {pct(abs(ratio))} from {then}"


def rate(block, key, text):
    """``text`` holds {value} and {period}; the year before is added. Rates keep a decimal."""
    points = run_of(block, key)
    if len(points) < 2:
        return None
    (before_day, before), (day, now) = points[-2:]
    grain = block["grain"]
    return f"{text.format(value=pct(now, 1), period=period(day, grain))}, against {pct(before, 1)} in {period(before_day, grain)}"


def top_line(block, text):
    """``text`` holds {name}, {value} and {period} of the line with the most dollars in the newest finished period."""
    found = [
        (points[-1], line["label"])
        for line in (block or {}).get("nominal", [])
        if (points := points_of(block, line["key"]))
    ]
    if not found:
        return None
    newest = max(day for (day, _), _ in found)
    (day, value), name = max(
        (row for row in found if row[0][0] == newest), key=lambda row: (row[0][1], row[1])
    )
    return text.format(name=name, value=money(value), period=period(day, block["grain"]))


def top_part(block, whole, text):
    """``text`` holds {name}, {share} and {period} of the first bar, as part of a whole that can be more than the bars."""
    if not block or not whole:
        return None
    top = block["rows"][0]
    return text.format(name=top["label"], share=pct(top["value"] / whole), period=block["period_label"])


def highest_bar(block, text):
    """``text`` holds {name} and {value} of the highest bar, for bars in an order of their own, such as years."""
    if not block or not block["rows"]:
        return None
    top = max(block["rows"], key=lambda row: (row["value"], row["label"]))
    return text.format(name=top["label"], value=money(top["value"]))


def amount_in(amount, year, text):
    """``text`` holds {value} and {period}. None for nothing."""
    return text.format(value=money(amount), period=year) if amount else None


def attendance(rows):
    """The middle member of the newest full council term. Never says who."""
    if not rows:
        return None
    row = rows[0]
    return f"Half of the members of Toronto council were at {pct(row['value'])} or more of its sessions in the {row['label']} term"


# --- Transportation ---------------------------------------------------------------------


def each(amount):
    """Dollars for one of something: 4.264 -> '$4.26'."""
    return f"{'−' if amount < 0 else ''}${abs(amount):,.2f}"


def _more(new, old, more="more", less="less"):
    """'45% more', '21% less' or 'about the same'."""
    ratio = new / old - 1
    return (
        "about the same" if abs(ratio) < SMALL_CHANGE else f"{pct(abs(ratio))} {more if ratio > 0 else less}"
    )


def _values(series, key):
    """{day: value} of one line, without gaps."""
    return next(
        (
            {day: value for day, value in line["points"] if value is not None}
            for line in series
            if line["key"] == key
        ),
        {},
    )


def ride(block, before):
    """'Riders paid 37% of what a TTC trip cost to run in 2025, against 62% in 2019; ...'. ``before`` is a day."""
    if not block:
        return None
    fares, rest = (_values(block["series"], key) for key in ("fares", "rest"))
    now = max(fares)
    share_of = {day: fares[day] / (fares[day] + rest[day]) for day in (before, now) if fares.get(day)}
    text = f"Riders paid {pct(share_of[now])} of what a TTC trip cost to run in {now[:4]}"
    if before not in share_of or before == now:
        return f"{text}; the rest came to {each(rest[now])} a trip"
    return (
        f"{text}, against {pct(share_of[before])} in {before[:4]}; the rest came to {each(rest[now])} a trip, "
        f"{'up' if rest[now] > rest[before] else 'down'} from {each(rest[before])}"
    )


def cost_and_trips(cost, trips):
    """Both as shares of one year: 'Running the TTC cost 45% more in 2025 than in 2019, or 18% more after inflation; ...'."""
    if not cost or not trips:
        return None
    published, constant, carried = (
        _values(cost["nominal"], "published"),
        _values(cost["nominal"], "constant"),
        _values(trips["nominal"], "trips"),
    )
    now = max(carried.keys() & published.keys(), default=None)
    base = next((day for day, value in published.items() if value == 1), None)
    if not now or not base or now == base:
        return None
    real = f", or {_more(constant[now], 1)} after inflation" if now in constant else ""
    return (
        f"Running the TTC cost {_more(published[now], 1)} in {now[:4]} than in {base[:4]}{real}; "
        f"it carried {_more(carried[now], 1, 'more trips', 'fewer trips')}"
    )


def real_each(block, before, text):
    """``text`` holds {before}, {start}, {now} and {end}, from the line after inflation."""
    values = _values((block or {}).get("nominal", []), "constant")
    now = max(values, default=None)
    if not now or before not in values or now == before:
        return None
    return text.format(before=each(values[before]), start=before[:4], now=each(values[now]), end=now[:4])


def running_paid(block):
    """Who paid the running costs that fares did not, for each resident."""
    lines = (block or {}).get("nominal", [])
    city, ontario, federal = (_values(lines, key) for key in ("toronto", "ontario", "federal"))
    now = max(city, default=None)
    if not now or now not in ontario or now not in federal:
        return None
    return (
        f"Toward running the TTC, the City and the TTC's other income paid {money(city[now])} per resident in {now[:4]}, "
        f"Ontario {money(ontario[now])} and Ottawa {money(federal[now])}"
    )


def building_paid(block):
    lines = (block or {}).get("nominal", [])
    ontario, federal = (_values(lines, key) for key in ("ontario", "federal"))
    now = max(federal, default=None)
    if not now or now not in ontario:
        return None
    return (
        f"Toward building, Ottawa gave {money(federal[now])} per resident in {now[:4]} and Ontario {money(ontario[now])}; "
        "what the City paid itself is not in the return"
    )


def employer_listed(block, name, before):
    """One employer on the salary list, beside what the unmoved line explains."""
    lines = (block or {}).get("nominal", [])
    everyone, indexed = (_values(lines, key) for key in ("listed", "indexed"))
    now = max(everyone, default=None)
    if not now or now not in indexed or before not in everyone or before == now:
        return None
    return (
        f"{name} had {everyone[now]:,} people on the {now[:4]} list, against {everyone[before]:,} in {before[:4]}; counting only pay "
        f"above the original line after inflation, {indexed[now]:,} against {indexed[before]:,}"
    )


def place_among(block, name, noun):
    """'Toronto's $4.26 a trip was the 8th lowest of 22 Ontario services ...'. Rows ascend."""
    labels = [row["label"] for row in (block or {}).get("rows", [])]
    if name not in labels or len(labels) < 3:
        return None
    place, row = labels.index(name) + 1, block["rows"][labels.index(name)]
    ending = "th" if 10 <= place % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(place % 10, "th")
    ordinal = "lowest" if place == 1 else f"{place}{ending} lowest"
    return f"{name}’s {each(row['value'])} a trip was the {ordinal} of {len(labels)} {noun} in {block['period_label']}"


def batch_reports(entries, totals, largest, period_label):
    """'562 batch reports stand for $34.7 billion of federal grants, 2018-19 to 2025-26; 88% of it is from Veterans Affairs Canada'."""
    total = sum(totals.values())
    return (
        f"{entries:,} batch {'report stands' if entries == 1 else 'reports stand'} for {money(total)} of federal grants, "
        f"{period_label}; {pct(totals[largest] / total)} of it is from {largest}"
    )


def against_past(block, years):
    """'Fares paid 37% of the TTC's running cost in 2025, against 61% on average from 2015 to 2019'."""
    values = _values((block or {}).get("nominal", []), "toronto")
    average = _values((block or {}).get("nominal", []), "average")
    now = max((day for day, value in values.items() if value is not None), default=None)
    if not now or not average:
        return None
    return (
        f"Fares paid {pct(values[now])} of the TTC’s running cost in {period(now, 'year')}, against {pct(average[now])} on average "
        f"from {years}"
    )


def go_subsidy(block):
    values = _values((block or {}).get("nominal", []), "subsidy")
    now = max(values, default=None)
    if not now:
        return None
    return (
        f"Ontario's subsidy for running Metrolinx came to {each(values[now])} for each GO and airport-train trip "
        f"in {period(now, 'year')}, at most"
    )


def trips_by_agency(block):
    """The newest twelve months of each agency against the twelve before. Side by side, not added."""
    parts = []
    for line in (block or {}).get("nominal", []):
        points = [(day, value) for day, value in line["points"] if value is not None]
        if len(points) < 24:
            continue
        now, before = (sum(value for _, value in part) for part in (points[-12:], points[-24:-12]))
        end = period(points[-1][0], "month")
        name = line["label"] if not parts else line["label"].replace("All ", "all ")
        parts.append((name, now, _more(now, before, "more", "fewer"), end))
    if not parts:
        return None
    first, *rest = parts
    text = f"{first[0]} carried {first[1] / 1e6:,.0f} million trips in the 12 months to {first[3]}, {first[2]} than in the 12 before".replace(
        "about the same than in", "about as many as in"
    )
    return "; ".join([text, *(f"{name} {now / 1e6:,.0f} million, {words}" for name, now, words, _ in rest)])


def trips_long_run(block):
    """The newest year against the year with most trips."""
    points = points_of(block, "trips") if block else []
    if len(points) < 3:
        return None
    (day, now), (peak, most) = points[-1], max(points, key=lambda point: point[1])
    if day == peak:
        return f"The TTC carried {now / 1e6:,.0f} million trips in {day[:4]}, more than in any year since {points[0][0][:4]}"
    return (
        f"The TTC carried {now / 1e6:,.0f} million trips in {day[:4]}, {pct(1 - now / most)} fewer than in {peak[:4]}, when it had most since "
        f"{points[0][0][:4]}"
    )


def city_fund(block):
    """'Ottawa set aside $184 million for Toronto in 2026-27 from the fund for cities and towns'."""
    points = points_of(block, "set_aside") if block else []
    if not points:
        return None
    day, now = points[-1]
    return f"Ottawa set aside {money(now)} for Toronto in {period(day, 'year')} from its Community-Building Fund, once the Gas Tax Fund"


def fund_cities(block, total):
    if not block:
        return None
    top = block["rows"][0]
    return f"{top['label']} has {pct(top['value'] / total)} of the {money(total)} set aside for Ontario’s municipalities in {block['period_label']}"


def transit_fund(block, total):
    named = [row for row in block["rows"] if not row["label"].startswith("Multiple")] if block else []
    if not named:
        return None
    top = named[0]
    return (
        f"The {top['label'].removeprefix('The ')} is set to get {money(top['value'])} over ten years from the Canada Public Transit Fund’s steady "
        f"part, {pct(top['value'] / total)} of it"
    )


def finished_late(rows, months):
    """How many finished projects ended late, by the only planned date there is."""
    projects, late = sum(row["projects"] for row in rows), sum(row["late"] for row in rows)
    if not projects:
        return None
    return (
        f"At least {late:,} of {projects:,} finished federal transit, road and rail projects ended {months} months or more "
        "after their planned date"
    )


def large_highways(rows, line):
    total = sum(row["contracts"] for row in rows)
    large = sum(row["contracts"] for row in rows if row["cost_low"] >= line)
    if not total:
        return None
    return f"{large:,} of {total:,} contracts in Ontario's highway program are expected to cost {money(line)} or more"


# --- Health -------------------------------------------------------------------------------


def transfer(block):
    """What Ottawa paid Ontario for health, and what is expected next."""
    lines = (block or {}).get("nominal", [])
    paid, expected = _values(lines, "paid"), _values(lines, "expected")
    now = max(paid, default=None)
    if not now:
        return None
    text = f"Ottawa paid Ontario {money(paid[now])} for health in {period(now, 'year')}"
    later = max(expected, default=None)
    return f"{text}; {money(expected[later])} is expected for {period(later, 'year')}" if later else text


def health_programs(block):
    """The two largest programs. No share: the parts count some money twice, which an entry below zero takes off."""
    rows = (block or {}).get("rows", [])
    if len(rows) < 2:
        return None
    first, second = rows[:2]
    return (
        f"“{first['label']}” was the largest of Ontario's health programs in {block['period_label']}, at {money(first['value'])}; "
        f"“{second['label']}” came next, at {money(second['value'])}"
    )


def hospitals(rows, first, last):
    """How many hospitals' money kept up with prices and population."""
    known = [row["real_change_per_person"] for row in rows if row["real_change_per_person"] is not None]
    if not known:
        return None
    less = sum(change < 0 for change in known)
    return (
        f"{less:,} of {len(known):,} hospital corporations got less operating money per Ontarian, after inflation, in {last} than in "
        f"{first}"
    )


def institutions(block):
    """Costs, income and pay of the newest year that is not preliminary."""
    if not block:
        return None
    income, costs, pay = (dict(points_of(block, key)) for key in ("income", "costs", "pay"))
    now = max(income.keys() & costs.keys() & pay.keys(), default=None)
    if not now:
        return None
    return (
        f"Ontario's hospitals and other health institutions took in {money(income[now])} in {period(now, 'year')} and spent "
        f"{money(costs[now])}, {pct(pay[now] / costs[now])} of it on pay"
    )


def care_homes(public, private):
    """Each kind of home in its own newest year: they are published a year apart."""
    parts = []
    for block, name in ((private, "Privately run homes"), (public, "publicly run homes")):
        lines = (block or {}).get("nominal", [])
        income, costs = _values(lines, "income"), _values(lines, "costs")
        now = max(income.keys() & costs.keys(), default=None)
        if now:
            parts.append(f"{name} took in {money(income[now])} and spent {money(costs[now])} in {now[:4]}")
    return "; ".join(parts) or None


def city_health(block):
    """The part of each city health service the Province paid."""
    rows = [row for row in (block or {}).get("rows", []) if row["from_province"] is not None and row["cost"]]
    if not rows:
        return None
    parts = [
        f"{pct(min(row['from_province'] / row['cost'], 1))} of {lower_first(row['service'])}" for row in rows
    ]
    listed = f"{', '.join(parts[:-1])} and {parts[-1]}" if len(parts) > 1 else parts[0]
    return f"Ontario's grants covered {listed} in Toronto in {block['fiscal_year']}"


def ambulances(rows, year):
    """How many kinds of call were reached in time as often as planned."""
    known = [row for row in rows if row["planned_share"] is not None]
    if not known:
        return None
    met = sum(row["actual_share"] >= row["planned_share"] for row in known)
    worst = min(known, key=lambda row: row["actual_share"])
    return (
        f"Toronto's ambulances met their own target for {'all' if met == len(known) else met} {'' if met == len(known) else 'of '}"
        f"{len(known)} kinds of call in {year}; the lowest share reached in time was {pct(worst['actual_share'])}"
    )


def ambulance_trend(block):
    """'Toronto's ambulances reached 81% of sudden cardiac arrests in time in 2024, against 87% in 2014'."""
    found = block and long_run(block, "arrest", real=False)
    if not found:
        return None
    (start, before), (end, now) = found
    return f"Toronto’s ambulances reached {pct(now)} of sudden cardiac arrests in time in {end[:4]}, against {pct(before)} in {start[:4]}"


def ambulance_calls(block):
    found = block and long_run(block, "calls", real=False)
    if not found:
        return None
    (start, before), (end, now) = found
    return f"Toronto’s ambulances had {now:,.0f} emergency calls in {end[:4]}, {_more(now, before, 'more', 'fewer')} than in {start[:4]}"


def clock(minutes):
    """14.8 -> '14 min 48 s'."""
    whole, rest = divmod(round(minutes * 60), 60)
    return f"{whole} min {rest} s" if rest else f"{whole} min"


def ambulance_wait(block):
    found = block and long_run(block, "wait", real=False)
    if not found:
        return None
    (start, before), (end, now) = found
    return f"In {end[:4]} nine of ten life-threatening calls in Toronto were reached within {clock(now)}, against {clock(before)} in {start[:4]}"


def older_people(block):
    lines = (block or {}).get("nominal", [])
    over_65, over_80 = _values(lines, "over_65"), _values(lines, "over_80")
    now = max(over_65, default=None)
    before = now and f"{int(now[:4]) - LOOK_BACK}{now[4:]}"
    if not now or before not in over_65 or now not in over_80 or before not in over_80:
        return None
    return (
        f"Ontario had {over_65[now] / 1e6:.1f} million people aged 65 or more in {now[:4]}, {_more(over_65[now], over_65[before])} than ten "
        f"years before; the number aged 80 or more {change(over_80[now], over_80[before])}"
    )


# --- Money in politics, and what members bought and declared ----------------------------------


def _against(now, before, year):
    """'32% more than in 2024'."""
    ratio = now / before - 1
    if abs(ratio) < SMALL_CHANGE:
        return f"about the same as in {year}"
    return f"{pct(abs(ratio))} {'more' if ratio > 0 else 'less'} than in {year}"


def party_words(name):
    """'Liberal' -> 'the Liberal party', 'NDP' -> 'the NDP'."""
    return (
        f"the {name}"
        if name.isupper() or name.startswith("Bloc") or name.endswith("Party")
        else f"the {name} party"
    )


def party_money(block, total, before):
    """'Federal parties received $91.4 million in contributions in 2025, 32% more than in 2024; $47.8 million
    of it went to the Conservative party'."""
    if not block or not block["rows"]:
        return None
    top, year = block["rows"][0], block["period_label"]
    change_words = f", {_against(total, before, int(year) - 1)}" if before else ""
    return (
        f"Federal parties received {money(total)} in contributions in {year}{change_words}; {pct(top['value'] / total)} of it went to "
        f"{party_words(top['label'])}"
    )


def party_lines(block):
    """The two parties whose contributions changed most since the last change of the rules."""
    moves = []
    for line in (block or {}).get("nominal", []):
        found = line["key"] != "others" and long_run(block, line["key"], real=False)
        if found:
            (start, before), (end, now) = found
            moves.append((abs(now - before), line["label"], before, now, start, end))
    if len(moves) < 2:
        return None
    parts = [
        f"{label} from {money(before)} in {period(start, 'year')} to {money(now)} in {period(end, 'year')}"
        for _, label, before, now, start, end in sorted(moves, reverse=True)[:2]
    ]
    return f"Contributions changed most for two parties: {parts[0]}, and {parts[1]}"


def recipients(block):
    """'In 2025 parties received $91.4 million, riding associations $37 million and candidates $5.2 million'."""
    found = [
        (points[-1], line["label"])
        for line in (block or {}).get("nominal", [])
        if (points := points_of(block, line["key"]))
    ]
    newest = max((point[0] for point, _ in found), default=None)
    found = sorted(((point[1], label) for point, label in found if point[0] == newest), reverse=True)[:3]
    if len(found) < 2:
        return None
    parts = [f"{lower_first(label)} {money(value)}" for value, label in found]
    first = parts[0].replace(" $", " received $", 1)
    return f"In {period(newest, 'year')} {first}, {' and '.join([', '.join(parts[1:-1]), parts[-1]]) if len(parts) > 2 else parts[-1]}"


def last_business_year(block, who):
    """What part businesses and unions gave in the last year before the rules shut them out."""
    if not block:
        return None
    lines = {line["key"]: dict(line["points"]) for line in block["series"]}
    given = {
        day: sum(lines[key].get(day) or 0 for key in ("business", "union") if key in lines)
        for day in next(iter(lines.values()), {})
    }
    totals = {day: sum(points.get(day) or 0 for points in lines.values()) for day in given}
    # A few gifts came in after the rules had changed.
    years = [day for day, amount in given.items() if totals[day] and amount >= 0.01 * totals[day]]
    if not years:
        return None
    day, total = max(years), totals[max(years)]
    return f"Businesses and unions gave {pct(given[day] / total)} of what {who} received in {period(day, 'year')}, the last year they could"


def gift_sizes(block):
    """The parties that depend most and least on small gifts."""
    rows = (block or {}).get("rows", [])
    parts = sorted(
        (
            row["up_to_200"]
            / sum(row[key] for key in ("up_to_200", "up_to_500", "up_to_1000", "above_1000")),
            row["party"],
        )
        for row in rows
    )
    if len(parts) < 2:
        return None
    (low, least), (high, most) = parts[0], parts[-1]
    return (
        f"Gifts of $200 or less made up {pct(high)} of what {party_words(most)} received in {block['period_label']}, and {pct(low)} of "
        f"what {party_words(least)} did"
    )


def top_riding(block):
    if not block or not block["rows"]:
        return None
    top = block["rows"][0]
    return (
        f"The riding association that received most in {block['period_label']} was the {top['note'].split(',')[0]} one in {top['label']}, "
        f"with {money(top['value'])}"
    )


def public_costs(block):
    """'Ottawa paid back $83.3 million of election costs in 2025-26; the party allowance ended in 2015-16'."""
    costs = points_of(block, "election_costs") if block else []
    if not costs:
        return None
    day, amount = costs[-1]
    text = f"The federal government paid {money(amount)} towards election and audit costs in {period(day, 'year')}"
    allowance = points_of(block, "allowance")
    if allowance and allowance[-1][0] < day:
        text += f"; it last paid parties an allowance for their votes in {period(allowance[-1][0], 'year')}"
    return text


def tax_credit(block):
    points = points_of(block, "credit") if block else []
    if not points:
        return None
    day, amount = points[-1]
    return f"The tax credit for political contributions cost the federal government an estimated {money(amount)} in {period(day, 'year')}"


def provincial_parties(block):
    points = [
        points_of(block, line["key"])
        for line in (block or {}).get("nominal", [])
        if points_of(block, line["key"])
    ]
    if not points:
        return None
    day = max(line[-1][0] for line in points)
    total = sum(value for line in points for found, value in line if found == day)
    return f"Ontario paid its political parties {money(total)} in {period(day, 'year')}"


def lobbyists(block):
    total = sum(row["value"] for row in block["rows"]) if block else 0
    if not total:
        return None
    top = block["rows"][0]
    return (
        f"{total:,} lobbying registrations were active in Ontario on {block['period_label']}; {pct(top['value'] / total)} of them were by "
        f"{lower_first(top['label'])}"
    )


# --- Toronto: contributions in the city election, and who lobbies whom -------------------------------


def city_offices(block):
    """'Candidates for city councillor in Toronto received $5.4 million in 2018, those for mayor $3.3 million ...'."""
    if not block:
        return None
    first, *rest = [f"for {lower_first(row['label'])}" for row in block["rows"]]
    amounts = [money(row["value"]) for row in block["rows"]]
    parts = [f"Candidates {first} in Toronto received {amounts[0]} in {block['period_label']}"]
    parts += [f"those {who} {amount}" for who, amount in zip(rest, amounts[1:], strict=True)]
    return parts[0] + (f", {and_list(parts[1:])}" if rest else "")


def city_mayor(block, total):
    if not block:
        return None
    top = block["rows"][0]
    return (
        f"{top['label']} received {pct(top['value'] / total)} of the {money(total)} given to candidates for mayor of Toronto in "
        f"{block['period_label']}"
    )


def city_gift_sizes(block):
    """How much of the money for each office came in large contributions, highest first."""
    keys = ("up_to_200", "up_to_500", "up_to_1000", "above_1000")
    parts = sorted(
        (
            (row["above_1000"] / sum(row[key] for key in keys), row["office"])
            for row in (block or {}).get("rows", [])
        ),
        reverse=True,
    )
    if len(parts) < 2:
        return None
    (high, most), (low, least) = parts[0], parts[-1]
    return (
        f"Contributions above $1,000 made up {pct(high)} of the money for candidates for {lower_first(most)} in {block['period_label']}, and "
        f"{pct(low)} of the money for those for {lower_first(least)}"
    )


def city_contacts(block):
    """The newest year against the one before, and what part of it was with council."""
    if not block:
        return None
    lines = {line["key"]: [value for _, value in line["points"]] for line in block["series"]}
    years = [day[:4] for day, _ in block["series"][0]["points"]]
    totals = [sum(values) for values in zip(*lines.values(), strict=True)]
    before = (
        f", {_more(totals[-1], totals[-2], 'more', 'fewer')} than in {years[-2]}" if len(totals) > 1 else ""
    )
    return (
        f"Lobbyists reported {totals[-1]:,} contacts with public office-holders in Toronto in {years[-1]}{before}; "
        f"{pct(lines['members'][-1] / totals[-1])} were with members of council and {pct(lines['member_staff'][-1] / totals[-1])} with their staff"
    ).replace("about the same than", "about as many as")


def city_contacted(block, total):
    """What part went to council, and the division contacted most."""
    if not block:
        return None
    council = [row for row in block["rows"] if row["label"] in (COUNCILLORS, MAYOR)]
    others = [row for row in block["rows"] if row not in council]
    if not council or not others:
        return None
    part = pct(sum(row["value"] for row in council) / total)
    top = others[0]
    return (
        f"Council offices, the mayor’s with them, had {part} of the contacts lobbyists reported in Toronto in {block['period_label']}; of all other "
        f"offices, {top['label']} had most, {top['value']:,}"
    )


def city_subjects(block, total):
    if not block:
        return None
    first, *rest = block["rows"]
    second = f", and {rest[0]['label']} of {pct(rest[0]['value'] / total)}" if rest else ""
    return f"{first['label']} was a subject of {pct(first['value'] / total)} of the contacts in {block['period_label']}{second}"


def city_clients(block):
    return top_bar(block, "{name} had most reported contacts of all clients named here in {period}: {value}")


def city_funding(block, active):
    found = {row["level"]: row["value"] for row in block["rows"]} if block else {}
    parts = [
        f"{found[level]:,} say that the client gets money from {who}"
        for level, who in (("federal", "Ottawa"), ("ontario", "Ontario"), ("toronto", "the City"))
        if found.get(level)
    ]
    if not parts or not active:
        return None
    return f"Of {active:,} active registrations in Toronto, " + and_list(
        [parts[0], *(part.replace("say that the client gets money from", "from") for part in parts[1:])]
    )


def _quarter_end(day):
    """'2026-07-01' -> 'September 2026'."""
    return period(day, "quarter").split(" to ")[1]


def purchases_trend(block):
    """The kind of purchase that changed most in dollars: the newest four quarters against those three years before."""
    best = None
    for line in (block or {}).get("nominal", []):
        values = dict(line["points"])
        now = [point for point in line["points"][-4:] if point[1] is not None]
        days = [f"{int(day[:4]) - 3}{day[4:]}" for day, _ in now]
        before = [(day, values[day]) for day in days if values.get(day)]
        if len(now) < 4 or len(before) < 4:
            continue
        new, old = (sum(value for _, value in part) for part in (now, before))
        if best is None or abs(new - old) > abs(best[2] - best[1]):
            best = (line["label"], old, new, before[-1][0], now[-1][0])
    if not best:
        return None
    label, old, new, then, last = best
    return (
        f"{label} changed most: MPs’ offices spent {money(new)} on it in the 12 months to {_quarter_end(last)}, against {money(old)} in "
        f"the 12 months to {_quarter_end(then)}"
    )


def declared(block):
    """'MPs and ministers declared 161 gifts and 9 trips paid by someone else in 2025'."""
    lines = {line["key"]: points_of(block, line["key"]) for line in (block or {}).get("nominal", [])}
    if not lines.get("gift"):
        return None
    day, gifts = lines["gift"][-1]
    trips = dict(lines.get("sponsored_travel", [])).get(day)
    text = f"MPs and ministers declared {gifts:,} gifts"
    return f"{text}{f' and {trips:,} trips paid by someone else' if trips else ''} in {period(day, 'year')}"


def penalties(block, orders):
    total = sum(row["value"] for row in block["rows"]) if block else 0
    if not total:
        return None
    top = block["rows"][0]
    return (
        f"The registry lists {total:,} penalties and {orders:,} compliance orders from {block['period_label']}; {top['value']:,} of the "
        f"penalties went to {lower_first(top['label'])}"
    )
