import { resolve } from '$app/paths';
import { LEVELS, LEVEL_KEYS } from './data/levels.ts';
import type { Level } from './data/types.ts';

export interface NavLink {
	href: string;
	label: string;
	/** What a reader finds there, in one line. Shown wherever pages are listed, and searched. */
	about: string;
	level?: Level;
	/** Its name beside the other pages of its group, where the name of the group is in view. */
	tab?: string;
	/** Pages about a part of the same thing. In the menu they stand under it, and each page of the group links to the others. */
	children?: NavLink[];
	/** The question the page answers. Pages with one are offered as a way in on the overview. */
	ask?: string;
}

/** Every page, in the order and groups of the menu. A new page is one entry here: the menu, the ways in and the search follow. */
export const NAV: { heading: string | null; links: NavLink[] }[] = [
	{ heading: null, links: [{ href: resolve('/'), label: 'Overview', about: 'The main figures for all three governments.' }] },
	{
		heading: 'Governments',
		links: LEVEL_KEYS.map((level) => ({
			href: resolve('/[level=level]', { level }),
			label: LEVELS[level].label,
			tab: 'Spending',
			about: LEVELS[level].intro,
			level,
			children: [{ href: resolve('/[level=level]/finances', { level }), label: LEVELS[level].finances.title, tab: 'Finances', about: LEVELS[level].finances.intro }]
		}))
	},
	{
		heading: 'Follow the money',
		links: [
			{ href: resolve('/explore'), label: 'Explore spending', ask: 'Where does the money go?', about: 'From a whole government down to one program and its records.' },
			{ href: resolve('/flags'), label: 'Worth a closer look', ask: 'What stands out?', about: 'Programs and contracts that match a fixed rule, with the ordinary reason.' },
			{ href: resolve('/contracts'), label: 'Contracts and grants', ask: 'Who gets contracts and grants?', about: 'Suppliers, recipients, and what was awarded without competition.' },
			{ href: resolve('/sectors'), label: 'Sectors', ask: 'How do the governments compare?', about: 'Health, education and ten other sectors, per resident.' },
			{ href: resolve('/infrastructure'), label: 'Infrastructure', about: 'Projects each government funds, their cost, progress and place.' },
			{ href: resolve('/transportation'), label: 'Transportation', ask: 'What does the TTC cost, and who pays?', about: 'TTC and GO costs, fares and trips, transit projects, roads and gas tax.' },
			{ href: resolve('/health'), label: 'Health', ask: 'Where does health money go?', about: 'Ontario’s health spending, Ottawa’s transfer, hospitals, care homes and Toronto’s services.' },
			{ href: resolve('/ridings'), label: 'Grants by riding', ask: 'What was granted in my riding?', about: 'Federal grants by where the recipient is based.' }
		]
	},
	{
		heading: 'Politicians and votes',
		links: [
			{ href: resolve('/politicians'), label: 'Politicians', about: 'Pay, expenses, declared gifts and voting records of members and senators.' },
			{ href: resolve('/money-in-politics'), label: 'Money in politics', ask: 'Who funds political parties?', about: 'Contributions to federal parties and candidates, and what the public pays towards them.' },
			{ href: resolve('/votes'), label: 'Votes on public money', ask: 'How did my member vote on money?', about: 'Budgets, supply and tax bills, by party and by member.' }
		]
	},
	{ heading: null, links: [{ href: resolve('/about'), label: 'About the data', about: 'Sources, licences, ways of counting, and what is missing.' }] }
];

export const PAGES: NavLink[] = NAV.flatMap((group) => group.links).flatMap((link) => [link, ...(link.children ?? [])]);

const plain = (path: string) => path.replace(/\/+$/, '');
/** Whether a link leads to the page at this address. */
export const isAt = (href: string, pathname: string) => plain(href) === plain(pathname);

/** The pages grouped with the one at this address, itself included, in the order of the menu. Null where it stands alone. */
export function familyOf(pathname: string): { of: string; pages: NavLink[] } | null {
	const parent = PAGES.find((link) => link.children && [link, ...link.children].some((p) => isAt(p.href, pathname)));
	return parent ? { of: parent.label, pages: [parent, ...(parent.children ?? [])] } : null;
}

/** Where a link to a section that is no longer on a page leads: the page under it. */
export const movedTo = (pathname: string): string | undefined => PAGES.find((link) => isAt(link.href, pathname))?.children?.[0].href;
