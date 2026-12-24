<script lang="ts">
	import type { Snippet } from 'svelte';
	interface Props {
		title: string;
		intro?: string;
		/** Controls that apply to everything in the section. */
		filters?: Snippet;
		/** Side by side on wide screens. */
		columns?: boolean;
		children: Snippet;
	}
	let { title, intro, filters, columns = false, children }: Props = $props();
</script>

<section>
	<div class="head">
		<h2>{title}</h2>
		{#if intro}<p>{intro}</p>{/if}
	</div>
	{#if filters}<div class="filters">{@render filters()}</div>{/if}
	<div class={["items", { columns }]}>{@render children()}</div>
</section>

<style>
	section {
		margin-top: var(--s5);
		display: flex;
		flex-direction: column;
		gap: var(--s4);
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
	.items {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s5);
	}
	@media (min-width: 80rem) {
		.columns {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
</style>
