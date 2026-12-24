import type { FlagKind } from '#lib/data/types.ts';

/** What each flag measures, and the ordinary reason it can appear. The rule itself, with its threshold, comes with the data. */
export const FLAG_KINDS: Record<FlagKind, { label: string; measures: string; benign: string }> = {
	lapsed_budget: {
		label: 'Underspent budget',
		measures: 'Less was spent than was approved or planned for the year.',
		benign: 'Projects slip for reasons such as weather or negotiations, and savings also show up this way.'
	},
	overspent_budget: {
		label: 'Over budget',
		measures: 'More was spent than the plan made before the year began.',
		benign: 'Demand-driven programs grow with need, and budgets are often topped up during the year.'
	},
	capital_delay: {
		label: 'Project past its target date',
		measures: 'A project was still not marked complete a year or more after its published target date. The measure is months late.',
		benign: 'The date or status may not have been updated, and dates move for weather, permits or added work.'
	},
	sole_source: {
		label: 'High sole-source share',
		measures: 'A large share of contract value was awarded without competition.',
		benign: 'Emergencies, patents and security needs can leave only one possible supplier.'
	},
	contract_growth: {
		label: 'Contract grew after award',
		measures: 'The contract is now worth much more than when it was signed.',
		benign: 'Planned option years and added scope are recorded as amendments.'
	},
	vendor_concentration: {
		label: 'Few vendors',
		measures: 'A small number of vendors received most of the contract value.',
		benign: 'Some markets, such as transit vehicles, have few suppliers.'
	},
	consultant_reliance: {
		label: 'Heavy consultant use',
		measures: 'Management and IT consultants make up a large share of contract value.',
		benign: 'Short-term specialist work can cost less than hiring.'
	},
	year_end_spike: {
		label: 'Year-end spike',
		measures: 'The last month of the fiscal year holds far more contracts or purchases than a usual month.',
		benign: 'Annual renewals and grant payments are often scheduled for year-end.'
	},
	missed_target: {
		label: 'Missed targets',
		measures: 'At least half of the organization’s published results targets were not met.',
		benign: 'Targets can be ambitious, or outside the program’s control.'
	},
	audit_finding: {
		label: 'Audit finding',
		measures: 'An auditor general reported a concern.',
		benign: 'The organization may have fixed the issue since the report.'
	}
};
