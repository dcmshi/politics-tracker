/**
 * THE DATA CONTRACT between the Python export step and this website.
 *
 * The export step writes one JSON file per page to `web/static/data/<page>.json`.
 * `PageDataMap` at the bottom of this file maps each file name to its type.
 *
 * Rules that apply everywhere
 * ---------------------------
 * - Field names are snake_case, matching the DuckDB columns in ingest/schema.sql.
 * - Dollars are raw Canadian dollars as JSON numbers: 1250000, never 1.25 or "1.25M".
 * - Percentages and shares are fractions: 0.125 means 12.5%.
 * - Dates are ISO strings, 'YYYY-MM-DD'. Timestamps are ISO 8601 UTC.
 * - An unknown value is `null`. Never 0, "", "N/A" or NaN (NaN is not valid JSON;
 *   use json.dump(..., allow_nan=False)).
 * - Every block (chart, table, map) typed `| null` may be null when its data is not
 *   loaded yet. The page then shows "data not loaded yet" for that block only.
 *   The key itself must still be present.
 * - Arrays are already sorted as described on each type. Dates ascend.
 * - Keep each file under about 2 MB: it is embedded in the page's HTML. Pre-aggregate,
 *   and cut long tables to the top rows, putting the full count in `total_rows`.
 * - Titles and explanations live in the pages; the files carry only data, sources
 *   and caveats.
 */

export type IsoDate = string;
export type IsoDateTime = string;

export type Level = 'federal' | 'ontario' | 'toronto';
export type Grain = 'month' | 'quarter' | 'year';

/** cad: raw dollars. percent: a fraction, 0.125 = 12.5%. count: a plain number. */
export type Unit = 'cad' | 'percent' | 'count';

/**
 * Common sector list, following the ten StatCan CCOFOG divisions, plus `other`
 * for money that has not been mapped. These are the values expected in
 * core.sector_map.sector. Another key still displays, in a neutral colour.
 */
export type SectorKey =
	| 'health'
	| 'education'
	| 'social_protection'
	| 'economic_affairs' // includes transport and transit
	| 'general_public_services' // includes public debt interest
	| 'public_order_safety'
	| 'defence'
	| 'housing_community'
	| 'environment'
	| 'recreation_culture'
	| 'other';

// ---------------------------------------------------------------------------
// Shared pieces
// ---------------------------------------------------------------------------

/** Shown under every chart. */
export interface SourceRef {
	/** Publisher and dataset, e.g. "Statistics Canada, table 10-10-0133". */
	name: string;
	/** Public page a reader can open to check the figure. */
	url: string;
	/** Date of the newest data in the block, or of the download if that is all we know. */
	as_of: IsoDate | null;
	/** One or two plain sentences on limits or method. Null if there are none. */
	caveat: string | null;
}

export interface PageMeta {
	/** Raise only on a breaking change to this file. */
	schema_version: 1;
	generated_at: IsoDateTime;
	/** True only in web/static/data/sample/. The export step always writes false. */
	is_sample: boolean;
}

/** Fields every block has. */
interface Block {
	/** At least one. */
	sources: SourceRef[];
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
	/** Short, e.g. "Election" or "New mayor". */
	label: string;
	kind: 'election' | 'government_change' | 'policy' | 'other';
}

/** Lines over time. At most 8 series. */
export interface TimeSeriesData extends Block {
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
	/**
	 * Extra markers. General elections are already built into the site
	 * (src/lib/data/events.ts), so this is usually [].
	 */
	events: EventMarker[];
}

/**
 * Parts of a whole over time, in raw dollars; the site computes shares.
 * All series must cover the same dates. Values must be >= 0.
 * More than 8 series: the smallest are folded into "Other" by the site.
 */
export interface StackedAreaData extends Block {
	grain: Grain;
	series: Series[];
}

export interface BudgetActualRow {
	/** Ministry, department or program name. */
	label: string;
	budget: number;
	actual: number;
}

/** One fiscal year. Rows descend by budget; about 15 at most. */
export interface BudgetActualData extends Block {
	/** As published, e.g. "2024-25". */
	fiscal_year: string;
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
export interface SankeyData extends Block {
	fiscal_year: string;
	nodes: SankeyNode[];
	links: SankeyLink[];
}

export interface TreemapNode {
	label: string;
	/** Raw dollars, > 0. For a parent, the sum of its children. */
	value: number;
	/** Sets the colour of a top-level node; null for neutral. Ignored on children. */
	sector: SectorKey | null;
	/** One level of children at most; [] for none. */
	children: TreemapNode[];
}

export interface TreemapData extends Block {
	fiscal_year: string;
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

/** Rows descend by value; about 15 at most. */
export interface RankedBarData extends Block {
	unit: Unit;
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
	/** Four to six. */
	stats: Stat[];
	/** Federal expenses and revenue. Series keys: 'expenses', 'revenue'. Grain 'month'. */
	federal_monthly: TimeSeriesData | null;
	/** One series per Level (keys are Levels). Grain 'year'. Total spending. */
	spending_by_level: TimeSeriesData | null;
	/** Federal to Ontario to Toronto transfers, then out to sectors. */
	money_flow: SankeyData | null;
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
}

export interface LevelPageData {
	meta: PageMeta;
	level: Level;
	stats: Stat[];
	/** Total spending at the finest grain published: month (federal), quarter (Ontario), year (Toronto). */
	spending_timeline: TimeSeriesData | null;
	/** One series per sector (keys are SectorKeys). Grain 'year'. */
	sector_spending: TimeSeriesData | null;
	/** Same sectors, for the share-of-total chart. */
	sector_share: StackedAreaData | null;
	/** Latest complete fiscal year. */
	budget_vs_actual: BudgetActualData | null;
	/** Ministries or divisions, with their largest programs as children. */
	organizations: TreemapData | null;
	/** Latest complete fiscal year. Up to 2,000 rows, largest actual first. */
	programs: TableData<ProgramRow> | null;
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
	/** Dollars per resident of that jurisdiction. */
	federal_per_capita: number | null;
	ontario_per_capita: number | null;
	toronto_per_capita: number | null;
}

export interface SectorsData {
	meta: PageMeta;
	/** Largest sector first. */
	comparisons: SectorComparison[] | null;
	/** Year the table covers, e.g. "2024-25 (Toronto: 2024)". */
	period_label: string;
	table: TableData<SectorLevelRow> | null;
}

// ---------------------------------------------------------------------------
// contracts.json (contracts and grants)
// ---------------------------------------------------------------------------

export type ProcurementMethod = 'competitive' | 'non_competitive' | 'unknown';

/** From core.contracts. */
export interface ContractRow {
	level: Level;
	contract_id: string | null;
	organization: string | null;
	vendor: string | null;
	description: string | null;
	contract_date: IsoDate | null;
	/** Current total value, after amendments. */
	value: number | null;
	original_value: number | null;
	procurement_method: ProcurementMethod;
	number_of_bids: number | null;
}

/** From core.grants. */
export interface GrantRow {
	level: Level;
	grant_id: string | null;
	organization: string | null;
	program: string | null;
	recipient: string | null;
	recipient_province: string | null;
	agreement_date: IsoDate | null;
	value: number | null;
}

export interface ContractsData {
	meta: PageMeta;
	stats: Stat[];
	/**
	 * Non-competitive share of contract value, one series per Level. Unit 'percent',
	 * grain 'year' or 'quarter'. Leave 'unknown' methods out of the denominator and
	 * say in the caveat how much was unknown.
	 */
	non_competitive_share: TimeSeriesData | null;
	/** Contract value by method. Series keys are ProcurementMethods. */
	value_by_method: StackedAreaData | null;
	/** By total contract value. */
	top_vendors: RankedBarData | null;
	/** By total grant value. */
	top_recipients: RankedBarData | null;
	/** Up to 2,000 rows, largest value first. */
	contracts: TableData<ContractRow> | null;
	/** Up to 2,000 rows, largest value first. */
	grants: TableData<GrantRow> | null;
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
}

export interface VoteRow {
	level: Level;
	vote_id: string;
	vote_date: IsoDate | null;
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
	/** Votes they could have taken part in. */
	eligible_votes: number;
	/** Fraction of eligible votes with a recorded yes or no. */
	participation: number | null;
	/** Fraction of cast votes that matched their party's majority. Null for Toronto. */
	party_agreement: number | null;
	/** Yes votes on spending measures. */
	spending_yes: number;
	/** No votes on spending measures. */
	spending_no: number;
}

export interface PoliticiansData {
	meta: PageMeta;
	stats: Stat[];
	/**
	 * Expenses of all members, by category. Series keys: 'staff_salaries', 'travel',
	 * 'hospitality', 'contracts', 'other'. Grain 'quarter'.
	 */
	expenses_over_time: StackedAreaData | null;
	/** Every sitting member, highest total_expenses first. */
	people: TableData<PersonRow> | null;
	/** Newest first, up to 1,000 rows. */
	votes: TableData<VoteRow> | null;
	scorecards: TableData<ScorecardRow> | null;
}

// ---------------------------------------------------------------------------
// flags.json
// ---------------------------------------------------------------------------

export type FlagKind =
	| 'lapsed_budget' // spent well under budget
	| 'overspent_budget'
	| 'capital_delay' // announced versus delivered capital
	| 'sole_source' // high share of non-competitive contracts
	| 'contract_growth' // value rose a lot after award
	| 'vendor_concentration'
	| 'consultant_reliance'
	| 'year_end_spike'
	| 'missed_target'
	| 'audit_finding';

export interface FlagRow {
	flag_id: string;
	kind: FlagKind;
	level: Level;
	organization: string;
	/** What was flagged: a program, vendor or contract. */
	subject: string | null;
	/** e.g. "2024-25". */
	period_label: string;
	/** The measure that set the flag, in metric_unit. */
	metric_value: number | null;
	metric_unit: Unit;
	/** The level at which this kind of flag is raised, in the same unit. Null for audit findings. */
	threshold: number | null;
	/** Dollars involved. */
	amount: number | null;
	/** One neutral sentence saying what was measured. No judgement about cause. */
	explanation: string;
	/** Record or report behind the flag. */
	url: string | null;
}

export interface FlagsData {
	meta: PageMeta;
	/** One row per FlagKind. Unit 'count'. */
	counts_by_kind: RankedBarData | null;
	/** Non-competitive share of contract value by organization. Unit 'percent'. */
	sole_source_by_organization: RankedBarData | null;
	/** Contract value signed per month. Shows year-end spikes. One series per Level. */
	monthly_contract_value: TimeSeriesData | null;
	/** Largest amount first, up to 2,000 rows. */
	flags: TableData<FlagRow> | null;
}

// ---------------------------------------------------------------------------
// infrastructure.json
// ---------------------------------------------------------------------------

/** From core.infrastructure_projects. */
export interface ProjectRow {
	level: Level;
	project_id: string | null;
	title: string;
	category: string | null;
	municipality: string | null;
	/** WGS84. Null leaves the project off the map but in the table. */
	latitude: number | null;
	longitude: number | null;
	status: string | null;
	start_date: IsoDate | null;
	end_date: IsoDate | null;
	total_cost: number | null;
	/** This level's own share. */
	government_contribution: number | null;
}

export interface AreaValue {
	/** Matches properties.code in the boundary file: Toronto wards are '01' to '25'. */
	code: string;
	name: string;
	value: number | null;
}

/** Shaded areas. The site bundles the boundary file, so only values are needed. */
export interface AreaMapData extends Block {
	/** toronto_wards: the 25-ward model in force since December 2018. */
	geography: 'toronto_wards';
	unit: Unit;
	/** e.g. "2026-2035 capital plan". */
	period_label: string;
	areas: AreaValue[];
}

export interface InfrastructureData {
	meta: PageMeta;
	stats: Stat[];
	/** Largest total_cost first. Up to 5,000 rows. */
	projects: TableData<ProjectRow> | null;
	/** Approved capital plan by ward. */
	ward_capital: AreaMapData | null;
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
	granularity: string;
	licence: string | null;
	row_count: number | null;
	/** Newest period covered. */
	data_through: IsoDate | null;
	/** When we last loaded it (date only). */
	loaded_at: IsoDate | null;
	caveat: string | null;
	url: string;
}

export interface AboutData {
	meta: PageMeta;
	/** Sorted by level, then name. */
	sources: SourceRow[] | null;
}

// ---------------------------------------------------------------------------
// File name to type
// ---------------------------------------------------------------------------

/** Each key is a file: `overview` is web/static/data/overview.json. */
export interface PageDataMap {
	overview: OverviewData;
	federal: LevelPageData;
	ontario: LevelPageData;
	toronto: LevelPageData;
	sectors: SectorsData;
	contracts: ContractsData;
	politicians: PoliticiansData;
	flags: FlagsData;
	infrastructure: InfrastructureData;
	about: AboutData;
}
export type PageName = keyof PageDataMap;
