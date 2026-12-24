<!-- Cautions a reader needs before using the page's figures. -->
<script lang="ts">
	import type { DataNote } from '#lib/data/types.ts';
	let { notes }: { notes: DataNote[] } = $props();
</script>

{#if notes.length}
	<aside aria-label="Read this first">
		<h2>Read this first</h2>
		<ul>
			{#each notes as n (n.title)}
				<li><strong>{n.title}.</strong> {n.text}</li>
			{/each}
		</ul>
	</aside>
{/if}

<style>
	aside {
		border-left: 3px solid var(--notice-edge);
		padding: var(--s1) 0 var(--s1) var(--s4);
		font-size: var(--text-sm);
	}
	h2 {
		font-size: var(--text-md);
		margin-bottom: var(--s2);
	}
	ul {
		padding: 0;
		list-style: none;
		display: grid;
		gap: var(--s2);
	}
	li {
		max-width: 85ch;
		color: var(--ink-2);
	}
	strong {
		color: var(--ink);
	}
</style>
