"""politicians.json"""

import re
from datetime import date

from export.common import (cad, iso, note, share, source_ref, stacked, stat, table, year_after, year_end, year_label)

EXPENSES = "parliament.commons_expenses"
PAY = "parliament.politician_pay"
CATEGORIES = [("staff_salaries", "Staff salaries"), ("travel", "Travel"), ("contracts", "Contracts"), ("hospitality", "Hospitality")]
# The council data does not say who the mayor is. Source: City Clerk's declarations of
# results for the 2023 by-election and the 2026 election. Update after the next election.
MAYOR = "Olivia Chow"
ROLES = {
    "mp": "Member of Parliament", "mpp": "Member of Provincial Parliament", "councillor": "City councillor", "mayor": "Mayor",
    "nsicop_chair_additional": "Chair, National Security and Intelligence Committee",
    "nsicop_member_additional": "Member, National Security and Intelligence Committee",
}
ORDINAL = {1: "st", 2: "nd", 3: "rd"}


def politicians(db):
    pay = {row["role"]: row for row in db.rows("pay_rates")} if db.has("raw.politician_pay") else {}
    db.setup("votes")
    sessions = db.rows("spending_votes_count")
    quarters = {}
    for row in db.rows("commons_expenses_by_quarter"):
        quarters.setdefault(row["period_start"], {})[row["category"]] = row["amount"]
    return {
        "stats": stats(db, pay, quarters, sessions),
        "expenses_over_time": expenses_over_time(quarters),
        "people": people(db, pay, quarters),
        "votes": votes(db),
        "scorecards": scorecards(db, sessions),
        "pay_rates": pay_rates(pay),
        "council_expenses": council_expenses(db),
        "officials_expenses": officials_expenses(db),
        "notes": notes(db),
    }


def expense_years(quarters):
    """Complete fiscal years: {April 1: total of all categories}."""
    years = {}
    for day, amounts in quarters.items():
        start = date(day.year if day.month >= 4 else day.year - 1, 4, 1)
        years.setdefault(start, []).append(sum(amounts.values()))
    return {start: sum(totals) for start, totals in years.items() if len(totals) == 4}


def quarter_end(day):
    return date(day.year, day.month + 2, {3: 31, 6: 30, 9: 30, 12: 31}[day.month + 2])


def pay_ref(row, caveat=None):
    return {**source_ref(PAY, None, caveat), "url": row["source_url"]}


def stats(db, pay, quarters, sessions):
    result = []
    for role, words in (("mp", "Base pay of an MP"), ("mpp", "Base pay of an MPP"), ("councillor", "Pay of a Toronto councillor")):
        if role in pay:
            row = pay[role]
            result.append(stat(f"{role}_pay", words, cad(row["annual_salary"]), "cad", f"From {row['effective_date']:%B} {row['effective_date'].year}", pay_ref(row)))
    years = expense_years(quarters)
    if years:
        now = max(years)
        before = year_after(now, -1)
        result.append(stat("mp_expenses", "Office expenses of all MPs", cad(years[now]), "cad", year_label(now),
                           source_ref(EXPENSES, year_end(now)), cad(years.get(before)), year_label(before)))
    federal = [row for row in sessions if row["level"] == "federal"]
    if federal:
        row = federal[0]
        result.append(stat("spending_votes", "House of Commons votes on money measures", row["spending_votes"], "count",
                           f"{session_name(row['session'])}, of {row['votes']:,} recorded votes",
                           source_ref("parliament.votes", row["last_vote"])))
    return result


def expenses_over_time(quarters):
    lines = [(key, words, {day: amounts.get(key) for day, amounts in quarters.items()}) for key, words in CATEGORIES]
    if not quarters:
        return None
    return stacked(lines, "quarter", [source_ref(
        EXPENSES, quarter_end(max(quarters)),
        "“Staff salaries” pays members' employees, never the members. January to March is high every year because of year-end payments.")])


def people(db, pay, quarters):
    rows, refs = [], []
    years = expense_years(quarters)
    if years:
        start = max(years)
        for row in db.rows("commons_expenses_by_member", {"first": start, "last": year_end(start)}):
            rows.append({
                "level": "federal", "name": row["name"], "role": "mp", "party": row["party"], "district": row["district"],
                "period_label": year_label(start), "pay": cad(pay["mp"]["annual_salary"]) if "mp" in pay else None,
                **{key: cad(row[key]) for key in ("staff_salaries", "travel", "hospitality", "contracts")},
                "office_other": None, "total_expenses": cad(row["total"])})
        refs.append(source_ref(EXPENSES, year_end(start), "Sitting members are those whose office paid staff in the newest quarter. “Own pay” is the "
                               "base rate; ministers, party leaders and others get more, listed under pay rates."))
    members = db.rows("mpp_expenses")
    for row in members:
        start = date(row["newest"].year if row["newest"].month >= 4 else row["newest"].year - 1, 4, 1)
        rows.append({
            "level": "ontario", "name": row["name"], "role": "mpp", "party": row["party"], "district": row["district"],
            "period_label": year_label(start), "pay": cad(pay["mpp"]["annual_salary"]) if "mpp" in pay else None,
            **{key: cad(row[key]) for key in ("staff_salaries", "travel", "hospitality", "contracts", "office_other")},
            "total_expenses": cad(row["total"])})
    if members:
        refs.append({"name": "Legislative Assembly of Ontario, members' expenses", "url": "https://www.ola.org/", "as_of": None, "caveat": None})
    for name in [row["person_name"] for row in db.rows("council_current")]:
        role = "mayor" if name == MAYOR else "councillor"
        rate = pay.get(role)
        rows.append({
            "level": "toronto", "name": name, "role": role, "party": None, "district": None,
            "period_label": str(rate["effective_date"].year) if rate else "", "pay": cad(rate["annual_salary"]) if rate else None,
            **dict.fromkeys(["staff_salaries", "travel", "hospitality", "contracts", "office_other", "total_expenses"])})
    if any(row["level"] == "toronto" for row in rows):
        refs.append(source_ref("toronto.council_votes", None, "Council members in the newest term. The City's expense files stop in 2022, so their current "
                               "expenses are not known; older years are in the council expenses table."))
    if pay:
        refs.append(pay_ref(pay.get("mp") or next(iter(pay.values()))))
    return table(rows, refs)


def votes(db):
    rows = db.rows("votes_shown")
    if not rows:
        return None
    newest = {}
    for row in rows:
        newest.setdefault(row["level"], row["vote_date"])
    return table([{
        "level": row["level"], "vote_id": row["vote_id"], "vote_date": iso(row["vote_date"]), "body": row["body"],
        "subject": row["subject"], "bill_number": row["bill_number"], "result": row["result"], "yeas": row["yeas"], "nays": row["nays"],
        "is_spending": row["is_spending"], "url": vote_url(row)} for row in rows],
        [source_ref("parliament.votes", newest.get("federal"),
                    "“Spending vote” marks votes that decide a budget, tax or spending measure. Votes on amendments and time limits are not marked."),
         source_ref("toronto.council_votes", newest.get("toronto"))],
        rows[0]["total_rows"])


def vote_url(row):
    if row["level"] == "federal":
        match = re.fullmatch(r"(\d+)-(\d+)/(\d+)", row["vote_id"])
        return "https://www.ourcommons.ca/members/en/votes/{}/{}/{}".format(*match.groups()) if match else None
    if row["level"] != "toronto":
        return None
    return f"https://secure.toronto.ca/council/agenda-item.do?item={row['agenda_item']}" if row["agenda_item"] else None


def session_name(session):
    if not re.fullmatch(r"\d+-\d+", session):
        return session
    parliament, number = (int(part) for part in session.split("-"))
    ending = lambda n: "th" if n % 100 in (11, 12, 13) else ORDINAL.get(n % 10, "th")
    return f"{parliament}{ending(parliament)} Parliament, {number}{ending(number)} session"


def scorecards(db, sessions):
    rows, refs = [], []
    found = db.rows("scorecards_legislatures")
    for row in found:
        rows.append({
            "level": row["level"], "name": row["person_name"], "party": row["party"], "period_label": session_name(row["session"]),
            "eligible_votes": row["eligible"], "participation": share(row["cast_votes"], row["eligible"]),
            "party_agreement": share(row["with_party"], row["party_votes"]) if row["party_votes"] else None,
            "majority_agreement": None, "spending_yes": row["spending_yes"], "spending_no": row["spending_no"]})
    federal = [s for s in sessions if s["level"] == "federal"]
    if federal and any(row["level"] == "federal" for row in found):
        partial = [f"{session_name(s['session'])}: {s['with_ballots']:,} of {s['votes']:,} votes" for s in federal
                   if 0 < s["with_ballots"] < s["votes"]]
        refs.append(source_ref("parliament.ballots", federal[0]["last_vote"], " ".join([
            "The House does not record absences, so a vote with no yes or no from a member counts as not taking part. Members can be away for "
            "good reasons, paired members agree not to vote, and the Speaker votes only to break a tie. Members who changed party are compared "
            "with the party they sat with at the time.",
            *([f"Individual votes are only partly loaded for the {'; '.join(partial)}."] if partial else [])])))
    if any(row["level"] == "ontario" for row in found):
        refs.append({"name": "Legislative Assembly of Ontario, recorded votes", "url": "https://www.ola.org/", "as_of": None,
                     "caveat": "Counted the same way as the House of Commons."})
    council = db.rows("scorecards_council")
    for row in council:
        rows.append({
            "level": "toronto", "name": row["person_name"], "party": None, "period_label": f"{row['session'].replace('-', '–')} council",
            "eligible_votes": row["eligible"], "participation": share(row["cast_votes"], row["eligible"]) if row["eligible"] else None,
            "party_agreement": None, "majority_agreement": share(row["with_majority"], row["decided_votes"]) if row["decided_votes"] else None,
            "spending_yes": row["spending_yes"], "spending_no": row["spending_no"]})
    if council:
        refs.append(source_ref("toronto.council_votes", None, "City Council votes only, by term, because most votes before November 2022 have no date. "
                               "Declared conflicts of interest are not counted as missed votes."))
    return table(rows, refs)


def pay_rates(pay):
    def words(role):
        if role in ROLES:
            text = ROLES[role]
        else:
            text = re.sub(r"_additional$", "", role).replace("_other", ", other recognized party").replace("_", " ").capitalize()
        return f"{text} (on top of MP pay)" if role.endswith("_additional") else text

    rows = [{"level": row["level"], "role": words(role), "annual_salary": cad(row["annual_salary"]),
             "effective_date": iso(row["effective_date"]), "note": row["note"], "url": row["source_url"]} for role, row in pay.items()]
    return table(rows, [pay_ref(next(iter(pay.values())))]) if rows else None


def council_expenses(db):
    rows = db.rows("council_expenses")
    if not rows:
        return None
    return table([{key: row[key] for key in ("name", "district", "year", "period_label", "category")} | {"amount": cad(row["amount"])} for row in rows],
                 [source_ref("toronto.council_travel"), source_ref("toronto.office_expenses", None,
                             "Published as data for 2008 to March 2016 only. The 2013 file does not name councillors. Ward numbers changed in 2018.")])


def officials_expenses(db):
    rows = db.rows("officials_expenses")
    if not rows:
        return None
    from export.sources import SOURCES
    found = db.con.execute("SELECT source, max(period_end) FROM core.expenses WHERE level = 'federal' AND source <> ? "
                           "GROUP BY source ORDER BY source", [EXPENSES]).fetchall()
    refs = [source_ref(name, end) if name in SOURCES else {"name": name, "url": "", "as_of": iso(end), "caveat": None} for name, end in found]
    return table([{
        "fiscal_year": year_label(date(row["start_year"], 4, 1)), "organization": row["organization"], "role": row["role"],
        "travel": cad(row["travel"]), "hospitality": cad(row["hospitality"]), "claims": row["claims"]} for row in rows], refs)


def notes(db):
    ontario = db.con.execute("SELECT 1 FROM core.expenses WHERE role = 'mpp' UNION ALL SELECT 1 FROM core.vote_ballots WHERE level = 'ontario' LIMIT 1").fetchone()
    return NOTES if ontario else [*NOTES, ONTARIO_MISSING]


NOTES = [
    note("Pay and office expenses are different things", "A member's own pay is set by law and is the same for every member in the same role. Office "
         "expenses pay for staff, travel and an office, from a budget each member gets. “Salaries” in the House of Commons data is staff pay."),
    note("Distance matters", "Members who represent large or remote ridings spend more on travel. High travel costs alone say little."),
    note("A missed vote has many possible reasons", "Illness, parental leave, government travel and committee work all count as not voting here."),
]
ONTARIO_MISSING = note("Ontario is mostly missing", "The names, expenses and votes of Ontario's members are not loaded yet. Only their base pay rate is here.")
