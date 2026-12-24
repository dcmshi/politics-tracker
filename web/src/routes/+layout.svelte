<script lang="ts">
	import '@fontsource-variable/public-sans/wght.css';
	import '#lib/design/app.css';
	import { afterNavigate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import LevelFlag from '#lib/components/LevelFlag.svelte';
	import MapleLeaf from '#lib/components/MapleLeaf.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { REPOSITORY, REPOSITORY_ISSUES, SITE_INDEPENDENCE, SITE_NAME, SITE_PLACES } from '#lib/config.ts';
	import { LEVELS, LEVEL_KEYS } from '#lib/data/levels.ts';
	import type { Level } from '#lib/data/types.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import { theme, type ThemeChoice } from '#lib/design/theme.svelte.ts';

	let { children } = $props();

	/** The menu. A new page is one line here, in the group it belongs to. */
	const NAV: { heading: string | null; links: { href: string; label: string; level?: Level }[] }[] = [
		{ heading: null, links: [{ href: resolve('/'), label: 'Overview' }] },
		{
			heading: 'Governments',
			links: LEVEL_KEYS.map((level) => ({ href: resolve('/[level=level]', { level }), label: LEVELS[level].label, level }))
		},
		{
			heading: 'Follow the money',
			links: [
				{ href: resolve('/explore'), label: 'Explore' },
				{ href: resolve('/sectors'), label: 'Sectors' },
				{ href: resolve('/contracts'), label: 'Contracts and grants' },
				{ href: resolve('/infrastructure'), label: 'Infrastructure' },
				{ href: resolve('/flags'), label: 'Worth a closer look' }
			]
		},
		{
			heading: 'Who decides',
			links: [
				{ href: resolve('/politicians'), label: 'Politicians' },
				{ href: resolve('/votes'), label: 'Votes on public money' },
				{ href: resolve('/ridings'), label: 'Grants by riding' }
			]
		},
		{ heading: null, links: [{ href: resolve('/about'), label: 'About the data' }] }
	];

	const plain = (path: string) => path.replace(/\/+$/, '');
	const samePage = (href: string) => plain(href) === plain(page.url.pathname);

	let open = $state(false);
	afterNavigate(() => (open = false));

	let choice = $state<ThemeChoice>(theme.choice);
	$effect(() => {
		if (choice !== theme.choice) theme.set(choice);
	});
</script>

<svelte:head><link rel="icon" href={resolve('/favicon.svg')} type="image/svg+xml" /></svelte:head>

<a class="skip" href="#main">Skip to content</a>
<div class="site">
	<aside>
		<div class="top">
			<a class="brand" href={resolve('/')}>
				<MapleLeaf size="1.75rem" />
				<span>{SITE_NAME}<small>{SITE_PLACES}</small></span>
			</a>
			<button class="btn menu" aria-expanded={open} aria-controls="nav" onclick={() => (open = !open)}>Menu</button>
		</div>
		<nav id="nav" class={{ open }} aria-label="Main">
			{#each NAV as group, i (i)}
				<div>
					{#if group.heading}<h2>{group.heading}</h2>{/if}
					<ul>
						{#each group.links as link (link.href)}
							<li>
								<a href={link.href} aria-current={samePage(link.href) ? 'page' : undefined}>
									{#if link.level}<span class="key" style:background={levelCssColor(link.level)}></span>{/if}{link.label}{#if link.level}<span class="flag"><LevelFlag level={link.level} height="0.8rem" /></span>{/if}
								</a>
							</li>
						{/each}
					</ul>
				</div>
			{/each}
			<div class="theme">
				<Segmented
					legend="Colour theme"
					bind:value={choice}
					options={[
						{ value: 'system', label: 'Auto' },
						{ value: 'light', label: 'Light' },
						{ value: 'dark', label: 'Dark' }
					]}
				/>
			</div>
		</nav>
	</aside>
	<div class="page">
		<main id="main" tabindex="-1">{@render children()}</main>
		<footer>
			<p class="independent"><LevelFlag level="federal" height="0.9rem" decorative /><span>{SITE_INDEPENDENCE}</span></p>
			<p>The code and data pipeline are open. Contributions are welcome.</p>
			<ul>
				<li><a href={REPOSITORY} rel="external noopener">Code on GitHub</a></li>
				<li><a href={REPOSITORY_ISSUES} rel="external noopener">Report a wrong figure</a></li>
				<li><a href="{resolve('/about')}#contribute">How to contribute</a></li>
			</ul>
		</footer>
	</div>
</div>

<style>
	.skip {
		position: absolute;
		left: -999rem;
	}
	.skip:focus {
		left: var(--s3);
		top: var(--s3);
		background: var(--surface);
		padding: var(--s2) var(--s4);
		z-index: 10;
	}
	.site {
		display: grid;
		grid-template-columns: 15rem minmax(0, 1fr);
		min-height: 100vh;
	}
	aside {
		border-right: 1px solid var(--rule);
		padding: var(--s5) var(--s4);
		background: var(--surface);
	}
	nav {
		position: sticky;
		top: var(--s4);
		display: flex;
		flex-direction: column;
		gap: var(--s4);
		margin-top: var(--s5);
	}
	.brand {
		display: flex;
		align-items: flex-start;
		gap: var(--s2);
		font-weight: 750;
		font-size: var(--text-lg);
		letter-spacing: -0.02em;
		line-height: 1.15;
		color: var(--ink);
		text-decoration: none;
		padding-left: var(--s3);
	}
	.brand small {
		white-space: nowrap;
		display: block;
		margin-top: var(--s1);
		font-size: var(--text-xs);
		font-weight: 550;
		letter-spacing: 0;
		color: var(--ink-2);
	}
	nav h2 {
		font-size: var(--text-xs);
		font-weight: 550;
		letter-spacing: 0;
		color: var(--ink-2);
		padding: 0 var(--s3) var(--s1);
	}
	ul {
		list-style: none;
		padding: 0;
	}
	nav li a {
		display: flex;
		align-items: center;
		gap: var(--s2);
		padding: 0.35rem var(--s3);
		border-radius: var(--radius);
		color: var(--ink);
		text-decoration: none;
		font-size: var(--text-sm);
	}
	nav li a:hover {
		background: var(--surface-2);
	}
	nav li a[aria-current] {
		background: var(--surface-2);
		font-weight: 650;
	}
	.key {
		width: 10px;
		height: 10px;
		border-radius: 2px;
	}
	.flag {
		display: flex;
		margin-left: auto;
	}
	.theme {
		padding: var(--s3);
		border-top: 1px solid var(--rule);
	}
	.menu {
		display: none;
	}
	.page {
		display: flex;
		flex-direction: column;
		width: 100%;
		max-width: 88rem;
		--side: clamp(1rem, 3vw, 3rem);
	}
	main {
		flex: 1;
		padding: var(--s6) var(--side) var(--s7);
		outline: none;
	}
	footer {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: var(--s2) var(--s5);
		margin: 0 var(--side);
		padding: var(--s4) 0 var(--s5);
		border-top: 1px solid var(--rule);
		font-size: var(--text-sm);
		color: var(--ink-2);
	}
	.independent {
		display: flex;
		flex-basis: 100%;
		align-items: baseline;
		gap: var(--s2);
	}
	footer ul {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s2) var(--s4);
	}
	@media (max-width: 56rem) {
		.site {
			grid-template-columns: minmax(0, 1fr);
			grid-template-rows: auto 1fr;
		}
		aside {
			border-right: 0;
			border-bottom: 1px solid var(--rule);
			padding: var(--s3) var(--s4);
		}
		.top {
			display: flex;
			justify-content: space-between;
			align-items: center;
			gap: var(--s3);
		}
		.brand {
			padding: 0;
			font-size: var(--text-md);
		}
		.menu {
			display: block;
		}
		nav {
			display: none;
			position: static;
		}
		nav.open {
			display: flex;
		}
		main {
			padding-top: var(--s5);
		}
	}
	@media print {
		aside,
		footer {
			display: none;
		}
		.site {
			display: block;
		}
	}
</style>
