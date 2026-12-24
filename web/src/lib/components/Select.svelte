<!-- A labelled menu, for choices too many for Segmented. -->
<script lang="ts" generics="T extends string">
	interface Props {
		label: string;
		options: { value: T; label: string }[];
		value: T;
	}
	let { label, options, value = $bindable() }: Props = $props();
</script>

<label>
	{label}
	<select class="btn" bind:value>
		{#each options as o (o.value)}<option value={o.value}>{o.label}</option>{/each}
	</select>
</label>

<style>
	label {
		display: inline-flex;
		align-items: center;
		gap: var(--s2);
		font-size: var(--text-xs);
		font-weight: 550;
		min-width: 0;
		max-width: 100%;
	}
	select {
		min-width: 0;
		max-width: 20rem;
		flex-shrink: 1;
	}
</style>
