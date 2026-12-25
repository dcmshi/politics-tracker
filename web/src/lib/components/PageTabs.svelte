<!--
	The pages about one thing, such as a government's spending and its finances, as they are grouped in nav.ts:
	tabs under the title, or at the end of the page (`next`) the others with what they hold. Nothing on a page without others.
-->
<script lang="ts">
	import { familyOf, isAt } from '#lib/nav.ts';
	import { page } from '$app/state';
	let { next = false }: { next?: boolean } = $props();
	const family = $derived(familyOf(page.url.pathname));
	const here = (href: string) => isAt(href, page.url.pathname);
</script>

{#if family && next}
	{#each family.pages.filter((p) => !here(p.href)) as p (p.href)}<p>Next: <a href={p.href}>{p.tab ? `${family.of}: ${p.tab.toLowerCase()}` : p.label}</a>. {p.about}</p>{/each}
{:else if family}
	<nav aria-label="Pages about {family.of}">
		{#each family.pages as p (p.href)}<a href={p.href} aria-current={here(p.href) ? 'page' : undefined}>{p.tab ?? p.label}</a>{/each}
	</nav>
{/if}

<style>
	nav {
		display: flex;
		gap: var(--s2);
		margin-top: var(--s3);
		border-bottom: 1px solid var(--axis);
	}
	nav a {
		display: flex;
		align-items: center;
		min-height: max(var(--tap), 2.5rem);
		padding-inline: var(--s4);
		margin-bottom: -1px;
		border: 1px solid transparent;
		border-bottom-color: var(--axis);
		border-radius: var(--radius) var(--radius) 0 0;
		font-weight: 550;
		text-decoration: none;
	}
	nav a:hover {
		background: var(--surface-2);
	}
	nav a[aria-current] {
		color: var(--ink);
		font-weight: 650;
		background: var(--plane);
		border-color: var(--axis);
		border-bottom-color: var(--plane);
	}
	p {
		max-width: 80ch;
	}
	@media print {
		nav {
			display: none;
		}
	}
</style>
