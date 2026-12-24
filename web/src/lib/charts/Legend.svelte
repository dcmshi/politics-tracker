<!-- Colour key above a chart. Wraps, unlike a canvas legend. With `hidden`, entries switch series on and off. -->
<script lang="ts">
	interface Props {
		items: { key: string; label: string; color: string }[];
		hidden?: string[];
	}
	let { items, hidden = $bindable() }: Props = $props();

	function toggle(key: string) {
		if (!hidden) return;
		const next = hidden.includes(key) ? hidden.filter((k) => k !== key) : [...hidden, key];
		// Hiding the last line would leave an empty chart: show everything again.
		hidden = next.length === items.length ? [] : next;
	}
</script>

<ul>
	{#each items as item (item.key)}
		<li>
			{#if hidden}
				<button aria-pressed={!hidden.includes(item.key)} onclick={() => toggle(item.key)}>
					<span class="key" style:background={item.color}></span>{item.label}
				</button>
			{:else}
				<span class="key" style:background={item.color}></span>{item.label}
			{/if}
		</li>
	{/each}
</ul>

<style>
	ul {
		list-style: none;
		padding: 0;
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1) var(--s4);
		font-size: var(--text-xs);
	}
	button {
		all: unset;
		cursor: pointer;
	}
	button:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	button[aria-pressed='false'] {
		color: var(--ink-2);
		text-decoration: line-through;
	}
	button[aria-pressed='false'] .key {
		opacity: 0.3;
	}
	.key {
		display: inline-block;
		width: 11px;
		height: 11px;
		border-radius: 2px;
		margin-right: 0.4rem;
	}
</style>
