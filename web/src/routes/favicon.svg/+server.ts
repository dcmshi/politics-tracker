import { FLAG_RED, LEAF_PATH } from '#lib/design/maple-leaf.ts';

/** Written to a file when the site is built, from the same leaf as the header mark. */
export const prerender = true;

const ICON = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" rx="16" fill="${FLAG_RED}"/><path d="${LEAF_PATH}" fill="#fff" transform="translate(9 9) scale(.82)"/></svg>`;

export const GET = () => new Response(ICON, { headers: { 'content-type': 'image/svg+xml' } });
