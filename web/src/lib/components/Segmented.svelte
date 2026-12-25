<script lang="ts" generics="T extends string">
	interface Props {
		/** Names the group for screen readers. */
		legend: string;
		options: { value: T; label: string }[];
		value: T;
	}
	let { legend, options, value = $bindable() }: Props = $props();
	const name = $props.id();
</script>

<fieldset>
	<legend class="visually-hidden">{legend}</legend>
	{#each options as o (o.value)}
		<label class={{ on: value === o.value }}>
			<input class="visually-hidden" type="radio" {name} value={o.value} bind:group={value} />
			{o.label}
		</label>
	{/each}
</fieldset>

<style>
	fieldset {
		display: inline-flex;
		justify-self: start;
		flex-wrap: wrap;
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: 2px;
		margin: 0;
		background: var(--surface-2);
	}
	label {
		position: relative;
		display: flex;
		align-items: center;
		min-height: calc(var(--tap) - 6px);
		padding: 0.15rem 0.7rem;
		font-size: var(--text-xs);
		font-weight: 550;
		border-radius: 3px;
		cursor: pointer;
		color: var(--ink-2);
	}
	@media (pointer: coarse), (max-width: 40rem) {
		label {
			min-height: var(--tap);
		}
	}
	label:hover {
		color: var(--ink);
	}
	.on {
		background: var(--surface);
		color: var(--ink);
		box-shadow: 0 0 0 1px var(--axis);
	}
	label:has(:focus-visible) {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}
</style>
