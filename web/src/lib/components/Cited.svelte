<!-- A statement and, where it rests on an official page rather than on the figures, a link to that page. -->
<script lang="ts">
	import type { Citation } from '#lib/data/types.ts';

	let { text, source }: { text: string; source?: Citation } = $props();
</script>

{text}{#if source}{' '}<a href={source.url} rel="external noopener">{source.name}</a>.{/if}
