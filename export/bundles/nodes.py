"""What every accountability file shares: a node of the drill-down, years, and who was in office."""

from collections import defaultdict

from export.common import cad, iso, share, year_after, year_end


def real_change(db, level, now, before, start):
    """Change from the year before with inflation taken out, as a fraction. None if it has no meaning."""
    if now is None or not before or before < 0:
        return None
    factor_now = db.deflator.factor(level, start, year_end(start))
    factor_before = db.deflator.factor(level, year_after(start, -1), year_end(year_after(start, -1)))
    if not factor_now or not factor_before:
        return None
    return round(now * factor_now / (before * factor_before) - 1, 4)


def plan_block(plan):
    """{plan, actual, measure} from the queries -> the plan beside the actual, both from one source."""
    if not plan:
        return None
    gap = plan["actual"] - plan["plan"]
    return {
        "measure": plan["plan_measure"],
        "plan": cad(plan["plan"]),
        "actual": cad(plan["actual"]),
        "gap": cad(gap),
        "gap_share": share(gap, plan["plan"]) if plan["plan"] > 0 else None,
    }


def in_office(rows, start, end):
    """The rows whose time in office touches a period, each with its days inside it."""
    found = []
    for row in rows:
        first, last = max(row["start_date"], start), min(row["end_date"] or end, end)
        if first <= last:
            found.append((row, (last - first).days + 1))
    return found


def governments_by_level(db):
    result = defaultdict(list)
    if db.has("core.governments"):
        for row in db.rows("governments"):
            result[row["level"]].append(row)
    return result


def government_block(row, days=None):
    block = {
        "leader": row["leader"],
        "leader_title": row["leader_title"],
        "party": row["party"],
        "term": row["term"],
        "is_majority": row["is_majority"],
        "start_date": iso(row["start_date"]),
        "end_date": iso(row["end_date"]),
        "note": row["note"],
    }
    return block if days is None else {**block, "days_in_year": days}
