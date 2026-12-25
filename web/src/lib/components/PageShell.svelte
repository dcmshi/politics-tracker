<!--
	The first screen of every page, in one order: what it covers, what it answers, up to three
	numbers (on a phone), the lead chart. Then the folded cautions and the page's own sections.
-->
<script lang="ts" generics="T extends { meta: PageMeta; answer?: string | null; answer_counted?: Counted | null; stats?: Stat[]; notes?: DataNote[] }">
	import type { Snippet } from 'svelte';
	import type { LoadResult } from '#lib/data/load.ts';
	import { generalNotes, providePage } from '#lib/data/page-context.ts';
	import type { Counted, DataNote, Level, PageMeta, Stat } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import CountedAs from './CountedAs.svelte';
	import LevelFlag from './LevelFlag.svelte';
	import PageFiles from './PageFiles.svelte';
	import PageHead from './PageHead.svelte';
	import PageTabs from './PageTabs.svelte';
	import Notes from './Notes.svelte';
	import StatRow from './StatRow.svelte';

	interface Props {
		title: string;
		/** What the page covers, in a sentence or two: the first thing under the title. */
		intro: string;
		/** Adds the government's colour to the heading, and its flag at the far end of the line. */
		level?: Level;
		/** Shows the national flag by the heading, on pages about the whole country. */
		flag?: boolean;
		result: LoadResult<T>;
		/** The one chart a reader should see first. */
		lead?: Snippet<[T]>;
		/** The page's sections. Leave out on a page that is all lead. */
		children?: Snippet<[T]>;
	}
	let { title, intro, level, flag = false, result, lead, children }: Props = $props();

	const page = $derived(result.data as (T & Record<string, unknown>) | null);
	providePage(
		() => page,
		() => result.status === 'sample'
	);
	const answer = $derived(page?.answer ?? null);

	/** Links to the page's sections, read from the page itself so the two cannot differ. */
	let body = $state.raw<HTMLElement>();
	let sections = $state.raw<{ id: string; label: string }[]>([]);
	/** The section being read. */
	let current = $state<string | null>(null);
	/** Whether the reader is above the first section, where none is current. */
	let above = $state(true);
	let bar = $state.raw<HTMLElement>();
	$effect(() => {
		void page;
		const found = [...(body?.querySelectorAll('section[id]') ?? [])];
		sections = found.map((s) => ({ id: s.id, label: s.querySelector('h2')?.textContent ?? s.id }));
		const inView = new Set<string>();
		// A line a third of the way down the screen: the section that crosses it is the one being read.
		const watch = new IntersectionObserver(
			(changes) => {
				for (const c of changes) if (c.isIntersecting) inView.add(c.target.id);
					else inView.delete(c.target.id);
				current = found.find((s) => inView.has(s.id))?.id ?? null;
				above = found[0]?.getBoundingClientRect().top > innerHeight / 3;
			},
			{ rootMargin: '-33% 0px -66% 0px' }
		);
		for (const s of found) watch.observe(s);
		return () => watch.disconnect();
	});
	$effect(() => {
		const link = current && bar?.querySelector<HTMLElement>(`a[href="#${current}"]`);
		if (link && bar) bar.scrollLeft = link.offsetLeft - bar.clientWidth / 3;
		else if (above && bar) bar.scrollLeft = 0;
	});
</script>

<PageHead {title} description={answer ?? intro} />

{#if result.status === 'sample'}
	<div class="banner" role="note">
		<strong>Sample data.</strong> Every figure and name on this page is made up to show the layout. Do not quote it.
		{#if result.problem}<br />The real file has a problem: {result.problem}.{/if}
	</div>
{/if}

<header>
	<div class="title">
		<h1>
			{#if level}<span class="key" style:background={levelCssColor(level)}></span>{/if}{title}{#if flag}&nbsp;<LevelFlag level="federal" height="0.72em" decorative />{/if}
		</h1>
		{#if level}<LevelFlag {level} height="2.25rem" />{/if}
	</div>
	<PageTabs />
	<p>{intro}</p>
	{#if answer}<p class="answer">{fmt.keepYears(answer).replace(/\.?$/, '.')}</p>{/if}
	{#if answer && page?.answer_counted}<CountedAs {...page.answer_counted} />{/if}
</header>

{#if page}
	<div class="body" bind:this={body}>
		{#if children}
			<nav aria-label="On this page" bind:this={bar}>
				<a href="#main">Top</a>
				{#each sections as s (s.id)}<a href="#{s.id}" aria-current={s.id === current ? 'location' : undefined}>{s.label}</a>{/each}
			</nav>
		{/if}
		<!-- The parts before the first section need a heading of their own, or chart titles would hang under nothing. -->
		{#if page.stats || lead}<h2 class="visually-hidden">At a glance</h2>{/if}
		{#if page.stats}<StatRow stats={page.stats} />{/if}
		{@render lead?.(page)}
		{#if page.notes}
			<Notes
				notes={generalNotes(page)}
				updated={result.status === 'live' ? `Updated ${fmt.date(page.meta.generated_at)}` : null}
			/>
		{/if}
		{@render children?.(page)}
		<PageTabs next />
		{#if result.status === 'live'}<PageFiles page={result.page} />{/if}
	</div>
{:else}
	<div class="banner" role="alert">
		<strong>This page’s data did not load.</strong> Try reloading the page. Detail: {result.problem}.
	</div>
{/if}

<style>
	header {
		margin-bottom: var(--s3);
	}
	.title {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--s5);
	}
	header p {
		margin-top: var(--s2);
		max-width: 68ch;
		color: var(--ink-2);
	}
	header .answer {
		margin-top: var(--s3);
		color: var(--ink);
		font-size: var(--text-lg);
		line-height: 1.35;
	}
	.key {
		display: inline-block;
		width: 0.62em;
		height: 0.62em;
		border-radius: 3px;
		margin-right: 0.4em;
	}
	/* Stays in view down a long page. Cut off at the edge of the screen, so it shows there is more. */
	nav {
		position: sticky;
		top: 0;
		z-index: 6;
		display: flex;
		gap: var(--s5);
		overflow-x: auto;
		scrollbar-width: none;
		white-space: nowrap;
		font-size: var(--text-sm);
		background: var(--plane);
		border-bottom: 1px solid var(--rule);
		margin-inline: calc(-1 * var(--side));
		padding-inline: var(--side);
		mask-image: linear-gradient(to right, #000 calc(100% - 2.5rem), transparent);
	}
	nav a {
		display: flex;
		align-items: center;
		min-height: max(var(--tap), 2.5rem);
		color: var(--ink-2);
		text-decoration: none;
		border-bottom: 2px solid transparent;
	}
	nav a:hover,
	nav a[aria-current] {
		color: var(--ink);
		border-bottom-color: var(--accent);
	}
	nav a:focus-visible {
		outline-offset: -2px;
	}
	.banner {
		background: var(--notice-bg);
		color: var(--notice-ink);
		border: 1px solid var(--notice-edge);
		border-radius: var(--radius);
		padding: var(--s3) var(--s4);
		font-size: var(--text-sm);
		margin-bottom: var(--s5);
	}
	.body {
		display: flex;
		flex-direction: column;
		gap: var(--s5);
	}
	@media print {
		nav {
			display: none;
		}
	}
	@media (max-width: 40rem) {
		header p {
			font-size: var(--text-sm);
		}
		header .answer {
			font-size: var(--text-md);
		}
		.body {
			gap: var(--s4);
		}
	}
</style>
