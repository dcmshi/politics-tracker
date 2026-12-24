<script lang="ts">
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import type { AccessIssueRow, SourceRow } from '#lib/data/types.ts';
	let { data } = $props();

	const columns: Column<SourceRow>[] = [
		{ key: 'name', label: 'Source', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{
			key: 'core_table',
			label: 'Holds',
			map: {
				spending: 'Spending',
				contracts: 'Contracts',
				grants: 'Grants',
				payments: 'Payments',
				public_salaries: 'Salaries',
				expenses: 'Expenses',
				bills: 'Bills',
				votes: 'Votes',
				vote_ballots: 'Each member’s votes',
				infrastructure_projects: 'Projects',
				reference_series: 'Prices or population'
			}
		},
		{ key: 'granularity', label: 'Detail' },
		{ key: 'data_through', label: 'Data through', format: 'date' },
		{ key: 'loaded_at', label: 'Last updated', format: 'date' },
		{ key: 'row_count', label: 'Records', format: 'count' },
		{ key: 'licence', label: 'Licence' },
		{ key: 'caveat', label: 'Limits', wide: true },
		{ key: 'url', label: 'Link', format: 'link' }
	];
	const missing: Column<AccessIssueRow>[] = [
		{ key: 'source', label: 'Source', wide: true },
		{ key: 'level', label: 'Government' },
		{ key: 'status', label: 'Status', map: { blocked: 'Blocked', partial: 'Partly loaded', 'not built': 'Not started' } },
		{ key: 'reason', label: 'What happened', wide: true },
		{ key: 'checked', label: 'Last checked', format: 'date' }
	];
</script>

<PageShell
	title="About the data"
	intro="Where the figures come from, how current they are, and what they cannot tell you."
	result={data.result}
>
	{#snippet children(d)}
		<Section title="Sources">
			<DataTable caption="Data sources" {columns} rows={d.sources} searchLabel="Search sources" />
		</Section>
		<Section title="Not available yet" intro="Sources we want but could not get in full. Gaps on this site often trace back to one of these.">
			<DataTable caption="Sources not available yet" columns={missing} rows={d.unavailable} searchLabel="Search missing sources" />
		</Section>
		<Section title="Reading the figures">
			<dl>
				<div>
					<dt>Detail differs by government</dt>
					<dd>
						Only the federal government publishes monthly spending. Ontario is quarterly at best. Toronto’s data files hold
						yearly budgets, not what was spent.
					</dd>
				</div>
				<div>
					<dt>Fiscal years differ</dt>
					<dd>Canada and Ontario run April to March. Toronto runs January to December. “2024–25” starts in April 2024.</dd>
				</div>
				<div>
					<dt>Transfers can look like double spending</dt>
					<dd>
						Federal money sent to Ontario is federal spending, then Ontario spending when the province uses it. Do not add
						the governments together.
					</dd>
				</div>
				<div>
					<dt>Inflation and population</dt>
					<dd>
						Per-person figures are adjusted with Statistics Canada’s consumer price index and population estimates. Use
						them to compare years.
					</dd>
				</div>
				<div>
					<dt>Sectors are our own grouping</dt>
					<dd>
						Governments name their programs differently. We sort them into twelve sectors based on Statistics Canada’s
						functions of government, and some placements are judgement calls.
					</dd>
				</div>
				<div>
					<dt>Spending belongs to governments</dt>
					<dd>
						A department’s spending is not one politician’s spending. We tie people only to their own pay, office expenses
						and votes.
					</dd>
				</div>
				<div>
					<dt>Flags are questions</dt>
					<dd>A flag marks a pattern worth checking. It is not proof of waste or wrongdoing.</dd>
				</div>
			</dl>
		</Section>
	{/snippet}
</PageShell>

<style>
	dl {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(22rem, 100%), 1fr));
		gap: var(--s5);
	}
	dt {
		font-weight: 650;
	}
	dd {
		color: var(--ink-2);
		max-width: 60ch;
	}
</style>
