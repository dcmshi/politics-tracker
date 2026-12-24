<!-- The "not proof of waste" wording is part of the badge on purpose: do not make it optional. -->
<script lang="ts">
	import type { FlagKind } from '#lib/data/types.ts';
	import { FLAG_KINDS } from './flags.ts';
	let { kind }: { kind: FlagKind } = $props();
	const info = $derived(FLAG_KINDS[kind] ?? { label: kind, measures: '', benign: '' });
</script>

<span class="badge" title="{info.measures} {info.benign}">
	<svg viewBox="0 0 12 14" width="11" height="13" aria-hidden="true"
		><path d="M1.5 1v12M1.5 1.8h8.4L7.8 4.7l2.1 2.9H1.5" fill="none" stroke="currentColor" stroke-width="1.5" /></svg
	>
	<span><strong>{info.label}</strong><small>Worth a closer look; not proof of waste</small></span>
</span>

<style>
	.badge {
		display: inline-flex;
		gap: 0.45rem;
		align-items: baseline;
		background: var(--notice-bg);
		color: var(--notice-ink);
		border: 1px solid var(--notice-edge);
		border-radius: var(--radius);
		padding: 0.2rem 0.55rem 0.25rem;
		font-size: var(--text-xs);
		line-height: 1.3;
		white-space: nowrap;
	}
	svg {
		transform: translateY(1px);
	}
	strong {
		display: block;
		font-weight: 650;
	}
	small {
		font-size: 0.75rem;
	}
</style>
