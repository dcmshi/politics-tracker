"""Sentences that state a chart's finding, built from the chart's own figures.

Every function takes a finished block and returns one sentence, or None when the block has
too little data for its rule; the site then falls back to the topic title. Rules:

* subject, verb, number, period. Never a cause.
* a change is worked out only between complete periods on the same side of a break.
* the three governments are never added together, and never compared per contract dollar.
"""

from datetime import date

from export.common import period_words
from export.config import GOVERNMENTS, LEVEL_LABEL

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
    for line in series:
        if line["key"] == key:
            return [
                (day, value)
                for day, value in line["points"]
                if value is not None
                and (not block["incomplete_before"] or day >= block["incomplete_before"])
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


def balance(block):
    rows = [row for row in block["rows"] if not row["partial_label"]] if block else []
    if not rows:
        return None
    last = rows[-1]
    gap = last["balance"]
    words = "more than its revenue" if gap < 0 else "less than its revenue"
    return f"The federal government spent {money(abs(gap))} {words} in {last['fiscal_year']}"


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
    """A share over the years: newest value, and the lowest and highest before it.

    ``beside`` is (words, fraction) of the same whole, for a part that is close but counted apart.
    """
    points = points_of(block, key) if block else []
    if len(points) < 3:
        return None
    values = [value for _, value in points]
    day, now = points[-1]
    apart = f", with another {pct(beside[1])} {beside[0]}" if beside and beside[1] else ""
    return (
        f"{subject} was {pct(now)} in {period(day, block['grain'])}{apart}; since {period(points[0][0], block['grain'])} "
        f"it has ranged from {pct(min(values))} to {pct(max(values))}"
    )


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
    """'12 programs', '3 organizations' or '15 organizations and programs'."""
    programs = sum(row["program"] is not None for row in rows)
    one = len(rows) == 1
    if programs == len(rows):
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
        parts.append(f"{often:,} in three or more years")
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
