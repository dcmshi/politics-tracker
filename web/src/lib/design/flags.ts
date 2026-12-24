import type { Level } from '#lib/data/types.ts';
// Files of their own, not text inside each page: the same flag appears several times on every page.
import canada from '#lib/assets/flags/canada.svg?no-inline';
import ontario from '#lib/assets/flags/ontario.svg?no-inline';

export interface Flag {
	src: string;
	name: string;
	/** Whose design it is, and the terms it is shown under. Printed on the About page. */
	terms: string;
	terms_url: string;
	/** Who drew this copy, and its licence. */
	drawing: string;
	drawing_url: string;
}

/**
 * The flag of each government whose terms allow this site to show it. A government without an
 * entry is labelled by its name and colour alone. Read assets/flags/README.md before adding one.
 */
export const FLAGS: Partial<Record<Level, Flag>> = {
	federal: {
		src: canada,
		name: 'Flag of Canada',
		terms: 'Protected against unauthorized commercial use by the Trademarks Act.',
		terms_url: 'https://www.canada.ca/en/canadian-heritage/services/commercial-use-symbols-canada.html',
		drawing: 'Drawing by MapGrid and others, public domain.',
		drawing_url: 'https://commons.wikimedia.org/wiki/File:Flag_of_Canada_(Pantone).svg'
	},
	ontario: {
		src: ontario,
		name: 'Flag of Ontario',
		terms: 'Set out in the Flag Act, R.S.O. 1990, c. F.20, © King’s Printer for Ontario, 1990. This copy is not an official version.',
		terms_url: 'https://www.ontario.ca/laws/statute/90f20',
		drawing: 'Drawing by Kooma, public domain.',
		drawing_url: 'https://commons.wikimedia.org/wiki/File:Flag_of_Ontario.svg'
	}
};
