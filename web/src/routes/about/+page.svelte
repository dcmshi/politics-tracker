<script lang="ts">
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import ScrollArea from '#lib/components/ScrollArea.svelte';
	import Section from '#lib/components/Section.svelte';
	import { REPOSITORY, REPOSITORY_CONTRIBUTING, REPOSITORY_DATA_GUIDE, REPOSITORY_ISSUES, REPOSITORY_README, SITE_ABOUT, SITE_INDEPENDENCE, SITE_NAME, USE_THE_DATA } from '#lib/config.ts';
	import { asset } from '$app/paths';
	import { WAYS_TITLE } from '#lib/data/counting.ts';
	import { LEVELS } from '#lib/data/levels.ts';
	import type { AccessIssueRow, ConsentRow, CountedRow, CountingGroup, HeldRow, LicenceRow, SourceRow } from '#lib/data/types.ts';
	import { FLAGS } from '#lib/design/flags.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();
	const file = (path: string) => asset(path as Parameters<typeof asset>[0]);

	const columns: Column<SourceRow>[] = [
		{ key: 'name', label: 'Source', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'holds', label: 'Holds' },
		{ key: 'counted_as', label: 'Counted as', wide: true },
		{ key: 'covers', label: 'Years' },
		{ key: 'granularity', label: 'Detail' },
		{ key: 'data_through', label: 'Data through', format: 'date' },
		{ key: 'dated_ahead', label: 'Dated after loading, not counted as newer', format: 'count' },
		{ key: 'loaded_at', label: 'Last updated', format: 'date' },
		{ key: 'row_count', label: 'Records', format: 'count' },
		{ key: 'licence', label: 'Licence', wide: true },
		{ key: 'attribution', label: 'Attribution', wide: true },
		{ key: 'caveat', label: 'Limits', wide: true },
		{ key: 'url', label: 'Link', format: 'link' }
	];
	const licences: Column<LicenceRow>[] = [
		{ key: 'name', label: 'Licence', wide: true },
		{ key: 'conditions', label: 'Conditions', wide: true },
		{ key: 'attribution', label: 'Attribution asked for', wide: true },
		{ key: 'read', label: 'Read on the publisher’s page', format: 'yes_no' },
		{ key: 'checked', label: 'Checked', format: 'date' },
		{ key: 'url', label: 'Terms', format: 'link' }
	];
	const missing: Column<AccessIssueRow>[] = [
		{ key: 'source', label: 'Source', wide: true },
		{ key: 'level', label: 'Government' },
		{ key: 'status', label: 'Status', map: { blocked: 'Blocked', partial: 'Partly loaded', 'not built': 'Not started' } },
		{ key: 'reason', label: 'What happened', wide: true },
		{ key: 'checked', label: 'Last checked', format: 'date' }
	];
	const held: Column<HeldRow>[] = [
		{ key: 'publisher', label: 'Publisher' },
		{ key: 'name', label: 'What it is', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'needs', label: 'Awaiting', wide: true },
		{ key: 'terms_url', label: 'Terms', format: 'link' }
	];
	const consents: Column<ConsentRow>[] = [
		{ key: 'publisher', label: 'Publisher' },
		{ key: 'date', label: 'Date', format: 'date' },
		{ key: 'given_by', label: 'Given by' },
		{ key: 'covers', label: 'What it allows', wide: true },
		{ key: 'url', label: 'Consent', format: 'link' }
	];
	const nameOf = (g: CountingGroup) => (g.level ? LEVELS[g.level].title : 'All governments together');
</script>

{#snippet ways(name: string, caption: string, rows: CountedRow[])}
	<ScrollArea label="{name}: {caption}">
		<table>
			<caption>{caption}</caption>
			<thead><tr><th scope="col">Counted as</th><th scope="col">Newest amount</th><th scope="col">Year</th><th scope="col">What that means</th></tr></thead>
			<tbody>
				{#each rows as r (r.basis.label)}
					<tr><th scope="row">{r.basis.label}</th><td>{fmt.cadCompact(r.amount)}</td><td>{r.period_label}</td><td class="words">{r.basis.definition}</td></tr>
				{/each}
			</tbody>
		</table>
	</ScrollArea>
{/snippet}

<PageShell
	title="About the data"
	intro="{SITE_ABOUT} {SITE_INDEPENDENCE} This page says where the figures come from, how current they are, and what they cannot tell you."
	result={data.result}
>
	{#snippet children(d)}
		<Section
			title={WAYS_TITLE}
			intro="No single source answers every question: one is monthly, another names programs, another sorts every government by the same purposes. Each counts money its own way, so two figures for one government can both be right. Every number on this site says which way it is counted."
		>
			{#each d.counting ?? [] as g (g.level)}
				<article>
					<h3>{nameOf(g)}</h3>
					{#if g.ways.length}{@render ways(nameOf(g), 'Its spending', g.ways)}{/if}
					{#if g.other_measures.length}{@render ways(nameOf(g), 'Other measures, never added to spending', g.other_measures)}{/if}
				</article>
			{:else}
				<EmptyState kind="missing" />
			{/each}
		</Section>
		<Section title="Sources">
			<DataTable caption="Data sources" {columns} rows={d.sources} searchLabel="Search sources" />
		</Section>
		<Section
			title="Licences"
			intro="What each publisher asks of anyone who repeats its figures, in short. Where a page refused our request, the terms are as quoted by a search engine. Read the publisher’s own page before relying on this."
		>
			<DataTable caption="Licences of the sources" columns={licences} rows={d.licences} searchLabel="Search licences" />
		</Section>
		{#if d.held}
			<Section
				title="Held, not published"
				intro="Data whose publisher asks for written consent before it is reused. No figure from it is on this site until the publisher agrees."
			>
				<DataTable caption="Data awaiting its publisher’s consent" columns={held} rows={d.held} />
			</Section>
		{/if}
		{#if d.consents}
			<Section title="Consents given" intro="Publishers whose terms ask for written consent, and who gave it.">
				<DataTable caption="Consents on record" columns={consents} rows={d.consents} />
			</Section>
		{/if}
		<Section title="Not available yet" intro="Sources we want but could not get in full. Gaps on this site often trace back to one of these.">
			<DataTable caption="Sources not available yet" columns={missing} rows={d.unavailable} searchLabel="Search missing sources" />
		</Section>
		<Section title="Reading the figures">
			<dl>
				<div>
					<dt>Detail differs by government</dt>
					<dd>
						Only the federal government publishes monthly spending. Ontario is quarterly at best. Toronto’s
						figures are yearly.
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
		<Section
			title={USE_THE_DATA}
			intro="Everything on this site can be downloaded and reused, by people and by programs such as language models. No key or account is needed."
		>
			<dl>
				<div>
					<dt>Summaries</dt>
					<dd>
						Each page has a summary in plain Markdown, linked at the bottom of the page; a long one is split into a file for each section.
						<a href={file('llms.txt')} rel="external">llms.txt</a> lists them all, and <a href={file('llms-full.txt')} rel="external">llms-full.txt</a> has what every
						page finds in one short file.
					</dd>
				</div>
				<div>
					<dt>Data files</dt>
					<dd>
						Each page also has a JSON file with every figure on it. The <a href={file('data/index.json')} rel="external">catalogue</a>
						describes every file: what it holds, its governments, sources, dates and size, how its money is counted, and its JSON Schema. The
						<a href={REPOSITORY_DATA_GUIDE} rel="external noopener">guide to the data</a> has examples in curl and Python.
					</dd>
				</div>
				<div>
					<dt>Licences</dt>
					<dd>
						The data belongs to its publishers, each under its own licence. The table of sources above names the licence and the
						attribution to use, and the table of licences gives the conditions. Some allow only non-commercial use.
					</dd>
				</div>
				<div>
					<dt>How to cite</dt>
					<dd>
						Name the publisher’s source, the period and how the figure is counted, then “via {SITE_NAME}” with a link to the page. Say when the data
						was loaded{#if data.result.status === 'live'}: this copy, {fmt.date(d.meta.generated_at)}{/if}.
					</dd>
				</div>
				<div>
					<dt>What to keep in mind</dt>
					<dd>
						Never add the three governments together, or contracts and grants to spending. Compare only figures counted the same way. A
						signal is a prompt for a closer look, not proof of waste.
					</dd>
				</div>
			</dl>
		</Section>
		<Section
			title="Contribute"
			intro="The code and the data pipeline behind this site are open. Corrections and new sources are welcome, as GitHub issues or pull requests."
		>
			<dl>
				<div>
					<dt>Report a wrong figure</dt>
					<dd>
						<a href={REPOSITORY_ISSUES} rel="external noopener">Open an issue</a> with the page, the figure, and the published source that says
						otherwise.
					</dd>
				</div>
				<div>
					<dt>Suggest or add a source</dt>
					<dd>
						It has to be published by the government or body it is about. The
						<a href={REPOSITORY_CONTRIBUTING} rel="external noopener">contributing guide</a> explains how to add one and the rules for handling the
						figures.
					</dd>
				</div>
				<div>
					<dt>Run it yourself</dt>
					<dd>
						The <a href={REPOSITORY_README} rel="external noopener">README</a> covers setting up, downloading the data and building the site. The code
						is in the <a href={REPOSITORY} rel="external noopener">public repository</a>.
					</dd>
				</div>
			</dl>
		</Section>
		<Section title="Symbols" intro="Flags identify the governments this site covers. Showing one does not mean that government approves of the site.">
			<dl>
				{#each Object.values(FLAGS) as f (f.name)}
					<div>
						<dt>{f.name}</dt>
						<dd>
							{f.terms} <a href={f.terms_url} rel="external noopener">Terms</a>.
							{f.drawing} <a href={f.drawing_url} rel="external noopener">Wikimedia Commons</a>.
						</dd>
					</div>
				{/each}
				<div>
					<dt>Maple leaf</dt>
					<dd>The leaf beside the site’s name was drawn for this site. It is not a government logo.</dd>
				</div>
			</dl>
		</Section>
	{/snippet}
</PageShell>

<style>
	article {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s3);
	}
	table {
		border-collapse: collapse;
		font-size: var(--text-sm);
		width: 100%;
	}
	caption {
		text-align: left;
		color: var(--ink-2);
		padding: var(--s3) var(--s4) var(--s1);
	}
	th,
	td {
		text-align: left;
		vertical-align: top;
		padding: var(--s2) var(--s4);
		border-bottom: 1px solid var(--rule);
	}
	tbody th {
		font-weight: 550;
		min-width: 11rem;
	}
	td {
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	.words {
		color: var(--ink-2);
		white-space: normal;
		min-width: 18rem;
	}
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
