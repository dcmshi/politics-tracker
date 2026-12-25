/** What the site calls itself and says it is about. The one place these words are written. */
export const SITE_NAME = 'Canada Public Money Tracker';
export const SITE_PLACES = 'Canada · Ontario · Toronto';
export const SITE_ABOUT = 'Public money in Canada: the federal government, Ontario and the City of Toronto.';
/** Shown in the footer of every page and at the top of the About page. */
export const SITE_INDEPENDENCE =
	'This is an independent, non-commercial project, not affiliated with or endorsed by any government. Its figures come from published open data.';

/** Where the code and data pipeline are published. The one place the address is written. */
export const REPOSITORY = 'https://github.com/dcmshi/politics-tracker';
export const REPOSITORY_ISSUES = `${REPOSITORY}/issues`;
export const REPOSITORY_README = `${REPOSITORY}#readme`;
export const REPOSITORY_CONTRIBUTING = `${REPOSITORY}/blob/main/CONTRIBUTING.md`;
export const REPOSITORY_DATA_GUIDE = `${REPOSITORY}/blob/main/docs/data-access.md`;

/** Where the site is published, without a slash at the end. The export step reads it from here for llms.txt, the sitemap and links in the summaries. */
export const SITE_URL = 'https://public-money-tracker.onrender.com';

/** The picture a shared link shows, for every page. Made by `npm run preview-image` from the words above. */
export const PREVIEW_LINE = 'Where public money goes — from published open data';
export const PREVIEW = {
	path: '/preview.png',
	width: 1200,
	height: 630,
	alt: `${SITE_NAME}. ${SITE_PLACES}. ${PREVIEW_LINE}.`
};

/** Section of the About page that explains the files for programs. Every page links to it. */
export const USE_THE_DATA = 'Use the data';
