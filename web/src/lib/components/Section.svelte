<!-- A titled part of a page. Its title becomes a link at the top of the page. -->
<script lang="ts">
	import type { Snippet } from 'svelte';
	import { slug } from '#lib/data/csv.ts';
	interface Props {
		title: string;
		intro?: string;
		/** Former titles, or those of sections it took in: links to them still lead here. */
		was?: string[];
		/** Controls that apply to everything in the section. */
		filters?: Snippet;
		/** Side by side on wide screens. */
		columns?: boolean;
		children: Snippet;
	}
	let { title, intro, was = [], filters, columns = false, children }: Props = $props();
</script>

<section id={slug(title)}>
	{#each was as old (old)}<span id={slug(old)}></span>{/each}
	<div class="head">
		<h2>{title}</h2>
		{#if intro}<p>{intro}</p>{/if}
	</div>
	{#if filters}<div class="filters">{@render filters()}</div>{/if}
	<div class={['items', { columns }]}>{@render children()}</div>
</section>

<style>
	section {
		margin-top: var(--s5);
		/* Clear of the bar of section links. */
		scroll-margin-top: 4rem;
		display: flex;
		flex-direction: column;
		gap: var(--s4);
	}
	section > span {
		position: absolute;
		scroll-margin-top: 4rem;
	}
	p {
		color: var(--ink-2);
		margin-top: var(--s1);
		max-width: 68ch;
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s3);
		align-items: center;
	}
	.filters:not(:has(*)) {
		display: none;
	}
	.items {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s5);
	}
	@media (max-width: 40rem) {
		section {
			margin-top: var(--s3);
		}
		.items {
			gap: var(--s4);
		}
	}
	@media (min-width: 80rem) {
		.columns {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
</style>
