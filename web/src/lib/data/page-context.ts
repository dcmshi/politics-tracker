import { getContext, setContext } from 'svelte';
import type { DataNote, Difference } from './types.ts';

/** What a chart may ask about the page it is on, so pages need not pass it down. */
interface PageContext {
	/** Cautions about one block, printed beside it. */
	notesAbout: (block: unknown) => DataNote[];
	/** Other figures for what one block shows, and why they differ. */
	differencesAbout: (block: unknown) => Difference[];
	/** The sentence at the top of the page. The lead chart does not repeat it as its title. */
	answer: () => string | null;
	/** The page shows sample figures, so files it fetches must be samples too. */
	sample: () => boolean;
}
const KEY = Symbol('page');
type Page = Record<string, unknown> & { notes?: DataNote[]; differences?: Difference[]; answer?: string | null };

/**
 * A note's `about` names a field of the page's data, with a dot for a chart inside a group (debt.interest).
 * The field may hold the chart itself, a group of charts (debt) or a list, whose first chart then carries the note.
 */
const at = (page: Page | null, about: string) => about.split('.').reduce<unknown>((found, part) => (found as Page | null | undefined)?.[part], page);
const isAbout = (section: unknown, block: unknown) =>
	section === block ||
	(Array.isArray(section) ? section[0] === block : typeof section === 'object' && section !== null && Object.values(section)[0] === block);

export function providePage(page: () => Page | null, sample: () => boolean) {
	const about = <T extends { about: string | null }>(items: T[] | undefined, block: unknown): T[] =>
		block ? (items ?? []).filter((item) => item.about && isAbout(at(page(), item.about), block)) : [];
	setContext<PageContext>(KEY, {
		notesAbout: (block) => about(page()?.notes, block),
		differencesAbout: (block) => about(page()?.differences, block),
		answer: () => page()?.answer ?? null,
		sample
	});
}
export const usePage = (): PageContext => getContext<PageContext | undefined>(KEY) ?? { notesAbout: () => [], differencesAbout: () => [], answer: () => null, sample: () => false };

/** Cautions about the whole page, or about a section that is not loaded. */
export const generalNotes = (page: Page): DataNote[] => (page.notes ?? []).filter((n) => !n.about || !at(page, n.about));
