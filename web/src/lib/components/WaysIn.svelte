<!-- The questions this site can answer, each leading to its page (see `ask` in nav.ts), and the search. -->
<script lang="ts">
	import { PAGES } from '#lib/nav.ts';
	import { searchBox } from '#lib/search.svelte.ts';
	import SearchIcon from './SearchIcon.svelte';
	const ways = PAGES.filter((p) => p.ask);
</script>

<div>
	<ul>
		{#each ways as p (p.href)}
			<li><a href={p.href}>{p.ask}</a><span>{p.about}</span></li>
		{/each}
	</ul>
	<button class="btn" onclick={() => searchBox.open()}><SearchIcon /> Find a department, program, member or riding</button>
</div>

<style>
	div {
		display: grid;
		gap: var(--s3);
	}
	ul {
		list-style: none;
		padding: 0;
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(17rem, 100%), 1fr));
		gap: 1px;
		background: var(--rule);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		overflow: hidden;
	}
	li {
		position: relative;
		background: var(--surface);
		padding: var(--s3) var(--s4);
	}
	li:hover {
		background: var(--surface-2);
	}
	li:focus-within {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}
	a {
		font-weight: 650;
	}
	a:focus-visible {
		outline: none;
	}
	/* The whole tile is the link. */
	a::after {
		content: '';
		position: absolute;
		inset: 0;
	}
	span {
		display: block;
		font-size: var(--text-sm);
		color: var(--ink-2);
	}
	button {
		justify-self: start;
		text-align: left;
		display: inline-flex;
		align-items: center;
		gap: var(--s2);
	}
</style>
