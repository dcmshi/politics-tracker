<script lang="ts">
	import { resolve } from '$app/paths';
	import BudgetVsActualBars from '#lib/charts/BudgetVsActualBars.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import StackedLineCharts from '#lib/charts/StackedLineCharts.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import type { CityHealthRow, HealthAgreementRow, HealthProgramRow, HospitalRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();

	const agreements: Column<HealthAgreementRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'program', label: 'Program or agreement', wide: true },
		{ key: 'organization', label: 'Paid by', wide: true },
		{ key: 'amount', label: 'Paid to Ontario', format: 'cad' }
	];
	const programs: Column<HealthProgramRow>[] = [
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'organization', label: 'Ministry', wide: true },
		{ key: 'budget', label: 'Planned at start', format: 'cad' },
		{ key: 'actual', label: 'Spent', format: 'cad' },
		{ key: 'variance', label: 'Difference', format: 'percent' }
	];
	const services: Column<CityHealthRow>[] = [
		{ key: 'service', label: 'Service' },
		{ key: 'cost', label: 'Cost', format: 'cad' },
		{ key: 'from_province', label: 'Grants from Ontario', format: 'cad' },
		{ key: 'from_ottawa', label: 'Grants from Ottawa', format: 'cad' },
		{ key: 'fees', label: 'Fees', format: 'cad' },
		{ key: 'city', label: 'Left for the City', format: 'cad' }
	];

	/** One column for each year the file holds. */
	type Hospital = Omit<HospitalRow, 'amounts'> & { [year: `year_${number}`]: number | null };
	const list = $derived(data.result.data?.hospitals ?? null);
	const hospitals = $derived(
		list && { ...list, rows: list.rows.map(({ amounts, ...row }): Hospital => ({ ...row, ...Object.fromEntries(amounts.map((amount, i) => [`year_${i}`, amount])) })) }
	);
	const hospitalColumns: Column<Hospital>[] = $derived([
		{ key: 'hospital', label: 'Hospital corporation', wide: true },
		...(list?.years ?? []).map((year, i) => ({ key: `year_${i}` as const, label: year, format: 'cad_compact' as const })).reverse(),
		{ key: 'change', label: `Change since ${list?.years[0]}`, format: 'percent' },
		{ key: 'real_change_per_person', label: 'Per Ontarian, after inflation', format: 'percent' },
		{ key: 'renamed', label: 'Merged, new or renamed', format: 'yes_no' }
	]);
</script>

<PageShell
	title="Health"
	intro="What Ontario spends on health, what Ottawa sends for it, where the money goes, and what Toronto’s own health services cost."
	result={data.result}
>
	{#snippet lead(d)}
		<TimeSeriesChart
			title="Ontario’s health spending"
			description="The ministries of health and long-term care, complete fiscal years."
			data={d.spending}
			level="ontario"
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="What Ottawa sends">
			<TimeSeriesChart
				title="The Canada Health Transfer to Ontario"
				description="Paid each fiscal year, then what the law sets for the years to come."
				data={d.transfer}
				level="ontario"
			/>
			<TimeSeriesChart
				title="The transfer against Ontario’s health spending"
				description="How large the transfer is next to what the health ministries spent. It is not tied to any service."
				data={d.transfer_share}
				level="ontario"
			/>
			<Browse title="Other federal health money paid to Ontario" data={d.agreements} columns={agreements} searchLabel="Search agreements" />
		</Section>
		<Section title="Where Ontario’s health money goes">
			<RankedBarChart title="The largest health programs" description="Spent in the newest full year, as first counted by the Financial Accountability Office." data={d.program_spending} />
			<BudgetVsActualBars title="Spending against the plan" data={d.programs_vs_plan} />
			<Browse title="Every health program, planned and spent" data={d.programs} columns={programs} searchLabel="Search programs" />
			<p>
				For health spending since the 1970s, counted by the Canadian Institute for Health Information, see <a href="{resolve('/[level=level]', { level: 'ontario' })}#by-sector">Ontario, by sector</a>.
			</p>
		</Section>
		<Section title="Hospitals">
			<RankedBarChart title="Hospitals that get the most operating money" description="Paid by the health ministry to run them, not to build. An order by size." data={d.largest_hospitals} />
			{#if list?.headline}<p>{fmt.keepYears(list.headline)}.</p>{/if}
			<Browse title="Operating money of every hospital, by year" data={hospitals} columns={hospitalColumns} searchLabel="Search hospital" />
			<TimeSeriesChart
				title="The hospitals’ own books"
				description="Income and costs of all Ontario hospitals and other health institutions together."
				data={d.institutions}
				level="ontario"
			/>
		</Section>
		<Section title="Care homes">
			<StackedLineCharts
				title="What care homes take in and spend"
				description="Nursing and residential care homes in Ontario, on one scale. Dollars of each year."
				panels={[
					{ label: 'Privately run', data: d.care_private },
					{ label: 'Publicly run', data: d.care_public }
				]}
			/>
		</Section>
		<Section title="Toronto’s health services">
			<TimeSeriesChart
				title="What the City’s health services cost"
				description="Services the City runs itself. Hospitals and doctors are paid by Ontario."
				data={d.city_services}
				level="toronto"
			/>
			<ShareBarsChart
				title="Who paid for the City’s health services"
				description="Share of each service’s money in the newest year."
				data={d.city_funding}
				parts={[
					{ key: 'from_province', label: 'Ontario', tone: 'mark' },
					{ key: 'from_ottawa', label: 'Ottawa', tone: 'dark' },
					{ key: 'fees', label: 'Fees', tone: 'grey' },
					{ key: 'city', label: 'City', tone: 'light' }
				]}
				name={(r) => ({ label: r.service, note: `Cost ${fmt.cadCompact(r.cost)}` })}
				columns={services}
			/>
		</Section>
		<Section title="How services do, and who needs them" intro="Results and need, not money. Neither is divided into dollars here.">
			<RankedBarChart
				title="Ambulances that arrived in time in Toronto"
				description="Share of calls reached within the City’s own time, most serious first."
				data={d.ambulances}
			/>
			<TimeSeriesChart
				title="Urgent calls reached in time in Toronto, over the years"
				description="Share reached within the City’s own time, for the three most serious kinds of call."
				data={d.ambulance_trend}
				level="toronto"
			/>
			<TimeSeriesChart title="Emergency calls to Toronto’s ambulances" description="Calls through 9-1-1, and patients transported." data={d.ambulance_calls} level="toronto" />
			<TimeSeriesChart
				title="How long the most urgent calls wait in Toronto"
				description="Time within which nine of ten life-threatening calls were reached. One of ten took longer."
				data={d.ambulance_wait}
				level="toronto"
			/>
			<TimeSeriesChart title="Older people in Ontario" description="People on July 1 of each year." data={d.older_people} />
		</Section>
	{/snippet}
</PageShell>
