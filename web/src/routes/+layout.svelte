<script lang="ts">
	import '@fontsource-variable/public-sans/wght.css';
	import font from '@fontsource-variable/public-sans/files/public-sans-latin-wght-normal.woff2?url';
	import '#lib/design/app.css';
	import { afterNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import LevelFlag from '#lib/components/LevelFlag.svelte';
	import MapleLeaf from '#lib/components/MapleLeaf.svelte';
	import SearchIcon from '#lib/components/SearchIcon.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import SiteSearch from '#lib/components/SiteSearch.svelte';
	import { REPOSITORY, REPOSITORY_ISSUES, SITE_INDEPENDENCE, SITE_NAME, SITE_PLACES } from '#lib/config.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import { theme, type ThemeChoice } from '#lib/design/theme.svelte.ts';
	import { isAt, movedTo, NAV, type NavLink } from '#lib/nav.ts';
	import { searchBox } from '#lib/search.svelte.ts';

	let { children } = $props();

	/** The menu on a small screen. */
	let open = $state(false);
	let menu = $state.raw<HTMLButtonElement>();
	afterNavigate(() => {
		open = false;
		// A link to a section that has since moved to the page under this one.
		const { hash, pathname } = page.url;
		const next = hash && !document.getElementById(hash.slice(1)) && movedTo(pathname);
		if (next) void goto(next + hash, { replaceState: true });
	});

	let choice = $state<ThemeChoice>(theme.choice);
	$effect(() => {
		if (choice !== theme.choice) theme.set(choice);
	});
</script>

<svelte:head>
	<link rel="icon" href={resolve('/favicon.svg')} type="image/svg+xml" />
	<!-- Asked for with the page, not after its styles, so the text is drawn once. -->
	<link rel="preload" href={font} as="font" type="font/woff2" crossorigin="anonymous" />
</svelte:head>

{#snippet menuLink(link: NavLink)}
	<a href={link.href} aria-current={isAt(link.href, page.url.pathname) ? 'page' : undefined}>
		{#if link.level}<span class="key" style:background={levelCssColor(link.level)}></span>{/if}{link.label}{#if link.level}<span class="flag"><LevelFlag level={link.level} height="0.8rem" /></span>{/if}
	</a>
{/snippet}

<a class="skip" href="#main">Skip to content</a>
<svelte:window
	onkeydown={(e) => {
		if (e.key !== 'Escape' || !open) return;
		open = false;
		menu?.focus();
	}}
/>
<SiteSearch />
<div class="site">
	<aside aria-label="Site">
		<div class="top">
			<a class="brand" href={resolve('/')}>
				<MapleLeaf size="1.75rem" />
				<span>{SITE_NAME}<small>{SITE_PLACES}</small></span>
			</a>
			<button class="btn find" aria-haspopup="dialog" aria-keyshortcuts="/ Control+K" onclick={() => searchBox.open()}><SearchIcon /><span>Search</span><kbd aria-hidden="true">/</kbd></button>
			<button class="btn menu" aria-expanded={open} aria-controls="nav" bind:this={menu} onclick={() => (open = !open)}>{open ? 'Close' : 'Menu'}</button>
		</div>
		<nav id="nav" class={{ open }} aria-label="Main">
			{#each NAV as group, i (i)}
				<div>
					{#if group.heading}<h2>{group.heading}</h2>{/if}
					<ul>
						{#each group.links as link (link.href)}
							<li>
								{@render menuLink(link)}
								{#if link.children}
									<ul>
										{#each link.children as child (child.href)}<li>{@render menuLink(child)}</li>{/each}
									</ul>
								{/if}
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
		/* Stays in view, and scrolls by itself in a window too short for the menu. */
		position: sticky;
		top: 0;
		height: 100vh;
		overflow-y: auto;
	}
	.find {
		display: flex;
		align-items: center;
		gap: var(--s2);
		width: 100%;
		margin-top: var(--s5);
		border-color: var(--axis);
		color: var(--ink-2);
		font-size: var(--text-sm);
		font-weight: 400;
	}
	kbd {
		margin-left: auto;
		padding: 0 0.4rem;
		border: 1px solid var(--rule);
		border-radius: 3px;
		font: inherit;
		font-size: var(--text-xs);
	}
	nav {
		display: flex;
		flex-direction: column;
		gap: var(--s4);
		margin-top: var(--s4);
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
		min-height: var(--tap);
		padding: 0.2rem var(--s3);
		border-radius: var(--radius);
		color: var(--ink);
		text-decoration: none;
		font-size: var(--text-sm);
	}
	/* A page under another: its name begins where the other's does. */
	nav li li a {
		padding-left: calc(var(--s3) + 10px + var(--s2));
		color: var(--ink-2);
	}
	nav li a:hover {
		background: var(--surface-2);
	}
	nav li a[aria-current] {
		color: var(--ink);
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
			position: static;
			height: auto;
			border-right: 0;
			border-bottom: 1px solid var(--rule);
			padding: var(--s3) var(--s4);
		}
		.top {
			display: flex;
			align-items: center;
			gap: var(--s2);
		}
		.brand {
			margin-right: auto;
		}
		.find {
			width: auto;
			margin: 0;
			color: var(--ink);
			font-size: var(--text-xs);
			font-weight: 550;
		}
		kbd {
			display: none;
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
		}
		nav.open {
			display: flex;
		}
		main {
			padding-top: var(--s5);
		}
	}
	/* Two buttons and the name on one line: the places are named again in the opening line. */
	@media (max-width: 30rem) {
		.brand small,
		.find span {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip-path: inset(50%);
		}
		.find {
			justify-content: center;
			min-width: var(--tap);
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
