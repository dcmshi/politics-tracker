<!-- Page heading, sample-data banner and a last-resort message, shared by every route. -->
<script lang="ts" generics="T extends { meta: PageMeta }">
	import type { Snippet } from 'svelte';
	import type { LoadResult } from '#lib/data/load.ts';
	import type { Level, PageMeta } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { levelCssColor } from '#lib/design/palette.ts';

	interface Props {
		title: string;
		intro: string;
		/** Adds the government's colour to the heading. */
		level?: Level;
		result: LoadResult<T>;
		children: Snippet<[T]>;
	}
	let { title, intro, level, result, children }: Props = $props();
</script>

<svelte:head>
	<title>{title} | Public Money Tracker</title>
	<meta name="description" content={intro} />
</svelte:head>

{#if result.status === 'sample'}
	<div class="banner" role="note">
		<strong>Sample data.</strong> Every figure and name on this page is made up to show the layout. Do not quote it.
		{#if result.problem}<br />The real file has a problem: {result.problem}.{/if}
	</div>
{/if}

<header>
	<h1>
		{#if level}<span class="key" style:background={levelCssColor(level)}></span>{/if}{title}
	</h1>
	<p>{intro}</p>
	{#if result.status === 'live'}
		<p class="updated">Updated {fmt.date(result.data.meta.generated_at)}</p>
	{/if}
</header>

{#if result.data}
	<div class="body">{@render children(result.data)}</div>
{:else}
	<div class="banner" role="alert">
		<strong>This page’s data did not load.</strong> Try reloading the page. Detail: {result.problem}.
	</div>
{/if}

<style>
	header {
		margin-bottom: var(--s5);
	}
	header p {
		margin-top: var(--s2);
		max-width: 68ch;
		color: var(--ink-2);
	}
	header .updated {
		font-size: var(--text-sm);
	}
	.key {
		display: inline-block;
		width: 0.62em;
		height: 0.62em;
		border-radius: 3px;
		margin-right: 0.4em;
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
</style>
