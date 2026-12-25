<!--
	The drill-down, the same for every government: sector, organization, program, what it was spent
	on, then single records. Each step is a part of the one above it, from one source, for one year.
	Which steps exist, and what to say where one does not, comes with the data. The path is in the
	address, so any view can be shared: ?gov, year, sector, org, program, apart. Beside the steps,
	?org with paid (a kind of payment) and to (a payment program) goes down to who was paid.
-->
<script lang="ts">
	import { tick, untrack } from 'svelte';
	import { beforeNavigate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import ChartFrame from '#lib/charts/ChartFrame.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Bars from '#lib/charts/marks/Bars.svelte';
	import NotNamed from './NotNamed.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import { usePage } from '#lib/data/page-context.ts';
	import { Query, withQuery } from '#lib/data/query.svelte.ts';
	import { LEVELS } from '#lib/data/levels.ts';
	import { searchBox } from '#lib/search.svelte.ts';
	import { METHOD_LABEL } from '#lib/data/methods.ts';
	import type {
		ExploreData,
		ExploreLevelData,
		ExploreNode,
		ExploreOrganizationData,
		ExplorePayeesData,
		ExploreRecord,
		ExploreSeparateData,
		ExploreYearData,
		Level,
		PlanGap,
		RealChange,
		SourceRef
	} from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import Browse from './Browse.svelte';
	import CountedAs from './CountedAs.svelte';
	import type { Column } from './DataTable.svelte';
	import EmptyState from './EmptyState.svelte';
	import InOffice from './InOffice.svelte';
	import LevelFilter from './LevelFilter.svelte';
	import Segmented from './Segmented.svelte';
	import Select from './Select.svelte';
	import SignalBadge from './SignalBadge.svelte';

	interface Props {
		levels: ExploreData['levels'];
		/** The files of the first view, embedded in the page. */
		first: { index: ExploreLevelData; year: ExploreYearData } | null;
	}
	let { levels, first }: Props = $props();
	const query = new Query();
	const page = usePage();
	const REST = 'not-broken-down';
	const SHOWN = 12;

	// --- The path, and the files it needs ---

	interface Files {
		index: ExploreLevelData;
		year: ExploreYearData;
		org: ExploreOrganizationData | null;
		apart: ExploreSeparateData | null;
		payees: ExplorePayeesData | null;
	}
	const level: Level = $derived(levels?.find((l) => l.level === query.get('gov'))?.level ?? levels?.[0]?.level ?? 'federal');

	/** Null when a file did not load; `problem` then says why. */
	let files = $state.raw<Files | null>(untrack(() => (first ? { ...first, org: null, apart: null, payees: null } : null)));
	let problem = $state<string | null>(null);
	/** The view asked for is on its way; the one on screen is still the last. */
	let waiting = $state(false);
	let heading = $state.raw<HTMLElement>();
	let followed = false;
	beforeNavigate((navigation) => {
		followed = navigation.type === 'link' && navigation.to?.url.pathname === navigation.from?.url.pathname;
	});

	async function read(level: Level, year: string | null, org: string | null, apart: string | null, paid: string | null): Promise<Files | string> {
		const from = { sample: page.sample() };
		const index = await loadFile(from, 'explore/*/index', level);
		if (typeof index === 'string') return index;
		const known = index.years?.find((y) => y.fiscal_year === year) ?? index.years?.at(-1);
		if (!known) return 'no years are loaded for this government';
		const [yearFile, orgFile, apartFile] = await Promise.all([
			loadFile(from, 'explore/*/years/*', level, known.fiscal_year),
			org && index.organizations?.some((o) => o.id === org) ? loadFile(from, 'explore/*/organizations/*', level, org) : null,
			apart && index.separate_measures.some((m) => m.key === apart) ? loadFile(from, 'explore/*/separate/*', level, apart) : null
		]);
		for (const file of [yearFile, orgFile, apartFile]) if (typeof file === 'string') return file;
		const found = orgFile as Files['org'];
		const payees = found && paid && found.payee_kinds.includes(paid) ? await loadFile(from, 'explore/*/payees/*', level, found.id) : null;
		if (typeof payees === 'string') return payees;
		return { index, year: yearFile as ExploreYearData, org: found, apart: apartFile as Files['apart'], payees };
	}
	$effect(() => {
		if (!query.live) return;
		let stale = false;
		waiting = true;
		void read(level, query.get('year'), query.get('org'), query.get('apart'), query.get('paid')).then(async (found) => {
			if (stale) return;
			waiting = false;
			problem = typeof found === 'string' ? found : null;
			if (typeof found !== 'string') files = found;
			if (followed) {
				// The list that was clicked is gone: move to what replaced it.
				followed = false;
				await tick();
				heading?.focus();
			}
		});
		return () => {
			stale = true;
		};
	});

	// --- What is on screen ---

	const index = $derived(files?.index);
	const year = $derived(files?.year);
	const org = $derived(files?.org ?? null);
	const apart = $derived(files?.apart ?? null);
	const summary = $derived(index?.years?.find((y) => y.fiscal_year === year?.fiscal_year));
	const orgYear = $derived(org?.years.find((y) => y.fiscal_year === year?.fiscal_year) ?? null);
	/** Who was paid: its own list of programs and years, which begin before the steps do. */
	const paid = $derived(files?.payees?.kinds.find((k) => k.key === query.get('paid')) ?? null);
	const paidKind = $derived(paid ? index?.record_kinds.find((k) => k.key === paid.key) : undefined);
	const paidYear = $derived(paid?.years.find((y) => y.fiscal_year === query.get('year')) ?? paid?.years.at(-1));
	const paidTo = $derived(paid?.programs.findIndex((p) => p.id === query.get('to')) ?? -1);
	const paidProgram = $derived(paidYear?.programs.find((p) => p.program === paidTo) ?? null);
	/** Said beside a year from before the list was complete. */
	const paidCaution = $derived(paid?.trend.events.find((e) => e.kind === 'break' && paidYear && e.date.slice(0, 4) > paidYear.fiscal_year.slice(0, 4))?.text);
	/** The year on screen. */
	const shownYear = $derived(paidYear?.fiscal_year ?? year?.fiscal_year);
	const asked = $derived(org && !paid ? query.get('program') : null);
	const program = $derived(orgYear?.programs.find((p) => p.id === asked) ?? null);
	const sector = $derived(org || apart ? null : (year?.sectors.find((s) => s.id === query.get('sector')) ?? null));
	/** The sector to go back to: the one on the path, or the organization's own. */
	const above = $derived(year?.sectors.find((s) => s.id === (query.get('sector') ?? index?.organizations?.find((o) => o.id === org?.id)?.sector)));
	const apartYear = $derived(apart?.years?.find((y) => y.fiscal_year === year?.fiscal_year) ?? apart?.years?.at(-1));

	const money = $derived(index?.amount_label ?? 'Spending');
	const label = $derived(index ? LEVELS[index.level].label : '');
	const missing = (step: string) => index?.missing.filter((m) => m.step === step).map((m) => m.text).join(' ') || undefined;
	const at = $derived({ gov: index?.level, year: year?.fiscal_year });
	const TOP = { sector: null, org: null, program: null, apart: null, paid: null, to: null };
	const go = (path: Record<string, string | null>) => query.href({ ...at, year: shownYear, ...TOP, ...path });
	const goPaid = (path: Record<string, string | null>) => go({ sector: query.get('sector'), org: org!.id, ...path });

	const crumbs = $derived.by(() => {
		if (!index || !year) return [];
		const list = [{ text: `${label} ${year.fiscal_year}`, href: go({}) }];
		if (apart) list.push({ text: apart.label, href: go({}) });
		const inSector = sector ?? (org ? above : null);
		if (inSector) list.push({ text: inSector.name, href: go({ sector: inSector.id }) });
		if (org) list.push({ text: orgYear?.name ?? org.name, href: go({ sector: query.get('sector'), org: org.id }) });
		if (program) list.push({ text: program.name, href: '' });
		if (paid && paidKind) list.push({ text: `${paidKind.label}, ${shownYear}`, href: goPaid({ paid: paid.key }) });
		if (paid && paidProgram) list.push({ text: paid.programs[paidTo].name, href: '' });
		return list;
	});

	const planWord: Record<PlanGap['measure'], string> = { authority: 'Approved by year-end', budget: 'Approved budget', planned: 'Planned at start' };
	const fromPlan = (p: PlanGap) => `${fmt.percent(Math.abs(p.gap_share ?? 0))} ${p.gap < 0 ? 'below' : 'above'}`;
	const changeText: Record<RealChange['change_status'], string> = {
		ok: '',
		first_year: 'first year published',
		new: 'no figure the year before',
		not_comparable: 'not comparable with the year before'
	};
	const change = (n: RealChange) =>
		n.change_real === null ? changeText[n.change_status] : Math.abs(n.change_real) < 0.0005 ? 'no real change' : `${n.change_real > 0 ? 'up' : 'down'} ${fmt.percent(Math.abs(n.change_real))}`;

	// --- The parts of this step ---

	let by = $state<'program' | 'category'>('program');
	const signalsOn = (id: string | null) => (org?.signals ?? []).filter((s) => s.program_id === id);
	/** The program step splits one program by type of spending, from the organization's grid. */
	const programParts = $derived.by((): ExploreNode[] => {
		if (!orgYear || !program) return [];
		const place = orgYear.programs.indexOf(program);
		return orgYear.program_categories
			.filter((cell) => cell[0] === place)
			.map(([, category, amount, share, real]) => ({ ...orgYear.categories[category], amount, share, change_real: real, change_status: real === null ? 'not_comparable' : 'ok', plan: null }));
	});

	interface Parts {
		title: string;
		description: string;
		headline: string | null;
		nodes: (ExploreNode & { href?: string; ministers?: { name: string }[]; note?: string; rest?: boolean; noName?: boolean })[];
		/** What to say when the step has nothing for this year. */
		none: string | undefined;
		source: SourceRef | null | undefined;
	}
	/** A part of a year's payments, as a bar. Payments are not compared by program from year to year. */
	const payment = (id: string, name: string, amount: number, whole: number, note: string, rest = false) =>
		({ id, name, sector: null, amount, share: whole > 0 ? amount / whole : null, change_real: null, change_status: 'not_comparable', plan: null, note, rest }) as const;
	const count = (n: number, one: string, many: string) => `${n.toLocaleString('en-CA')} ${n === 1 ? one : many}`;
	function paidParts(list: NonNullable<typeof paid>, kind: NonNullable<typeof paidKind>, of: NonNullable<typeof paidYear>): Parts {
		const shared = (amount: number, whole: number) => (whole > 0 ? `${fmt.percent(amount / whole)}` : '');
		if (!paidProgram)
			return {
				title: `By ${kind.by}`,
				description: `${org!.name}, ${of.fiscal_year}. Choose one to see who was paid.`,
				headline: of.headline,
				nodes: of.programs.map((p) => ({
					...payment(list.programs[p.program].id, list.programs[p.program].name, p.amount, of.amount, [shared(p.amount, of.amount), count(p.payee_count, 'named payee', 'named payees')].filter(Boolean).join(' · ')),
					href: goPaid({ paid: list.key, to: list.programs[p.program].id })
				})),
				none: undefined,
				source: kind.source
			};
		const { amount, unnamed, not_named = [], payee_count, payees } = paidProgram;
		const others = amount - (unnamed ?? 0) - not_named.reduce((sum, [, paidOut]) => sum + paidOut, 0) - payees.reduce((sum, [, paidOut]) => sum + paidOut, 0);
		return {
			title: 'Who was paid',
			description: `${list.programs[paidTo].name}, ${of.fiscal_year}. ${payees.length ? 'The largest named payees, spelled as published.' : 'The source names none of them.'}`,
			headline: null,
			nodes: [
				...payees.map(([who, paidOut], i) => payment(`${i}`, files!.payees!.payees[who], paidOut, amount, shared(paidOut, amount))),
				...(payee_count > payees.length ? [payment('others', count(payee_count - payees.length, 'other named payee', 'other named payees'), others, amount, shared(others, amount), true)] : []),
				...not_named.map(([reason, paidOut]) => ({ ...payment(reason, files!.payees!.not_named_labels![reason], paidOut, amount, shared(paidOut, amount)), noName: true })),
				...(unnamed === null ? [] : [{ ...payment('unnamed', 'Payees too small to be named', unnamed, amount, shared(unnamed, amount)), noName: true }])
			],
			none: undefined,
			source: kind.source
		};
	}

	const step = (key: string) => index?.steps.find((s) => s.key === key);
	const parts = $derived.by((): Parts | null => {
		if (!index || !year) return null;
		if (apart)
			return {
				title: apart.label,
				description: `${apart.why} ${apartYear?.fiscal_year ?? ''}.`,
				headline: null,
				nodes: apartYear?.nodes ?? [],
				none: undefined,
				source: apart.source
			};
		if (paid && paidKind && paidYear) return paidParts(paid, paidKind, paidYear);
		if (program)
			return {
				title: 'What it was spent on',
				description: `${program.name}, by type of spending, ${year.fiscal_year}.`,
				headline: null,
				nodes: programParts,
				none: missing('category'),
				source: step('category')?.source
			};
		if (org && by === 'category')
			return {
				title: 'What it was spent on',
				description: `The same ${money.toLowerCase()} by type, ${year.fiscal_year}.`,
				headline: orgYear?.categories_headline ?? null,
				nodes: orgYear?.categories ?? [],
				none: missing('category'),
				source: step('category')?.source
			};
		if (org)
			return {
				title: 'Its programs',
				description: `${money} by program, ${year.fiscal_year}.`,
				headline: orgYear?.programs_headline ?? null,
				nodes: (orgYear?.programs ?? []).map((n) => ({ ...n, href: n.id === REST ? undefined : go({ sector: query.get('sector'), org: org.id, program: n.id }) })),
				none: missing('program'),
				source: step('program')?.source
			};
		if (sector)
			return {
				title: 'Organizations in this sector',
				description: `${money}, ${year.fiscal_year}. An organization that serves several sectors appears in each with only that part.`,
				headline: sector.headline,
				nodes: year.organizations.filter((o) => o.sector === sector.id).map((n) => ({ ...n, href: go({ sector: sector.id, org: n.id }) })),
				none: missing('organization'),
				source: step('organization')?.source
			};
		return {
			title: 'By sector',
			description: `${label} ${money.toLowerCase()}, ${year.fiscal_year}.`,
			headline: year.headline,
			nodes: year.sectors.map((n) => ({ ...n, href: go({ sector: n.id }) })),
			none: undefined,
			source: step('sector')?.source
		};
	});
	const anyPlan = $derived(!!parts?.nodes.some((n) => n.plan));
	const noteOf = (n: ExploreNode & { note?: string }) =>
		n.note ??
		[
			...(n.share === null ? [] : [fmt.percent(n.share)]),
			change(n),
			...(n.plan && Math.abs(n.plan.gap_share ?? 0) >= 0.0005 ? [`${fromPlan(n.plan)} plan`] : []),
			...(org && !program && by === 'program' ? signalsOn(n.id).map((s) => `closer look: ${s.label.toLowerCase()}`) : [])
		]
			.filter(Boolean)
			.join(' · ');

	const rows = $derived((parts?.nodes ?? []).map((n) => ({ ...n, planned: n.plan?.plan ?? null, planned_actual: n.plan?.actual ?? null, gap: n.plan?.gap_share ?? null, who: n.ministers?.map((m) => m.name).join(', ') || null })));
	const columns: Column<(typeof rows)[number]>[] = $derived([
		{ key: 'name', label: 'Name', wide: true },
		{ key: 'amount', label: money, format: 'cad' },
		{ key: 'share', label: 'Share of the step above', format: 'percent' },
		{ key: 'change_real', label: 'Change after inflation', format: 'percent', optional: true },
		{ key: 'planned', label: 'Planned or approved', format: 'cad', optional: true },
		{ key: 'planned_actual', label: 'Actual, counted as the plan is', format: 'cad', optional: true },
		{ key: 'gap', label: 'Above or below plan', format: 'percent', optional: true },
		{ key: 'who', label: 'Responsible minister', wide: true, optional: true }
	]);

	/** The figure the whole step is about. */
	const now = $derived.by(() => {
		if (apart) return apartYear ? { name: apart.label, amount: apartYear.amount, share: null, of: '', plan: null, ...pick(apartYear) } : null;
		if (paid && paidKind && paidYear) {
			const whole = `${paidKind.label.split(',')[0].toLowerCase()} by ${org!.name}`;
			return paidProgram
				? { name: paid.programs[paidTo].name, amount: paidProgram.amount, share: paidYear.amount > 0 ? paidProgram.amount / paidYear.amount : null, of: whole, plan: null, change_real: null, change_status: 'ok' as const }
				: { name: `${paidKind.label}: ${org!.name}`, amount: paidYear.amount, share: null, of: '', plan: null, ...pick(paidYear) };
		}
		if (program) return { name: program.name, amount: program.amount, share: program.share, of: orgYear!.name, plan: program.plan, ...pick(program) };
		if (org) return orgYear ? { name: orgYear.name, amount: orgYear.amount, share: summary ? orgYear.amount / summary.amount : null, of: `all ${label} ${money.toLowerCase()}`, plan: orgYear.plan, ...pick(orgYear) } : null;
		if (sector) return { name: sector.name, amount: sector.amount, share: sector.share, of: `all ${label} ${money.toLowerCase()}`, plan: null, ...pick(sector) };
		return year ? { name: `${label}, all sectors`, amount: year.amount, share: null, of: '', plan: null, ...pick(year) } : null;
	});
	const pick = (n: RealChange) => ({ change_real: n.change_real, change_status: n.change_status });

	const block = $derived(
		parts && {
			headline: parts.headline,
			wholes: now && year ? [{ level: null, period_label: (apart && apartYear?.fiscal_year) || shownYear!, amount: now.amount }] : [],
			sources: [...(parts.source ? [parts.source] : []), ...(anyPlan ? (index?.plan_sources ?? []).map((p) => p.source).filter((s) => s.name !== parts.source?.name) : [])]
		}
	);
	/** Only the whole and its sectors are also counted another way elsewhere on the site. */
	const differences = $derived.by(() => {
		const found = apart || org ? null : sector ? sector.difference : year?.difference;
		return found ? [found] : [];
	});
	const signals = $derived(org && !paid ? signalsOn(program?.id ?? null) : []);
	const notComparable = $derived(paid ? undefined : org?.not_comparable.find((n) => n.fiscal_year === year?.fiscal_year)?.note);

	const years = $derived([...(paid?.years ?? index?.years ?? [])].reverse());
	const recordColumns: Column<ExploreRecord>[] = [
		{ key: 'name', label: 'Paid to or project', wide: true },
		{ key: 'description', label: 'For', wide: true, optional: true },
		{ key: 'amount', label: 'Amount', format: 'cad' },
		{ key: 'original_amount', label: 'Value at award', format: 'cad', optional: true },
		{ key: 'date', label: 'Date', format: 'date', optional: true },
		{ key: 'end_date', label: 'Until', format: 'date', optional: true },
		{ key: 'detail', label: 'Kind', map: METHOD_LABEL, optional: true },
		{ key: 'reference', label: 'Publisher’s reference', optional: true },
		{ key: 'possible_duplicate_of', label: 'May be the same as', optional: true }
	];
	const found = (text: string) => index?.organizations?.find((o) => [o.name, ...o.former_names].some((n) => n.toLowerCase() === text.trim().toLowerCase()));
	const id = $props.id();
</script>

{#if !levels}
	<EmptyState kind="missing" />
{:else if !index || !year}
	<p role="status">{problem ? `This view did not load: ${problem}. Try reloading the page.` : 'Loading…'}</p>
{:else}
	<div class="explorer" aria-busy={waiting}>
		<p class="visually-hidden" role="status">{waiting ? 'Loading…' : ''}</p>
		<div class="controls">
			<LevelFilter
				all={false}
				levels={levels.map((l) => l.level)}
				bind:value={() => index.level, (v) => query.set({ gov: v, year: null, ...TOP })}
			/>
			<Select
				label="Year"
				bind:value={() => shownYear!, (v) => query.set({ gov: index.level, year: v })}
				options={years.map((y) => ({ value: y.fiscal_year, label: y.fiscal_year }))}
			/>
			<label class="find" for="{id}-find">
				<span class="visually-hidden">Go to an organization</span>
				<input
					id="{id}-find"
					type="search"
					list="{id}-names"
					placeholder="Go to an organization"
					onchange={(e) => {
						const text = e.currentTarget.value;
						const hit = found(text);
						if (hit) query.set({ ...at, ...TOP, org: hit.id });
						// Not one of this government's: look for it everywhere.
						else if (text.trim()) searchBox.open(text);
						e.currentTarget.value = '';
					}}
				/>
				<datalist id="{id}-names">
					{#each index.organizations ?? [] as o (o.id)}<option value={o.name}></option>{#each o.former_names as n (n)}<option value={n}>Now {o.name}</option>{/each}{/each}
				</datalist>
			</label>
		</div>

		{#if crumbs.length > 1}
			<nav aria-label="Path">
				<ol>
					{#each crumbs as c, i (i)}
						<li>{#if i < crumbs.length - 1}<a href={c.href} data-sveltekit-reset={false}>{c.text}</a>{:else}<span aria-current="page">{c.text}</span>{/if}</li>
					{/each}
				</ol>
			</nav>
		{/if}

		<header>
			<h2 tabindex="-1" bind:this={heading}>{now?.name ?? org?.name}</h2>
			{#if problem}<p role="alert">The next view did not load: {problem}. This is still the last one.</p>{/if}
			{#if now}
				<p class="amount">
					<strong title={fmt.cadFull(now.amount)}>{fmt.cadCompact(now.amount)}</strong>
					{#if apart}spent{:else if paid}paid{:else}{money.toLowerCase()}{/if} in {(apart && apartYear?.fiscal_year) || shownYear}{#if now.share !== null}, {fmt.percent(now.share)} of {now.of}{/if}{#if change(now)}; {change(now)}{#if now.change_real !== null}{' '}from the year before, after inflation{/if}{/if}.
				</p>
				{#if parts?.source}<CountedAs bases={[parts.source.basis]} />{/if}
				{#if notComparable}<p>{notComparable}.</p>{/if}
				{#if paid && paidKind}
					<p>{paidKind.note}</p>
					{#if paidCaution}<p><strong>{shownYear} is incomplete.</strong> {paidCaution}</p>{/if}
					{#if query.get('to') && !paidProgram}<p>Nothing was paid in {shownYear} under the name in this address, so every one is shown.</p>{/if}
				{/if}
				{#if now.plan}
					<p>
						{planWord[now.plan.measure]}: {fmt.cadCompact(now.plan.plan)}. Spent, counted the same way: {fmt.cadCompact(now.plan.actual)}{#if Math.abs(now.plan.gap_share ?? 0) >= 0.0005}, {fromPlan(now.plan)}{/if}.
					</p>
				{:else if org && !paid && missing('plan')}
					<p>No plan is published beside this figure. {missing('plan')}</p>
				{/if}
			{:else if org}
				<p>Nothing is published for {org.name} in {year.fiscal_year}. Its figures cover {org.years.map((y) => y.fiscal_year).filter((_, i, list) => i === 0 || i === list.length - 1).join(' to ')}.</p>
			{/if}
			{#if asked && orgYear && !program}
				<p>The program in this address is not in the {year.fiscal_year} list, so the whole organization is shown. Programs are renamed often, and plans can come from a source that names them differently.</p>
			{/if}
			{#if summary && !apart && summary.fiscal_year === shownYear}
				<InOffice year={summary} ministers={org ? (orgYear?.ministers ?? []) : undefined} noMinisters={missing('minister')} />
				{#if summary.money_items}
					<p>
						<a href={withQuery(resolve('/votes'), { gov: index.level, period: year.fiscal_year })}>How members voted on the bills and motions behind {year.fiscal_year}</a>: {summary.money_items}
						for the whole government. They cannot be matched to one organization.
					</p>
				{/if}
			{/if}
			{#if signals.length}
				<div class="signals">
					{#each signals as s (s.id + s.signal)}<SignalBadge label={s.label} href={withQuery(resolve('/flags'), { initiative: s.id })} />{/each}
				</div>
			{/if}
		</header>

		{#if parts && (now || !org)}
			<ChartFrame title={parts.title} description={parts.description} headline={parts.headline} {block} {differences} bases={[parts.source?.basis ?? null]} table={{ columns, rows }}>
				{#snippet controls()}
					{#if org && !program && !paid}
						<Segmented
							legend="Break down by"
							bind:value={by}
							options={[
								{ value: 'program', label: step('program')?.label ?? 'Program' },
								{ value: 'category', label: step('category')?.label ?? 'What it was spent on' }
							]}
						/>
					{/if}
				{/snippet}
				{#if parts.nodes.length}
					{const ranked = $derived(parts.nodes.filter((n) => !n.noName))}
					{#if ranked.length}<Bars limit={SHOWN} bars={ranked.map((n) => ({ label: n.name, value: n.amount, text: fmt.cadCompact(n.amount), note: noteOf(n), href: n.href, apart: n.rest || n.id === REST }))} />{/if}
					<NotNamed rows={parts.nodes.filter((n) => n.noName).map((n) => ({ label: n.name, text: fmt.cadCompact(n.amount), note: n.note }))} />
					<p class="note">Shares are of the step above.{#if !paid}{' '}Changes are from the year before, after inflation.{/if}</p>
				{:else}
					<p>Not published for {year.fiscal_year}. {parts.none ?? ''}</p>
				{/if}
			</ChartFrame>
		{/if}

		{#if paid && !paidProgram}
			<TimeSeriesChart title="Paid each year" description="{org!.name}, {paidKind?.label.toLowerCase()}. Dollars as published, not adjusted for inflation." data={paid.trend} level={index.level} />
		{/if}

		{#if !org && !sector && !apart}
			{#each index.separate_measures as m (m.key)}
				<p><a href={go({ apart: m.key })} data-sveltekit-reset={false}>{m.label}</a>: {m.why}</p>
			{/each}
		{/if}

		{#if paid}
			<p><a href={goPaid({})} data-sveltekit-reset={false}>Back to the spending of {org!.name}</a>.</p>
		{:else if program}
			<p>{missing('records')} <a href={go({ sector: query.get('sector'), org: org!.id })} data-sveltekit-reset={false}>See the records of {orgYear!.name}</a>.</p>
		{:else if orgYear}
			{#if orgYear.other_plans.length}
				<Browse
					title="Plans under other program names"
					data={{ rows: orgYear.other_plans, total_rows: orgYear.other_plans.length, sources: index.plan_sources.map((p) => p.source) }}
					columns={[
						{ key: 'name', label: 'Program', wide: true },
						{ key: 'plan', label: 'Planned', format: 'cad' },
						{ key: 'actual', label: 'Actual, same source', format: 'cad' },
						{ key: 'gap_share', label: 'Above or below plan', format: 'percent' }
					]}
				/>
			{/if}
			{#if index.staff_source}
				<section aria-labelledby="{id}-staff">
					<h2 id="{id}-staff">Staff</h2>
					{#if org!.staff}
						<TimeSeriesChart title="Full-time equivalents" description="{org!.name}, by fiscal year. Two people who each work half the time are one." data={org!.staff.people} level={index.level} />
						{#if org!.staff.cost}
							<TimeSeriesChart
								title="Personnel spending per full-time equivalent"
								description="{org!.name}, by fiscal year, not adjusted for inflation. Only spending on its own people is divided: total spending also holds money passed on to others.{org!.staff.cost_note ? ` ${org!.staff.cost_note}` : ''}"
								data={org!.staff.cost}
								level={index.level}
							/>
						{:else if org!.staff.cost_note}
							<p>{org!.staff.cost_note}</p>
						{/if}
					{:else}
						<p>None published for {org!.name}. {missing('staff')}</p>
					{/if}
				</section>
			{/if}
			<section aria-labelledby="{id}-records">
				<h2 id="{id}-records">Records: a different measure</h2>
				{#each index.record_kinds as kind (kind.key)}
					{const list = $derived(orgYear.records.find((r) => r.kind === kind.key))}
					<p>
						<strong>{kind.label}.</strong>
						{#if list}{list.total_count.toLocaleString('en-CA')}{#if kind.by}{' '}named payees{/if} in {year.fiscal_year}, {fmt.cadCompact(list.total_amount)} in all.{:else}None in {year.fiscal_year} under this name.{/if}
						{kind.note}
					</p>
					{#if kind.by && org!.payee_kinds.includes(kind.key)}
						<p><a href={goPaid({ paid: kind.key })} data-sveltekit-reset={false}>See who was paid, by {kind.by} and year</a></p>
					{:else if list}<Browse title={kind.label} data={{ rows: list.rows, total_rows: list.total_count, sources: [kind.source] }} columns={recordColumns} />{/if}
				{/each}
				{#if missing('records')}<p>{missing('records')}</p>{/if}
			</section>
			{#if org!.names.length > 1 || org!.formed_from.length}
				<section aria-labelledby="{id}-names-h">
					<h2 id="{id}-names-h">Name history</h2>
					<ul>
						{#each org!.names as n (n.name + n.first_year)}<li>{n.name}: {n.first_year === n.last_year ? n.first_year : `${n.first_year} to ${n.last_year}`}</li>{/each}
						{#each org!.formed_from as o (o.id)}<li>Formed from <a href={go({ org: o.id })} data-sveltekit-reset={false}>{o.name}</a></li>{/each}
					</ul>
				</section>
			{/if}
		{/if}
	</div>
{/if}

<style>
	.explorer,
	header,
	section {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s4);
	}
	header,
	section {
		gap: var(--s2);
	}
	.controls,
	.signals {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s2) var(--s4);
		align-items: center;
	}
	/* A row of its own on a phone, where it would fit beside the year in one font and not in another. */
	@media (max-width: 40rem) {
		.controls > :global(fieldset) {
			flex-basis: 100%;
		}
	}
	.find {
		flex: 0 1 17rem;
	}
	input {
		width: 100%;
	}
	/* After a moment, so that a quick change does not flicker. */
	.explorer > :global(:not(.controls)) {
		transition: opacity 0.15s;
	}
	.explorer[aria-busy='true'] > :global(:not(.controls)) {
		opacity: 0.45;
		transition-delay: 0.2s;
	}
	nav ol {
		list-style: none;
		padding: 0;
		display: flex;
		flex-wrap: wrap;
		font-size: var(--text-sm);
	}
	nav li {
		display: flex;
		align-items: center;
	}
	nav a {
		display: flex;
		align-items: center;
		min-height: max(1.5rem, var(--tap) - 0.5rem);
	}
	nav li:not(:last-child)::after {
		content: '›';
		margin: 0 var(--s2);
		color: var(--ink-2);
	}
	h2 {
		scroll-margin-top: var(--s4);
	}
	h2:focus:not(:focus-visible) {
		outline: none;
	}
	.amount {
		font-size: var(--text-md);
	}
	.amount strong {
		font-size: var(--text-xl);
		letter-spacing: -0.02em;
	}
	p {
		font-size: var(--text-sm);
		max-width: 80ch;
	}
	.note {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	ul {
		padding-left: 1.2rem;
		font-size: var(--text-sm);
	}
</style>
