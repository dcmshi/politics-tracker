// Draws static/preview.png, the picture a shared link shows, from the site's own words, colours, font and leaf.
//   npm run preview-image     run again after changing any of them
// Needs Google Chrome, or run once: npx playwright install chromium
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { PREVIEW, PREVIEW_LINE, SITE_NAME, SITE_PLACES } from '../src/lib/config.ts';
import { LEAF_PATH } from '../src/lib/design/maple-leaf.ts';

const read = (path, encoding) => readFileSync(new URL(path, import.meta.url), encoding);
const font = read('../node_modules/@fontsource-variable/public-sans/files/public-sans-latin-wght-normal.woff2', 'base64');

const html = `<!doctype html><html data-theme="dark"><meta charset="utf-8"><style>
${read('../src/lib/design/app.css', 'utf8')}
@font-face { font-family: 'Public Sans Variable'; font-weight: 100 900; src: url(data:font/woff2;base64,${font}) format('woff2'); }
body { width: ${PREVIEW.width}px; height: ${PREVIEW.height}px; padding: 0 84px; display: flex; align-items: center; gap: 58px; background: var(--surface); }
svg { flex: none; width: 262px; fill: var(--brand); }
h1 { font-size: 88px; line-height: 1.02; letter-spacing: -0.03em; }
p { font-size: 38px; font-weight: 600; margin-top: 30px; }
p + p { font-size: 28px; font-weight: 450; margin-top: 12px; color: var(--ink-2); white-space: nowrap; }
</style><body><svg viewBox="0 0 100 100"><path d="${LEAF_PATH}"/></svg><div><h1>${SITE_NAME}</h1><p>${SITE_PLACES}</p><p>${PREVIEW_LINE}</p></div></body></html>`;

const browser = await chromium.launch().catch(() => chromium.launch({ channel: 'chrome' }));
const page = await browser.newPage({ viewport: { width: PREVIEW.width, height: PREVIEW.height } });
await page.setContent(html);
await page.evaluate(() => document.fonts.ready);
const path = fileURLToPath(new URL(`../static${PREVIEW.path}`, import.meta.url));
await page.screenshot({ path });
await browser.close();
console.log(`Wrote ${path}`);
