import { getContext, setContext } from 'svelte';
import type { DataNote } from './types.ts';

/** What a chart may ask about the page it is on, so pages need not pass it down. */
interface PageContext {
	/** Cautions about one block, printed beside it. */
	notesAbout: (block: unknown) => DataNote[];
	/** The sentence at the top of the page. The lead chart does not repeat it as its title. */
	answer: () => string | null;
	/** The page shows sample figures, so files it fetches must be samples too. */
	sample: () => boolean;
}
const KEY = Symbol('page');
type Page = Record<string, unknown> & { notes?: DataNote[]; answer?: string | null };

/**
 * A note's `about` names a field of the page's data. The field may hold the chart itself,
 * a group of charts (annual_accounts) or a list, whose first chart then carries the note.
 */
const isAbout = (section: unknown, block: unknown) =>
	section === block ||
	(Array.isArray(section) ? section[0] === block : typeof section === 'object' && section !== null && Object.values(section)[0] === block);

export function providePage(page: () => Page | null, sample: () => boolean) {
	setContext<PageContext>(KEY, {
		notesAbout: (block) => {
			const data = page();
			return block ? (data?.notes ?? []).filter((n) => n.about && isAbout(data?.[n.about], block)) : [];
		},
		answer: () => page()?.answer ?? null,
		sample
	});
}
export const usePage = (): PageContext => getContext<PageContext | undefined>(KEY) ?? { notesAbout: () => [], answer: () => null, sample: () => false };

/** Cautions about the whole page, or about a section that is not loaded. */
export const generalNotes = (page: Page): DataNote[] => (page.notes ?? []).filter((n) => !n.about || !page[n.about]);
