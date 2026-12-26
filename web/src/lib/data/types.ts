/**
 * THE DATA CONTRACT between the Python export step and this website.
 *
 * The export step writes one JSON file per page to `web/static/data/<page>.json`.
 * `PageDataMap` and `FileDataMap` at the bottom of this file map each file name to its type.
 *
 * Rules that apply everywhere
 * ---------------------------
 * - Field names are snake_case, matching the DuckDB columns in ingest/schema.sql.
 * - Dollars are raw Canadian dollars as JSON numbers: 1250000, never 1.25 or "1.25M".
 * - Percentages and shares are fractions: 0.125 means 12.5%.
 * - Dates are ISO strings, 'YYYY-MM-DD'. Timestamps are ISO 8601 UTC.
 * - An unknown value is `null`. Never 0, "", "N/A" or NaN (NaN is not valid JSON;
 *   use json.dump(..., allow_nan=False)).
 * - Every figure names how it is counted: a block through its sources' `basis`, with `wholes`
 *   for what its shares are of, and the opening sentence through `answer_counted`.
 * - Every block (chart, table, map) typed `| null` may be null when its data is not
 *   loaded yet. The page then shows "data not loaded yet" for that block only.
 *   The key itself must still be present.
 * - Arrays are already sorted as described on each type. Dates ascend.
 * - Keep each file under about 2 MB: it is embedded in the page's HTML. Pre-aggregate,
 *   and cut long tables to the top rows, putting the full count in `total_rows`. Tables that
 *   would still be too long go in files of their own: see `FileDataMap`.
 * - Topic titles and explanations live in the pages. The files carry data, sources,
 *   caveats, and the sentences that state a figure (`headline`, `answer`): those are
 *   built by export/headlines.py from the same numbers, never typed by hand.
 */

export type IsoDate = string;
export type IsoDateTime = string;

export type Level = 'federal' | 'ontario' | 'toronto';
export type Grain = 'month' | 'quarter' | 'year';

/**
 * cad: raw dollars. cad_each: dollars and cents for one of something, such as a transit trip.
 * minutes: a length of time, 14.8 = 14 min 48 s.
 * percent: a fraction, 0.125 = 12.5%. times: how many times another amount, 2.5 = 2.5 times. count: a plain number.
 */
export type Unit = 'cad' | 'cad_each' | 'minutes' | 'percent' | 'points' | 'times' | 'count';

/**
 * The twelve sectors in core.sectors (ingest/sectors.py), written as ids:
 * lower case, words joined by underscores. Another key still displays, in a
 * neutral colour.
 */
export type SectorKey =
	| 'health'
	| 'education'
	| 'social_services_and_housing'
	| 'transportation_and_infrastructure'
	| 'public_safety_and_justice'
	| 'defence'
	| 'environment'
	| 'economy_and_jobs'
	| 'culture_and_recreation'
	| 'general_government'
	| 'debt_charges'
	| 'other';

// ---------------------------------------------------------------------------
// Shared pieces
// ---------------------------------------------------------------------------

/**
 * One way of counting money (BASES in export/sources.py). Two figures can be compared only if
 * they share one, so every total, share and per-person figure on the site names its own.
 */
export interface Basis {
	/** Completes "Counted as ...", e.g. "spending by purpose, Statistics Canada method". */
	label: string;
	/** What is in it and what is not, in a sentence or two. */
	definition: string;
}

/** The amount that shares are part of, or that a per-person figure is worked out from. */
export interface Whole {
	/** Set where a block shows several governments. */
	level: Level | null;
	/** e.g. "2025-26". */
	period_label: string;
	/** Raw dollars. */
	amount: number;
}

/** How the figures in a sentence are counted. */
export interface Counted {
	bases: Basis[];
	wholes: Whole[];
}

export interface CountedRow {
	basis: Basis;
	period_label: string;
	/** Raw dollars. */
	amount: number;
	/** Of all spending counted the same way, a fraction. Null when the row is all of it. */
	share: number | null;
	/** The way used by the block it is printed beside. */
	here: boolean;
}

/** One subject under each way of counting it, printed where a reader may have met another figure. */
export interface Difference {
	/** Field name of the block it belongs beside, as in DataNote. Null where the file holds only one. */
	about: string | null;
	level: Level;
	/** e.g. "Federal spending on health". */
	subject: string;
	/** Two or more. The one used here comes first. */
	rows: CountedRow[];
	/** For a government's result (revenue less spending) or its spending in one year: what takes one count to its final accounts. The parts add up to the gap. */
	steps?: ResultSteps;
	/** Why they differ, for two counts of one thing. The definitions of `rows` say it for the others. */
	why?: string;
	/** The official page that says so. */
	source?: Citation;
}

/** From one count of a government's result, or of its spending, to another. Raw dollars. */
export interface ResultSteps {
	from: number;
	to: number;
	/** Largest first. */
	parts: { label: string; amount: number }[];
	/** How to read the signs, e.g. "Below zero makes the result worse." Null where the labels say it. */
	note: string | null;
}

/** Shown under every chart. */
export interface SourceRef {
	/** Publisher and dataset, e.g. "Statistics Canada, table 10-10-0133". */
	name: string;
	/** Public page a reader can open to check the figure. */
	url: string;
	/** Date of the newest data in the block, or of the download if that is all we know. */
	as_of: IsoDate | null;
	/** Years the source covers, read from the data, e.g. "2016 to 2022". Null for a single year or list. */
	covers: string | null;
	/** One or two plain sentences on limits or method. Null if there are none. */
	caveat: string | null;
	/** How it counts money. Null when the block shows no dollars from it. */
	basis: Basis | null;
}

export interface PageMeta {
	/** Raise only on a breaking change to this file. */
	schema_version: 1;
	generated_at: IsoDateTime;
	/** True only in web/static/data/sample/. The export step always writes false. */
	is_sample: boolean;
}

/** A short plain-language caution. */
export interface DataNote {
	title: string;
	text: string;
	/**
	 * Field name of the block it is about, e.g. "spending_timeline": the site prints it
	 * beside that chart. Null for a caution about the whole page, which goes in the
	 * folded "Read this first" line.
	 */
	about: string | null;
	/** The official page it rests on, linked after the text. Left out when the data itself says it. */
	source?: Citation;
}

/** An official page that a statement rests on. */
export interface Citation {
	name: string;
	url: string;
}

/** Fields every block has. */
interface Block {
	/** At least one. */
	sources: SourceRef[];
	/** Where the block or its headline states a share or a per-person figure: of what. */
	wholes?: Whole[];
}

/** Fields every chart has. */
interface ChartBlock extends Block {
	/**
	 * The finding in one sentence, made from this block's own figures: subject, verb,
	 * number, period. No causes. Shown as the chart's title and read out as its
	 * description. Null when no rule applies; the site then shows the topic title.
	 */
	headline: string | null;
}

// ---------------------------------------------------------------------------
// Chart blocks
// ---------------------------------------------------------------------------

/**
 * [first day of the period, value]. For the federal and Ontario fiscal year
 * 2024-25 the date is '2024-04-01'; for a Toronto budget year it is '2024-01-01'.
 */
export type Point = [IsoDate, number | null];

export interface Series {
	/**
	 * Stable id. Use a SectorKey or a Level when the series is one of those: the
	 * site gives each its own fixed colour. Otherwise any snake_case id.
	 */
	key: string;
	/** Reader-facing name, e.g. "Health". */
	label: string;
	/** Ascending by date. Leave no gaps: write [date, null] for a missing period. */
	points: Point[];
}

export interface EventMarker {
	date: IsoDate;
	/** Short, e.g. "Count widened". */
	label: string;
	/** What changed, in a sentence. Printed below the chart. */
	text: string;
	/**
	 * break: the way of counting changed on this date. The line stops before it and a new
	 * one starts, and no change is worked out across it.
	 */
	kind: 'break' | 'other';
	/** Breaks only: the one line it cuts. Leave out when it cuts every line. */
	series_key?: string;
	/** The official page that says so, linked after the text. Left out when it is the source of the figures. */
	source?: Citation;
}

/** Lines over time. At most 8 series. */
export interface TimeSeriesData extends ChartBlock {
	grain: Grain;
	unit: Unit;
	/** Values as published. */
	nominal: Series[];
	/**
	 * The same series (same keys) adjusted for inflation and divided by population,
	 * in dollars per person. When present, the chart offers a switch and opens on
	 * this view. Null when it does not apply.
	 */
	real_per_capita: Series[] | null;
	/** Year whose dollars `real_per_capita` is in, e.g. 2025. Null with it. */
	real_base_year: number | null;
	/** Usually []. Who governed when is drawn by the site itself, from governments.json. */
	events: EventMarker[];
	/** Records before this date are incomplete: shaded and labelled. Null when all are complete. */
	incomplete_before: IsoDate | null;
	/** Key of the one line whose records those are. Leave out when it is every line. */
	incomplete_series?: string;
	/** Periods starting on or after this date are not finished: shaded and labelled. Null when all are. */
	partial_after: IsoDate | null;
	/** What those periods are, e.g. "Not finished" or "Forecast". Null with partial_after. */
	partial_label: string | null;
}

/**
 * Parts of a whole over time, in raw dollars or plain numbers; the site computes shares.
 * All series must cover the same dates. Values must be >= 0.
 * More than 8 series: the smallest are folded into "Other" by the site.
 */
export interface StackedAreaData extends ChartBlock {
	grain: Grain;
	unit: 'cad' | 'cad_each' | 'count';
	/** Breaks in the way of counting: explained below the chart, since bands cannot be cut. */
	events: EventMarker[];
	series: Series[];
}

export interface BudgetActualRow {
	/** Ministry, department or program name. */
	label: string;
	budget: number;
	actual: number;
}

/** One fiscal year. Rows descend by budget; about 15 at most. */
export interface BudgetActualData extends ChartBlock {
	/** As published, e.g. "2024-25". */
	fiscal_year: string;
	/** Set when the rows are one part of the government, e.g. "Police". Null for all of it. */
	scope: string | null;
	/** What `budget` is, e.g. "Approved by year-end" or "Planned at start". */
	budget_label: string;
	rows: BudgetActualRow[];
}

export interface SankeyNode {
	/** Unique within the diagram; links refer to it. */
	id: string;
	label: string;
	/** Set for a government node, null otherwise. */
	level: Level | null;
	/** Set for a sector node, null otherwise. */
	sector: SectorKey | null;
}

export interface SankeyLink {
	/** SankeyNode.id */
	source: string;
	/** SankeyNode.id */
	target: string;
	/** Raw dollars, > 0. */
	value: number;
}

/** Money flows. Links must not form a loop, or the diagram cannot be drawn. */
export interface SankeyData extends ChartBlock {
	fiscal_year: string;
	nodes: SankeyNode[];
	links: SankeyLink[];
}

export interface TreemapNode {
	label: string;
	/** Raw dollars, > 0. For a parent, the sum of its children. */
	value: number;
	/** Sets the box's colour; null for neutral. A parent with children is drawn as a neutral frame. */
	sector: SectorKey | null;
	/** One level of children at most; [] for none. */
	children: TreemapNode[];
}

export interface TreemapData extends ChartBlock {
	fiscal_year: string;
	/** 'budget' when only the approved budget is published, as for most of Toronto. */
	measure: 'actual' | 'budget';
	/** Descends by value. */
	nodes: TreemapNode[];
}

export interface RankedBarRow {
	label: string;
	/** >= 0. */
	value: number;
	/** Set to colour the bar by government; null for the default colour. */
	level: Level | null;
	/** Short extra fact shown after the label, e.g. "42 contracts". */
	note: string | null;
}

/**
 * Rows descend by value, or follow a natural order when the labels have one (one bid,
 * two bids, ...). About 25 at most. Never a ranking of named people.
 */
export interface RankedBarData extends ChartBlock {
	unit: Unit;
	/** An amount that is not part of the comparison, e.g. "Not stated": drawn first, hatched, on the same scale. */
	apart: RankedBarRow | null;
	/**
	 * What goes to no name, by the reason ("Name withheld by the publisher", "Not filled in"): listed beside the bars,
	 * never as one of them, since it can be larger than any name's. Left out when every amount has a name.
	 */
	not_named?: RankedBarRow[];
	/** What the bars cover, e.g. "2024-25" or "Apr 2023 to Mar 2026". */
	period_label: string;
	rows: RankedBarRow[];
}

/** A headline number. */
export interface Stat {
	key: string;
	label: string;
	value: number | null;
	unit: Unit;
	/** e.g. "2024-25" or "12 months to Sep 2026". */
	period_label: string;
	/** Same measure one period earlier, for the change line. Null hides the line. */
	prior_value: number | null;
	/** e.g. "2023-24". Null with prior_value. */
	prior_label: string | null;
	source: SourceRef;
	/** What a share is part of, or a per-person figure is worked out from. [] for a plain total. */
	wholes: Whole[];
}

/** One government's sectors as parts of $100. */
export interface HundredPanel {
	level: Level;
	/** e.g. "2025-26". */
	period_label: string;
	/** Raw dollars spent in all sectors. */
	total: number;
	/** Largest first. `value` is a fraction of the total: 0.27 is $27 of every $100. `amount` is raw dollars. */
	rows: { sector: SectorKey; label: string; value: number; amount: number }[];
}

/** Read side by side, never added. */
export interface HundredData extends ChartBlock {
	panels: HundredPanel[];
}

/** One year of revenue minus spending. */
export interface BalanceRow {
	fiscal_year: string;
	revenue: number;
	spending: number;
	/** revenue - spending. Below zero is a deficit. */
	balance: number;
	/** Spending in the final, audited accounts of the year. Null until they are published. */
	final_spending: number | null;
	/** Revenue minus spending in the same accounts. */
	final_balance: number | null;
	/** e.g. "April to September only" for a year still running. Null for a full year. */
	partial_label: string | null;
}

export interface BalanceData extends ChartBlock {
	/** Oldest first. Raw dollars, not adjusted for inflation. */
	rows: BalanceRow[];
}

/** How one year's result changed between the monthly accounts to its last month and the final ones. Raw dollars. */
export interface BalanceChangeRow {
	fiscal_year: string;
	monthly: number;
	final: number;
	/** final - monthly. Above zero: the final result was better. */
	change: number;
	/** Revenue in the final accounts less revenue in the monthly ones, and so on. */
	revenue: number;
	program_spending: number;
	interest: number;
	/** The final accounts of the year were corrected later, so part of the change is that. */
	restated: boolean;
}

export interface BalanceChangeData extends ChartBlock {
	/** Oldest first. */
	rows: BalanceChangeRow[];
}

/** Two values of the same thing, joined by a line. */
export interface DumbbellRow {
	label: string;
	note: string | null;
	start: number;
	end: number;
}

export interface DumbbellData extends ChartBlock {
	start_label: string;
	end_label: string;
	/** Largest difference first, 20 at most. */
	rows: DumbbellRow[];
}

export interface TableData<Row> extends Block {
	/** Sorted so that the most relevant rows come first. */
	rows: Row[];
	/** Rows that exist in the database, which can exceed rows.length. */
	total_rows: number;
}

// ---------------------------------------------------------------------------
// overview.json
// ---------------------------------------------------------------------------

export interface OverviewData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	/** Four to six, the three most useful first: phones show three. */
	stats: Stat[];
	/** The lead chart: the newest year of each government's spending by sector. */
	per_hundred: HundredData | null;
	federal_balance: BalanceData | null;
	/** Federal expenses and revenue. Series keys: 'expenses', 'revenue'. Grain 'month'. */
	federal_monthly: TimeSeriesData | null;
	/** One series per Level (keys are Levels). Grain 'year'. Total spending. */
	spending_by_level: TimeSeriesData | null;
	/** Every government in Canada as one, by sector: the only total that may add them together. */
	all_governments: RankedBarData | null;
	/** The same governments as one: series 'spending' (all costs, depreciation too) and 'revenue'. Another table than all_governments. */
	all_governments_accounts: TimeSeriesData | null;
	/** What they owe together, less their financial assets. Series key 'net_debt'. Same table as all_governments_accounts. */
	all_governments_debt: TimeSeriesData | null;
	/**
	 * Where Ontario's money comes from (federal transfers, its own revenue,
	 * borrowing) and which sectors it goes to.
	 */
	money_flow: SankeyData | null;
	differences: Difference[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// federal.json, ontario.json, toronto.json (all three share this shape)
// ---------------------------------------------------------------------------

export interface ProgramRow {
	organization: string;
	program: string | null;
	sector: SectorKey | null;
	/** As published, e.g. "2024-25". */
	fiscal_year: string;
	budget: number | null;
	actual: number | null;
	/** (actual - budget) / budget, a fraction. Null if either is missing or budget is 0. */
	variance: number | null;
	/** Why a line below zero is no program's spending. Left out for the others. */
	note?: string;
}

/** One ministry (Ontario) or city service (Toronto) in one year of the accounts. */
export interface AccountRow {
	fiscal_year: string;
	organization: string;
	/** Toronto: the group of services it belongs to. Null for Ontario. */
	program: string | null;
	sector: SectorKey | null;
	actual: number;
}

/** From core.payments. */
export interface PayeeRow {
	organization: string | null;
	payee: string;
	/** vendor, transfer or other. */
	payment_type: string | null;
	amount: number;
}

/** One year of one sector in the Ontario salary disclosure ("Sunshine List"). */
export interface SalarySectorRow {
	year: number;
	sector: string;
	/** People paid $100,000 or more. */
	headcount: number;
	total_salary: number;
	average_salary: number;
	/** `average_salary` in dollars of PublicSalariesData.real_base_year. */
	average_salary_real: number | null;
}

/** Latest year only. Individuals are never listed. */
export interface SalaryEmployerRow {
	employer: string;
	sector: string;
	headcount: number;
	total_salary: number;
	average_salary: number;
}

/** Latest year only, for titles held by at least five listed people. */
export interface SalaryJobRow {
	job_title: string;
	sector: string;
	headcount: number;
	average_salary: number;
}

/** How many listed people fall in each pay band, one year. */
export interface PayYear {
	year: number;
	headcount: number;
	/** What $100,000 of 1996 is worth in this year's dollars. */
	indexed_threshold: number;
	/** People paid that or more. */
	indexed: number;
	/** People per band; the last holds everyone at top_code or more. Adds up to headcount. */
	bins: number[];
}

export interface PayDistributionData extends ChartBlock {
	/** Bottom of the first band: 100000. */
	bin_start: number;
	bin_width: number;
	/** The last band is this amount and up. */
	top_code: number;
	/** Oldest first. */
	years: PayYear[];
}

export interface PublicSalariesData {
	latest_year: number;
	real_base_year: number;
	/** What $100,000 in 1996 is worth in dollars of real_base_year. */
	threshold_today: number;
	stats: Stat[];
	/**
	 * Unit 'count'. Series keys: 'listed' (everyone on the list) and 'indexed'
	 * (those who would be on it had the $100,000 line risen with prices since 1996).
	 */
	headcount: TimeSeriesData;
	pay_distribution: PayDistributionData;
	/** Headcount by sector, unit 'count', at most 8 series. */
	headcount_by_sector: TimeSeriesData;
	top_employers: RankedBarData;
	by_sector: TableData<SalarySectorRow>;
	employers: TableData<SalaryEmployerRow>;
	job_titles: TableData<SalaryJobRow>;
}

/** Outcomes of the targets federal departments set themselves, one year. The four add up to all targets. */
export interface TargetYearRow {
	fiscal_year: string;
	met: number;
	not_met: number;
	/** The department published no result. */
	not_available: number;
	/** The target date is still ahead. */
	to_be_achieved: number;
}

export interface TargetsByYearData extends ChartBlock {
	/** Oldest first. */
	rows: TargetYearRow[];
}

export interface TargetDepartmentRow {
	organization: string;
	met: number;
	/** Targets with an outcome: met plus not met. */
	assessed: number;
	/** met / assessed. */
	share_met: number;
}

export interface TargetsByDepartmentData extends ChartBlock {
	fiscal_year: string;
	/** Departments with fewer assessed targets are left out. */
	min_targets: number;
	/** How many were left out for that reason. */
	left_out: number;
	/** The same share for all departments together. */
	overall: number;
	/** Most targets first: an order by size, not by result. */
	rows: TargetDepartmentRow[];
}

// --- Whole governments' finances (export/pages/finance_sections.py) ---

/** What a government owes on the last day of each year, and the interest it pays. Never in one plot. */
export interface DebtData {
	/** Series keys: 'net_debt', and for Canada 'accumulated_deficit'. */
	owed: TimeSeriesData | null;
	/** Canada only: the accumulated deficit as a share of the economy, unit 'percent'. */
	owed_to_gdp: TimeSeriesData | null;
	/** Ontario only: net debt as a share of a year's revenue, unit 'percent'. Above 1 when more is owed than comes in. */
	owed_to_revenue: TimeSeriesData | null;
	/** Series key 'interest'. */
	interest: TimeSeriesData | null;
	/** Interest as a share of revenue, unit 'percent'. */
	interest_to_revenue: TimeSeriesData | null;
	/** Canada only: interest by what it is paid on. */
	interest_by_kind: StackedAreaData | null;
	/** Canada only: what new borrowing costs, yearly averages, unit 'percent'. Context, not the government's own cost. */
	rates: TimeSeriesData | null;
}

/** Money the federal government is owed or has lost. Three counts of three things: never added. */
export interface UncollectedData {
	/** Taxes unpaid on March 31, by how long they have been owed. */
	taxes_owed: StackedAreaData | null;
	/** Debts written off, forgiven or waived in the year. */
	written_off: StackedAreaData | null;
	written_off_by: RankedBarData | null;
	/** Money and property lost, each loss in the year it was first reported. */
	losses: StackedAreaData | null;
	losses_by: RankedBarData | null;
	stats: Stat[];
	/** Rows in federal_finances/written_off.json and federal_finances/losses.json. */
	written_off_rows: number;
	losses_rows: number;
}

/** What tax measures cost. They have no total: each is estimated as if only it were ended. */
export interface TaxMeasuresData {
	/** The newest tax year that is not a projection. */
	largest: RankedBarData | null;
	/** The largest of them over the years, projections marked. */
	over_time: TimeSeriesData | null;
	/** Rows in federal_finances/tax_measures.json. */
	rows: number;
}

export interface CrownCorporationsData {
	/** By costs, newest year. */
	largest: RankedBarData | null;
	/** Net income of the largest; below zero is a loss. */
	results: TimeSeriesData | null;
	/** Rows in federal_finances/crown_corporations.json. */
	rows: number;
}

/** Ontario's school boards. School years, September to August. */
export interface SchoolBoardsData {
	/** All boards together. Series keys: 'spent', 'budget'. */
	total: TimeSeriesData | null;
	/** The gaps from the plan, all boards together. Series keys: 'spending' (spent above plan), 'revenue' (taken in above plan). */
	funded: TimeSeriesData | null;
	/** The largest boards, newest year. */
	largest: BudgetActualData | null;
	/** Rows in ontario/school_boards.json. */
	rows: number;
}

/** One amount a ministry asked the legislature for after the year had begun. */
export interface MidYearRow {
	fiscal_year: string;
	organization: string;
	/** Type of spending, e.g. "Transfer payments". */
	kind: string;
	/** Name of the transfer. Null for other types. */
	program: string | null;
	amount: number;
}

export interface MidYearRequestsData {
	/** One bar a year, oldest first. A year without a bar is not known to have had none. */
	by_year: RankedBarData | null;
	rows: TableData<MidYearRow> | null;
}

/** From the return the City files with the Province each year. */
export interface CityFinancesData {
	/** Property tax billed. Series keys: 'city_levy', 'school_levy'. */
	tax_levy: TimeSeriesData | null;
	/** The City's part, newest year. */
	tax_by_class: RankedBarData | null;
	/** Net long-term debt on December 31. Series key 'net_debt'. */
	debt: TimeSeriesData | null;
	debt_by_purpose: RankedBarData | null;
	/** Reserves on December 31, by how free the City is to use them. */
	reserves: StackedAreaData | null;
	/** Profit and dividends of the companies it owns. */
	companies: TimeSeriesData | null;
	/** Funded positions, the largest services. Unit 'count'. */
	staff: TimeSeriesData | null;
	/** Police staff by kind. Unit 'count'. */
	police: TimeSeriesData | null;
}

/** A row of federal_finances/written_off.json. */
export interface WrittenOffRow {
	fiscal_year: string;
	organization: string;
	/** Written off, forgiven, remitted or waived. */
	action: string;
	/** The law it was done under. Null when the publisher names none. */
	law: string | null;
	amount: number;
}

/** A row of federal_finances/losses.json. */
export interface LossRow {
	fiscal_year: string;
	organization: string;
	kind: string;
	amount: number | null;
	/** What became of `amount`. Null where the publisher gives no figure. */
	recovered: number | null;
	expected: number | null;
	not_expected: number | null;
}

/** A row of federal_finances/tax_measures.json. */
export interface TaxMeasureRow {
	measure: string;
	group: string;
	/** Newest tax year with an estimate that is not a projection. */
	estimate_year: number | null;
	estimate: number | null;
	projection_year: number | null;
	projection: number | null;
}

/** A row of federal_finances/crown_corporations.json. */
export interface CrownCorporationRow {
	fiscal_year: string;
	organization: string;
	/** False: it depends on money from Parliament. */
	is_self_supporting: boolean;
	from_others: number | null;
	/** From the government and its other bodies. */
	from_government: number | null;
	expenses: number | null;
	net_income: number | null;
	dividends: number | null;
}

/** A row of ontario/school_boards.json. */
export interface SchoolBoardRow {
	fiscal_year: string;
	board: string;
	budget: number | null;
	spent: number | null;
	/** spent - budget. */
	difference: number | null;
	/** difference / budget, a fraction. */
	gap_share: number | null;
	/** What the board took in above what it had planned to. */
	revenue_difference: number | null;
	administration: number | null;
	/** Revenue less spending. */
	surplus: number | null;
}

/** A row of politicians/attendance.json: sessions listed for a member of Toronto council in one term. */
export interface AttendanceRow {
	term: string;
	name: string;
	council_sessions: number;
	council_attended: number;
	/** Null with too few sessions. */
	council_share: number | null;
	/** Committees and boards the member sits on. */
	other_sessions: number;
	other_attended: number;
	other_share: number | null;
}

export interface AttendanceData {
	/** Share of council sessions the middle member attended, by term, newest first. Unit 'percent'. */
	by_term: RankedBarData | null;
	/** Rows in politicians/attendance.json. */
	rows: number;
}

/** A long list in a file of its own. */
export interface ListFile<Row> extends TableData<Row> {
	meta: PageMeta;
}

export interface LevelPageData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	level: Level;
	stats: Stat[];
	/** The lead chart: actual spending in complete years. One series, keyed by the Level. */
	annual_spending: TimeSeriesData | null;
	/**
	 * Total spending at the finest grain published: month (federal), quarter (Ontario),
	 * year (Toronto: approved operating and capital budgets, as two series; its actual
	 * spending is in annual_spending).
	 */
	spending_timeline: TimeSeriesData | null;
	/** One series per sector (keys are SectorKeys), the 8 largest. Grain 'year'. */
	sector_spending: TimeSeriesData | null;
	/** Same sectors, for the share-of-total chart. */
	sector_share: StackedAreaData | null;
	/** Latest complete fiscal year. */
	budget_vs_actual: BudgetActualData | null;
	/** Ministries or divisions, with their largest programs as children. */
	organizations: TreemapData | null;
	/** Latest complete fiscal year. Up to 2,000 rows, largest actual first. */
	programs: TableData<ProgramRow> | null;
	/** What the programs' `budget` column is. Null with programs. */
	programs_budget_label: string | null;
	/** Federal only. Null hides the chart. */
	results_by_year: TargetsByYearData | null;
	/** Federal only. Null hides the chart. */
	results_by_department: TargetsByDepartmentData | null;
	/** Federal only: departments' spending by type of expense. Null hides the chart. */
	spending_by_type: RankedBarData | null;
	/** Ontario only: its forecast for the year under way, by ministry. Null hides the chart, as when the year is over. */
	outlook: RankedBarData | null;
	/** Ontario and Toronto only: what each organization spent in every year of the yearly accounts. Null hides the list. */
	accounts_by_year: TableData<AccountRow> | null;
	/** Ontario only: largest suppliers by amount paid. Null hides the chart. */
	top_suppliers: RankedBarData | null;
	/** Payments to named payees in the newest year. Null hides the section. */
	payees: TableData<PayeeRow> | null;
	/** Ontario only: what the province pays for health since the 1970s. Series key 'health'. Null hides the chart. */
	provincial_health: TimeSeriesData | null;
	/** Ontario only. */
	school_boards: SchoolBoardsData | null;
	/** Ontario only: cases in an average month. Series key 'cases', unit 'count'. */
	social_assistance: TimeSeriesData | null;
	differences: Difference[];
	notes: DataNote[];
}

/** What a government lives on, owes, owns and employs: the page beside LevelPageData. Null hides a section. */
export interface FinancesPageData {
	meta: PageMeta;
	answer: string | null;
	answer_counted: Counted | null;
	level: Level;
	stats: Stat[];
	/** Federal and Ontario: series 'spending' and 'revenue' of the audited accounts, hospitals and schools included. */
	whole_accounts: TimeSeriesData | null;
	/** Federal only: the monthly accounts to March set against the final ones, year by year. */
	balance_changes: BalanceChangeData | null;
	/** Ontario and Toronto: series 'spending' and 'revenue' of their yearly accounts, another count than whole_accounts. */
	annual_accounts: TimeSeriesData | null;
	/** Federal only: revenue and spending of the newest year, from the accounts of whole_accounts. */
	money_flow: SankeyData | null;
	/** Federal and Ontario: each kind of revenue as a share of all of it, unit 'percent'. */
	revenue_by_kind: TimeSeriesData | null;
	/** Ontario only: what each business it owns brings in, as forecast. */
	businesses: TimeSeriesData | null;
	/** Toronto only: all its income in the newest yearly accounts, by kind. Null hides the chart. */
	city_revenue: RankedBarData | null;
	/** Toronto only: where the operating budget's money comes from. Null hides the chart. */
	revenue_sources: RankedBarData | null;
	/** Toronto only: charges collected from developers, by year. Null hides the chart. */
	development_charges: TimeSeriesData | null;
	/** Federal and Ontario. */
	debt: DebtData | null;
	/** Toronto only. */
	city_finances: CityFinancesData | null;
	/** Federal only. */
	uncollected: UncollectedData | null;
	/** Federal only. */
	tax_measures: TaxMeasuresData | null;
	/** Federal only. */
	crown_corporations: CrownCorporationsData | null;
	/** Federal only: the Main Estimates by type of spending beside what was spent. */
	plan_by_type: BudgetActualData | null;
	/** Ontario only: Supplementary Estimates. */
	mid_year_requests: MidYearRequestsData | null;
	/** Ontario only; null on the other two pages, which leave the section out. */
	public_salaries: PublicSalariesData | null;
	differences: Difference[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// sectors.json
// ---------------------------------------------------------------------------

export interface SectorComparison {
	sector: SectorKey;
	/** Reader-facing name, e.g. "Health". */
	label: string;
	/** One series per Level (keys are Levels); leave out a level that spends nothing here. Grain 'year'. */
	series: TimeSeriesData;
}

export interface SectorLevelRow {
	sector: SectorKey;
	label: string;
	/** Raw nominal dollars in the period named by period_label. */
	federal: number | null;
	ontario: number | null;
	toronto: number | null;
	/** Dollars per resident of that jurisdiction, after inflation, as in the charts over time. */
	federal_per_capita: number | null;
	ontario_per_capita: number | null;
	toronto_per_capita: number | null;
}

/** The lead chart and its table. Largest sector first. */
export interface SectorsByLevelData extends ChartBlock {
	/** e.g. "2024-25 (Toronto: 2024), in 2025 dollars". */
	period_label: string;
	rows: SectorLevelRow[];
}

export interface SectorsData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	by_government: SectorsByLevelData | null;
	/** Per government: which sector's spending per person changed most. Heads the small multiples. */
	panel_headlines: Partial<Record<Level, string | null>>;
	/** Largest sector first. */
	comparisons: SectorComparison[] | null;
	differences: Difference[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// contracts.json (contracts and grants)
// ---------------------------------------------------------------------------

/**
 * advance_notice: a supplier was named in advance and others could object before the award. The
 * publisher lists it apart from the other two, so it is never counted as either.
 */
export type ProcurementMethod = 'competitive' | 'advance_notice' | 'non_competitive' | 'unknown';

/** From core.contracts. */
export interface ContractRow {
	level: Level;
	contract_id: string | null;
	organization: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `organization` is null. */
	organization_missing?: string;
	vendor: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `vendor` is null. */
	vendor_missing?: string;
	description: string | null;
	contract_date: IsoDate | null;
	/** Current total value, after amendments. */
	value: number | null;
	original_value: number | null;
	procurement_method: ProcurementMethod;
	number_of_bids: number | null;
	/** Id of a contract that may be the same one, listed twice: see PossibleDuplicateRow. */
	possible_duplicate_of: string | null;
}

/** What one program paid in batch reports: entries that each stand for many recipients. */
export interface BatchProgramRow {
	organization: string;
	program: string;
	/** Years with an entry, e.g. "2018-19 to 2022-23, 2024-25". */
	years: string;
	entries: number;
	value: number;
}

/** From core.grants. */
export interface GrantRow {
	level: Level;
	grant_id: string | null;
	organization: string | null;
	program: string | null;
	recipient: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `recipient` is null. */
	recipient_missing?: string;
	recipient_province: string | null;
	agreement_date: IsoDate | null;
	value: number | null;
	/** Id of a grant that may be the same one, listed twice: see PossibleDuplicateRow. */
	possible_duplicate_of: string | null;
}

/**
 * Grants or contracts that may be one agreement listed twice: they share the organization, the name,
 * the day and the amount agreed, under different references. Nothing proves it, so all are counted.
 * A row of contracts/possible_duplicates.json, the most repeated money first.
 */
export interface PossibleDuplicateRow {
	kind: 'grants' | 'contracts';
	level: Level;
	organization: string | null;
	/** Recipient or vendor. */
	name: string | null;
	/** Start of the grant, or the day the contract was signed. */
	date: IsoDate;
	/** The amount they share: a grant's value, or a contract's value at award. */
	agreed: number;
	/** How many records share it. */
	records: number;
	/** What the records add to the totals beyond the largest of them. */
	repeated: number;
	/** The publisher's numbers, with "; " between them. */
	references: string;
}


/** A contract whose value rose a lot after award. */
export interface GrowthRow {
	level: Level;
	contract_id: string | null;
	organization: string | null;
	vendor: string | null;
	description: string | null;
	contract_date: IsoDate | null;
	original_value: number;
	value: number;
	increase: number;
	/** increase / original_value, a fraction. */
	growth: number;
}

/** One organization's contracts over the period in the source caveat. */
export interface ContractOrgRow {
	level: Level;
	organization: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `organization` is null. */
	organization_missing?: string;
	contracts: number;
	value: number;
	/** Of contracts with a stated award method, by value. */
	non_competitive_share: number | null;
	/** The same share, counting contracts instead of dollars. */
	non_competitive_share_by_count: number | null;
	/** Of the same value, the part awarded after an advance notice. */
	advance_notice_share: number | null;
	/** Share of value held by the three largest vendors. */
	top3_vendor_share: number | null;
	top_vendor: string | null;
	/** (value now - value at award) / value at award, where both are published. */
	growth: number | null;
}

/** Federal contracts of one size, over the newest five complete years. */
export interface SizeBandRow {
	/** e.g. "$25,000 to $100,000". */
	label: string;
	contracts: number;
	value: number;
	non_competitive_value: number;
	advance_notice_value: number;
	/** Fractions of all contracts and of all dollars; each column adds up to 1. */
	contract_share: number;
	value_share: number;
}

export interface SizeBandsData extends ChartBlock {
	period_label: string;
	/** Smallest first. */
	rows: SizeBandRow[];
}

/** Federal purchases of $10,000 or less, one department and year. No suppliers are published. */
export interface SmallContractRow {
	fiscal_year: string;
	organization: string;
	contracts: number;
	value: number;
	/** Fraction of `contracts` made on acquisition cards. */
	card_share: number | null;
}

export interface ContractsData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** The lead chart. */
	size_bands: SizeBandsData | null;
	/** Value of contracts by year signed, one series per Level, in total dollars only. Grain 'year'. */
	contracts_by_year: TimeSeriesData | null;
	/**
	 * Share of contract value awarded without competition, one series per Level. Unit 'percent',
	 * grain 'year'. Of contracts with a stated method: advance notices are in the whole, not in
	 * the share.
	 */
	non_competitive_share: TimeSeriesData | null;
	/** The same share, counting contracts. Same series and dates, so the two can be stacked. */
	non_competitive_share_by_count: TimeSeriesData | null;
	/** Federal contracts by method, by number and by value. Series keys are ProcurementMethods. */
	count_by_method: StackedAreaData | null;
	value_by_method: StackedAreaData | null;
	/**
	 * The central buying department's contracts from CanadaBuys: a list of its own that overlaps the
	 * departments' disclosure, so never in one chart or sum with the fields above. Share awarded
	 * without competition, by number and by value, with series key 'federal' and the same dates.
	 */
	central_share_by_count: TimeSeriesData | null;
	central_share: TimeSeriesData | null;
	/** The number behind those shares. Series keys are ProcurementMethods. */
	central_count_by_method: StackedAreaData | null;
	/** Federal, by total contract value. */
	top_vendors: RankedBarData | null;
	/** Toronto, by total award value. */
	top_vendors_toronto: RankedBarData | null;
	/** Federal competitive contracts by number of bids, one to four or more. Blank or zero is `apart`. Unit 'count'. */
	bids_received: RankedBarData | null;
	organizations: TableData<ContractOrgRow> | null;
	/** Value at award and now, for the 20 largest increases. */
	growth_chart: DumbbellData | null;
	/** Largest dollar increase first, up to 300 rows. */
	contract_growth: TableData<GrowthRow> | null;
	/** Largest value first. */
	small_contracts: TableData<SmallContractRow> | null;
	/** Toronto: paid to consultants per year. Series key 'toronto'. */
	consulting: TimeSeriesData | null;
	/** Value of grant agreements by year started, one series per Level. Grain 'year'. */
	grants_by_year: TimeSeriesData | null;
	/** Federal, by total grant value. */
	grants_by_organization: RankedBarData | null;
	grants_by_program: RankedBarData | null;
	grants_by_recipient_type: RankedBarData | null;
	/** Federal, by total grant value. */
	top_recipients: RankedBarData | null;
	/** Federal grants that are one entry for many recipients ("batch reports"), by year and department. */
	batch_reports: StackedAreaData | null;
	/** The same by department and program, largest first. */
	batch_programs: TableData<BatchProgramRow> | null;
	/** Up to 2,000 rows, largest value first. */
	contracts: TableData<ContractRow> | null;
	/** Up to 2,000 rows, largest value first. */
	grants: TableData<GrantRow> | null;
	/** Rows of the page's list files, contracts/<name>.json. Null when there is nothing to list. */
	record_lists: Record<'possible_duplicates', number | null>;
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// politicians.json
// ---------------------------------------------------------------------------

export type ElectedRole = 'mp' | 'minister' | 'mpp' | 'councillor' | 'mayor' | 'senator';

export interface PersonRow {
	level: Level;
	name: string;
	role: ElectedRole;
	/** Null for Toronto, where candidates run without parties. */
	party: string | null;
	/** Riding or ward. */
	district: string | null;
	/** What the expense columns cover, e.g. "2025-26". */
	period_label: string;
	/**
	 * The politician's own annual pay. Null until a source is loaded.
	 * NOT the House of Commons "Salaries" column: that is their employees' pay
	 * and belongs in staff_salaries.
	 */
	pay: number | null;
	/** Pay of the member's staff, core.expenses category 'staff_salaries'. */
	staff_salaries: number | null;
	travel: number | null;
	hospitality: number | null;
	/** Core.expenses category 'contracts'. */
	contracts: number | null;
	/** Categories 'office', 'purchasing_card' and 'other'. */
	office_other: number | null;
	/** Sum of the expense columns; leaves out `pay`. */
	total_expenses: number | null;
	/** Name of the file about them in politicians/members/. Null when there is none. */
	file: string | null;
}

export interface VoteRow {
	level: Level;
	vote_id: string;
	/** The day, or the first day of the meeting where only that is known. */
	vote_date: IsoDate | null;
	/** Last day of that meeting. Left out when `vote_date` is the day itself. */
	vote_date_to?: IsoDate;
	/** "House of Commons", "City Council", or a committee name. */
	body: string | null;
	subject: string;
	bill_number: string | null;
	/** As published, e.g. "Agreed to". */
	result: string | null;
	yeas: number | null;
	nays: number | null;
	/** True when the vote is on a budget, estimates or another spending measure. */
	is_spending: boolean;
	/** Official page for this vote. */
	url: string | null;
}

/** One person's voting summary over the period in the source caveat. */
export interface ScorecardRow {
	level: Level;
	name: string;
	party: string | null;
	/** Parliament and session, or council term, e.g. "45th Parliament, 1st session". */
	period_label: string;
	/** Votes they could have taken part in. */
	eligible_votes: number;
	/** Fraction of eligible votes with a recorded yes or no. */
	participation: number | null;
	/**
	 * Fraction of cast votes that matched their party's majority. Null for Toronto, for
	 * independents and for parties with fewer than three members voting.
	 */
	party_agreement: number | null;
	/** Toronto and Ontario: fraction of cast votes on the winning side. Null for the Commons. */
	majority_agreement: number | null;
	/** Yes votes on spending measures. */
	spending_yes: number;
	/** No votes on spending measures. */
	spending_no: number;
}

/** From raw.politician_pay: rates checked by hand against an official page. */
export interface PayRateRow {
	level: Level;
	/** e.g. "Member of Parliament" or "Cabinet minister (on top of MP pay)". */
	role: string;
	annual_salary: number;
	effective_date: IsoDate;
	note: string | null;
	url: string;
}

/** A percentage of pay set in Ontario law. No dollar amounts are published. */
export interface PayRuleRow {
	position: string;
	/** base: the pay itself. additional: paid on top of it. */
	kind: 'base' | 'additional';
	/** A fraction: 0.75 = 75%. */
	percent: number;
	percent_of: string;
	section: string;
	url: string | null;
}

export type BillOutcome = 'became_law' | 'rejected' | 'in_progress' | 'ended_with_session';

/** From core.bills. */
export interface BillRow {
	level: Level;
	/** e.g. "45th Parliament, 1st session". */
	session: string;
	number: string | null;
	title: string | null;
	bill_type: string | null;
	/** Null for federal bills: the source leaves it out. */
	sponsor: string | null;
	/** As published. Read it with `outcome`. */
	status: string | null;
	/** ended_with_session: the session closed before the bill passed, so it went no further. */
	outcome: BillOutcome;
	introduced_date: IsoDate | null;
	latest_date: IsoDate | null;
}

/** One Toronto council member's published expenses of one kind in one year. */
export interface CouncilExpenseRow {
	name: string;
	district: string | null;
	year: number;
	/** Usually the year; "Jan to Mar 2016" for a part year. */
	period_label: string;
	category: 'travel' | 'office';
	amount: number;
}

/** Ministers, their staff and senior officials: claims per department and year. */
export interface OfficialsExpenseRow {
	fiscal_year: string;
	organization: string | null;
	role: string;
	travel: number | null;
	hospitality: number | null;
	claims: number;
}

/** How one expense is spread across the members of one group. */
export interface SpreadMeasure {
	/** The PersonRow field it summarizes. */
	key: 'total_expenses' | 'staff_salaries' | 'travel' | 'hospitality' | 'office_other';
	label: string;
	/** Members with a figure. */
	members: number;
	median: number;
	/** The middle 80% of members lie between these two. */
	low: number;
	high: number;
	headline: string | null;
}

/** One group only: MPs, senators and MPPs report different things and never share an axis. */
export interface ExpenseSpreadData extends Block {
	role: 'mp' | 'senator' | 'mpp';
	/** e.g. "MPs". */
	label: string;
	period_label: string;
	measures: SpreadMeasure[];
}

export interface PartyPair {
	/** PartyAgreementData.parties */
	a: string;
	b: string;
	/** Fraction of `votes` where the two majorities took the same side. */
	share: number;
	/** Votes where both parties had a majority side. */
	votes: number;
}

/** One Parliament. Independents are left out. */
export interface PartyAgreementData extends ChartBlock {
	level: Level;
	/** e.g. "45th Parliament". */
	period_label: string;
	/** Recorded votes held. */
	votes: number;
	/** Most ballots cast first. `short` fits a narrow column. */
	parties: { key: string; name: string; short: string }[];
	/** Every ordered pair of different parties, so the grid is symmetric. */
	pairs: PartyPair[];
}

/** A vote where members of a party voted against most of their own party. */
export interface DissentRow {
	level: Level;
	period_label: string;
	vote_date: IsoDate | null;
	subject: string;
	bill_number: string | null;
	/** Members on the other side from their party's majority. */
	dissenters: number;
	/** Yes and no votes cast by the parties counted. */
	party_ballots: number;
	/** e.g. "Liberal 12, NDP 1". */
	by_party: string;
	url: string | null;
}

/** Toronto has no parties, so its council is described by how split its votes were. */
export interface CouncilTermRow {
	/** e.g. "2022–2026". */
	term: string;
	/** City Council votes with a yes or a no. */
	votes: number;
	/** Fractions of `votes`; the three add up to 1. */
	unanimous: number;
	/** Fewer than a quarter of the ballots were on the losing side. */
	lopsided: number;
	divided: number;
}

export interface CouncilDivisionData extends ChartBlock {
	/** Oldest first. */
	rows: CouncilTermRow[];
}

// --- What members bought and declared (export/pages/member_records.py) ---

/** One line of a member's published travel, hospitality or contract report. */
export interface PurchaseRow {
	/** The quarter it was reported in, e.g. "January to March 2026". */
	period_label: string;
	period_start: IsoDate;
	/** Day of the trip, event or invoice. Null when none is stated, or when it cannot be right. */
	date: IsoDate | null;
	kind: 'travel' | 'hospitality' | 'contract';
	/** As published. */
	purpose: string | null;
	/** Only where the name shows an organization: others may be private people. Always null for travel. */
	supplier: string | null;
	/** Below zero for a repayment. */
	amount: number;
}
/** A row of politicians/largest_purchases.json. */
export interface LargestPurchaseRow extends PurchaseRow {
	name: string;
}

/** What a member spent on one kind of purchase in one fiscal year. */
export interface MemberPurchaseRow {
	fiscal_year: string;
	/** e.g. "Office space". */
	purchase: string;
	amount: number;
	lines: number;
	/** The same of the middle member of the same chamber. */
	middle: number;
	/** True when a report of that year is missing, for everyone. */
	is_incomplete: boolean;
}

export type DeclarationKind = 'gift' | 'sponsored_travel' | 'travel' | 'recusal' | 'agreed_measure' | 'order' | 'penalty' | 'report' | 'exemption';

/** One entry about a member in the federal ethics registry. Its free text is left out, since it often names private people. */
export interface DeclarationRow {
	disclosed_date: IsoDate | null;
	kind: DeclarationKind;
	/** Who gave the gift or paid for the trip, only where the name shows an organization. */
	given_by: string | null;
	place: string | null;
	start_date: IsoDate | null;
	end_date: IsoDate | null;
	/** "Forfeited", or the registry's own remark that it no longer applies. */
	remark: string | null;
	/** Dollars, for a penalty. */
	penalty: number | null;
}

/** politicians/members/<file>.json, for sitting MPs and senators. */
export interface MemberFileData {
	meta: PageMeta;
	name: string;
	role: 'mp' | 'senator';
	/** Complete fiscal years, newest first. */
	purchases: TableData<MemberPurchaseRow> | null;
	/** The largest lines of their reports. */
	largest: TableData<PurchaseRow> | null;
	/** MPs only: senators declare to an officer of their own. Newest first. */
	declarations: TableData<DeclarationRow> | null;
}

/** A row of politicians/trips.json: a trip of an MP that someone else paid for. No cost is published. */
export interface TripRow {
	name: string;
	/** Only where the name shows an organization. */
	sponsor: string | null;
	place: string | null;
	start_date: IsoDate | null;
	end_date: IsoDate | null;
	disclosed_date: IsoDate | null;
}

/** A row of politicians/ontario_ministries.json. */
export interface MinistryClaimsRow {
	fiscal_year: string;
	organization: string | null;
	role: 'minister' | 'parliamentary_assistant' | 'staff' | 'other' | 'official';
	travel: number | null;
	hospitality: number | null;
	other: number | null;
	total: number;
}

/** A row of politicians/ontario_ministers.json, by year and name: not a ranking. */
export interface MinisterClaimsRow {
	fiscal_year: string;
	name: string;
	role: 'minister' | 'parliamentary_assistant';
	ministry: string | null;
	travel: number | null;
	hospitality: number | null;
	total: number;
}

/** A row of politicians/senate_contracts.json. Values, not amounts paid. */
export interface SenateContractRow {
	/** "Senate Administration", or the senator. */
	office: string;
	/** Only where the name shows an organization. */
	supplier: string | null;
	subject: string | null;
	/** As published. */
	contract_period: string | null;
	original_value: number | null;
	current_value: number | null;
	/** The newest quarter that lists it. */
	last_listed: string;
}

export interface PoliticiansData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** The lead chart (MPs), then senators and MPPs. One entry per group loaded. */
	expense_spread: ExpenseSpreadData[] | null;
	/** Newest Parliament first, federal before Ontario. */
	party_agreement: PartyAgreementData[] | null;
	/** Most dissent first within each Parliament; ten per Parliament at most. */
	dissent: TableData<DissentRow> | null;
	council_division: CouncilDivisionData | null;
	/**
	 * Expenses of all MPs, by category. Series keys: 'staff_salaries', 'travel',
	 * 'hospitality', 'contracts', 'other'. Grain 'quarter'.
	 */
	expenses_over_time: StackedAreaData | null;
	/** Every sitting member whose name is published, by level, role and name: not a ranking. */
	people: TableData<PersonRow> | null;
	/** Newest first, up to 1,500 rows. */
	votes: TableData<VoteRow> | null;
	scorecards: TableData<ScorecardRow> | null;
	/** Newest first, up to 1,500 rows. */
	bills: TableData<BillRow> | null;
	/** Newest rate per role. */
	pay_rates: TableData<PayRateRow> | null;
	/** Newest year first. */
	council_expenses: TableData<CouncilExpenseRow> | null;
	/** Series keys: 'constant' (inflation-adjusted) and 'as_paid'. Grain 'year'. */
	mp_pay_history: TimeSeriesData | null;
	ontario_pay_rules: TableData<PayRuleRow> | null;
	/** Newest year first, then largest. */
	officials_expenses: TableData<OfficialsExpenseRow> | null;
	/** Toronto council. Null hides it. */
	attendance: AttendanceData | null;
	/** What all MPs' offices spent the newest full year on, staff pay left out. */
	purchases: RankedBarData | null;
	/** The same kinds of purchase by quarter. A quarter whose report is missing has no figure. */
	purchases_over_time: TimeSeriesData | null;
	/** Trips and events senators itemized. */
	senate_purchases: RankedBarData | null;
	/** Declarations of MPs and ministers in the federal ethics registry, by kind and year. Unit 'count'. */
	declarations_by_kind: TimeSeriesData | null;
	/** Penalties of all office-holders by the kind of office, never by name. Unit 'count'. */
	penalties_by_office: RankedBarData | null;
	/** Travel, meals and hospitality paid by Ontario's ministries. Series keys: 'ministers', 'assistants', 'staff', 'officials'. */
	ontario_claims: StackedAreaData | null;
	/** Rows in the file of that name in politicians/. Null when it is not there. */
	record_lists: Record<'largest_purchases' | 'senate_contracts' | 'trips' | 'ontario_ministries' | 'ontario_ministers', number | null>;
	differences: Difference[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// politics_money.json
// ---------------------------------------------------------------------------

/** What part of a party's money came in gifts of each size, in dollars. A gift counts at its own size, not its donor's total. */
export interface GiftSizeRow {
	party: string;
	/** $200 or less each, with the small gifts that are reported as one total. */
	up_to_200: number;
	up_to_500: number;
	up_to_1000: number;
	above_1000: number;
}
export interface GiftSizesData extends ChartBlock {
	period_label: string;
	/** Largest total first. */
	rows: GiftSizeRow[];
}

/** A row of politics_money/ridings.json: what an association, or a party's candidate, received in one riding and year. */
export interface RidingContributionsRow {
	year: number;
	riding: string;
	party: string | null;
	recipient: 'riding_association' | 'candidate';
	amount: number;
	/** Contributions listed, small ones as one. Never fewer than five: such rows are left out. */
	contributions: number;
}

/** The sizes of contributions to all candidates for one office in Toronto's election, as in GiftSizeRow. */
export interface OfficeGiftSizeRow extends Omit<GiftSizeRow, 'party'> {
	office: string;
}
export interface OfficeGiftSizesData extends ChartBlock {
	period_label: string;
	rows: OfficeGiftSizeRow[];
}

/** A row of politics_money/city_candidates.json. Candidates with fewer than five contributions are left out. */
export interface CityCandidateRow {
	candidate: string;
	office: string;
	ward: string | null;
	amount: number;
	contributions: number;
}

/** Lobbyists' contacts with one member of Toronto's council, or with that member's staff. */
export interface CityMemberRow {
	member: string;
	year: number;
	contacts: number;
	/** With the member, not only with staff. */
	in_person: number;
	before: number;
}

/** A row of politics_money/city_clients.json. Only clients that are plainly organizations. */
export interface CityClientRow {
	client: string;
	year: number;
	contacts: number;
	before: number;
	/** Active now. */
	registrations: number;
}

/** No field of this file names or describes a donor. Figures resting on fewer than five contributions are left out or folded into "others". */
export interface PoliticsMoneyData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** The lead chart: contributions to each federal party, newest full year. */
	party_ranking: RankedBarData | null;
	/** A line for each larger party. Series keys: 'party_0' and on, by size over all years, and 'others'. */
	parties_over_time: TimeSeriesData | null;
	/** Series keys: 'party', 'riding_association', 'candidate', 'leadership_contestant', 'nomination_contestant'. Never added up. */
	recipient_types: TimeSeriesData | null;
	/** Series keys: 'individual' (with the small gifts reported as one total), 'business', 'union', 'organization'. */
	donors_to_parties: StackedAreaData | null;
	/** The same for everyone else who may receive. */
	donors_to_candidates: StackedAreaData | null;
	gift_sizes: GiftSizesData | null;
	/** Riding associations that received most. */
	top_ridings: RankedBarData | null;
	/** Rows in the file of that name in politics_money/. Null when it is not there. */
	record_lists: Record<'ridings' | 'city_candidates' | 'city_clients', number | null>;
	/** Public money. Series keys: 'election_costs', 'allowance'. */
	public_support: TimeSeriesData | null;
	/** Series key 'credit'. */
	tax_credit: TimeSeriesData | null;
	/** What Ontario paid each of its parties. Series keys: 'party_0' and on. */
	ontario_support: TimeSeriesData | null;
	/** Active registrations in Ontario by who lobbies. Unit 'count'. */
	lobbying: RankedBarData | null;
	/** Contributions to all candidates for each office in Toronto's newest published election. */
	city_offices: RankedBarData | null;
	city_mayor: RankedBarData | null;
	city_gift_sizes: OfficeGiftSizesData | null;
	/** Contacts reported in Toronto by year and by who was contacted. Unit 'count'. Series keys: 'members', 'member_staff', 'city_staff', 'boards'. */
	city_contacts: StackedAreaData | null;
	city_contacted: RankedBarData | null;
	/** Most contacts first. */
	city_members: TableData<CityMemberRow> | null;
	/** Never added: a contact can count under up to three subjects. */
	city_subjects: RankedBarData | null;
	city_clients: RankedBarData | null;
	/** Active registrations whose client says it gets government money, by whose. Never added. */
	city_funding: RankedBarData | null;
	/** Sources about this subject that could not be had. */
	missing: AccessIssueRow[] | null;
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// flags.json
// ---------------------------------------------------------------------------

/** One rule, from export/signals.py. Chart block: its `headline` says how many raise it and how often it recurs. */
export interface SignalInfo extends ChartBlock {
	id: string;
	/** e.g. "Over plan". */
	label: string;
	measure: string;
	/** When it is raised, in words, with the threshold and who is tested. */
	rule: string;
	/** The everyday explanation, always shown with the signal. */
	ordinary_reason: string;
	/** The official page that reason rests on, where it is not the figures themselves. */
	reason_source?: Citation;
	/** What was particular about some of the years that raised it. They are counted all the same. */
	period_notes?: PeriodNote[];
	metric_label: string;
	metric_unit: 'percent' | 'points' | 'times' | 'count';
	/** Whether an initiative's own `metric` is its highest year or case, or covers all years tested. */
	metric_over: 'highest' | 'all years';
	/** Null when the signal has no dollars, such as missed targets. */
	amount_label: string | null;
	/** A second way to read the rule, e.g. "Counting advance notices as no competition". Null for one that has none. */
	other_reading: string | null;
	/** What the list opens on: most dollars, or most years. */
	order: 'amount' | 'years';
	/** Where the site shows what is tested, for bodies without a page in the explorer. `{level}` in the path is the government's. */
	section: { path: string; title: string } | null;
	/** How many raise it. Not a score: it depends on how much is published. */
	initiatives: number;
}

/** Why some years of a source stand out, from config.PERIOD_NOTES. */
export interface PeriodNote {
	/** As in SignalYear.fiscal_year. */
	years: string[];
	title: string;
	text: string;
	source?: Citation;
}

export interface SignalYear {
	/** When it occurred. */
	fiscal_year: string;
	/** Null when the measure belongs to single cases. */
	metric: number | null;
	amount: number | null;
	/** What the amount is measured against: the plan, or all contracts tested. */
	base_amount: number | null;
	count: number | null;
	base_count: number | null;
}

/** One contract, project, vendor or program behind a signal. */
export interface SignalCase {
	name: string;
	detail: string | null;
	metric: number | null;
	amount: number | null;
	original_amount: number | null;
	/** When the contract was signed, which may have been under another government. */
	award_year: string | null;
	years: { fiscal_year: string; amount: number | null }[];
}

export interface InitiativeSignal {
	/** SignalInfo.id */
	signal: string;
	/** Over every year tested, or the highest year or case. */
	metric: number;
	/** Added over the years listed. */
	amount: number | null;
	/** The same figures by SignalInfo.other_reading. Null when it changes nothing. */
	other: { metric: number; amount: number } | null;
	/** Oldest first. */
	years: SignalYear[];
	/** Largest first, 100 at most. */
	cases: SignalCase[];
	cases_total: number;
}

/** An organization, or one of its programs, with every signal that applies to it. */
export interface Initiative {
	/** e.g. "federal/133/equipment-support"; "federal" for the government as a whole. */
	id: string;
	level: Level;
	/** Its id in the explorer. Null when the name matches no organization in the spending data. */
	organization_id: string | null;
	organization: string;
	program: string | null;
	program_id: string | null;
	sector: SectorKey | null;
	signals: InitiativeSignal[];
}

/** How a year's records spread over the calendar. An even spread is 8.3% a month. */
export interface MonthProfileRow {
	/** 1 to 12. */
	month: number;
	month_name: string;
	federal_contract_count: number | null;
	federal_contract_value: number | null;
	toronto_contract_count: number | null;
	toronto_contract_value: number | null;
	/** Toronto staff purchasing cards. */
	toronto_card_value: number | null;
}

/** The twelve months of one kind of record, over complete years. */
export interface YearEndPanel {
	/** As read inside a sentence, e.g. "federal contracts". The site capitalizes it. */
	label: string;
	level: Level;
	/** 'value' where the source has no count of records; the site says so. */
	measure: 'count' | 'value';
	period_label: string;
	/** In fiscal-year order, so the year-end month is last. `share` is a fraction; they add up to 1. */
	months: { month_name: string; share: number }[];
}

export interface YearEndData extends ChartBlock {
	/** An even spread: 1/12. */
	even_share: number;
	panels: YearEndPanel[];
}

export interface FlagsData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	/** Signals that something raised, in the fixed order of the registry. */
	signals: SignalInfo[] | null;
	/** Largest single amount first. Signals can be about the same dollars, so they are never added. */
	initiatives: Initiative[] | null;
	/** Fiscal years marked on the site because no plan could foresee them. */
	marked_years: { label: string; years: string[] };
	year_end: YearEndData | null;
	/** Share of the yearly total in each calendar month. Twelve rows. */
	month_profile: TableData<MonthProfileRow> | null;
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// transportation.json
// ---------------------------------------------------------------------------

/** One year of the TTC's approved operating budget and what else changed that year. Changes are fractions of the year before; null when not known. */
export interface TransitBudgetYear {
	year: string;
	budget: number;
	budget_change: number | null;
	/** Consumer prices in Toronto. */
	prices_change: number | null;
	trips_change: number | null;
	/** What running it cost, from the yearly return: another count than the budget. */
	cost_change: number | null;
}

export interface CityContractRow {
	contract_date: IsoDate | null;
	/** The City division that awarded it. */
	organization: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `organization` is null. */
	organization_missing?: string;
	vendor: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `vendor` is null. */
	vendor_missing?: string;
	description: string | null;
	value: number | null;
	procurement_method: ProcurementMethod | null;
}

/** A published report that the site lists. What it found is only here once it has been read. */
export interface ReportRow {
	title: string;
	published: IsoDate | null;
	url: string;
	is_read: boolean;
}

export interface LateProjectRow {
	title: string | null;
	category: string | null;
	recipient: string | null;
	province: string | null;
	/** The newest date planned, which may have been moved during the work. */
	planned_end: IsoDate;
	actual_end: IsoDate;
	months_late: number;
	total_cost: number | null;
}

/** One of Ontario's larger transit services in the newest year, held against its own past and against the others. */
export interface TransitTestRow {
	municipality: string;
	trips: number;
	/** The part of the running cost that fares pay. */
	fare_share: number;
	/** Its average before the pandemic. Null where fewer than three of those years are filed. */
	fare_share_before: number | null;
	/** `fare_share_before` minus `fare_share`. Null with it. */
	fall: number | null;
	/** Whether the fall is past the signal's margin. Null with it. */
	below_past: boolean | null;
	/** Cost of a trip beyond what riders pay. */
	net_cost_per_trip: number;
	/** Whether that is in the highest quarter of the services. */
	above_peers: boolean;
}

export interface GasTaxRow {
	municipality: string;
	year: string;
	amount: number;
	/** Of all municipalities' gas tax money for transit in the year. */
	share: number;
	/** The year before. */
	prior_amount: number | null;
}

export interface TransitFundRow {
	recipient: string;
	province: string;
	/** For ten years together. */
	amount: number;
}

/** A row of transportation/community_building_fund.json. */
export interface FundRecipientRow {
	recipient: string;
	/** As published, e.g. "City" or "Regional Municipality". */
	kind: string | null;
	province: string;
	/** Of `amount`, e.g. "2026-27". */
	fiscal_year: string;
	amount: number | null;
	prior_amount: number | null;
	/** All years since `since`, a fiscal year such as "2005-06". */
	all_years: number;
	since: string;
}

export interface TransportationData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** The lead chart: the cost of one trip in two parts. Series keys: 'fares', 'rest'. */
	ttc_who_pays: StackedAreaData | null;
	/** Cost of running the TTC as a fraction of the last year before the pandemic. Series keys: 'published', 'constant' (after inflation). */
	ttc_cost_index: TimeSeriesData | null;
	/** Trips on the same scale and the same dates as ttc_cost_index, so that the two are drawn one above the other. */
	ttc_trips_index: TimeSeriesData | null;
	/** Cost left after fares, for each trip. Series keys: 'nominal', 'constant'. */
	ttc_net_cost: TimeSeriesData | null;
	/** Dollars per resident from each government. Series keys are Levels; 'toronto' also holds what the TTC earns besides fares. */
	ttc_running_funding: TimeSeriesData | null;
	/** The same for building. What the City paid itself is not published by service. */
	ttc_building_funding: TimeSeriesData | null;
	/** The part of the TTC's running cost that fares pay (series "toronto"), its "average" before the pandemic and the "middle" service's. Unit 'percent'. */
	ttc_against_past: TimeSeriesData | null;
	/** Cost left after fares for each trip, lowest first, in Ontario's larger transit services. */
	transit_compared: RankedBarData | null;
	/** Both transit signals applied to each of those services in the newest year. Lowest cost first. */
	transit_tests: TableData<TransitTestRow> | null;
	ttc_budget: TimeSeriesData | null;
	/** Newest year first. */
	ttc_budget_changes: TableData<TransitBudgetYear> | null;
	/** Building budget of each year, by the City's reason for the work. */
	ttc_capital: StackedAreaData | null;
	/** The newest ten-year building plan by kind of work. */
	ttc_projects: RankedBarData | null;
	/** People on Ontario's salary list. Series keys: 'listed', 'indexed'. */
	ttc_pay: TimeSeriesData | null;
	/** The signals the TTC raises, as on the closer-look page. Null when it raises none. */
	signals: SignalInfo[] | null;
	initiatives: Initiative[] | null;
	marked_years: { label: string; years: string[] };
	/** City contracts whose description names the TTC: the TTC's own are not published as data. */
	ttc_contracts: TableData<CityContractRow> | null;
	/** Reports of Toronto's auditor general about the TTC. Null until they are loaded. */
	ttc_audits: TableData<ReportRow> | null;
	/** For each GO and airport-train trip. Series keys: 'subsidy', 'fares'. */
	go_subsidy: TimeSeriesData | null;
	/** Trips by month. Series keys: 'ttc', 'metrolinx', 'canada'. Never added: Canada holds the other two. */
	trips_monthly: TimeSeriesData | null;
	/** Ontario Builds: the costliest transit projects with a published cost. */
	transit_projects: RankedBarData | null;
	/** Who spends each government's transport money. One block per government; never add them. */
	organizations: (RankedBarData & { level: Level })[] | null;
	/** Finished federal projects that ended a year or more after the planned date, as a share, by kind. */
	late_projects: RankedBarData | null;
	late_project_list: TableData<LateProjectRow> | null;
	/** Number of highway contracts by range of cost. */
	highways: RankedBarData | null;
	gas_tax: TableData<GasTaxRow> | null;
	/** Trips by year since 1985: the TTC's own count, then the City's yearly return. Series key 'trips'. */
	ttc_long_run: TimeSeriesData | null;
	/** One sum from both ends, never added. Series keys: 'set_aside' (by fiscal year), 'counted' (as the City's income, by calendar year). */
	city_fund: TimeSeriesData | null;
	/** Ontario's municipalities with most set aside by the Canada Community-Building Fund. An allocation, not spending. */
	fund_cities: RankedBarData | null;
	/** The Canada Public Transit Fund's steady part, ten years in one sum. */
	transit_fund: RankedBarData | null;
	transit_fund_list: TableData<TransitFundRow> | null;
	/** Rows in the file of that name in transportation/. Null when it is not there. */
	record_lists: Record<'community_building_fund', number | null>;
	differences: Difference[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// health.json
// ---------------------------------------------------------------------------

export interface HealthAgreementRow {
	fiscal_year: string;
	program: string | null;
	organization: string;
	amount: number;
}

export interface HealthProgramRow {
	program: string;
	organization: string;
	budget: number | null;
	/** Below zero for a bookkeeping entry. */
	actual: number | null;
	/** (actual - budget) / budget. Null without a budget above zero. */
	variance: number | null;
}

export interface HospitalRow {
	hospital: string;
	/** One for each of the table's `years`. Null where the corporation was not listed. */
	amounts: (number | null)[];
	/** From the first of the years to the newest. Null for one that merged, opened or was renamed. */
	change: number | null;
	/** The same for each Ontarian and after inflation. */
	real_change_per_person: number | null;
	/** Not listed under this name in both the first and the newest year. */
	renamed: boolean;
}

export interface HospitalTable extends TableData<HospitalRow> {
	headline: string | null;
	years: string[];
}

export interface CityHealthRow {
	service: string;
	cost: number;
	from_province: number | null;
	from_ottawa: number | null;
	fees: number | null;
	/** What grants and fees leave of the cost: property tax and other City money. 0 when they exceed it. */
	city: number;
}

export interface CityHealthData extends ChartBlock {
	fiscal_year: string;
	/** Largest cost first. */
	rows: CityHealthRow[];
}

export interface HealthData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** The lead chart: Ontario's health ministries. Series key 'health'. */
	spending: TimeSeriesData | null;
	/** The Canada Health Transfer to Ontario. Series keys: 'paid', 'expected' (years still to come). */
	transfer: TimeSeriesData | null;
	/** The transfer against health spending. Series key 'transfer'. */
	transfer_share: TimeSeriesData | null;
	/** Newest year first. */
	agreements: TableData<HealthAgreementRow> | null;
	/** Largest programs of the newest full year. Entries below zero are left out and named in a note. */
	program_spending: RankedBarData | null;
	programs_vs_plan: BudgetActualData | null;
	/** Every program, entries below zero too. */
	programs: TableData<HealthProgramRow> | null;
	largest_hospitals: RankedBarData | null;
	/** Largest first. */
	hospitals: HospitalTable | null;
	/** The books of hospitals and other health institutions together. Series keys: 'income', 'costs', 'pay'. Never add to spending. */
	institutions: TimeSeriesData | null;
	/** Nursing and residential care homes. Series keys: 'income', 'costs'. The two blocks cover the same dates. */
	care_private: TimeSeriesData | null;
	care_public: TimeSeriesData | null;
	/** Cost of the City of Toronto's health services. One series per service. */
	city_services: TimeSeriesData | null;
	city_funding: CityHealthData | null;
	/** Share of calls reached within the City's own time, most serious first. */
	ambulances: RankedBarData | null;
	/** The same share by year for the most urgent calls. Series keys: 'arrest', 'level_1', 'level_2'. */
	ambulance_trend: TimeSeriesData | null;
	/** Series keys: 'calls', 'transports'. */
	ambulance_calls: TimeSeriesData | null;
	/** Minutes within which nine of ten life-threatening calls were reached. Series key 'wait'. */
	ambulance_wait: TimeSeriesData | null;
	/** Series keys: 'over_65', 'over_80'. */
	older_people: TimeSeriesData | null;
	differences: Difference[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// infrastructure.json
// ---------------------------------------------------------------------------

/**
 * What one government's list holds. Never add governments together: they pay for the
 * same projects and count the cost differently.
 */
export interface ProjectTotalsRow {
	level: Level;
	projects: number;
	/** Projects that publish a cost; total_cost covers only these. */
	with_cost: number;
	total_cost: number | null;
	/** This government's own share. Null when it is not published. */
	government_contribution: number | null;
	/** Projects with a published location, which are the only ones a map can show. */
	located: number;
	located_share: number;
	/** Projects by status; the four add up to `projects`. */
	complete: number;
	under_construction: number;
	planning: number;
	other_status: number;
	/** Projects whose name and municipality are also on another government's list. */
	named_elsewhere: number;
	/** Rows in this government's list file, which keeps the costliest. */
	listed: number;
}
export interface ProjectTotalsData extends ChartBlock {
	/** Only governments with projects, in the usual order. */
	rows: ProjectTotalsRow[];
}

/** One government's 20 largest published costs. `note` tells same-named rows apart and says when a project is missing from the map. */
export interface ProjectRanking extends RankedBarData {
	level: Level;
}

export interface ProjectPoint {
	level: Level;
	title: string;
	category: string | null;
	municipality: string | null;
	status: string | null;
	/** WGS84. */
	latitude: number;
	longitude: number;
	total_cost: number | null;
}
export interface ProjectMapData extends ChartBlock {
	/**
	 * Only projects with a location; empty when no list publishes any. Largest total_cost first
	 * within a government. Up to 6,000, shared evenly by the governments that have locations.
	 */
	rows: ProjectPoint[];
}

export interface InfrastructureData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** One per government with published costs, in the usual order. */
	top_projects: ProjectRanking[] | null;
	project_totals: ProjectTotalsData | null;
	project_map: ProjectMapData | null;
	/** Toronto's approved capital plan by ward. `apart` is the part not tied to a ward. */
	ward_capital: RankedBarData | null;
	notes: DataNote[];
}

/** One row of a government's list, from core.infrastructure_projects. */
export interface ProjectRow {
	project_id: string | null;
	title: string;
	category: string | null;
	municipality: string | null;
	/** Two-letter code. Null when the list covers one province. */
	province: string | null;
	/** Who receives the money. */
	recipient: string | null;
	status: string | null;
	start_date: IsoDate | null;
	end_date: IsoDate | null;
	total_cost: number | null;
	/** This government's own share. */
	government_contribution: number | null;
}

/** infrastructure/<level>.json */
export interface ProjectListData {
	meta: PageMeta;
	/** Largest total_cost first. Up to 5,000 rows. */
	projects: TableData<ProjectRow>;
}

// ---------------------------------------------------------------------------
// governments.json
// ---------------------------------------------------------------------------

/** Who governed from one date to another: one row per leader and term. */
export interface Government {
	/** Null while the office was vacant. */
	leader: string | null;
	/** e.g. "Prime Minister". */
	leader_title: string;
	/** Everyday name. Null for Toronto, which has no parties. */
	party: string | null;
	/** Parliament number or council term. */
	term: string | null;
	is_majority: boolean | null;
	start_date: IsoDate;
	/** Null: still in office. */
	end_date: IsoDate | null;
	note: string | null;
}
/** A span of years named above a line, because figures in it are out of the ordinary. Not an explanation of them. */
export interface MarkedYears {
	/** e.g. "Pandemic years". */
	label: string;
	start_date: IsoDate;
	/** Last day of the last of those fiscal years. */
	end_date: IsoDate;
}
export interface GovernmentsData {
	meta: PageMeta;
	/** `bands`: oldest first within each government. */
	levels: { level: Level; bands: (Government & { source_url: string | null })[] | null; marked: MarkedYears[] }[];
	cautions: string[];
}

// ---------------------------------------------------------------------------
// explore.json and explore/
// ---------------------------------------------------------------------------

export interface ExploreData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	/** Governments that can be explored, in the usual order. */
	levels: { level: Level; amount_label: string; first_year: string; last_year: string; headline: string | null }[] | null;
	notes: DataNote[];
}

/**
 * Change from the year before with inflation taken out, a fraction. When null, the status says why:
 * first_year (no earlier data), new (no figure the year before), not_comparable (the source or
 * the organization changed what it counts).
 */
export interface RealChange {
	change_real: number | null;
	change_status: 'ok' | 'first_year' | 'new' | 'not_comparable';
}

/** Planned or approved money beside actual spending, both counted the same way. */
export interface PlanGap {
	measure: 'authority' | 'budget' | 'planned';
	plan: number;
	actual: number;
	/** actual - plan */
	gap: number;
	/** gap / plan */
	gap_share: number | null;
}

/** One part of the step above it. The parts add up to the whole. */
export interface ExploreNode extends RealChange {
	/** Unique among its siblings. "not-broken-down" is the rest that the source does not split. */
	id: string;
	name: string;
	sector: SectorKey | null;
	/** Can be below zero, for revenue netted against spending. */
	amount: number;
	/** Of the step above. */
	share: number | null;
	plan: PlanGap | null;
}

export interface Minister {
	name: string;
	party: string | null;
	title: string | null;
	/** department: the minister of it. portfolio: it reports to Parliament through this minister. */
	link: 'department' | 'portfolio';
	start_date: IsoDate;
	end_date: IsoDate | null;
}

export type ExploreStep = 'sector' | 'organization' | 'program' | 'category' | 'records';

export interface ExploreYearSummary extends RealChange {
	fiscal_year: string;
	start_date: IsoDate;
	end_date: IsoDate;
	amount: number;
	/** In office at any time in the year, with the days each held it. */
	governments: (Government & { days_in_year: number })[];
}

/** explore/<level>/index.json */
export interface ExploreLevelData {
	meta: PageMeta;
	level: Level;
	/** e.g. "Spending" or "Approved budget". */
	amount_label: string;
	measure: 'actual' | 'budget';
	real_base_year: number | null;
	/** `source` is null for records, whose kinds have their own. */
	steps: { key: ExploreStep; number: number; label: string; years: string[]; source: SourceRef | null }[];
	/**
	 * `by` is set for payments that have files of their own, with every year, program and largest
	 * payees: see ExplorePayeesData. It names what they are sorted by, e.g. "type of service".
	 */
	record_kinds: { key: string; label: string; note: string; source: SourceRef; by: string | null }[];
	plan_sources: { key: string; label: string; source: SourceRef }[];
	/** Where staff figures come from. Null when the government publishes none by organization. */
	staff_source: SourceRef | null;
	/** What this government does not publish, said where a reader would look for it. */
	missing: { step: ExploreStep | 'plan' | 'minister' | 'staff'; text: string }[];
	/** Oldest first. `money_items` counts the year's bills and motions on public money. */
	years: (ExploreYearSummary & { money_items: number })[] | null;
	/** Largest first. */
	organizations:
		| {
				id: string;
				name: string;
				sector: SectorKey;
				first_year: string;
				last_year: string;
				last_amount: number;
				former_names: string[];
		  }[]
		| null;
	/** Accounts that count differently, shown on their own. */
	separate_measures: { key: string; label: string; why: string; source: SourceRef }[];
}

/** explore/<level>/years/<year>.json: steps 1 and 2. */
export interface ExploreYearData extends ExploreYearSummary {
	meta: PageMeta;
	level: Level;
	headline: string | null;
	/** The year's total under each way of counting it. Null when there is no other. */
	difference: Difference | null;
	/** Largest first. `headline` is about the organizations in the sector. */
	sectors: (ExploreNode & { headline: string | null; difference: Difference | null })[];
	/** One row per organization and sector: an organization can serve several. `share` is of the sector. */
	organizations: (ExploreNode & { organization_amount: number; ministers: Minister[] })[];
}

export interface ExploreRecord {
	date: IsoDate | null;
	/** Vendor, recipient, payee or project. */
	name: string | null;
	/** Why there is no name, in words, e.g. "Name withheld by the publisher". Only where `name` is null. */
	name_missing?: string;
	description: string | null;
	amount: number | null;
	/** Value at award, for contracts that publish it. */
	original_amount: number | null;
	end_date: IsoDate | null;
	/** How it was awarded, the program, or the type of payment. */
	detail: string | null;
	/** The publisher's id. */
	reference: string | null;
	/** Id of a record that may be the same one, listed twice: see PossibleDuplicateRow. Left out for the others. */
	possible_duplicate_of?: string;
}

export interface ExploreOrganizationYear extends RealChange {
	fiscal_year: string;
	/** Its name in that year. */
	name: string;
	amount: number;
	plan: PlanGap | null;
	ministers: Minister[];
	programs_headline: string | null;
	/** Add up to `amount`. Empty when not published for the year. */
	programs: ExploreNode[];
	categories_headline: string | null;
	/** The same amount by type of spending. */
	categories: ExploreNode[];
	/** What each program was spent on: [index in programs, index in categories, dollars, share of the program, real change]. */
	program_categories: [number, number, number, number | null, number | null][];
	/** Plans of a source that names its programs differently, so they fit no node. */
	other_plans: (PlanGap & { name: string; source: string })[];
	/** A different measure: never part of `amount`. The largest of `total_count` are in `rows`, which is empty for a kind with `by`. */
	records: { kind: string; total_count: number; total_amount: number | null; rows: ExploreRecord[] }[];
}

/** Staff in full-time equivalents: two people who each work half the time are one. */
export interface ExploreStaff {
	/** Series "actual" and "planned". */
	people: TimeSeriesData;
	/** Personnel spending divided by full-time equivalents, as published dollars, for every year with both. */
	cost: TimeSeriesData | null;
	/** Which years of `cost` are unusually high or rest on few staff, why, and which have no staff to divide by. Null when none. */
	cost_note: string | null;
}

/** One payment program, or type of service, in one year. */
export interface ExplorePayeeProgram {
	/** Place in the kind's `programs`. */
	program: number;
	amount: number;
	/** The part of `amount` paid to payees too small to be named. Null when the source has no such line. */
	unnamed: number | null;
	/** The parts paid to no name: [reason, dollars], with the reason a key of the file's `not_named_labels`. Absent when there is none. */
	not_named?: [string, number][];
	/** Named payees. */
	payee_count: number;
	/** The largest named payees: [place in the file's `payees`, dollars]. */
	payees: [number, number][];
}

export interface ExplorePayeeYear extends RealChange {
	fiscal_year: string;
	amount: number;
	unnamed: number;
	/** Different named payees, in any program. */
	payee_count: number;
	headline: string | null;
	/** Largest first; they add up to `amount`. */
	programs: ExplorePayeeProgram[];
}

/**
 * explore/<level>/payees/<id>.json: who an organization paid. The payment programs are the
 * payment list's own, and match no program in the steps. Years go back further than the steps do.
 */
export interface ExplorePayeesData {
	meta: PageMeta;
	level: Level;
	id: string;
	name: string;
	/** Every payee named in the file. */
	payees: string[];
	/** Each reason in the file why a payee has no name, in words. Absent when all have one. */
	not_named_labels?: Record<string, string>;
	/** In the order of record_kinds in index.json. */
	kinds: {
		key: string;
		/** What was paid each year. */
		trend: TimeSeriesData;
		programs: { id: string; name: string }[];
		/** Oldest first. */
		years: ExplorePayeeYear[];
	}[];
}

/** explore/<level>/organizations/<id>.json: steps 3 to 5 for every year. */
export interface ExploreOrganizationData {
	meta: PageMeta;
	level: Level;
	id: string;
	/** Newest name. */
	name: string;
	/** Institutional form, federal only. */
	kind: string | null;
	/** Every published name, oldest first. */
	names: { name: string; first_year: string; last_year: string }[];
	/** Organizations merged or split to make this one. */
	formed_from: { id: string; name: string }[];
	/** Years whose change is not shown, and why. */
	not_comparable: { fiscal_year: string; note: string | null }[];
	/** Kinds of record with a list in explore/<level>/payees/<id>.json. Empty when there is no such file. */
	payee_kinds: string[];
	/** Null when none is published. */
	staff: ExploreStaff | null;
	/** Signals on the organization (program_id null) and on its programs. `id` is Initiative.id. */
	signals: { id: string; program_id: string | null; signal: string; label: string; amount: number | null; years: string[] }[];
	/** Oldest first. */
	years: ExploreOrganizationYear[];
}

/** explore/<level>/separate/<key>.json */
export interface ExploreSeparateData {
	meta: PageMeta;
	level: Level;
	label: string;
	/** Why it is apart from the steps. */
	why: string;
	source: SourceRef;
	years: (RealChange & { fiscal_year: string; amount: number; nodes: ExploreNode[] })[] | null;
}

// ---------------------------------------------------------------------------
// votes.json and votes/
// ---------------------------------------------------------------------------

/** Ballots on the votes that decided a measure, added up by party. */
export interface PartyVotesData extends ChartBlock {
	/** Deciding votes whose ballots are known. */
	votes: number;
	/** Most ballots first. `other` is paired, absent or abstained. A council without parties is one row. */
	rows: { party: string; yes: number; no: number; other: number }[];
}

export interface VotePeriod {
	/** A fiscal year, a council term, or "unstated". */
	key: string;
	label: string;
	/** Fiscal years of its measures. */
	years: string[];
	/** Places in VotesLevelData.items. */
	items: number[];
	votes: number;
	/** Votes on the measure itself, not on an amendment or procedure. */
	deciding: number;
	deciding_with_ballots: number;
	/** Null when no ballots are known. */
	by_party: PartyVotesData | null;
}

export interface VotesData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	stats: Stat[];
	/** Newest period first. */
	levels: { level: Level; periods: VotePeriod[]; cautions: string[] }[] | null;
	notes: DataNote[];
}

/** A bill, motion or council item that raises or spends money. */
export interface MoneyItem {
	id: string;
	session: string | null;
	number: string | null;
	title: string | null;
	kind: string;
	fiscal_year: string | null;
	/** How the year is known: stated in the title, or worked out from a date. */
	fiscal_year_basis: string | null;
	status: string | null;
	/** Who brought in a bill. Null for motions and council items, and where it is not published. */
	sponsor: string | null;
	introduced_date: IsoDate | null;
	latest_date: IsoDate | null;
	/** Places in VotesLevelData.votes. */
	votes: number[];
}

export interface MoneyVote {
	id: string;
	item_id: string;
	/** The day, or the first day of the meeting where only that is known. */
	date: IsoDate | null;
	/** Last day of that meeting. Left out when `date` is the day itself. */
	date_to?: IsoDate;
	/** First and last day of the meeting that probably voted, for a vote without a date. Always shown as likely. */
	likely_date?: IsoDate;
	likely_date_to?: IsoDate;
	subject: string;
	stage: string;
	/** True when a yes is a vote for the measure itself. */
	decides: boolean;
	result: string | null;
	yeas: number | null;
	nays: number | null;
	url: string | null;
	/** Null when only the totals are known. */
	parties: { party: string; yes: number; no: number; paired: number; absent: number; other: number }[] | null;
}

/** votes/<level>.json */
export interface VotesLevelData {
	meta: PageMeta;
	level: Level;
	kinds: { kind: string; description: string }[];
	items: MoneyItem[];
	votes: MoneyVote[];
	/**
	 * By name. `parties` is empty where members belong to none. `ballots` has one letter per entry of `votes`: y yes, n no, p paired, a absent,
	 * o other, "." no ballot recorded.
	 */
	members: { name: string; parties: string[]; districts: string[]; ballots: string }[];
	cautions: string[];
	sources: SourceRef[];
}

// ---------------------------------------------------------------------------
// ridings.json
// ---------------------------------------------------------------------------

export interface RidingCoverageYear {
	fiscal_year: string;
	/** False while grants of the year are still being published. */
	complete: boolean;
	grants: number;
	value: number;
	/** Grants whose riding is stated and was held by a member that day. */
	linked: number;
	linked_value: number;
	/** linked / grants */
	linked_share: number;
	no_riding_stated: number;
}

export interface Riding {
	id: string;
	name: string;
	province: string | null;
	/** Who held it, oldest first. */
	members: { name: string; party: string | null; start_date: IsoDate; end_date: IsoDate | null }[];
	/** One row per year and member. `member` is a place in `members`. */
	years: {
		fiscal_year: string;
		member: number;
		grants: number;
		value: number;
		largest_recipient: string | null;
		largest_value: number | null;
	}[];
}

export interface RidingsData {
	meta: PageMeta;
	answer: string | null;
	/** How the figures in `answer` are counted. Null when it states no dollars. */
	answer_counted: Counted | null;
	/** Oldest first. */
	years: RidingCoverageYear[] | null;
	coverage: (ChartBlock & { rows: { fiscal_year: string; linked: number; no_riding_stated: number; not_matched: number }[] }) | null;
	/** By name, never by amount. */
	ridings: Riding[] | null;
	sources: SourceRef[];
	notes: DataNote[];
}

// ---------------------------------------------------------------------------
// about.json
// ---------------------------------------------------------------------------

/** One row per loaded source; from core.load_log plus sources.yaml. */
export interface SourceRow {
	/** Loader name, matching the `source` column in the core tables. */
	source: string;
	name: string;
	/** Null for a cross-level source such as StatCan. */
	level: Level | null;
	/** Core table it fills, e.g. "spending". */
	core_table: string;
	/** What that table holds, in words. */
	holds: string;
	granularity: string;
	/** LicenceRow.name. Null when no one publisher's terms cover it. */
	licence: string | null;
	/** The words its licence asks for, filled in for this source. */
	attribution: string | null;
	row_count: number | null;
	/** How it counts money: Basis.label. Null for a source of no dollars. */
	counted_as: string | null;
	/** As SourceRef.covers. */
	covers: string | null;
	/** Newest period covered. */
	data_through: IsoDate | null;
	/** Records dated after they were loaded: typing errors or agreements signed ahead. Left out of data_through. */
	dated_ahead: number;
	/** When we last loaded it (date only). */
	loaded_at: IsoDate | null;
	caveat: string | null;
	url: string;
}

/** The terms of one licence, in short. From LICENCES in export/sources.py. */
export interface LicenceRow {
	name: string;
	/** The publisher's page of terms, or the page that names the licence when there is none. */
	url: string;
	conditions: string;
	/** The words the publisher asks for, or null when it prescribes none. */
	attribution: string | null;
	/** False when only a search engine's extract of the terms was seen. */
	read: boolean;
	checked: IsoDate;
}

/** A source we want but cannot fully fetch. From ACCESS_LOG.md. */
export interface AccessIssueRow {
	source: string;
	level: string;
	status: string;
	reason: string;
	checked: IsoDate | null;
}

/** Data that is not on the site because its publisher has not agreed yet. From CONSENT_NEEDED in export/sources.py. */
export interface HeldRow {
	name: string;
	publisher: string;
	level: Level;
	/** What the consent has to allow. */
	needs: string;
	/** The publisher's terms of use. */
	terms_url: string;
}

/** A publisher's written consent. From consents.yaml. */
export interface ConsentRow {
	publisher: string;
	date: IsoDate;
	/** An office or a role. */
	given_by: string;
	/** What it allows. */
	covers: string;
	/** Where it can be read, or null when it is not online. */
	url: string | null;
}

/** Every way one government's money is counted, with the newest amount of each. */
export interface CountingGroup {
	/** Null for all governments together. */
	level: Level | null;
	/** Its whole spending. The first is the one behind its headline total. */
	ways: CountedRow[];
	/** Money that is not a year's spending, such as contracts signed. */
	other_measures: CountedRow[];
}

export interface AboutData {
	meta: PageMeta;
	/** The explainer that every "why these differ" note links to. */
	counting: CountingGroup[] | null;
	/** Sorted by level, then name. */
	sources: SourceRow[] | null;
	/** The terms of every licence named in `sources`. */
	licences: LicenceRow[] | null;
	/** Names of sources only: no figure comes from them. */
	held: HeldRow[] | null;
	consents: ConsentRow[] | null;
	unavailable: AccessIssueRow[] | null;
}

// ---------------------------------------------------------------------------
// index.json, the catalogue for programs
// ---------------------------------------------------------------------------

/** One source of a data file. */
export interface CatalogueSource {
	/** SourceRow.source. Null when the block names the source another way than the About page. */
	key: string | null;
	name: string;
	url: string;
	/** LicenceRow.name, in `CatalogueData.licences`. Null when none is recorded here: see the publisher's page. */
	licence: string | null;
	/** As SourceRef.covers: the years of the source, which can be more than the file shows. */
	covers: string | null;
	/** Newest day covered. Later than today for a budget or a plan. */
	data_through: IsoDate | null;
	/** Every way the file counts this source's money: Basis.label. [] when it shows no dollars from it. */
	counted_as: string[];
}

/** One data file, or a family of files of one shape. Paths start at `CatalogueData.site`. */
export interface CatalogueFile {
	/** e.g. "/data/overview.json", or "/data/explore/{level}/years/{year}.json" for a family. */
	path: string;
	title: string;
	about: string;
	/** Page that shows it. Null when no single page does. */
	page: string | null;
	/** Markdown summary of that page. */
	summary: string | null;
	/** The page's own file only: its sections, where the summary is too long for one file and lists these. [] otherwise. */
	summary_parts: { title: string; path: string }[];
	/** JSON Schema of the contents. */
	schema: string;
	/** Each {name} in `path`, and where its values are. [] for a single file. */
	names: { name: string; values: string }[];
	/** Governments covered. */
	levels: Level[];
	/** Newest day any source covers, up to the day the data was loaded. Null when no source is named. */
	data_through: IsoDate | null;
	sources: CatalogueSource[];
	/** Files that exist, their size together, and the largest one. */
	files: number;
	bytes: number;
	largest_bytes: number;
}

/** Every other file under data/, made by export/access.py. Not read by the site's pages. */
export interface CatalogueData {
	meta: PageMeta;
	name: string;
	about: string;
	/** Address that every path starts from. */
	site: string;
	repository: string;
	/** What anyone who repeats a figure has to keep. */
	rules: string[];
	/** The terms of every licence named by a source of a file. */
	licences: LicenceRow[];
	files: CatalogueFile[];
}

// ---------------------------------------------------------------------------
// File name to type
// ---------------------------------------------------------------------------

/**
 * Every data file. A key is a path under web/static/data/ without ".json"; each * stands for
 * one name, such as a government or a year. The first group are pages and are embedded in
 * them (`loadPage`); the site fetches the rest when a reader gets to them (`loadFile`).
 */
export interface PageDataMap {
	overview: OverviewData;
	federal: LevelPageData;
	ontario: LevelPageData;
	toronto: LevelPageData;
	federal_finances: FinancesPageData;
	ontario_finances: FinancesPageData;
	toronto_finances: FinancesPageData;
	explore: ExploreData;
	sectors: SectorsData;
	contracts: ContractsData;
	infrastructure: InfrastructureData;
	transportation: TransportationData;
	health: HealthData;
	flags: FlagsData;
	politicians: PoliticiansData;
	politics_money: PoliticsMoneyData;
	votes: VotesData;
	ridings: RidingsData;
	about: AboutData;
}
export type PageName = keyof PageDataMap;

export interface FileDataMap {
	index: CatalogueData;
	governments: GovernmentsData;
	'contracts/possible_duplicates': ListFile<PossibleDuplicateRow>;
	'infrastructure/*': ProjectListData;
	'federal_finances/written_off': ListFile<WrittenOffRow>;
	'federal_finances/losses': ListFile<LossRow>;
	'federal_finances/tax_measures': ListFile<TaxMeasureRow>;
	'federal_finances/crown_corporations': ListFile<CrownCorporationRow>;
	'ontario/school_boards': ListFile<SchoolBoardRow>;
	'politicians/attendance': ListFile<AttendanceRow>;
	'politicians/largest_purchases': ListFile<LargestPurchaseRow>;
	'politicians/senate_contracts': ListFile<SenateContractRow>;
	'politicians/trips': ListFile<TripRow>;
	'politicians/ontario_ministries': ListFile<MinistryClaimsRow>;
	'politicians/ontario_ministers': ListFile<MinisterClaimsRow>;
	'politicians/members/*': MemberFileData;
	'politics_money/ridings': ListFile<RidingContributionsRow>;
	'politics_money/city_candidates': ListFile<CityCandidateRow>;
	'politics_money/city_clients': ListFile<CityClientRow>;
	'transportation/community_building_fund': ListFile<FundRecipientRow>;
	'votes/*': VotesLevelData;
	'explore/*/index': ExploreLevelData;
	'explore/*/years/*': ExploreYearData;
	'explore/*/organizations/*': ExploreOrganizationData;
	'explore/*/payees/*': ExplorePayeesData;
	'explore/*/separate/*': ExploreSeparateData;
}
