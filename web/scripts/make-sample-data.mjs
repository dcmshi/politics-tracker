// Writes MADE-UP figures to static/data/sample/ so every component renders before
// real data exists. Names are obviously fake. Repeatable: same output every run.
// Run with: npm run sample-data
import { mkdirSync, writeFileSync } from 'node:fs';

const out = new URL('../static/data/sample/', import.meta.url);
mkdirSync(out, { recursive: true });

let seed = 20261223;
const rand = () => {
	seed = (seed * 1664525 + 1013904223) % 4294967296;
	return seed / 4294967296;
};
/** Makes something without moving the random numbers on, so adding it leaves every other sample as it was. */
const apart = (make) => {
	const kept = seed;
	const made = make();
	seed = kept;
	return made;
};
const between = (a, b) => a + rand() * (b - a);
const pick = (list) => list[Math.floor(rand() * list.length)];
const round = (v, to = 1) => Math.round(v / to) * to;
const pad = (n) => String(n).padStart(2, '0');

const meta = { schema_version: 1, generated_at: '2026-12-23T00:00:00Z', is_sample: true };
const basis = (label) => ({ label: `a made-up count of ${label}`, definition: 'A made-up way of counting, to show the layout.' });
const src = (name, url, caveat = null, counts = 'spending') => ({
	name: `SAMPLE of ${name}`,
	url,
	as_of: '2026-09-30',
	covers: '2011-12 to 2025-26',
	caveat: caveat ?? 'Made-up figures for layout only.',
	basis: basis(counts)
});
const SRC = {
	fiscal: src('Statistics Canada, table 10-10-0133', 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1010013301', 'Made-up figures for layout only. The real monthly series is unaudited.'),
	function: src('Statistics Canada, table 10-10-0024', 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1010002401'),
	infobase: src('GC InfoBase', 'https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f'),
	ontario: src('Public Accounts of Ontario', 'https://data.ontario.ca/'),
	toronto: src('City of Toronto open data', 'https://open.toronto.ca/'),
	contracts: src('Proactive Publication, Contracts', 'https://open.canada.ca/data/en/dataset/d8f85d91-7dec-4fd1-8055-483b77225d8b'),
	grants: src('Proactive Disclosure, Grants and Contributions', 'https://open.canada.ca/data/en/dataset/432527ab-7aac-45b5-81d6-7597107a7013'),
	commons: src('House of Commons, Members’ expenditures', 'https://www.ourcommons.ca/ProactiveDisclosure/en/members'),
	infra: src('Ontario Builds and Infrastructure Canada project lists', 'https://data.ontario.ca/')
};
const levelSrc = { federal: SRC.infobase, ontario: SRC.ontario, toronto: SRC.toronto };

const SECTORS = [
	['health', 'Health'],
	['education', 'Education'],
	['social_services_and_housing', 'Social services and housing'],
	['economy_and_jobs', 'Economy and jobs'],
	['general_government', 'General government'],
	['public_safety_and_justice', 'Public safety and justice'],
	['defence', 'Defence'],
	['transportation_and_infrastructure', 'Transportation and infrastructure'],
	['environment', 'Environment'],
	['culture_and_recreation', 'Culture and recreation'],
	['debt_charges', 'Debt charges'],
	['other', 'Other']
];
const WEIGHTS = {
	federal: [0.13, 0.03, 0.34, 0.11, 0.22, 0.04, 0.08, 0.02, 0.02, 0.01, 0.09, 0.01],
	ontario: [0.4, 0.25, 0.1, 0.08, 0.09, 0.03, 0, 0.02, 0.01, 0.02, 0.07, 0.01],
	toronto: [0.05, 0, 0.17, 0.22, 0.12, 0.15, 0, 0.14, 0.07, 0.08, 0.04, 0.02]
};
const TOTAL = { federal: 500e9, ontario: 205e9, toronto: 17e9 };
const PEOPLE = { federal: 41e6, ontario: 16e6, toronto: 3.1e6 };
const LEVELS = ['federal', 'ontario', 'toronto'];
const NAME = { federal: 'Federal', ontario: 'Ontario', toronto: 'Toronto' };
const YEARS = Array.from({ length: 15 }, (_, i) => 2011 + i);
const yearDate = (level, y) => (level === 'toronto' ? `${y}-01-01` : `${y}-04-01`);
const growth = (y) => 1.045 ** (y - 2025);
const inflation = (y) => 1.022 ** (2025 - y);
const population = (level, y) => PEOPLE[level] * 1.012 ** (y - 2025);

/** Nominal yearly points plus the matching per-person, after-inflation points. */
function yearly(level, key, label, base) {
	const nominal = YEARS.map((y) => {
		const covid = y === 2020 ? 1.22 : y === 2021 ? 1.09 : 1;
		return [yearDate(level, y), round(base * growth(y) * covid * between(0.97, 1.03), 1e5)];
	});
	const real = nominal.map(([d, v], i) => [d, round((v * inflation(YEARS[i])) / population(level, YEARS[i]), 0.01)]);
	return [{ key, label, points: nominal }, { key, label, points: real.map(([d, v]) => [d, Number(v.toFixed(2))]) }];
}
const both = (pairs, source, extra = {}) => ({
	grain: 'year',
	unit: 'cad',
	nominal: pairs.map((p) => p[0]),
	real_per_capita: pairs.map((p) => p[1]),
	real_base_year: 2025,
	events: [], incomplete_before: null, partial_after: null, partial_label: null,
	sources: Array.isArray(source) ? source : [source],
	...extra
});
const months = (from, to) => {
	const list = [];
	for (let y = from; y <= to; y++) for (let m = 1; m <= 12; m++) list.push(`${y}-${pad(m)}-01`);
	return list;
};
const stat = (key, label, value, unit, period_label, prior_value, prior_label, source) => ({ key, label, value, unit, period_label, prior_value, prior_label, source, wholes: [] });
const table = (rows, sources, total_rows = rows.length) => ({ rows, total_rows, sources });
/** One subject counted two ways, beside the block named by `about`. */
const difference = (about, level, amount) => ({
	about,
	level,
	subject: `Sample ${level} spending`,
	rows: [['spending', 1], ['costs', 1.05]].map(([label, factor], i) => ({ basis: basis(label), period_label: '2025-26', amount: round(amount * factor), share: null, here: !i })),
	...(level === 'federal' && {
		steps: { from: round(amount), to: round(amount * 1.05), parts: [{ label: 'More program spending', amount: round(amount * 1.05) - round(amount) }], note: null },
		why: 'A made-up reason, to show the layout.'
	})
});
const notes = [{ title: 'Sample note', text: 'A made-up caution, to show the layout.', about: null }];

function monthlySpending(perMonth) {
	return months(2011, 2026)
		.filter((d) => d >= '2011-04-01' && d <= '2026-09-01')
		.map((d) => {
			const y = Number(d.slice(0, 4));
			const covid = d >= '2020-04-01' && d <= '2020-12-01' ? 1.7 : d >= '2021-01-01' && d < '2021-09-01' ? 1.25 : 1;
			const yearEnd = d.slice(5, 7) === '03' ? 1.35 : 1;
			return [d, round(perMonth * growth(y) * covid * yearEnd * between(0.95, 1.05), 1e6)];
		});
}

/** A few bars that get shorter. */
const bars = (unit, period_label, labels, top, source) => ({
	unit,
	period_label,
	apart: null,
	rows: labels.map((label, i) => ({ label, value: unit === 'percent' ? Number((top / (i + 1)).toFixed(3)) : round(top / (i + 1)), level: null, note: null })),
	sources: [source]
});
const nominalOnly = (unit, nominal, source) => ({ grain: 'year', unit, nominal, real_per_capita: null, real_base_year: null, events: [], incomplete_before: null, partial_after: null, partial_label: null, sources: [source] });

function sampleSalaries() {
	const groups = ['Sample schools', 'Sample hospitals', 'Sample cities'];
	const people = (key, label, base) => ({ key, label, points: YEARS.map((y) => [`${y}-01-01`, round(base * 1.08 ** (y - 2025))]) });
	return {
		latest_year: 2025,
		real_base_year: 2025,
		threshold_today: 180000,
		stats: [stat('listed', 'People paid $100,000 or more', 400000, 'count', '2025', 380000, '2024', SRC.ontario)],
		headcount: nominalOnly('count', [people('listed', 'Paid $100,000 or more', 400000), people('indexed', 'After inflation', 30000)], SRC.ontario),
		headcount_by_sector: nominalOnly('count', groups.map((g, i) => people(`employer_group_${i + 1}`, g, 150000 / (i + 1))), SRC.ontario),
		top_employers: bars('count', '2025', ['Sample Employer A', 'Sample Employer B', 'Sample Employer C'], 14000, SRC.ontario),
		pay_distribution: {
			bin_start: 100000,
			bin_width: 10000,
			top_code: 300000,
			years: YEARS.map((year) => {
				const bins = Array.from({ length: 21 }, (_, i) => round(90000 * 0.75 ** i * 1.08 ** (year - 2025)));
				const from = 100000 + round(5000 * (year - 2010), 1000);
				const sum = (list) => list.reduce((a, v) => a + v, 0);
				return { year, headcount: sum(bins), indexed_threshold: from, indexed: sum(bins.slice(Math.ceil((from - 100000) / 10000))), bins };
			}),
			sources: [SRC.ontario]
		},
		by_sector: table(groups.map((sector, i) => ({ year: 2025, sector, headcount: 150000 - i * 40000, total_salary: 18e9 - i * 4e9, average_salary: 121000, average_salary_real: 121000 })), [SRC.ontario]),
		employers: table(Array.from({ length: 20 }, (_, i) => ({ employer: `Sample Employer ${i + 1}`, sector: pick(groups), headcount: 9000 - i * 300, total_salary: 1e9 - i * 3e7, average_salary: 120000 })), [SRC.ontario]),
		job_titles: table(['Sample teacher', 'Sample nurse', 'Sample engineer'].map((job_title, i) => ({ job_title, sector: groups[i], headcount: 20000 - i * 6000, average_salary: 118000 })), [SRC.ontario])
	};
}

/** The sections of export/pages/finance_sections.py: null where a government has none. */
const sampleFinances = (level) =>
	apart(() => {
		const source = levelSrc[level];
		const only = (...levels) => (make) => (levels.includes(level) ? make() : null);
		const line = (unit, key, label, value) => nominalOnly(unit, [{ key, label, points: YEARS.map((y, i) => [yearDate(level, y), unit === 'percent' ? Number((value * (1 + i / 30)).toFixed(4)) : round(value * (1 + i / 30))]) }], source);
		const parts = (labels, size) => ({ grain: 'year', unit: 'cad', events: [], series: labels.map((label, i) => ({ key: `part_${i + 1}`, label, points: YEARS.map((y) => [yearDate(level, y), round((size / (i + 1)) * growth(y))]) })), sources: [source] });
		const plan = (labels) => ({ fiscal_year: '2024-25', scope: null, budget_label: 'Planned at start', rows: labels.map((label, i) => ({ label, budget: 4e9 / (i + 1), actual: 4.1e9 / (i + 1) })), sources: [source] });
		const real = (key, label, size) => both([yearly(level, key, label, size)], source);
		return {
			whole_accounts: only('federal', 'ontario')(() => both([yearly(level, 'spending', 'Spending', TOTAL[level]), yearly(level, 'revenue', 'Revenue', TOTAL[level] * 0.95)], source)),
			balance_changes: only('federal')(() => ({
				rows: YEARS.map((y) => {
					const [revenue, program_spending] = [round(between(2e9, 2.5e10), 1e8), round(between(2e9, 2.5e10), 1e8)];
					const change = revenue - program_spending;
					return { fiscal_year: `${y}-${String(y + 1).slice(2)}`, monthly: -4e10, final: -4e10 + change, change, revenue, program_spending, interest: 0, restated: y < 2017 };
				}),
				sources: [source]
			})),
			debt: only('federal', 'ontario')(() => ({
				owed: real('net_debt', 'Net debt', TOTAL[level] * 2),
				owed_to_gdp: level === 'federal' ? line('percent', 'debt_to_gdp', 'Sample share', 0.3) : null,
				owed_to_revenue: level === 'ontario' ? line('percent', 'debt_to_revenue', 'Sample share', 2) : null,
				interest: real('interest', 'Interest', TOTAL[level] * 0.08),
				interest_to_revenue: line('percent', 'interest_to_revenue', 'Sample share', 0.08),
				interest_by_kind: level === 'federal' ? parts(['Sample bonds', 'Sample pensions'], 3e10) : null,
				rates: level === 'federal' ? line('percent', 'policy_rate', 'Sample rate', 0.02) : null
			})),
			revenue_by_kind: only('federal', 'ontario')(() => line('percent', 'income_tax', 'Sample income tax', 0.4)),
			money_flow: only('federal')(() => ({
				fiscal_year: '2024-25',
				nodes: [['income_tax', 'Sample income tax', null], ['federal', 'Federal government', 'federal'], ['benefits', 'Sample benefits', null], ['gap', 'Borrowing', null]].map(([id, label, at]) => ({ id, label, level: at, sector: null })),
				links: [flow('income_tax', 'federal', 4.6e11), flow('gap', 'federal', 4e10), flow('federal', 'benefits', 5e11)],
				sources: [source]
			})),
			businesses: only('ontario')(() => ({ ...line('cad', 'sample_lottery', 'Sample lottery', 2e9), partial_after: '2025-04-01', partial_label: 'Forecast' })),
			uncollected: only('federal')(() => ({
				taxes_owed: parts(['Under 1 year', '1 to 5 years', 'Over 5 years'], 1.5e11),
				written_off: parts(['Written off', 'Forgiven'], 5e9),
				written_off_by: bars('cad', '2024-25', ['Sample Department A', 'Sample Department B'], 4e9, source),
				losses: parts(['Public money', 'Property'], 4e8),
				losses_by: bars('cad', '2024-25', ['Sample Department A', 'Sample Department B'], 3e8, source),
				stats: [stat('taxes_owed', 'Sample taxes owed', 2.6e11, 'cad', 'On March 31, 2026', 2.4e11, '2024-25', source)],
				written_off_rows: 1,
				losses_rows: 1
			})),
			tax_measures: only('federal')(() => ({ largest: bars('cad', 'Tax year 2024', ['Sample credit A', 'Sample credit B'], 4e10, source), over_time: line('cad', 'sample_credit_a', 'Sample credit A', 3e10), rows: 1 })),
			crown_corporations: only('federal')(() => ({ largest: bars('cad', '2024-25', ['Sample corporation A', 'Sample corporation B'], 1e10, source), results: line('cad', 'sample_corporation_a', 'Sample corporation A', 3e8), rows: 1 })),
			plan_by_type: only('federal')(() => plan(['Sample transfers', 'Sample salaries'])),
			school_boards: only('ontario')(() => ({ total: line('cad', 'spent', 'Spent', 3e10), funded: line('cad', 'spending', 'Spent above plan', 1e9), largest: plan(['Sample board A', 'Sample board B']), rows: 1 })),
			mid_year_requests: only('ontario')(() => ({
				by_year: bars('cad', '2022-23 to 2023-24', ['2022-23', '2023-24'], 6e9, source),
				rows: table([{ fiscal_year: '2023-24', organization: 'Sample Ministry A', kind: 'Transfer payments', program: 'Sample grants', amount: 3e9 }], [source])
			})),
			social_assistance: only('ontario')(() => line('count', 'cases', 'Sample cases', 600000)),
			city_finances: only('toronto')(() => ({
				tax_levy: real('city_levy', 'For the City', 6e9),
				tax_by_class: bars('cad', '2025', ['Sample homes', 'Sample offices'], 3.6e9, source),
				debt: real('net_debt', 'Net long-term debt', 9.8e9),
				debt_by_purpose: bars('cad', 'December 31, 2025', ['Sample transit', 'Sample roads'], 3e9, source),
				reserves: parts(['Set aside by law', 'Reserve funds'], 5e9),
				companies: line('cad', 'sample_hydro', 'Sample hydro company', 1.5e8),
				staff: line('count', 'transit', 'Sample transit', 16000),
				police: line('count', 'uniformed_officers', 'Uniformed officers', 5400)
			}))
		};
	});

// --- overview ---------------------------------------------------------------
const flowNodes = [
	{ id: 'federal', label: 'Federal', level: 'federal', sector: null },
	{ id: 'ontario', label: 'Ontario', level: 'ontario', sector: null },
	{ id: 'own', label: 'Ontario’s own revenue', level: null, sector: null },
	...SECTORS.slice(0, 6).map(([k, label]) => ({ id: k, label, level: null, sector: k }))
];
const flow = (source, target, value) => ({ source, target, value });
write('overview', {
	meta,
	stats: [
		stat('fed_12m', 'Federal spending', 541.2e9, 'cad', '12 months to Sep 2026', 520.4e9, 'a year earlier', SRC.fiscal),
		stat('on_year', 'Ontario spending', 214.6e9, 'cad', '2025-26', 206.1e9, '2024-25', SRC.ontario),
		stat('to_year', 'Toronto operating budget', 18.9e9, 'cad', '2026', 18.8e9, '2025', SRC.toronto),
		stat('fed_pc', 'Federal spending per person', 12940, 'cad', '2025-26', 12610, '2024-25', SRC.fiscal)
	],
	per_hundred: {
		panels: LEVELS.map((level) => {
			const rows = SECTORS.map(([sector, label], i) => ({ sector, label, value: WEIGHTS[level][i], amount: round(TOTAL[level] * WEIGHTS[level][i]) })).filter((x) => x.amount);
			return { level, period_label: level === 'toronto' ? '2025' : '2025-26', total: rows.reduce((a, x) => a + x.amount, 0), rows: rows.sort((a, b) => b.value - a.value) };
		}),
		sources: [SRC.function]
	},
	federal_balance: {
		rows: YEARS.map((y) => {
			const [revenue, spending] = [round(480e9 * growth(y) * between(0.93, 1.02), 1e8), round(500e9 * growth(y), 1e8)];
			return { fiscal_year: `${y}-${String(y + 1).slice(2)}`, revenue, spending, balance: revenue - spending, final_spending: y === YEARS.at(-1) ? null : round(spending * 1.02, 1e8), final_balance: y === YEARS.at(-1) ? null : round(revenue - spending + between(-1.5e10, 1.5e10), 1e8), partial_label: null };
		}),
		sources: [SRC.fiscal]
	},
	federal_monthly: {
		grain: 'month',
		unit: 'cad',
		nominal: [
			{ key: 'expenses', label: 'Expenses', points: monthlySpending(42e9) },
			{
				key: 'revenue',
				label: 'Revenue',
				points: monthlySpending(39e9).map(([d, v]) => [d, d >= '2020-04-01' && d < '2021-09-01' ? round(v * 0.55, 1e6) : v])
			}
		],
		real_per_capita: null,
		real_base_year: null,
		events: [], incomplete_before: null, partial_after: null, partial_label: null,
		sources: [SRC.fiscal]
	},
	spending_by_level: both(LEVELS.map((l) => yearly(l, l, NAME[l], TOTAL[l])), [SRC.function]),
	money_flow: {
		fiscal_year: '2024-25',
		nodes: flowNodes,
		links: [
			flow('federal', 'ontario', 34e9),
			flow('own', 'ontario', 170e9),
			flow('ontario', 'health', 90e9),
			flow('ontario', 'education', 52e9),
			flow('ontario', 'social_services_and_housing', 30e9),
			flow('ontario', 'economy_and_jobs', 20e9),
			flow('ontario', 'general_government', 6e9),
			flow('ontario', 'public_safety_and_justice', 6e9)
		],
		sources: [SRC.infobase, SRC.ontario]
	},
	all_governments: bars('cad', '2025-26', ['Sample health', 'Sample pensions', 'Sample schools'], 400e9, SRC.function),
	all_governments_accounts: apart(() => both([yearly('federal', 'spending', 'Costs', 1.28e12), yearly('federal', 'revenue', 'Revenue', 1.22e12)], SRC.function)),
	all_governments_debt: apart(() => both([yearly('federal', 'net_debt', 'Net debt of all governments', 1.6e12)], SRC.function)),
	differences: [difference('per_hundred', 'federal', TOTAL.federal)],
	notes
});

// --- federal, ontario, toronto ----------------------------------------------
const BODY = { federal: 'Department', ontario: 'Ministry', toronto: 'Division' };
for (const level of LEVELS) {
	const used = SECTORS.map(([k, label], i) => [k, label, WEIGHTS[level][i]]).filter((s) => s[2] > 0);
	const sectorSeries = used.map(([k, label, w]) => yearly(level, k, label, TOTAL[level] * w));
	const fy = level === 'toronto' ? '2025' : '2024-25';
	const bodies = used.map(([k, label, w], i) => ({
		label: `Sample ${BODY[level]} ${String.fromCharCode(65 + i)} (${label})`,
		sector: k,
		actual: round(TOTAL[level] * w * 0.96, 1e5)
	}));
	const programs = bodies.flatMap((b) => {
		let left = b.actual;
		return Array.from({ length: 6 }, (_, i) => {
			const actual = i === 5 ? left : round(left * between(0.25, 0.5), 1e5);
			left -= actual;
			const budget = i === 3 && rand() < 0.3 ? null : round(actual * between(0.88, 1.16), 1e5);
			return { organization: b.label, program: `Sample program ${b.label.split(' ')[2]}${i + 1}`, sector: b.sector, fiscal_year: fy, budget, actual, variance: budget ? Number(((actual - budget) / budget).toFixed(4)) : null };
		});
	});
	const timeline =
		level === 'federal'
			? { grain: 'month', points: monthlySpending(TOTAL.federal / 12) }
			: level === 'ontario'
				? { grain: 'quarter', points: monthlySpending(TOTAL.ontario / 4).filter(([d]) => ['01', '04', '07', '10'].includes(d.slice(5, 7))) }
				: { grain: 'year', points: yearly('toronto', 'x', 'x', TOTAL.toronto)[0].points };
	const sorted = [...bodies].sort((a, b) => b.actual - a.actual);
	const { school_boards, social_assistance, ...finances } = sampleFinances(level);
	write(level, {
		meta,
		level,
		stats: [
			stat('total', 'Total spending', TOTAL[level], 'cad', fy, TOTAL[level] / 1.043, 'the year before', levelSrc[level]),
			stat('per_person', 'Spending per person', Math.round(TOTAL[level] / PEOPLE[level]), 'cad', fy, Math.round(TOTAL[level] / PEOPLE[level] / 1.028), 'the year before', levelSrc[level]),
			stat('unspent', 'Budget left unspent', 0.047, 'percent', fy, 0.061, 'the year before', levelSrc[level])
		],
		spending_timeline: { grain: timeline.grain, unit: 'cad', nominal: [{ key: level, label: 'Spending', points: timeline.points }], real_per_capita: null, real_base_year: null, events: [], incomplete_before: null, partial_after: null, partial_label: null, sources: [level === 'federal' ? SRC.fiscal : levelSrc[level]] },
		sector_spending: both(sectorSeries.slice(0, 8), [SRC.function]),
		sector_share: { grain: 'year', unit: 'cad', events: [], series: sectorSeries.map((s) => s[0]), sources: [SRC.function] },
		annual_spending: both([yearly(level, level, 'Spending', TOTAL[level])], [levelSrc[level]]),
		programs_budget_label: 'Planned at start',
		results_by_year:
			level === 'federal'
				? { rows: ['2022-23', '2023-24', '2024-25'].map((fiscal_year, i) => ({ fiscal_year, met: 500 + 20 * i, not_met: 250, not_available: 90, to_be_achieved: 110 })), sources: [levelSrc[level]] }
				: null,
		results_by_department:
			level === 'federal'
				? { fiscal_year: '2024-25', min_targets: 10, left_out: 3, overall: 0.67, rows: ['A', 'B', 'C'].map((x, i) => ({ organization: `Sample Department ${x}`, met: 40 - 12 * i, assessed: 60 - 10 * i, share_met: Number(((40 - 12 * i) / (60 - 10 * i)).toFixed(4)) })), sources: [levelSrc[level]] }
				: null,
		budget_vs_actual: {
			fiscal_year: fy,
			scope: null,
			budget_label: 'Planned at start',
			rows: sorted.map((b) => ({ label: b.label, actual: b.actual, budget: round(b.actual * between(0.9, 1.14), 1e5) })).sort((a, b) => b.budget - a.budget),
			sources: [levelSrc[level]]
		},
		organizations: {
			fiscal_year: fy,
			measure: 'actual',
			nodes: sorted.map((b) => ({
				label: b.label,
				value: b.actual,
				sector: b.sector,
				children: programs.filter((p) => p.organization === b.label).map((p) => ({ label: p.program, value: p.actual, sector: p.sector, children: [] }))
			})),
			sources: [levelSrc[level]]
		},
		programs: table(programs.sort((a, b) => b.actual - a.actual), [levelSrc[level]]),
		spending_by_type: level === 'federal' ? bars('cad', fy, ['Transfers', 'Salaries', 'Equipment'], 250e9, levelSrc[level]) : null,
		outlook: level === 'ontario' ? bars('cad', fy, ['Sample Ministry A', 'Sample Ministry B'], 9e9, levelSrc[level]) : null,
		accounts_by_year: level === 'federal' ? null : table(bodies.map((b) => ({ fiscal_year: fy, organization: b.label, program: null, sector: b.sector, actual: b.actual })), [levelSrc[level]]),
		top_suppliers: level === 'ontario' ? bars('cad', fy, ['Sample Supplier A', 'Sample Supplier B'], 900e6, levelSrc[level]) : null,
		payees:
			level === 'federal'
				? null
				: table(
						Array.from({ length: 12 }, (_, i) => ({ organization: bodies[i % bodies.length].label, payee: `Sample Payee ${i + 1}`, payment_type: 'vendor', amount: round(between(1e5, 9e6)) })),
						[levelSrc[level]]
					),
		provincial_health: level === 'ontario' ? { ...both([yearly(level, 'health', 'Health', 90e9)], [levelSrc[level]]), partial_after: '2024-04-01', partial_label: 'Forecast' } : null,
		school_boards,
		social_assistance,
		differences: [difference('sector_share', level, TOTAL[level])],
		notes
	});
	write(`${level}_finances`, {
		meta,
		level,
		stats: [stat('net_debt', 'Sample debt', TOTAL[level] * 2, 'cad', fy, TOTAL[level] * 1.9, 'the year before', levelSrc[level])],
		annual_accounts: level === 'federal' ? null : both([yearly(level, 'spending', 'Spending', TOTAL[level]), yearly(level, 'revenue', 'Revenue', TOTAL[level])], [levelSrc[level]]),
		city_revenue: level === 'toronto' ? bars('cad', fy, ['Taxes', 'Grants', 'User fees'], 9e9, levelSrc[level]) : null,
		development_charges: level === 'toronto' ? { headline: null, ...nominalOnly('cad', [{ key: 'development_charges', label: 'Sample charges', points: YEARS.map((y) => [`${y}-01-01`, 5e8]) }], levelSrc[level]) } : null,
		revenue_sources: level === 'toronto' ? bars('cad', fy, ['Taxes', 'Subsidies', 'User fees'], 9e9, levelSrc[level]) : null,
		public_salaries: level === 'ontario' ? sampleSalaries() : null,
		...finances,
		differences: [],
		notes
	});
}

// --- sectors ----------------------------------------------------------------
write('sectors', {
	meta,
	panel_headlines: {},
	comparisons: SECTORS.map(([sector, label], i) => ({
		sector,
		label,
		series: both(LEVELS.filter((l) => WEIGHTS[l][i] > 0).map((l) => yearly(l, l, NAME[l], TOTAL[l] * WEIGHTS[l][i])), [SRC.function])
	})),
	by_government: {
		period_label: '2024-25 (Toronto: 2024)',
		rows: SECTORS.map(([sector, label], i) => {
			const row = { sector, label };
			for (const l of LEVELS) {
				const v = WEIGHTS[l][i] ? round(TOTAL[l] * WEIGHTS[l][i], 1e5) : null;
				row[l] = v;
				row[`${l}_per_capita`] = v === null ? null : Math.round(v / PEOPLE[l]);
			}
			return row;
		}),
		sources: [SRC.function]
	},
	differences: [],
	notes
});

// --- contracts --------------------------------------------------------------
const vendors = Array.from({ length: 24 }, (_, i) => `Sample Vendor ${i + 1} Inc.`);
const purposes = ['Software licences', 'Road resurfacing', 'Building maintenance', 'Temporary staff', 'Management consulting', 'Medical supplies', 'Fleet vehicles', 'Legal services'];
const day = (from, to) => `${Math.floor(between(from, to + 1))}-${pad(1 + Math.floor(rand() * 12))}-${pad(1 + Math.floor(rand() * 28))}`;
const contracts = Array.from({ length: 180 }, (_, i) => {
	const level = pick(['federal', 'federal', 'ontario', 'toronto']);
	const original = round(10 ** between(4.1, 7.8), 100);
	const method = pick(['competitive', 'competitive', 'advance_notice', 'non_competitive', 'unknown']);
	return {
		level,
		contract_id: `SAMPLE-C-${pad(i + 1)}`,
		organization: `Sample ${BODY[level]} ${pick(['A', 'B', 'C', 'D'])}`,
		vendor: pick(vendors),
		description: pick(purposes),
		contract_date: day(2023, 2026),
		value: rand() < 0.3 ? round(original * between(1.1, 2.6), 100) : original,
		original_value: original,
		procurement_method: method,
		number_of_bids: method === 'competitive' ? Math.ceil(rand() * 7) : method === 'non_competitive' ? 1 : null,
		possible_duplicate_of: null
	};
}).sort((a, b) => b.value - a.value);
const grants = Array.from({ length: 90 }, (_, i) => {
	const level = pick(['federal', 'federal', 'toronto']);
	return {
		level,
		grant_id: `SAMPLE-G-${pad(i + 1)}`,
		organization: `Sample ${BODY[level]} ${pick(['A', 'B', 'C'])}`,
		program: `Sample ${pick(['housing', 'research', 'arts', 'community'])} fund`,
		recipient: `Sample Recipient ${Math.ceil(rand() * 30)}`,
		recipient_province: level === 'toronto' ? 'ON' : pick(['ON', 'QC', 'BC', 'AB', 'NS']),
		agreement_date: day(2023, 2026),
		value: round(10 ** between(4, 7.5), 100),
		possible_duplicate_of: i < 2 ? `SAMPLE-G-${pad(2 - i)}` : null
	};
}).sort((a, b) => b.value - a.value);
const sumBy = (rows, key) => {
	const m = new Map();
	for (const r of rows) m.set(r[key], { v: (m.get(r[key])?.v ?? 0) + r.value, n: (m.get(r[key])?.n ?? 0) + 1 });
	return [...m].sort((a, b) => b[1].v - a[1].v).slice(0, 10);
};
const ranked = (rows, key, noun) => sumBy(rows, key).map(([label, { v, n }]) => ({ label, value: v, level: null, note: `${n} ${noun}${n === 1 ? '' : 's'}` }));
const methodSeries = (key, label, base) => ({ key, label, points: YEARS.slice(5).map((y) => [`${y}-04-01`, round(base * growth(y) * between(0.85, 1.15))]) });
const byMethod = (unit, total) => ({
	grain: 'year',
	unit,
	events: [],
	series: [['competitive', 'Competitive contracts', 0.64], ['advance_notice', 'Contracts after an advance notice', 0.02], ['non_competitive', 'Contracts without competition', 0.24], ['unknown', 'Not stated', 0.1]].map(([key, label, part]) => methodSeries(key, label, total * part)),
	sources: [SRC.contracts]
});
const shareLines = (base) =>
	['federal', 'toronto'].map((l, i) => ({ key: l, label: NAME[l], points: YEARS.slice(6).map((y) => [yearDate(l, y), Number((base - i * 0.07 + between(-0.03, 0.03)).toFixed(4))]) }));
write('contracts', {
	meta,
	contracts_by_year: nominalOnly('cad', [yearly('federal', 'federal', 'Federal', 28e9)[0], yearly('toronto', 'toronto', 'Toronto', 2e9)[0]], SRC.contracts),
	top_vendors_toronto: { unit: 'cad', period_label: '2021 to 2025', apart: null, rows: ranked(contracts.slice(40), 'vendor', 'contract'), sources: [SRC.toronto] },
	bids_received: bars('count', '2021-22 to 2025-26', ['One bid', 'Two bids', 'Three bids'], 60000, SRC.contracts),
	organizations: table(
		['A', 'B', 'C', 'D'].map((x, i) => ({ level: 'federal', organization: `Sample Department ${x}`, contracts: 900 - i * 100, value: 4e9 - i * 6e8, non_competitive_share: 0.3, non_competitive_share_by_count: 0.25, advance_notice_share: 0.02, top3_vendor_share: 0.4, top_vendor: vendors[i], growth: 0.2 })),
		[SRC.contracts]
	),
	size_bands: {
		period_label: '2021-22 to 2025-26',
		rows: [
			['Under $25,000', 0.5, 0.02],
			['$25,000 to $1 million', 0.45, 0.2],
			['$1 million or more', 0.05, 0.78]
		].map(([label, contract_share, value_share]) => ({ label, contracts: 60000 * contract_share, value: 30e9 * value_share, non_competitive_value: 9e9 * value_share, advance_notice_value: 1e9 * value_share, contract_share, value_share })),
		sources: [SRC.contracts]
	},
	growth_chart: {
		start_label: 'Value at award',
		end_label: 'Value now',
		rows: contracts.slice(0, 8).map((c) => ({ label: c.vendor, note: c.organization, start: c.original_value, end: c.original_value * 3 })),
		sources: [SRC.contracts]
	},
	contract_growth: table(
		contracts.slice(0, 20).map((c) => ({ level: 'federal', contract_id: c.contract_id, organization: c.organization, vendor: c.vendor, description: c.description, contract_date: c.contract_date, original_value: c.original_value, value: c.original_value * 3, increase: c.original_value * 2, growth: 2 })),
		[SRC.contracts]
	),
	consulting: both([yearly('toronto', 'toronto', 'Toronto', 60e6)], SRC.toronto),
	grants_by_year: both([yearly('federal', 'federal', 'Federal', 55e9)], SRC.grants),
	grants_by_organization: bars('cad', '2018-19 to 2025-26', ['Sample Department A', 'Sample Department B'], 60e9, SRC.grants),
	grants_by_program: bars('cad', '2018-19 to 2025-26', ['Sample program A', 'Sample program B'], 20e9, SRC.grants),
	grants_by_recipient_type: bars('cad', '2018-19 to 2025-26', ['Government', 'For-profit'], 90e9, SRC.grants),
	notes,
	stats: [
		stat('value', 'Contract value', 29.4e9, 'cad', '2025-26', 27.8e9, '2024-25', SRC.contracts),
		stat('noncomp', 'Awarded without competition', 0.273, 'percent', '2025-26', 0.291, '2024-25', SRC.contracts),
		stat('grants', 'Grant value', 61.2e9, 'cad', '2025-26', 57.9e9, '2024-25', SRC.grants)
	],
	non_competitive_share: nominalOnly('percent', shareLines(0.28), SRC.contracts),
	non_competitive_share_by_count: nominalOnly('percent', shareLines(0.3), SRC.contracts),
	count_by_method: byMethod('count', 60000),
	value_by_method: byMethod('cad', 28e9),
	...apart(() => ({
		central_share_by_count: nominalOnly('percent', shareLines(0.3).slice(0, 1), SRC.contracts),
		central_share: nominalOnly('percent', shareLines(0.28).slice(0, 1), SRC.contracts),
		central_count_by_method: byMethod('count', 4000)
	})),
	small_contracts: table([{ fiscal_year: '2025', organization: 'Sample Department A', contracts: 90000, value: 40e6, card_share: 0.9 }], [SRC.contracts]),
	top_vendors: { unit: 'cad', period_label: 'Jan 2023 to Dec 2026', apart: null, not_named: [{ label: 'Name withheld by the publisher', value: 5e6, level: null, note: '2 contracts' }], rows: ranked(contracts, 'vendor', 'contract'), sources: [SRC.contracts] },
	top_recipients: { unit: 'cad', period_label: 'Jan 2023 to Dec 2026', apart: null, rows: ranked(grants, 'recipient', 'grant'), sources: [SRC.grants] },
	// The first without a name, as publishers leave some.
	batch_reports: apart(() => ({ ...byMethod('cad', 5e9), series: [methodSeries('department_1', 'Sample Department A', 4e9), methodSeries('other', 'Other departments', 1e9)], sources: [SRC.grants] })),
	batch_programs: table([{ organization: 'Sample Department A', program: 'Sample benefit', years: '2018-19 to 2025-26', entries: 8, value: 30e9 }], [SRC.grants]),
	contracts: table([{ ...contracts[0], vendor: null, vendor_missing: 'Name withheld by the publisher' }, ...contracts.slice(1)], [SRC.contracts], 1340000),
	grants: table(grants, [SRC.grants], 1380000),
	record_lists: { possible_duplicates: 1 }
});
writeSample('contracts/possible_duplicates', { meta, ...table([{ kind: 'grants', level: 'federal', organization: 'Sample Department A', name: 'Sample Recipient 1', date: '2025-05-01', agreed: 2e6, records: 2, repeated: 2e6, references: 'SAMPLE-G-001; SAMPLE-G-002' }], [SRC.grants]) });

// --- politicians ------------------------------------------------------------
const people = Array.from({ length: 60 }, (_, i) => {
	const level = i < 30 ? 'federal' : i < 45 ? 'ontario' : 'toronto';
	const e = {
		staff_salaries: round(between(180e3, 420e3), 0.01),
		travel: round(between(2e3, 160e3), 0.01),
		hospitality: round(between(0, 12e3), 0.01),
		contracts: round(between(10e3, 90e3), 0.01),
		office_other: level === 'federal' ? null : round(between(4e3, 60e3), 0.01)
	};
	for (const k in e) if (e[k] !== null) e[k] = Number(e[k].toFixed(2));
	return {
		level,
		file: i === 0 ? 'mp-sample-member-1' : null,
		name: `Sample Member ${i + 1}`,
		role: level === 'federal' ? 'mp' : level === 'ontario' ? 'mpp' : i === 45 ? 'mayor' : 'councillor',
		party: level === 'toronto' ? null : `Sample Party ${pick(['A', 'B', 'C'])}`,
		district: level === 'toronto' ? (i === 45 ? null : `Ward ${i - 45}`) : `Sample Riding ${i + 1}`,
		period_label: level === 'toronto' ? '2025' : '2025-26',
		pay: level === 'ontario' ? null : level === 'federal' ? 200000 : 170000,
		...e,
		total_expenses: Number(Object.values(e).reduce((a, v) => a + (v ?? 0), 0).toFixed(2))
	};
});
const quarters = months(2021, 2026).filter((d) => ['01', '04', '07', '10'].includes(d.slice(5, 7)) && d >= '2021-04-01' && d <= '2026-07-01');
const cat = (key, label, base) => ({ key, label, points: quarters.map((d) => [d, round(base * between(0.85, 1.15), 1000)]) });
write('politicians', {
	meta,
	stats: [
		stat('mp_pay', 'Base pay of an MP', 200000, 'cad', '2026', 196000, '2025', SRC.commons),
		stat('mp_exp', 'Average MP office expenses', 498000, 'cad', '2025-26', 481000, '2024-25', SRC.commons),
		stat('votes', 'Recorded votes on spending', 64, 'count', '2025-26', 71, '2024-25', SRC.commons)
	],
	expenses_over_time: {
		grain: 'quarter',
		unit: 'cad',
		events: [],
		series: [cat('staff_salaries', 'Staff salaries', 27e6), cat('travel', 'Travel', 6e6), cat('hospitality', 'Hospitality', 0.5e6), cat('contracts', 'Contracts', 5e6), cat('other', 'Other', 2e6)],
		sources: [SRC.commons]
	},
	expense_spread: [
		['mp', 'MPs'],
		['mpp', 'MPPs']
	].map(([role, label]) => ({
		role,
		label,
		period_label: '2025-26',
		measures: [
			['total_expenses', 'Total expenses'],
			['travel', 'Travel']
		].map(([key, words]) => {
			const values = people.filter((p) => p.role === role).map((p) => p[key]).sort((a, b) => a - b);
			const at = (q) => Math.round(values[Math.floor(q * (values.length - 1))]);
			return { key, label: words, members: values.length, median: at(0.5), low: at(0.1), high: at(0.9), headline: null };
		}),
		sources: [SRC.commons]
	})),
	party_agreement: [
		{
			level: 'federal',
			period_label: '45th Parliament',
			votes: 160,
			parties: ['A', 'B', 'C'].map((x) => ({ key: `Sample Party ${x}`, name: `Sample Party ${x}`, short: x })),
			pairs: [
				['A', 'B', 0.35],
				['A', 'C', 0.8],
				['B', 'C', 0.5]
			].flatMap(([a, b, share]) => [
				{ a: `Sample Party ${a}`, b: `Sample Party ${b}`, share, votes: 160 },
				{ a: `Sample Party ${b}`, b: `Sample Party ${a}`, share, votes: 160 }
			]),
			sources: [SRC.commons]
		}
	],
	dissent: table([{ level: 'federal', period_label: '45th Parliament', vote_date: '2026-05-01', subject: 'Sample motion', bill_number: null, dissenters: 4, party_ballots: 300, by_party: 'Sample Party A 4', url: null }], [SRC.commons]),
	council_division: { rows: ['2018–2022', '2022–2026'].map((term, i) => ({ term, votes: 900, unanimous: 0.4 - 0.1 * i, lopsided: 0.4, divided: 0.2 + 0.1 * i })), sources: [SRC.toronto] },
	people: table(people, [SRC.commons]),
	votes: table(
		Array.from({ length: 40 }, (_, i) => {
			const level = pick(['federal', 'federal', 'toronto']);
			const seats = level === 'federal' ? 330 : 25;
			const yeas = Math.round(seats * between(0.35, 0.8));
			const spending = rand() < 0.4;
			return {
				level,
				vote_id: `sample-${i + 1}`,
				vote_date: day(2025, 2026),
				body: level === 'federal' ? 'House of Commons' : 'City Council',
				subject: spending ? `Sample budget measure ${i + 1}` : `Sample motion ${i + 1}`,
				bill_number: level === 'federal' ? `C-${100 + i}` : null,
				result: yeas > seats / 2 ? 'Agreed to' : 'Negatived',
				yeas,
				nays: seats - yeas,
				is_spending: spending,
				url: level === 'federal' ? 'https://www.ourcommons.ca/members/en/votes' : null
			};
		}).sort((a, b) => (a.vote_date < b.vote_date ? 1 : -1)),
		[SRC.commons]
	),
	scorecards: table(
		people.map((p) => ({
			level: p.level,
			name: p.name,
			party: p.party,
			period_label: p.level === 'toronto' ? '2022–2026 council' : '45th Parliament, 1st session',
			eligible_votes: 160,
			participation: Number(between(0.7, 1).toFixed(3)),
			party_agreement: p.party ? Number(between(0.94, 1).toFixed(3)) : null,
			majority_agreement: p.level === 'toronto' ? Number(between(0.7, 1).toFixed(3)) : null,
			spending_yes: Math.round(between(10, 50)),
			spending_no: Math.round(between(2, 14))
		})),
		[SRC.commons]
	),
	bills: table(
		['became_law', 'rejected', 'in_progress', 'ended_with_session'].map((outcome, i) => ({ level: i % 2 ? 'ontario' : 'federal', session: '45th Parliament, 1st session', number: `C-${i + 1}`, title: `Sample bill ${i + 1}`, bill_type: 'Government Bill', sponsor: null, status: 'Sample stage', outcome, introduced_date: '2025-06-01', latest_date: '2026-06-01' })),
		[SRC.commons]
	),
	mp_pay_history: nominalOnly('cad', ['constant', 'as_paid'].map((key, i) => ({ key, label: i ? 'As paid' : 'In 2025 dollars', points: YEARS.map((y) => [`${y}-01-01`, round(200000 * (i ? 1.02 ** (y - 2025) : 1), 100)]) })), SRC.commons),
	ontario_pay_rules: table([{ position: 'Sample position', kind: 'additional', percent: 0.1, percent_of: 'sample pay', section: 'Sample Act, s. 1', url: null }], [SRC.ontario]),
	pay_rates: table([{ level: 'federal', role: 'Sample role', annual_salary: 200000, effective_date: '2026-04-01', note: null, url: 'https://www.ourcommons.ca/' }], [SRC.commons]),
	council_expenses: table(
		Array.from({ length: 12 }, (_, i) => ({ name: `Sample Member ${46 + i}`, district: `Ward ${i + 1}`, year: 2020, period_label: '2020', category: i % 2 ? 'travel' : 'office', amount: round(between(100, 9000)) })),
		[SRC.toronto]
	),
	attendance: { by_term: bars('percent', 'Council terms, newest first', ['2022-2026', '2018-2022'], 0.92, SRC.toronto), rows: 1 },
	...apart(() => ({
		purchases: bars('cad', '2025-26', ['Sample travel', 'Sample office space', 'Sample printing'], 20e6, SRC.commons),
		purchases_over_time: { ...nominalOnly('cad', [cat('sample_travel', 'Sample travel', 5e6), cat('sample_space', 'Sample office space', 4e6)], SRC.commons), grain: 'quarter' },
		senate_purchases: bars('cad', '2025-26', ['Sample travel', 'Sample meals'], 3e6, SRC.commons),
		declarations_by_kind: nominalOnly('count', [['gift', 'Gifts', 150], ['sponsored_travel', 'Trips paid by someone else', 30]].map(([key, label, size]) => ({ key, label, points: YEARS.slice(5).map((y) => [`${y}-01-01`, round(size * between(0.6, 1.4))]) })), SRC.commons),
		penalties_by_office: bars('count', 'Sample years', ['Sample boards', 'Sample staff'], 12, SRC.commons),
		ontario_claims: { grain: 'year', unit: 'cad', events: [], series: [['ministers', 'Ministers', 5e5], ['staff', 'Their staff', 1e6]].map(([key, label, size]) => ({ key, label, points: YEARS.map((y) => [`${y}-04-01`, round(size * between(0.7, 1.2), 1000)]) })), sources: [SRC.ontario] }
	})),
	record_lists: { largest_purchases: 1, senate_contracts: 1, trips: 1, ontario_ministries: 1, ontario_ministers: 1 },
	differences: [],
	officials_expenses: table([{ fiscal_year: '2025-26', organization: 'Sample Department A', role: 'minister', travel: 52000, hospitality: 3100, claims: 14 }], [SRC.commons]),
	notes
});

// --- explore ----------------------------------------------------------------
const EXPLORE_YEARS = [2024, 2025];
const yearName = (level, y) => (level === 'toronto' ? `${y}` : `${y}-${pad((y + 1) % 100)}`);
const yearEndDate = (level, y) => (level === 'toronto' ? `${y}-12-31` : `${y + 1}-03-31`);
const leader = (level) => ({
	leader: 'Sample Leader',
	leader_title: { federal: 'Prime Minister', ontario: 'Premier', toronto: 'Mayor' }[level],
	party: level === 'toronto' ? null : 'Sample Party A',
	term: '1',
	is_majority: level === 'toronto' ? null : true,
	start_date: '2011-01-01',
	end_date: null,
	note: null
});
const realChange = (first) => (first ? { change_real: null, change_status: 'first_year' } : { change_real: Number(between(-0.1, 0.1).toFixed(4)), change_status: 'ok' });
const node = (id, name, sector, amount, whole, first) => ({ id, name, sector, amount, share: Number((amount / whole).toFixed(4)), ...realChange(first), plan: null });
const SAMPLE_SIGNAL = 'over_plan';

for (const level of LEVELS) {
	const total = TOTAL[level];
	const bodies = ['A', 'B', 'C'].map((letter, i) => ({ id: `sample-${letter.toLowerCase()}`, name: `Sample ${BODY[level]} ${letter}`, sector: SECTORS[i][0], amount: total / 2 ** (i + (i < 2 ? 1 : 0)) }));
	const minister = level === 'toronto' ? [] : [{ name: 'Sample Minister', party: 'Sample Party A', title: 'Minister of Samples', link: 'department', start_date: '2020-01-01', end_date: null }];
	const years = EXPLORE_YEARS.map((y, i) => ({
		fiscal_year: yearName(level, y),
		start_date: yearDate(level, y),
		end_date: yearEndDate(level, y),
		amount: total,
		...realChange(!i),
		governments: [{ ...leader(level), days_in_year: 365 }]
	}));
	const nominalYears = (unit, key, label, value) => ({ headline: null, ...nominalOnly(unit, [{ key, label, points: EXPLORE_YEARS.map((y) => [yearDate(level, y), value]) }], levelSrc[level]) });
	const labels = years.map((y) => y.fiscal_year);
	writeSample(`explore/${level}/index`, {
		meta,
		level,
		amount_label: level === 'toronto' ? 'Approved budget' : 'Spending',
		measure: level === 'toronto' ? 'budget' : 'actual',
		real_base_year: 2025,
		steps: [['sector', 'Sector'], ['organization', 'Organization'], ['program', 'Program'], ['category', 'What it was spent on'], ['records', 'Records']].map(([key, label], i) => ({ key, number: i + 1, label, years: labels, source: key === 'records' ? null : levelSrc[level] })),
		record_kinds: [{ key: 'contracts', label: 'Contracts signed in the year', note: 'Made-up contracts.', source: SRC.contracts, by: null }, { key: 'transfers', label: 'Sample payments, by recipient', note: 'Made-up payments.', source: levelSrc[level], by: 'payment program' }],
		staff_source: level === 'federal' ? levelSrc[level] : null,
		plan_sources: [],
		missing: [{ step: 'records', text: 'Sample records name no program.' }],
		years: years.map((y) => ({ ...y, money_items: 1 })),
		organizations: bodies.map((b) => ({ id: b.id, name: b.name, sector: b.sector, first_year: labels[0], last_year: labels[1], last_amount: b.amount, former_names: [] })),
		separate_measures: []
	});
	for (const [i, y] of years.entries()) {
		writeSample(`explore/${level}/years/${y.fiscal_year}`, {
			meta,
			level,
			...y,
			headline: null,
			difference: difference(null, level, total),
			sectors: bodies.map((b, n) => ({ ...node(b.sector, SECTORS[n][1], b.sector, b.amount, total, !i), headline: null, difference: null })),
			organizations: bodies.map((b) => ({ ...node(b.id, b.name, b.sector, b.amount, b.amount, !i), organization_amount: b.amount, ministers: minister }))
		});
	}
	for (const b of bodies) {
		writeSample(`explore/${level}/organizations/${b.id}`, {
			meta,
			level,
			id: b.id,
			name: b.name,
			kind: null,
			names: [{ name: b.name, first_year: labels[0], last_year: labels[1] }],
			formed_from: [],
			not_comparable: [],
			payee_kinds: ['transfers'],
			staff: level === 'federal' ? { people: nominalYears('count', 'actual', 'Actual', 5000), cost: nominalYears('cad', 'cost', 'Sample cost of each', 120000), cost_note: null } : null,
			signals: b === bodies[0] ? [{ id: `${level}/${b.id}/sample-program-1`, program_id: 'sample-program-1', signal: SAMPLE_SIGNAL, label: 'Sample signal', amount: 60e6, years: labels }] : [],
			years: years.map((y, i) => ({
				fiscal_year: y.fiscal_year,
				name: b.name,
				amount: b.amount,
				...realChange(!i),
				plan: null,
				ministers: minister,
				programs_headline: null,
				programs: [1, 2].map((n) => node(`sample-program-${n}`, `Sample program ${n}`, b.sector, b.amount / 2, b.amount, !i)),
				categories_headline: null,
				categories: ['Sample salaries', 'Sample transfers'].map((name) => node(name.toLowerCase().replace(' ', '-'), name, null, b.amount / 2, b.amount, !i)),
				program_categories: [[0, 0, b.amount / 2, 1, null], [1, 1, b.amount / 2, 1, null]],
				other_plans: [],
				records: [{ kind: 'transfers', total_count: 1, total_amount: 3e6, rows: [] }, { kind: 'contracts', total_count: 1, total_amount: 5e6, rows: [{ date: y.start_date, name: 'Sample Vendor 1 Inc.', description: 'Sample purchase', amount: 5e6, original_amount: 4e6, end_date: null, detail: 'competitive', reference: 'SAMPLE-1' }] }]
			}))
		});
		writeSample(`explore/${level}/payees/${b.id}`, {
			meta,
			level,
			id: b.id,
			name: b.name,
			payees: ['Sample Recipient 1'],
			kinds: [{
				key: 'transfers',
				trend: nominalYears('cad', 'transfers', 'Sample payments', 3e6),
				programs: [{ id: 'sample-payment-program', name: 'Sample payment program' }],
				years: years.map((y, i) => ({ fiscal_year: y.fiscal_year, amount: 3e6, ...realChange(!i), unnamed: 1e6, payee_count: 1, headline: null, programs: [{ program: 0, amount: 3e6, unnamed: 1e6, payee_count: 1, payees: [[0, 2e6]] }] }))
			}]
		});
	}
}
write('explore', {
	meta,
	levels: LEVELS.map((level) => ({ level, amount_label: level === 'toronto' ? 'Approved budget' : 'Spending', first_year: yearName(level, EXPLORE_YEARS[0]), last_year: yearName(level, EXPLORE_YEARS[1]), headline: null })),
	notes
});
writeSample('governments', { meta, levels: LEVELS.map((level) => ({ level, bands: [{ ...leader(level), source_url: null }], marked: [] })), cautions: ['Made-up leaders.'] });

// --- votes ------------------------------------------------------------------
const tally = (level) => (level === 'toronto' ? [['City Council', 2, 1]] : [['Sample Party A', 2, 0], ['Sample Party B', 0, 1]]);
for (const level of LEVELS) {
	const fiscal_year = yearName(level, 2025);
	writeSample(`votes/${level}`, {
		meta,
		level,
		kinds: [{ kind: 'sample', description: 'A made-up money measure' }],
		items: [{ id: 'sample-1', session: '1-1', number: 'S-1', title: 'Sample Supply Act', kind: 'sample', fiscal_year, fiscal_year_basis: 'stated', status: 'Passed', sponsor: 'Sample Member 1', introduced_date: null, latest_date: '2025-05-01', votes: [0, 1] }],
		votes: [true, false].map((decides, i) => ({
			id: `sample-vote-${i + 1}`,
			item_id: 'sample-1',
			date: '2025-05-01',
			subject: `Sample vote ${i + 1}`,
			stage: decides ? 'third reading' : 'amendment or procedure',
			decides,
			result: 'Agreed to',
			yeas: 2,
			nays: 1,
			url: null,
			parties: tally(level).map(([party, yes, no]) => ({ party, yes, no, paired: 0, absent: 0, other: 0 }))
		})),
		members: [['Sample Member 1', 0, 'yy'], ['Sample Member 2', 0, 'yy'], ['Sample Member 3', 1, 'nn']].map(([name, side, ballots]) => ({ name, parties: [tally(level)[Math.min(side, tally(level).length - 1)][0]], districts: [`Sample district ${name.at(-1)}`], ballots })),
		cautions: ['Made-up votes.'],
		sources: [levelSrc[level]]
	});
}
write('votes', {
	meta,
	stats: LEVELS.map((level) => stat(`${level}_votes`, `Sample ${level} votes`, 2, 'count', '2025', null, null, levelSrc[level])),
	levels: LEVELS.map((level) => ({
		level,
		periods: [
			{
				key: yearName(level, 2025),
				label: yearName(level, 2025),
				years: [yearName(level, 2025)],
				items: [0],
				votes: 2,
				deciding: 1,
				deciding_with_ballots: 1,
				by_party: { votes: 1, rows: tally(level).map(([party, yes, no]) => ({ party, yes, no, other: 0 })), sources: [levelSrc[level]] }
			}
		],
		cautions: ['Made-up votes.']
	})),
	notes
});

// --- ridings ----------------------------------------------------------------
write('ridings', {
	meta,
	years: ['2024-25', '2025-26'].map((fiscal_year, i) => ({ fiscal_year, complete: !i, grants: 1000, value: 900e6, linked: 400, linked_value: 300e6, linked_share: 0.4, no_riding_stated: 550 })),
	coverage: { rows: ['2024-25', '2025-26'].map((fiscal_year) => ({ fiscal_year, linked: 400, no_riding_stated: 550, not_matched: 50 })), sources: [SRC.grants] },
	ridings: [1, 2, 3].map((n) => ({
		id: `sample-riding-${n}`,
		name: `Sample riding ${n}`,
		province: 'Ontario',
		members: [{ name: `Sample Member ${n}`, party: 'Sample Party A', start_date: '2021-09-20', end_date: null }],
		years: ['2024-25', '2025-26'].map((fiscal_year) => ({ fiscal_year, member: 0, grants: 10 * n, value: round(between(1e6, 9e6), 1000), largest_recipient: `Sample recipient ${n}`, largest_value: 500000 }))
	})),
	sources: [SRC.grants],
	notes
});

// --- flags ------------------------------------------------------------------
const SIGNALS = [
	[SAMPLE_SIGNAL, 'Sample: over plan', 'percent', 'Sample dollars above plan', 'years'],
	['contract_growth', 'Sample: contract grew', 'percent', 'Sample dollars added', 'amount'],
	['missed_targets', 'Sample: targets missed', 'percent', null, 'years']
];
const initiatives = LEVELS.flatMap((level) =>
	SIGNALS.map(([signal, , , amount_label], n) => {
		const amount = amount_label ? round(between(10e6, 400e6), 1000) : null;
		const program = n ? null : 'Sample program 1';
		const id = `sample-${'abc'[n]}`;
		return {
			id: [level, id, ...(program ? ['sample-program-1'] : [])].join('/'),
			level,
			organization_id: id,
			organization: `Sample ${BODY[level]} ${'ABC'[n]}`,
			program,
			program_id: program && 'sample-program-1',
			sector: SECTORS[n][0],
			signals: [
				{
					signal,
					metric: 0.4,
					amount,
					other: null,
					years: [{ fiscal_year: yearName(level, 2024), metric: 0.4, amount, base_amount: amount && amount * 3, count: null, base_count: null }],
					cases: n === 1 ? [{ name: 'Sample Vendor 1 Inc.', detail: 'Sample contract', metric: 0.4, amount, original_amount: 5e6, award_year: yearName(level, 2020), years: [{ fiscal_year: yearName(level, 2024), amount }] }] : [],
					cases_total: n === 1 ? 1 : 0
				}
			]
		};
	})
).sort((a, b) => (b.signals[0].amount ?? 0) - (a.signals[0].amount ?? 0));
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
write('flags', {
	meta,
	signals: SIGNALS.map(([id, label, metric_unit, amount_label, order]) => ({
		id,
		label,
		measure: 'A made-up measure.',
		rule: 'Raised when a made-up threshold is passed.',
		ordinary_reason: 'A made-up reason.',
		metric_label: 'Sample measure',
		metric_unit,
		metric_over: 'highest',
		amount_label,
		other_reading: null,
		order,
		section: null,
		initiatives: LEVELS.length,
		sources: [SRC.infobase]
	})),
	initiatives,
	marked_years: { label: 'the sample years', years: ['2020-21', '2021'] },
	year_end: {
		even_share: 0.0833,
		panels: [{ label: 'federal contracts', level: 'federal', measure: 'count', period_label: '2024-25', months: MONTHS.map((_, i) => ({ month_name: MONTHS[(i + 3) % 12], share: i === 11 ? 0.12 : 0.08 })) }],
		sources: [SRC.contracts]
	},
	month_profile: table(
		MONTHS.map((month_name, i) => ({ month: i + 1, month_name, federal_contract_count: 0.08, federal_contract_value: 0.08, toronto_contract_count: 0.08, toronto_contract_value: 0.08, toronto_card_value: 0.08 })),
		[SRC.contracts]
	),
	notes
});

// --- infrastructure ---------------------------------------------------------
const PLACES = [['Toronto', 43.7, -79.4], ['Ottawa', 45.4, -75.7], ['Hamilton', 43.25, -79.87], ['London', 42.98, -81.25], ['Sudbury', 46.49, -81.0], ['Thunder Bay', 48.38, -89.25], ['Windsor', 42.3, -83.0], ['Kingston', 44.23, -76.5]];
const FAR = [['Vancouver', 49.25, -123.1], ['Calgary', 51.05, -114.07], ['Winnipeg', 49.9, -97.14], ['Halifax', 44.65, -63.6], ['Québec', 46.81, -71.21]];
const projects = Array.from({ length: 120 }, (_, i) => {
	const level = pick(LEVELS);
	const [municipality, lat, lng] = level === 'toronto' ? PLACES[0] : pick(level === 'federal' ? [...PLACES, ...FAR] : PLACES);
	const near = municipality === 'Toronto' ? 0.07 : 0.05;
	const located = rand() > 0.08;
	const total = round(10 ** between(5.7, 9.1), 1000);
	return {
		level,
		project_id: `SAMPLE-P-${i + 1}`,
		title: `Sample ${pick(['transit line', 'hospital wing', 'bridge repair', 'water main', 'school addition', 'community centre'])} ${i + 1}`,
		category: pick(['Transit', 'Health care', 'Roads and bridges', 'Water', 'Education', 'Communities']),
		municipality,
		latitude: located ? Number((lat + between(-near * 0.5, near)).toFixed(4)) : null,
		longitude: located ? Number((lng + between(-near * 2, near * 2)).toFixed(4)) : null,
		province: level === 'federal' ? pick(['ON', 'QC', 'BC', 'NS']) : null,
		recipient: level === 'federal' ? `Sample recipient ${i + 1}` : null,
		status: pick(['Planning', 'Under construction', 'Complete']),
		start_date: day(2019, 2025),
		end_date: day(2026, 2031),
		total_cost: total,
		government_contribution: round(total * between(0.2, 0.9), 1000)
	};
}).sort((a, b) => b.total_cost - a.total_cost);
const only = (row, keys) => Object.fromEntries(keys.map((k) => [k, row[k]]));
const byLevel = LEVELS.map((level) => [level, projects.filter((p) => p.level === level)]).filter(([, rows]) => rows.length);
const having = (rows, status) => rows.filter((p) => p.status === status).length;
const sum = (rows, key) => rows.reduce((a, p) => a + p[key], 0);
for (const [level, rows] of byLevel) {
	const keys = ['project_id', 'title', 'category', 'municipality', 'province', 'recipient', 'status', 'start_date', 'end_date', 'total_cost', 'government_contribution'];
	writeSample(`infrastructure/${level}`, { meta, projects: table(rows.map((p) => only(p, keys)), [SRC.infra]) });
}
write('infrastructure', {
	meta,
	stats: [
		...byLevel.map(([level, rows]) => stat(`${level}_projects`, `Sample ${level} projects listed`, rows.length, 'count', 'Dec 2026', null, null, SRC.infra)),
		stat('ward', 'Toronto capital plan', 59.6e9, 'cad', '2026-2035', 57.1e9, '2025-2034', SRC.toronto)
	],
	top_projects: byLevel.map(([level, rows]) => ({
		level,
		unit: 'cad',
		period_label: 'Newest list',
		apart: null,
		rows: rows.slice(0, 20).map((p) => ({ label: p.title, value: p.total_cost, level: null, note: p.latitude === null ? 'No published location' : null })),
		sources: [SRC.infra]
	})),
	project_totals: {
		rows: byLevel.map(([level, rows]) => {
			const located = rows.filter((p) => p.latitude !== null).length;
			return {
				level,
				projects: rows.length,
				with_cost: rows.length,
				total_cost: sum(rows, 'total_cost'),
				government_contribution: sum(rows, 'government_contribution'),
				located,
				located_share: Number((located / rows.length).toFixed(4)),
				complete: having(rows, 'Complete'),
				under_construction: having(rows, 'Under construction'),
				planning: having(rows, 'Planning'),
				other_status: 0,
				named_elsewhere: 0,
				listed: rows.length
			};
		}),
		sources: [SRC.infra]
	},
	project_map: {
		rows: byLevel.flatMap(([, rows]) => rows.filter((p) => p.latitude !== null)).map((p) => only(p, ['level', 'title', 'category', 'municipality', 'status', 'latitude', 'longitude', 'total_cost'])),
		sources: [SRC.infra]
	},
	ward_capital: {
		...bars('cad', '2026-2035 capital plan', ['Ward 1', 'Ward 2', 'Ward 3', 'Ward 4'], 2e9, SRC.toronto),
		apart: { label: 'Not tied to a ward', value: 9e9, level: null, note: null }
	},
	notes
});

// --- lists of whole governments' finances --------------------------------------
writeSample('federal_finances/written_off', { meta, ...table([{ fiscal_year: '2024-25', organization: 'Sample Department A', action: 'Written off', law: 'Sample Act', amount: 4e9 }], [SRC.infobase]) });
writeSample('federal_finances/losses', { meta, ...table([{ fiscal_year: '2024-25', organization: 'Sample Department A', kind: 'Public money', amount: 3e8, recovered: 1e8, expected: 1.5e8, not_expected: 5e7 }], [SRC.infobase]) });
writeSample('federal_finances/tax_measures', { meta, ...table([{ measure: 'Sample credit A', group: 'Tax measure', estimate_year: 2024, estimate: 4e10, projection_year: 2027, projection: 4.5e10 }], [SRC.infobase]) });
writeSample('federal_finances/crown_corporations', { meta, ...table([{ fiscal_year: '2024-25', organization: 'Sample corporation A', is_self_supporting: true, from_others: 9e9, from_government: 1e9, expenses: 1e10, net_income: 0, dividends: null }], [SRC.infobase]) });
writeSample('ontario/school_boards', { meta, ...table([{ fiscal_year: '2024-25', board: 'Sample board A', budget: 4e9, spent: 4.1e9, difference: 1e8, gap_share: 0.025, revenue_difference: 1e8, administration: 1e8, surplus: 0 }], [SRC.ontario]) });
writeSample('politicians/attendance', { meta, ...table([{ term: '2022-2026', name: 'Sample Councillor 1', council_sessions: 170, council_attended: 160, council_share: 0.9412, other_sessions: 90, other_attended: 81, other_share: 0.9 }], [SRC.toronto]) });

// --- what members bought and declared, and money in politics ----------------------
const purchase = { period_label: 'January to March 2026', period_start: '2026-01-01', date: '2026-02-01', kind: 'contract', purpose: 'Sample office rental', supplier: 'Sample Vendor 1 Inc.', amount: 9000 };
writeSample('politicians/largest_purchases', { meta, ...table([{ name: 'Sample Member 1', ...purchase }], [SRC.commons]) });
writeSample('politicians/senate_contracts', { meta, ...table([{ office: 'Sample Senate office', supplier: 'Sample Vendor 1 Inc.', subject: 'Sample services', contract_period: 'April 1, 2025 to March 31, 2026', original_value: 1e5, current_value: 1.2e5, last_listed: 'January to March 2026' }], [SRC.commons]) });
writeSample('politicians/trips', { meta, ...table([{ name: 'Sample Member 1', sponsor: 'Sample Society', place: 'Sample City', start_date: '2025-05-01', end_date: '2025-05-05', disclosed_date: '2025-06-01' }], [SRC.commons]) });
writeSample('politicians/ontario_ministries', { meta, ...table([{ fiscal_year: '2025-26', organization: 'Sample Ministry A', role: 'staff', travel: 9000, hospitality: null, other: null, total: 9000 }], [SRC.ontario]) });
writeSample('politicians/ontario_ministers', { meta, ...table([{ fiscal_year: '2025-26', name: 'Sample Minister', role: 'minister', ministry: 'Sample Ministry A', travel: 9000, hospitality: 100, total: 9100 }], [SRC.ontario]) });
writeSample('politicians/members/mp-sample-member-1', {
	meta,
	name: 'Sample Member 1',
	role: 'mp',
	purchases: table([{ fiscal_year: '2025-26', purchase: 'Sample office space', amount: 50000, lines: 40, middle: 48000, is_incomplete: false }], [SRC.commons]),
	largest: table([purchase], [SRC.commons]),
	declarations: table([{ disclosed_date: '2025-06-01', kind: 'gift', given_by: 'Sample Society', place: null, start_date: '2025-05-01', end_date: '2025-05-01', remark: null, penalty: null }], [SRC.commons])
});
writeSample('politics_money/city_candidates', { meta, ...table([{ candidate: 'Sample Candidate A', office: 'City councillor', ward: 'Ward 1', amount: 40000, contributions: 90 }], [SRC.toronto]) });
writeSample('politics_money/city_clients', { meta, ...table([{ client: 'Sample Company A Inc.', year: 2025, contacts: 80, before: 60, registrations: 3 }], [SRC.toronto]) });
writeSample('transportation/community_building_fund', {
	meta,
	...table([{ recipient: 'Sample town A', kind: 'City', province: 'Ontario', fiscal_year: '2026-27', amount: 2e7, prior_amount: 1.9e7, all_years: 3e8, since: '2005-06' }], [SRC.commons])
});
writeSample('politics_money/ridings', { meta, ...table([{ year: 2025, riding: 'Sample Riding 1', party: 'Sample Party A', recipient: 'riding_association', amount: 90000, contributions: 150 }], [SRC.commons]) });
apart(() => {
	const given = { ...SRC.commons, name: 'SAMPLE of Elections Canada, contributions', basis: basis('contributions') };
	const lines = (list) => list.map(([key, label, size]) => ({ key, label, points: YEARS.map((y) => [`${y}-01-01`, round(size * between(0.7, 1.3), 1000)]) }));
	write('politics_money', {
		meta,
		stats: [stat('parties', 'Sample contributions to parties', 60e6, 'cad', '2025', 50e6, '2024', given)],
		party_ranking: bars('cad', '2025', ['Sample Party A', 'Sample Party B', 'Sample Party C'], 30e6, given),
		parties_over_time: nominalOnly('cad', lines([['party_0', 'Sample Party A', 30e6], ['party_1', 'Sample Party B', 15e6], ['others', 'All other parties', 5e6]]), given),
		recipient_types: nominalOnly('cad', lines([['party', 'Parties', 50e6], ['riding_association', 'Riding associations', 15e6]]), given),
		donors_to_parties: { grain: 'year', unit: 'cad', events: [], series: lines([['individual', 'People', 40e6], ['business', 'Businesses', 10e6]]), sources: [given] },
		donors_to_candidates: { grain: 'year', unit: 'cad', events: [], series: lines([['individual', 'People', 10e6], ['business', 'Businesses', 4e6]]), sources: [given] },
		gift_sizes: { period_label: '2025', rows: ['A', 'B'].map((x) => ({ party: `Sample Party ${x}`, up_to_200: 9e6, up_to_500: 6e6, up_to_1000: 3e6, above_1000: 8e6 })), sources: [given] },
		top_ridings: bars('cad', '2025', ['Sample Riding 1', 'Sample Riding 2'], 5e5, given),
		record_lists: { ridings: 1, city_candidates: 1, city_clients: 1 },
		public_support: nominalOnly('cad', lines([['election_costs', 'Election costs paid back', 40e6], ['allowance', 'Allowance to parties', 20e6]]), SRC.infobase),
		tax_credit: nominalOnly('cad', lines([['credit', 'Sample tax credit', 35e6]]), SRC.infobase),
		ontario_support: nominalOnly('cad', lines([['party_0', 'Sample Party A', 5e6], ['party_1', 'Sample Party B', 4e6]]), SRC.ontario),
		lobbying: bars('count', 'Sample day', ['Sample consultants', 'Sample staff'], 3000, SRC.ontario),
		city_offices: bars('cad', '2018', ['Sample councillor', 'Sample mayor'], 5e6, given),
		city_mayor: bars('cad', '2018', ['Sample Candidate A', 'Sample Candidate B', 'All others'], 2e6, given),
		city_gift_sizes: { period_label: '2018', rows: ['mayor', 'councillor'].map((x) => ({ office: `Sample ${x}`, up_to_200: 1e5, up_to_500: 5e5, up_to_1000: 4e5, above_1000: 2e6 })), sources: [given] },
		city_contacts: {
			grain: 'year',
			unit: 'count',
			events: [],
			series: [['members', 'Members of council', 2000], ['member_staff', 'Their staff', 2500], ['city_staff', 'City staff', 1800], ['boards', 'Agencies, boards and advisers', 300]].map(([key, label, size]) => ({
				key,
				label,
				points: YEARS.map((y) => [`${y}-01-01`, Math.round(size * between(0.7, 1.3))])
			})),
			sources: [SRC.toronto]
		},
		city_contacted: bars('count', '2025', ['Sample councillors', 'Sample division A', 'Sample division B'], 3000, SRC.toronto),
		city_members: table([{ member: 'Sample Member A', year: 2025, contacts: 210, in_person: 80, before: 190 }], [SRC.toronto]),
		city_subjects: bars('count', '2025', ['Sample planning', 'Sample technology'], 2000, SRC.toronto),
		city_clients: bars('count', '2025', ['Sample Company A Inc.', 'Sample Association B'], 200, SRC.toronto),
		city_funding: bars('count', 'Sample day', ['Federal', 'Ontario', 'Toronto'], 150, SRC.toronto),
		missing: [{ source: 'Sample missing register', level: 'Ontario', status: 'blocked', reason: 'Made-up reason.', checked: '2026-12-23' }],
		notes
	});
});

// --- transportation and health ------------------------------------------------
apart(() => {
	/** A yearly line from 2014, moved a little up or down at random. */
	const line = (key, label, start, end, to = 1, day = '01-01') => ({
		key,
		label,
		points: YEARS.slice(3).map((y, i, all) => [`${y}-${day}`, Number(round((start + ((end - start) * i) / (all.length - 1)) * between(0.97, 1.03), to).toFixed(4))])
	});
	const lines = (unit, list, source, extra = {}) => ({ ...nominalOnly(unit, list, source), ...extra });
	const parts = (unit, series, source) => ({ grain: 'year', unit, events: [], series, sources: [source] });
	const own = initiatives.find((i) => i.level === 'toronto' && i.signals[0].signal === SAMPLE_SIGNAL);
	const signal = {
		id: SAMPLE_SIGNAL,
		label: 'Sample: over plan',
		measure: 'A made-up measure.',
		rule: 'Raised when a made-up threshold is passed.',
		ordinary_reason: 'A made-up reason.',
		metric_label: 'Sample measure',
		metric_unit: 'percent',
		metric_over: 'highest',
		amount_label: 'Sample dollars above plan',
		other_reading: null,
		order: 'years',
		section: null,
		initiatives: 1,
		sources: [SRC.toronto]
	};
	write('transportation', {
		meta,
		stats: [stat('ttc_net_cost_per_trip', 'Sample cost per trip', 3.21, 'cad_each', '2025', 3.05, '2024', SRC.toronto), stat('ttc_trips', 'Sample trips', 412e6, 'count', '2025', 405e6, '2024', SRC.toronto)],
		ttc_who_pays: parts('cad_each', [line('fares', 'Paid by riders', 2, 2.5, 0.01), line('rest', 'Not covered by fares', 1, 3, 0.01)], SRC.toronto),
		ttc_cost_index: lines('percent', [line('published', 'As published', 0.8, 1.4, 0.001), line('constant', 'After inflation', 0.95, 1.2, 0.001)], SRC.toronto),
		ttc_trips_index: lines('percent', [line('trips', 'Trips', 1, 0.8, 0.001)], SRC.toronto),
		ttc_net_cost: lines('cad_each', [line('nominal', 'As published', 1, 3, 0.01), line('constant', 'In 2025 dollars', 1.3, 3, 0.01)], SRC.toronto),
		ttc_running_funding: lines('cad_each', [line('toronto', 'City and other income', 300, 400, 0.01), line('ontario', 'Ontario', 30, 40, 0.01), line('federal', 'Federal', 1, 2, 0.01)], SRC.toronto),
		ttc_building_funding: lines('cad_each', [line('ontario', 'Ontario', 40, 50, 0.01), line('federal', 'Federal', 100, 120, 0.01)], SRC.toronto),
		ttc_against_past: apart(() => nominalOnly('percent', [line('toronto', 'TTC', 0.35, 0.45, 0.001), line('average', 'TTC average, 2015 to 2019', 0.6, 0.6, 0.001)], SRC.toronto)),
		transit_tests: table(
			['A', 'B'].map((x, i) => ({ municipality: `Sample town ${x}`, trips: 2e6, fare_share: 0.3, fare_share_before: 0.4, fall: 0.1, below_past: true, net_cost_per_trip: 4 + i, above_peers: i === 1 })),
			[SRC.toronto]
		),
		transit_compared: bars('cad_each', '2025', ['Sample town A', 'Sample town B', 'Sample town C'], 9, SRC.toronto),
		ttc_budget: both([yearly('toronto', 'budget', 'Approved operating budget', 2.6e9)], SRC.toronto),
		ttc_budget_changes: table([2025, 2024].map((y) => ({ year: String(y), budget: 2.6e9, budget_change: 0.04, prices_change: 0.02, trips_change: null, cost_change: 0.03 })), [SRC.toronto]),
		ttc_capital: parts('cad', [line('reason_1', 'Sample repairs', 6e8, 8e8, 1000), line('reason_2', 'Sample growth', 1e8, 2e8, 1000)], SRC.toronto),
		ttc_projects: bars('cad', '2026 to 2035', ['Sample trains', 'Sample tracks', 'Sample buses'], 2e9, SRC.toronto),
		ttc_pay: lines('count', [line('listed', 'Paid $100,000 or more', 2000, 9000), line('indexed', 'After inflation', 100, 140)], SRC.ontario),
		signals: [signal],
		initiatives: [own],
		marked_years: { label: 'the sample years', years: ['2020-21', '2021'] },
		ttc_contracts: table([{ contract_date: '2025-05-01', organization: 'Sample Division', vendor: 'Sample Vendor 1 Inc.', description: 'Sample track work', value: 2e6, procurement_method: 'competitive' }], [SRC.toronto]),
		ttc_audits: table([{ title: 'Sample audit report', published: '2025-03-01', url: 'https://example.com/report', is_read: false }], [SRC.toronto]),
		go_subsidy: lines('cad_each', [line('subsidy', 'Sample subsidy', 19, 15, 0.01, '04-01'), line('fares', 'Sample fares', 7, 8, 0.01, '04-01')], SRC.ontario),
		trips_monthly: {
			...nominalOnly('count', [['ttc', 'Sample city transit', 35e6], ['metrolinx', 'Sample regional trains', 6e6], ['canada', 'All sample transit', 150e6]].map(([key, label, size]) => ({ key, label, points: months(2024, 2025).map((d) => [d, round(size * between(0.85, 1.1), 1000)]) })), SRC.fiscal),
			grain: 'month'
		},
		transit_projects: bars('cad', 'Newest list', ['Sample line 1', 'Sample line 2', 'Sample station'], 9e9, SRC.infra),
		organizations: LEVELS.map((level) => ({ level, ...bars('cad', '2025', ['A', 'B', 'C'].map((x) => `Sample ${BODY[level]} ${x}`), 5e9, levelSrc[level]) })),
		late_projects: bars('percent', 'Sample projects', ['Sample roads', 'Sample transit', 'Sample paths'], 0.09, SRC.infra),
		late_project_list: table([{ title: 'Sample bridge', category: 'Sample roads', recipient: 'Sample town', province: 'ON', planned_end: '2020-06-30', actual_end: '2022-06-30', months_late: 24, total_cost: 4e6 }], [SRC.infra]),
		highways: bars('count', 'Sample program', ['Up to $10 million', '$10 million to $25 million', 'Over $25 million'], 300, SRC.infra),
		gas_tax: table([{ municipality: 'Sample town A', year: '2025', amount: 2e8, share: 0.5, prior_amount: 1.9e8 }], [SRC.toronto]),
		ttc_long_run: apart(() => lines('count', [line('trips', 'Trips', 5e8, 4e8)], SRC.toronto)),
		city_fund: apart(() => lines('cad', [line('set_aside', 'Set aside by Ottawa', 1.5e8, 1.8e8, 1, '04-01'), line('counted', 'Counted as income by the City', 1.5e8, 1.8e8)], SRC.toronto)),
		fund_cities: apart(() => bars('cad', '2026-27', ['Sample town A', 'Sample town B'], 1.8e8, SRC.commons)),
		transit_fund: apart(() => bars('cad', 'Ten years', ['Sample service A', 'Sample service B'], 1e9, SRC.commons)),
		transit_fund_list: table([{ recipient: 'Sample service A', province: 'Ontario', amount: 1e9 }], [SRC.commons]),
		record_lists: { community_building_fund: 1 },
		differences: [difference('ttc_budget', 'toronto', 2.6e9)],
		notes
	});
	const hospital = (n, renamed) => ({ hospital: `Sample hospital ${n}`, amounts: [renamed ? null : 9e8 / n, 1e9 / n], change: renamed ? null : 0.11, real_change_per_person: renamed ? null : -0.02, renamed });
	write('health', {
		meta,
		stats: [stat('spending', 'Sample health spending', 90e9, 'cad', '2025-26', 86e9, '2024-25', SRC.ontario)],
		spending: both([yearly('ontario', 'health', 'Sample health ministries', 90e9)], SRC.ontario),
		transfer: lines('cad', [line('paid', 'Paid to Ontario', 12e9, 21e9, 1e6, '04-01'), { key: 'expected', label: 'Expected', points: [['2026-04-01', 22e9], ['2027-04-01', 23e9]] }], SRC.infobase, { partial_after: '2026-04-01', partial_label: 'Expected' }),
		transfer_share: lines('percent', [line('transfer', 'Sample share', 0.25, 0.23, 0.001, '04-01')], SRC.infobase),
		agreements: table([{ fiscal_year: '2025-26', program: 'Sample home care agreement', organization: 'Sample Department', amount: 8e8 }], [SRC.infobase]),
		program_spending: bars('cad', '2025-26', ['Sample hospitals', 'Sample doctors', 'Sample drugs'], 27e9, SRC.ontario),
		programs_vs_plan: { fiscal_year: '2025-26', scope: 'Health programs', budget_label: 'Planned at start', rows: [{ label: 'Sample hospitals', budget: 27e9, actual: 27.4e9 }, { label: 'Sample drugs', budget: 6e9, actual: 5.8e9 }], sources: [SRC.ontario] },
		programs: table([{ program: 'Sample hospitals', organization: 'Sample Ministry', budget: 27e9, actual: 27.4e9, variance: 0.0148 }], [SRC.ontario]),
		largest_hospitals: bars('cad', '2025-26', ['Sample hospital 1', 'Sample hospital 2', 'Sample hospital 3'], 1e9, SRC.ontario),
		hospitals: { headline: null, ...table([hospital(1, false), hospital(2, true)], [SRC.ontario]), years: ['2020-21', '2025-26'] },
		institutions: lines('cad', [line('income', 'Income', 40e9, 63e9, 1e6, '04-01'), line('costs', 'Costs', 40e9, 64e9, 1e6, '04-01'), line('pay', 'Of which pay', 21e9, 32e9, 1e6, '04-01')], SRC.fiscal),
		care_private: lines('cad', [line('income', 'Income', 5e9, 8e9, 1e6), line('costs', 'Costs', 4.8e9, 7.4e9, 1e6)], SRC.fiscal),
		care_public: lines('cad', [line('income', 'Income', 3.5e9, 4.7e9, 1e6), line('costs', 'Costs', 3.7e9, 4.9e9, 1e6)], SRC.fiscal),
		city_services: both(['care', 'ambulances'].map((name, i) => yearly('toronto', `service_${i + 1}`, `Sample ${name}`, 4e8 / (i + 1))), SRC.toronto),
		city_funding: { fiscal_year: '2025', rows: [{ service: 'Sample care', cost: 4e8, from_province: 2.5e8, from_ottawa: null, fees: 6e7, city: 9e7 }], sources: [SRC.toronto] },
		ambulances: bars('percent', '2022', ['Sample level 1', 'Sample level 2', 'Sample level 3'], 0.9, SRC.ontario),
		ambulance_trend: apart(() => lines('percent', [line('arrest', 'Sample level 1', 0.87, 0.81, 0.001), line('level_1', 'Sample level 2', 0.8, 0.79, 0.001)], SRC.toronto)),
		ambulance_calls: apart(() => lines('count', [line('calls', 'Emergency calls', 27e4, 36e4), line('transports', 'Patients transported', 2e5, 24e4)], SRC.toronto)),
		ambulance_wait: apart(() => lines('minutes', [line('wait', 'Nine of ten calls reached within', 12, 14.8, 0.01)], SRC.toronto)),
		older_people: lines('count', [line('over_65', 'Aged 65 or more', 2e6, 3.1e6), line('over_80', 'Aged 80 or more', 5e5, 8e5)], SRC.fiscal),
		differences: [difference('spending', 'ontario', 90e9)],
		notes
	});
});

// --- about ------------------------------------------------------------------
write('about', {
	meta,
	counting: LEVELS.map((level) => ({ level, ways: difference(null, level, TOTAL[level]).rows.map((row) => ({ ...row, here: false })), other_measures: [] })),
	sources: [
		['statcan', null, SRC.fiscal, 'spending', 'Monthly'],
		['gc_infobase', 'federal', SRC.infobase, 'spending', 'Yearly'],
		['federal_contracts', 'federal', SRC.contracts, 'contracts', 'Per contract'],
		['federal_grants', 'federal', SRC.grants, 'grants', 'Per award'],
		['commons_expenses', 'federal', SRC.commons, 'expenses', 'Quarterly'],
		['ontario_accounts', 'ontario', SRC.ontario, 'spending', 'Yearly'],
		['toronto_budget', 'toronto', SRC.toronto, 'spending', 'Yearly']
	].map(([source, level, s, core_table, granularity]) => ({
		source,
		name: s.name,
		level,
		core_table,
		holds: core_table === 'spending' ? 'Spending' : 'Sample records',
		granularity,
		licence: 'Sample licence',
		attribution: 'Made-up attribution.',
		row_count: Math.round(between(500, 90000)),
		counted_as: s.basis.label,
		covers: s.covers,
		data_through: '2026-09-30',
		dated_ahead: 0,
		loaded_at: '2026-12-23',
		caveat: s.caveat,
		url: s.url
	})),
	licences: [
		{ name: 'Sample licence', url: 'https://example.com/licence', conditions: 'Made-up conditions.', attribution: 'Made-up attribution.', read: true, checked: '2026-12-23' }
	],
	held: [{ name: 'Sample reports', publisher: 'Sample Agency', level: 'ontario', needs: 'Made-up consent.', terms_url: 'https://example.com/terms' }],
	consents: [{ publisher: 'Other Sample Agency', date: '2026-12-23', given_by: 'Sample office', covers: 'Made-up use.', url: 'https://example.com/consent' }],
	unavailable: [{ source: 'Sample missing source', level: 'Ontario', status: 'blocked', reason: 'Made-up reason.', checked: '2026-12-23' }]
});

/** Sample charts state no finding: a made-up sentence could be quoted. Their titles fall back to the topic. */
function withoutFindings(value) {
	if (Array.isArray(value)) return value.map(withoutFindings);
	if (!value || typeof value !== 'object') return value;
	const copy = Object.fromEntries(Object.entries(value).map(([k, v]) => [k, withoutFindings(v)]));
	const isChart = Array.isArray(value.sources) && !('total_rows' in value) && !('measures' in value) && !value.meta;
	return isChart ? { headline: null, ...copy } : copy;
}

function write(page, data) {
	const answer = page === 'about' ? {} : { answer: null, answer_counted: null };
	writeSample(page, { ...withoutFindings(data), ...answer });
}

/** @param path without .json; may name a folder, for a list kept out of its page */
function writeSample(path, data) {
	const file = new URL(`${path}.json`, out);
	mkdirSync(new URL('.', file), { recursive: true });
	writeFileSync(file, JSON.stringify(data, null, '\t') + '\n');
}
