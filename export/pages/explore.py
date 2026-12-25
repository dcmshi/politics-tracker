"""explore.json and explore/: from a whole government down to a single record, without changing
what is counted.

The three governments share one structure, one file layout and one schema. What differs is
declared in EXPLORERS: which source each step reads, and what a government does not publish.

    explore.json                                the page: the governments and their newest year
    explore/<level>/index.json                  steps, years and organizations
    explore/<level>/years/<fiscal year>.json    sectors and the organizations inside them
    explore/<level>/organizations/<id>.json     one organization, every year: programs, types
                                                of spending, and the largest records
    explore/<level>/payees/<id>.json            who one organization paid, by payment program
    explore/<level>/separate/<key>.json         accounts that count differently, never mixed in
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from itertools import groupby

from export import headlines as say
from export.common import (
    answer,
    breaks_of,
    cad,
    iso,
    named,
    note,
    party_name,
    real_change,
    sector_key,
    share,
    slug,
    whole,
    year_after,
    year_end,
    year_label,
    year_ranges,
)
from export.config import MIN_PLAN
from export.counts import difference
from export.pages.governments import government_block, governments_by_level, in_office
from export.pages.payees import PayeeLists, payee_page
from export.pages.staff import Staff
from export.signals import SIGNALS, initiatives
from export.sources import BASES, SOURCES

RECORDS_SHOWN = 10  # per organization, year and kind of record
TEXT_LENGTH = 160  # of a record's description
NOT_BROKEN_DOWN = "not-broken-down"
SIGNAL_LABEL = {signal.id: signal.label for signal in SIGNALS}


@dataclass(frozen=True)
class Plans:
    """Where planned money is published beside actual spending."""

    source: str
    label: str
    query: str = "explore_plans"
    needs: str = "core.spending"  # the table the query reads
    fills_gaps: bool = False  # used only for years the plans listed before it do not cover


@dataclass(frozen=True)
class Records:
    """A kind of single record. Never a part of the spending above it."""

    key: str
    label: str
    note: str
    source: str
    query: str = ""
    # For payments listed under programs of their own: they get a file with every year, program
    # and largest payees (export/pages/payees.py) in place of a query for the largest records.
    # ``by`` and ``parts`` are one and several of what they are sorted by, and ``noun`` names the
    # payments in a sentence.
    by: str = ""
    parts: str = ""
    noun: str = ""


@dataclass(frozen=True)
class Explorer:
    """The sources of one government's steps. All read the same dollars."""

    amount_label: str
    # The same in a sentence: "30% of <whole> <joint> health".
    whole: str
    joint: str
    measure: str
    organizations: str
    programs: str
    categories: str
    program_categories: str
    records: tuple[Records, ...]
    plans: tuple[Plans, ...] = ()
    staff: str | None = None  # full-time equivalents, in core.staffing
    # Complete accounts counted another way: (key, basis, label, why they are apart).
    separate: tuple[tuple[str, str, str, str], ...] = ()
    # What a reader may expect and not find, by step. {years} is the years there are figures for,
    # or for plans the years of plans; a sentence about none is left out.
    missing: tuple[tuple[str, str], ...] = ()


CONTRACTS = Records(
    "contracts",
    "Contracts signed in the year",
    "Whole value agreed, often for many years. Not spending in this year, and not part of the amounts above.",
    "federal.contracts",
    "explore_records_contracts",
)
EXPLORERS = {
    "federal": Explorer(
        amount_label="Spending",
        whole="federal spending",
        joint="on",
        measure="actual",
        organizations="federal.infobase_org",
        programs="federal.infobase_program",
        categories="federal.infobase_object",
        program_categories="federal.program_objects",
        plans=(
            Plans("federal.infobase_org", "Approved by the end of the year"),
            Plans("federal.infobase_program", "Planned before the year began"),
        ),
        staff="federal.infobase_staff",
        records=(
            Records(
                "transfers",
                "Transfer payments, by recipient",
                "Cash paid in the year to people, provinces and organizations, as the Public Accounts list it. It is already inside "
                "the department's spending, but under other program names, so it is not a step of it.",
                "public_accounts.transfer_payments",
                by="payment program",
                parts="payment programs",
                noun="transfer payments",
            ),
            Records(
                "services",
                "Professional services, by supplier",
                "Cash paid in the year to consultants, engineers, lawyers and other suppliers, as the Public Accounts list it. It is "
                "already inside the department's spending, not on top of it.",
                "public_accounts.professional_services",
                by="type of service",
                parts="types of service",
                noun="professional services",
            ),
            CONTRACTS,
            Records(
                "grants",
                "Grants and contributions agreed in the year",
                "Whole value agreed, often for many years. Not spending in this year, and not part of the amounts above.",
                "federal.grants",
                "explore_records_grants",
            ),
        ),
        missing=(
            ("program", "Program figures cover {years}. The two security agencies publish none."),
            ("category", "What each program spent its money on is published for {program_category}."),
            (
                "records",
                "Contracts and grants name the department, not the program. Transfer payments are listed under programs of the "
                "Public Accounts, which are not the ones above.",
            ),
            (
                "staff",
                "Staff figures cover {years}. Some organizations publish none, among them the security agencies, Parliament and "
                "most Crown corporations.",
            ),
        ),
    ),
    "ontario": Explorer(
        amount_label="Spending",
        whole="Ontario spending",
        joint="on",
        measure="actual",
        organizations="ontario.ministry_statements",
        programs="ontario.ministry_statements",
        categories="ontario.ministry_statements",
        program_categories="ontario.ministry_statements",
        plans=(
            Plans("ontario.fao_spending", "Planned before the year began"),
            Plans(
                "ontario.estimates",
                "Put to the legislature at the start of the year",
                "explore_estimates",
                fills_gaps=True,
            ),
        ),
        records=(
            Records(
                "payments",
                "Payments to named payees",
                "Cash paid in the year, however the ministry accounts book it, so not part of the amounts above.",
                "ontario.payments",
                "explore_records_payments",
            ),
        ),
        missing=(
            (
                "plan",
                "Plans cover {years}. Where they come from the Financial Accountability Office, the actual figure beside them is "
                "that office's own, because it counts differently from the ministry accounts. For earlier years they are the "
                "Estimates put to the legislature, which count as the accounts do.",
            ),
            (
                "records",
                "Ontario publishes no list of contracts. Payments name the ministry, not the program.",
            ),
        ),
    ),
    "toronto": Explorer(
        amount_label="Approved budget",
        whole="the City of Toronto's approved budget",
        joint="for",
        measure="budget",
        organizations="toronto.operating_budget",
        programs="toronto.operating_budget",
        categories="toronto.operating_budget",
        program_categories="toronto.operating_budget",
        plans=(
            Plans(
                "toronto.police_budget",
                "Approved budget, by command",
                "explore_police_plans",
                "raw.toronto_police_by_command",
            ),
        ),
        records=(
            Records(
                "contracts",
                CONTRACTS.label,
                CONTRACTS.note,
                "toronto.awarded_contracts",
                CONTRACTS.query,
            ),
            Records(
                "consulting",
                "Payments to consultants",
                "Paid in the year. Published as a separate list, so not part of the amounts above.",
                "toronto.consulting",
                "explore_records_payments",
            ),
            Records(
                "capital",
                "Projects in the capital plan",
                "Budgeted for the year in the capital plan, which is on top of the operating budget above.",
                "toronto.capital_budget",
                "explore_records_capital",
            ),
        ),
        separate=(
            (
                "actual-by-service",
                "city_spending",
                "What the City spent, by service",
                "The City does not publish what each division or program spent. This yearly return to the province shows actual "
                "spending, but by its own list of services and with other rules, so it cannot be set beside the budget line by line.",
            ),
        ),
        missing=(
            ("plan", "Only the police publish a budget beside actual spending as data."),
            ("program", "Services within a division are published for {years}."),
            ("minister", "City divisions report to the city manager and council, not to a minister."),
            ("records", "Contracts and payments name the division, not the service."),
        ),
    ),
}
STEPS = (
    ("sector", "Sector"),
    ("organization", "Organization"),
    ("program", "Program"),
    ("category", "What it was spent on"),
    ("records", "Records"),
)


def explore(db):
    """The page itself: which governments can be explored, and the newest year of each."""
    levels, first = [], None
    for level, tree in db.once(trees).items():
        if not tree.years:
            continue
        year = tree.year_page(tree.years[-1])
        opening = {
            "headline": year["headline"],
            "sources": [db.ref(tree.config.organizations)],
            "wholes": [whole(year["amount"], year["fiscal_year"], level)],
        }
        first = first or opening
        levels.append(
            {
                "level": level,
                "amount_label": tree.config.amount_label,
                "first_year": year_label(tree.years[0]),
                "last_year": year["fiscal_year"],
                "headline": year["headline"],
            }
        )
    return {
        **answer(first),
        "levels": levels or None,
        "notes": NOTES,
    }


def explorer_files(db):
    """{path under explore/: file}."""
    found = db.once(trees)
    pages = {}
    for level, config in EXPLORERS.items():
        tree = found.get(level)
        pages[f"{level}/index"] = level_index(db, level, config, tree)
        if tree:
            for start in tree.years:
                pages[f"{level}/years/{year_label(start)}"] = tree.year_page(start)
            for organization_id in sorted(tree.organizations):
                pages[f"{level}/organizations/{organization_id}"] = tree.organization_page(organization_id)
                name = tree.organizations[organization_id]["name"]
                paid = payee_page(level, organization_id, name, tree.payees.values())
                if paid:
                    pages[f"{level}/payees/{organization_id}"] = paid
            for key, basis, label, why in config.separate:
                pages[f"{level}/separate/{key}"] = separate_page(db, level, basis, label, why)
    return pages


def trees(db):
    """{level: its LevelTree}. Empty without the organization list, which links the sources."""
    if not db.has("core.organization_names"):
        return {}
    return {level: LevelTree(db, level, config) for level, config in EXPLORERS.items()}


class LevelTree:
    """One government's spending by year, organization, program and type, ready to be written."""

    def __init__(self, db, level, config):
        db.setup("explore", "spending_by_year", "suspect_awards", "vendor_key", "contracts")
        self.db, self.level, self.config = db, level, config
        self.organizations = {
            row["organization_id"]: row for row in db.rows("explore_organizations", {"level": level})
        }
        self.sectors = db.sectors or {}
        self.events = defaultdict(list)
        for row in db.rows("explore_events", {"level": level}):
            self.events[row["organization_id"]].append(row)
        self.names = defaultdict(list)
        for row in db.rows("explore_names", {"source": config.organizations, "measure": config.measure}):
            self.names[row["organization_id"]].append(row)

        # {organization: {year: ...}}, all in dollars.
        self.totals = nested(float)
        self.own_sector = {}
        for row in self.amounts(config.organizations):
            self.totals[row["organization_id"]][row["year_start"]] += row["amount"]
            key = (row["organization_id"], row["year_start"])
            best = self.own_sector.get(key)
            if best is None or row["amount"] > best[0]:
                self.own_sector[key] = (row["amount"], row["sector"])
        self.organizations = {key: row for key, row in self.organizations.items() if key in self.totals}
        self.years = sorted({start for by_year in self.totals.values() for start in by_year})

        self.program_names = {}
        self.programs = nested(lambda: defaultdict(float))  # {(program id, sector): dollars}
        for row in self.amounts(config.programs):
            if row["program"]:
                program = self.program_id(row)
                self.programs[row["organization_id"]][row["year_start"]][program, row["sector"]] += row[
                    "amount"
                ]
        self.categories = nested(lambda: defaultdict(float))
        for row in self.amounts(config.categories):
            if row["category"]:
                self.categories[row["organization_id"]][row["year_start"]][row["category"]] += row["amount"]
        self.cells = nested(lambda: defaultdict(float))
        for row in self.amounts(config.program_categories):
            if row["program"] and row["category"]:
                key = (self.program_id(row), row["category"])
                self.cells[row["organization_id"]][row["year_start"]][key] += row["amount"]

        self.plans = nested(dict)  # {program id or None: plan}
        self.plan_names = {}
        for plan in config.plans:
            if not db.has(plan.needs):
                continue
            covered = {start for years in self.plans.values() for start in years} if plan.fills_gaps else ()
            for row in db.rows(plan.query, {"source": plan.source}):
                if row["year_start"] in covered:
                    continue
                program = slug(row["program"]) if row["program"] else None
                self.plan_names[row["organization_id"], program] = row["program"]
                entry = self.plans[row["organization_id"]][row["year_start"]].setdefault(
                    program, {"plan": 0.0, "actual": 0.0, "plan_measure": row["plan_measure"], "source": plan}
                )
                entry["plan"] += row["plan"]
                entry["actual"] += row["actual"]
        self.ministers = defaultdict(list)
        for row in db.rows("explore_ministers", {"level": level}):
            self.ministers[row["organization_id"]].append(row)
        self.payees = {
            kind.key: PayeeLists(db, level, kind) for kind in config.records if kind.by
        }  # {kind of record: its lists}
        self.records = self.load_records()
        self.staff = (
            Staff(db, level, config.staff, self.categories, config.categories) if config.staff else None
        )
        self.governments = governments_by_level(db)[level]
        self.signals = defaultdict(list)
        for row in db.once(initiatives) or []:
            if row["level"] == level and row["organization_id"]:
                self.signals[row["organization_id"]].append(row)
        self.whole = defaultdict(float)
        for by_year in self.totals.values():
            for start, amount in by_year.items():
                self.whole[start] += amount

    def amounts(self, source):
        return self.db.rows("explore_amounts", {"source": source, "measure": self.config.measure})

    def program_id(self, row):
        """Programs have no lasting id at the source, so spelling variants of a name share one."""
        key = slug(row["program"])
        self.program_names[row["organization_id"], key] = row["program"]  # rows come oldest first
        return key

    def load_records(self):
        records = nested(dict)
        for key, lists in self.payees.items():
            for organization_id, years in lists.years.items():
                for start in years:
                    records[organization_id][start][key] = lists.summary(organization_id, start)
        # The name and value too: one Toronto document can have several winners.
        self.db.setup("possible_duplicates")
        matches = {
            (row["kind"], row["reference"], row["name"], row["value"]): row["other_reference"]
            for row in self.db.rows("possible_duplicate_marks", {"level": self.level})
        }
        for kind in self.config.records:
            if kind.by:
                continue
            rows = self.db.rows(kind.query, {"level": self.level, "shown": RECORDS_SHOWN})
            for (organization_id, start), group in groupby(
                rows, key=lambda row: (row["organization_id"], row["year_start"])
            ):
                group = list(group)
                records[organization_id][start][kind.key] = {
                    "kind": kind.key,
                    "total_count": group[0]["total_count"],
                    "total_amount": cad(group[0]["total_amount"]),
                    "rows": [
                        record(row, matches.get((kind.key, row["reference"], row["name"], row["amount"])))
                        for row in group
                    ],
                }
        return records

    # --- Comparisons ---

    def change(self, now, history, start, organization_id=None):
        """{change_real, change_status} against the year before. ``history`` is {year: dollars}."""
        not_comparable = start in [found.day for found in breaks_of(self.config.organizations)] or any(
            event["kind"] == "not_comparable" and event["fiscal_year"] == year_label(start)
            for event in self.events.get(organization_id, ())
        )
        before = history.get(year_after(start, -1))
        if start == self.years[0]:
            status = "first_year"
        elif not_comparable:
            status = "not_comparable"
        elif not before:
            status = "new"
        else:
            status = "ok"
        value = real_change(self.db, self.level, now, before, start) if status == "ok" else None
        return {
            "change_real": value,
            "change_status": "not_comparable" if status == "ok" and value is None else status,
        }

    def node(self, key, name, sector, amount, parent, history, start, organization_id=None, plan=None):
        return {
            "id": key,
            "name": name,
            "sector": self.sectors.get(sector, sector_key(sector)) if sector else None,
            "amount": cad(amount),
            "share": share(amount, parent) if parent and parent > 0 else None,
            **self.change(amount, history, start, organization_id),
            "plan": plan_block(plan),
        }

    # --- Sectors and organizations ---

    def parts(self, organization_id, start):
        """An organization's year split by sector, adding up to its total."""
        total = self.totals[organization_id][start]
        own = self.own_sector[organization_id, start][1]
        parts = defaultdict(float)
        for (_, sector), amount in self.programs[organization_id][start].items():
            parts[sector] += amount
        rest = total - sum(parts.values())
        if abs(rest) >= 1 or not parts:
            parts[own] += rest
        return parts

    @cached_property
    def sector_amounts(self):
        """{year: {sector: dollars}}, the first step of every year."""
        result = nested(float)
        for organization_id, by_year in self.totals.items():
            for start in by_year:
                for sector, amount in self.parts(organization_id, start).items():
                    result[start][sector] += amount
        return {start: dict(amounts) for start, amounts in result.items()}

    def difference(self, start, sector=None):
        """How a figure of the first step compares with the other ways of counting it that year."""
        basis = SOURCES[self.config.organizations]["basis"]
        return difference(self.db, self.level, None, basis, start, sector)

    def year_page(self, start):
        split = {
            organization_id: {
                year: self.parts(organization_id, year)
                for year in (year_after(start, -1), start)
                if year in by_year
            }
            for organization_id, by_year in self.totals.items()
        }
        sectors = nested(float)  # {sector: {year: dollars}}
        for year in (year_after(start, -1), start):
            for sector, amount in self.sector_amounts.get(year, {}).items():
                sectors[sector][year] = amount
        organizations = []
        for organization_id, by_year in split.items():
            parts = by_year.get(start, {})
            for sector, amount in parts.items():
                history = {year: other[sector] for year, other in by_year.items() if sector in other}
                # The plan is for the whole organization, so it fits only one that is in one sector.
                plan = self.organization_plan(organization_id, start) if len(parts) == 1 else None
                organizations.append(
                    {
                        **self.node(
                            organization_id,
                            self.name_in(organization_id, start),
                            sector,
                            amount,
                            sectors[sector][start],
                            history,
                            start,
                            organization_id,
                            plan,
                        ),
                        "organization_amount": cad(self.totals[organization_id][start]),
                        "ministers": self.ministers_in(organization_id, start),
                    }
                )
        organizations = by_size(organizations)
        nodes = by_size(
            [
                self.node(
                    self.sectors.get(sector, sector_key(sector)),
                    sector,
                    sector,
                    years[start],
                    self.whole[start],
                    years,
                    start,
                )
                for sector, years in sectors.items()
                if cad(years.get(start))  # an organization with nothing to its name makes no sector
            ]
        )
        year, words = year_label(start), self.config.whole
        names = {self.sectors.get(name, sector_key(name)): name for name in sectors}
        for sector in nodes:
            sector["difference"] = self.difference(start, names[sector["id"]])
            inside = [row for row in organizations if row["sector"] == sector["id"]]
            sector["headline"] = say.largest_part(
                inside,
                "organizations",
                f"{words} {self.config.joint} {say.lower_first(sector['name'])}",
                year,
            )
        return {
            "level": self.level,
            **self.year_block(start),
            "headline": say.largest_part(nodes, "sectors", words, year),
            "difference": self.difference(start),
            "sectors": nodes,
            "organizations": organizations,
        }

    def year_block(self, start):
        return {
            "fiscal_year": year_label(start),
            "start_date": iso(start),
            "end_date": iso(year_end(start)),
            "amount": cad(self.whole[start]),
            **self.change(self.whole[start], self.whole, start),
            "governments": [
                government_block(row, days)
                for row, days in in_office(self.governments, start, year_end(start))
            ],
        }

    def name_in(self, organization_id, start):
        names = [
            row["name"]
            for row in self.names[organization_id]
            if row["first_year"] <= start <= row["last_year"]
        ]
        return tidy(names[-1]) if names else self.organizations[organization_id]["name"]

    def ministers_in(self, organization_id, start):
        found = {}
        for row, _ in in_office(self.ministers[organization_id], start, year_end(start)):
            # A minister whose title was reworded during the year is listed once, with the later title.
            key = (row["person_name"], row["link"])
            first = min(row["start_date"], found[key]["start"]) if key in found else row["start_date"]
            found[key] = {"row": row, "start": first}
        return [
            {
                "name": name,
                "party": party_name(item["row"]["party"]),
                "title": item["row"]["title"],
                "link": link,
                "start_date": iso(item["start"]),
                "end_date": iso(item["row"]["end_date"]),
            }
            for (name, link), item in found.items()
        ]

    # --- One organization ---

    def organization_page(self, organization_id):
        by_year = self.totals[organization_id]
        info = self.organizations[organization_id]
        return {
            "level": self.level,
            "id": organization_id,
            "name": info["name"],
            "kind": info["kind"],
            **self.history(organization_id),
            "payee_kinds": [key for key, lists in self.payees.items() if organization_id in lists.years],
            "staff": self.staff.block(organization_id, info["name"], self.break_events(organization_id))
            if self.staff
            else None,
            "signals": [
                {
                    "id": row["id"],
                    "program_id": row["program_id"],
                    "signal": block["signal"],
                    "label": SIGNAL_LABEL[block["signal"]],
                    "amount": block["amount"],
                    "years": [year["fiscal_year"] for year in block["years"]],
                }
                for row in self.signals[organization_id]
                for block in row["signals"]
            ],
            "years": [self.organization_year(organization_id, start) for start in sorted(by_year)],
        }

    def break_events(self, organization_id):
        """The years an organization does not compare across, as breaks in a line."""
        return [
            {
                "date": f"{event['fiscal_year'][:4]}-{self.years[0]:%m-%d}",
                "label": "Not comparable",
                "text": f"{(event['note'] or 'The organization changed').rstrip('.')}.",
                "kind": "break",
            }
            for event in self.events.get(organization_id, ())
            if event["kind"] == "not_comparable"
        ]

    def history(self, organization_id):
        events = self.events.get(organization_id, [])
        names = {}
        for row in self.names[organization_id]:
            name = tidy(row["name"])
            first, last = names.get(name, (row["first_year"], row["last_year"]))
            names[name] = (min(first, row["first_year"]), max(last, row["last_year"]))
        return {
            "names": [
                {"name": name, "first_year": year_label(first), "last_year": year_label(last)}
                for name, (first, last) in sorted(names.items(), key=lambda item: (item[1], item[0]))
            ],
            "formed_from": [
                {
                    "id": event["other_organization_id"],
                    "name": self.organizations[event["other_organization_id"]]["name"],
                }
                for event in events
                if event["kind"] == "formed_from" and event["other_organization_id"] in self.organizations
            ],
            "not_comparable": [
                {"fiscal_year": event["fiscal_year"], "note": event["note"]}
                for event in events
                if event["kind"] == "not_comparable"
            ],
        }

    def organization_year(self, organization_id, start):
        total = self.totals[organization_id][start]
        plans = self.plans[organization_id][start]
        programs, program_order = self.program_nodes(organization_id, start, total, plans)
        categories, category_order = self.category_nodes(organization_id, start, total)
        # Plans of a source that names its programs differently, so they fit no node.
        shown = {node["id"] for node in programs}
        other_plans = [
            {
                "name": self.plan_names[organization_id, program],
                "source": plan["source"].source,
                **(plan_block(plan) or {}),
            }
            for program, plan in plans.items()
            if program is not None and program not in shown
        ]
        records = self.records[organization_id][start]
        return {
            "fiscal_year": year_label(start),
            "name": self.name_in(organization_id, start),
            "amount": cad(total),
            **self.change(total, self.totals[organization_id], start, organization_id),
            "plan": plan_block(self.organization_plan(organization_id, start)),
            "ministers": self.ministers_in(organization_id, start),
            "programs_headline": self.largest(programs, "programs", organization_id, start),
            "programs": programs,
            "categories_headline": self.largest(categories, "types of spending", organization_id, start),
            "categories": categories,
            "program_categories": self.cell_rows(organization_id, start, program_order, category_order),
            "other_plans": sorted(other_plans, key=lambda row: (-row["plan"], row["name"])),
            "records": [records[kind.key] for kind in self.config.records if kind.key in records],
        }

    def largest(self, nodes, kind, organization_id, start):
        kind = f"{kind} at {self.name_in(organization_id, start)}"
        named = [node for node in nodes if node["id"] != NOT_BROKEN_DOWN]
        return say.largest_part(named, kind, "the total", year_label(start))

    def organization_plan(self, organization_id, start):
        """The organization's own plan, or its programs' plans added up where only those exist."""
        plans = self.plans[organization_id][start]
        if None in plans or not plans:
            return plans.get(None)
        return {
            "plan": sum(plan["plan"] for plan in plans.values()),
            "actual": sum(plan["actual"] for plan in plans.values()),
            "plan_measure": next(iter(plans.values()))["plan_measure"],
        }

    def program_nodes(self, organization_id, start, total, plans):
        years = self.programs[organization_id]
        if not years[start]:
            return [], {}
        history = nested(float)
        for year in (year_after(start, -1), start):
            for (program, _), amount in years.get(year, {}).items():
                history[program][year] += amount
        sector_of = {}
        for (program, sector), _ in sorted(years[start].items(), key=lambda item: (item[1], item[0])):
            sector_of[program] = sector
        nodes = [
            self.node(
                program,
                self.program_names[organization_id, program],
                sector_of[program],
                by_year[start],
                total,
                by_year,
                start,
                organization_id,
                plans.get(program),
            )
            for program, by_year in history.items()
            if start in by_year
        ]
        nodes = by_size(nodes)
        self.add_rest(
            nodes,
            total,
            sum(by_year.get(start, 0) for by_year in history.values()),
            "Not broken down by program",
        )
        return nodes, {node["id"]: index for index, node in enumerate(nodes)}

    def category_nodes(self, organization_id, start, total):
        years = self.categories[organization_id]
        if not years[start]:
            return [], {}
        nodes = [
            self.node(
                slug(category),
                category,
                None,
                amount,
                total,
                {
                    year: years[year][category]
                    for year in (year_after(start, -1), start)
                    if category in years.get(year, {})
                },
                start,
                organization_id,
            )
            for category, amount in years[start].items()
        ]
        nodes = by_size(nodes)
        self.add_rest(nodes, total, sum(years[start].values()), "Not broken down by type")
        return nodes, {node["id"]: index for index, node in enumerate(nodes)}

    @staticmethod
    def add_rest(nodes, total, found, name):
        """The part of a total its source does not break down, so that children add up to it."""
        rest = total - found
        if abs(rest) >= 1:
            nodes.append(
                {
                    "id": NOT_BROKEN_DOWN,
                    "name": name,
                    "sector": None,
                    "amount": cad(rest),
                    "share": share(rest, total) if total > 0 else None,
                    "change_real": None,
                    "change_status": "not_comparable",
                    "plan": None,
                }
            )

    def cell_rows(self, organization_id, start, program_order, category_order):
        """[program index, category index, dollars, share of the program, real change]."""
        years = self.cells[organization_id]
        parents = defaultdict(float)
        for (program, _), amount in years[start].items():
            parents[program] += amount
        cells = [
            (program_order[program], -amount, category_order[slug(category)], program, category)
            for (program, category), amount in years[start].items()
            if program in program_order and slug(category) in category_order
        ]
        rows = []
        for program_index, minus_amount, category_index, program, category in sorted(cells):
            amount = -minus_amount
            history = {
                year: years[year][program, category]
                for year in (year_after(start, -1), start)
                if (program, category) in years.get(year, {})
            }
            rows.append(
                [
                    program_index,
                    category_index,
                    cad(amount),
                    share(amount, parents[program]) if parents[program] > 0 else None,
                    self.change(amount, history, start, organization_id)["change_real"],
                ]
            )
        return rows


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
        "gap_share": share(gap, plan["plan"]) if plan["plan"] >= MIN_PLAN else None,
    }


def nested(factory):
    return defaultdict(lambda: defaultdict(factory))


def tidy(name):
    """'Ministry Of Community And Social Services' -> 'Ministry of Community and Social Services'."""
    name = re.sub(r"(?<=\S )(Of|And|The)\b", lambda word: word[0].lower(), name)
    return re.sub(r"^(.+), Office of the$", r"Office of the \1", name)


def by_size(nodes):
    return sorted(nodes, key=lambda node: (-node["amount"], node["name"], node["id"], node["sector"] or ""))


def record(row, same_as=None):
    text = " ".join((row["description"] or "").split())
    return {
        "date": iso(row["date"]),
        **named(row, "name"),
        "description": (text[: TEXT_LENGTH - 1] + "…" if len(text) > TEXT_LENGTH else text) or None,
        "amount": cad(row["amount"]),
        "original_amount": cad(row["original_amount"]),
        "end_date": iso(row["end_date"]),
        "detail": row["detail"],
        "reference": row["reference"],
        **({"possible_duplicate_of": same_as} if same_as else {}),
    }


def level_index(db, level, config, tree):
    sources = {
        "organization": config.organizations,
        "program": config.programs,
        "category": config.categories,
    }
    records = [
        {
            "key": kind.key,
            "label": kind.label,
            "note": kind.note,
            "source": db.ref(kind.source),
            "by": kind.by or None,
        }
        for kind in config.records
    ]
    page = {
        "level": level,
        "amount_label": config.amount_label,
        "measure": config.measure,
        "real_base_year": db.deflator.base_year,
        "steps": [],
        "record_kinds": records,
        "plan_sources": [
            {
                "key": plan.source,
                "label": plan.label,
                "source": db.ref(plan.source),
            }
            for plan in config.plans
        ],
        "staff_source": db.ref(config.staff, money=False) if config.staff else None,
        "missing": missing_words(config, tree),
        "years": None,
        "organizations": None,
        "separate_measures": [
            {
                "key": key,
                "label": label,
                "why": why,
                "source": db.ref(BASES[basis].source, basis=basis),
            }
            for key, basis, label, why in config.separate
        ],
    }
    years_with = {"sector": [], "organization": [], "program": [], "category": [], "records": []}
    if tree:
        votes = money_items_by_year(db, level)
        page["years"] = [
            {**tree.year_block(start), "money_items": votes.get(year_label(start), 0)} for start in tree.years
        ]
        page["organizations"] = [organization_entry(tree, key) for key in sorted(tree.organizations)]
        page["organizations"].sort(key=lambda row: (-row["last_amount"], row["id"]))
        found = {
            "sector": tree.totals,
            "organization": tree.totals,
            "program": tree.programs,
            "category": tree.categories,
            "records": tree.records,
        }
        for step, data in found.items():
            have = {start for by_year in data.values() for start, value in by_year.items() if value}
            years_with[step] = [year_label(start) for start in tree.years if start in have]
    page["steps"] = [
        {
            "key": key,
            "number": number,
            "label": label,
            "years": years_with[key],
            "source": db.ref(source)
            if (source := sources.get(key, config.organizations if key == "sector" else None))
            else None,
        }
        for number, (key, label) in enumerate(STEPS, start=1)
    ]
    return page


def missing_words(config, tree):
    """config.missing with the years that are there filled in."""

    def years(by_organization):
        return year_ranges(
            {start for by_year in by_organization.values() for start, found in by_year.items() if found}
        )

    known = {"program_category": years(tree.cells)} if tree else {}
    steps = (
        {
            "program": tree.programs,
            "category": tree.categories,
            "plan": tree.plans,
            "staff": tree.staff.years if tree.staff else {},
        }
        if tree
        else {}
    )
    result = []
    for step, text in config.missing:
        found = {**known, "years": years(steps[step]) if step in steps else ""}
        kept = [
            sentence.format(**found)
            for sentence in re.split(r"(?<=\.) ", text)
            if all(found.get(name) for name in re.findall(r"{(\w+)}", sentence))
        ]
        if kept:
            result.append({"step": step, "text": " ".join(kept)})
    return result


def organization_entry(tree, key):
    by_year = tree.totals[key]
    last = max(by_year)
    sector = tree.own_sector[key, last][1]
    return {
        "id": key,
        "name": tree.organizations[key]["name"],
        "sector": tree.sectors.get(sector, sector_key(sector)),
        "first_year": year_label(min(by_year)),
        "last_year": year_label(last),
        "last_amount": cad(by_year[last]),
        # What it was called before, so that a search finds it.
        "former_names": sorted(
            {row["name"] for row in tree.history(key)["names"]} - {tree.organizations[key]["name"]}
        ),
    }


def money_items_by_year(db, level):
    """{fiscal year: bills and motions on public money}. The site links to them on the votes page."""
    counts = defaultdict(int)
    if db.has("core.money_items"):
        for row in db.rows("money_items", {"level": level}):
            counts[row["fiscal_year"]] += 1
    return counts


def separate_page(db, level, key, label, why):
    basis = BASES[key]
    source = basis.source
    rows = db.rows(
        "explore_separate",
        {"source": source, "measure": basis.measure, "leaves_out": list(basis.leaves_out)},
    )
    amounts, whole = nested(float), defaultdict(float)
    for row in rows:
        amounts[row["name"]][row["year_start"]] += row["amount"]
        whole[row["year_start"]] += row["amount"]

    def change(history, start, sector=None):
        before = history.get(year_after(start, -1))
        if start == min(whole):
            status = "first_year"
        elif start in [found.day for found in breaks_of(source, sector)]:
            status = "not_comparable"
        else:
            status = "ok" if before else "new"
        value = real_change(db, level, history[start], before, start) if status == "ok" else None
        return {
            "change_real": value,
            "change_status": "not_comparable" if status == "ok" and value is None else status,
        }

    years = []
    for start, group in groupby(rows, key=lambda row: row["year_start"]):
        years.append(
            {
                "fiscal_year": year_label(start),
                "amount": cad(whole[start]),
                **change(whole, start),
                "nodes": by_size(
                    [
                        {
                            "id": slug(row["name"]),
                            "name": row["name"],
                            "sector": db.sectors.get(row["sector"], sector_key(row["sector"])),
                            "amount": cad(row["amount"]),
                            "share": share(row["amount"], whole[start]),
                            **change(amounts[row["name"]], start, row["sector"]),
                            "plan": None,
                        }
                        for row in group
                    ]
                ),
            }
        )
    newest = year_end(max(whole)) if whole else None
    return {
        "level": level,
        "label": label,
        "why": why,
        "source": db.ref(source, newest, basis=key),
        "years": years or None,
    }


NOTES = [
    note(
        "Each step is part of the one above it",
        "Sectors, organizations, programs and types of spending are one year's money from one source. Contracts, grants and payments are "
        "counted in other ways, so they are listed beside it and never added to it.",
    ),
    note(
        "Who was responsible is not who voted for the money",
        "The government of the day and the minister are shown with each year. How members voted on money bills is on its own page.",
    ),
    note(
        "A government inherits commitments",
        "Spending in a year also reflects programs and contracts that earlier governments began.",
    ),
    note(
        "Governments are never added together",
        "Money that Ottawa sends to Ontario, and Ontario to Toronto, is counted by each of them.",
    ),
]
