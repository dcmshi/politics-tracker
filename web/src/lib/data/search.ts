/**
 * The site-wide search: what can be found, where each kind of result leads, and how a query is
 * matched. The list itself is made from the data files when the site is built
 * (routes/search.json/+server.ts) and fetched when a reader opens the search.
 */

/** One entry: kind, name, what tells it apart from its namesakes, its choices in the address, other names it goes by. */
export type SearchEntry = [kind: SearchKind, name: string, note: string, query: string, also?: string];
export interface SearchIndex {
	entries: SearchEntry[];
}

/** In the order results are listed when they match equally well. Private people and companies are not here on purpose. */
export const SEARCH_KINDS = {
	sector: { label: 'Sectors', path: '/explore', hash: '' },
	organization: { label: 'Departments, ministries and divisions', path: '/explore', hash: '' },
	program: { label: 'Programs', path: '/explore', hash: '' },
	member: { label: 'Elected members: votes on money', path: '/votes', hash: '#how-a-member-voted' },
	riding: { label: 'Federal ridings: grants', path: '/ridings', hash: '#one-riding-year-by-year' }
} as const;
export type SearchKind = keyof typeof SEARCH_KINDS;

/** Lower case, without accents or punctuation, so "Montreal" finds "Montréal". */
export const plain = (text: string) =>
	text
		.normalize('NFD')
		.replace(/\p{M}/gu, '')
		.toLowerCase()
		.replace(/[^\p{L}\p{N}]+/gu, ' ')
		.trim();

/** Lower is better; null when a word of the query is missing. A name that begins with the query comes first. */
export function score(query: string, name: string, also = ''): number | null {
	const words = query.split(' ');
	const inName = ` ${name}`;
	if (words.every((w) => inName.includes(w))) {
		if (name.startsWith(query)) return name === query ? 0 : 1;
		if (words.every((w) => inName.includes(` ${w}`))) return 2;
		return 4;
	}
	const all = ` ${name} ${also}`;
	return words.every((w) => all.includes(` ${w}`)) ? 3 : null;
}
