// Opens every page of the built site in headless Chromium and fails on console
// errors, failed requests, requests to other sites, blank charts or sideways overflow.
//   npm run build && npm run smoke             add a folder to save screenshots there
// Set BASE_PATH to the same value used for the build.
// Needs Google Chrome, or run once: npx playwright install chromium
import { existsSync, mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { chromium } from 'playwright';
import { preview } from 'vite';

const shots = process.argv[2];
if (shots) mkdirSync(shots, { recursive: true });

const server = await preview({ preview: { port: 4319, strictPort: false } });
const origin = new URL(server.resolvedUrls.local[0]).origin;
const base = `/${(process.env.BASE_PATH ?? '').replace(/^\/+|\/+$/g, '')}/`.replace('//', '/');
// Every page that was built, so a new one is checked without being listed here.
const built = new URL('../build/', import.meta.url);
const PAGES = ['', ...readdirSync(built, { recursive: true, withFileTypes: false }).map((p) => p.replaceAll('\\', '/')).filter((p) => existsSync(new URL(`${p}/index.html`, built)))].sort();

/** Views behind a choice, which load files of their own. Taken from the data, so they follow what is exported. */
const read = (path) => (existsSync(new URL(`data/${path}.json`, built)) ? JSON.parse(readFileSync(new URL(`data/${path}.json`, built), 'utf8')) : null);
const view = (page, values) => `${page}/?${new URLSearchParams(values)}`;
const VIEWS = [];
for (const { level, last_year } of read('explore')?.levels ?? []) {
	const index = read(`explore/${level}/index`);
	const org = index.organizations[0].id;
	const { years, payee_kinds } = read(`explore/${level}/organizations/${org}`);
	const program = years.at(-1).programs[0]?.id;
	// Who was paid: every kind of payment, in its first year and, for one program, in its last.
	for (const { key: paid, years, programs } of payee_kinds.length ? read(`explore/${level}/payees/${org}`).kinds : []) {
		const { fiscal_year, programs: newest } = years.at(-1);
		VIEWS.push(view('explore', { gov: level, year: years[0].fiscal_year, org, paid }), view('explore', { gov: level, year: fiscal_year, org, paid, to: programs[newest[0].program].id }));
	}
	VIEWS.push(view('explore', { gov: level, sector: index.organizations[0].sector }), view('explore', { gov: level, year: last_year, org }));
	if (program) VIEWS.push(view('explore', { gov: level, year: last_year, org, program }));
	for (const { key } of index.separate_measures) VIEWS.push(view('explore', { gov: level, apart: key }));
	const member = read(`votes/${level}`)?.members.at(-1).name;
	if (member) VIEWS.push(view('votes', { gov: level, member }));
}
const flags = read('flags');
for (const { id } of flags?.signals ?? []) VIEWS.push(view('flags', { signal: id, years: 'outside' }));
if (flags?.initiatives) VIEWS.push(view('flags', { initiative: flags.initiatives[0].id }));

// Software WebGL, so maps draw without a graphics card. Falls back to installed Chrome.
const args = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const browser = await chromium.launch({ args }).catch(() => chromium.launch({ args, channel: 'chrome' }));
let failures = 0;
for (const mode of [
	{ name: 'desktop-light', viewport: { width: 1440, height: 900 }, colorScheme: 'light' },
	{ name: 'phone-dark', viewport: { width: 390, height: 844 }, colorScheme: 'dark' }
]) {
	const context = await browser.newContext({ viewport: mode.viewport, colorScheme: mode.colorScheme });
	for (const path of [...PAGES, ...VIEWS]) {
		const page = await context.newPage();
		const problems = [];
		page.on('console', (m) => ['error', 'warning'].includes(m.type()) && !/GPU stall|GL Driver/.test(m.text()) && problems.push(`console ${m.type()}: ${m.text()}`));
		page.on('crash', () => problems.push('the browser tab crashed'));
		page.on('pageerror', (e) => problems.push(`exception: ${e.message}`));
		page.on('response', (r) => r.status() >= 400 && problems.push(`HTTP ${r.status()}: ${r.url()}`));
		page.on('request', (r) => /^https?:/.test(r.url()) && !r.url().startsWith(origin) && problems.push(`request to another site: ${r.url()}`));
		try {
		await page.goto(`${origin}${base}${path && !path.includes('?') ? `${path}/` : path}`, { waitUntil: 'networkidle' });
		// Charts load as they come near the screen: pass every one of them.
		await page.evaluate(async () => {
			for (let y = 0; y < document.documentElement.scrollHeight; y += 500) {
				scrollTo(0, y);
				await new Promise((done) => setTimeout(done, 60));
			}
			scrollTo(0, 0);
		});
		await page.waitForTimeout(1200);
		const seen = await page.evaluate(() => ({
			hosts: document.querySelectorAll('.host').length,
			drawn: document.querySelectorAll('.host canvas').length,
			figures: document.querySelectorAll('figure').length,
			first: Math.round((document.querySelector('main figure')?.getBoundingClientRect().top ?? 0) + scrollY),
			height: document.documentElement.scrollHeight,
			title: document.title,
			overflow: document.documentElement.scrollWidth - innerWidth
		}));
		if (seen.hosts !== seen.drawn) problems.push(`${seen.hosts - seen.drawn} chart(s) not drawn`);
		if (await page.locator('main [role=alert]').count()) problems.push(`the page reports a problem: ${await page.locator('main [role=alert]').first().innerText()}`);
		if (seen.overflow > 0) problems.push(`page is ${seen.overflow}px too wide`);
		console.log(`     ${mode.name} /${path}  "${seen.title}"  figures: ${seen.figures}  drawn on canvas: ${seen.drawn}  first figure at: ${seen.first}px  page height: ${seen.height}px`);
		if (shots) await page.screenshot({ path: `${shots}/${mode.name}-${path.replace(/[^\w-]+/g, '-') || 'overview'}.png`, fullPage: true });
		} catch (e) {
			problems.push(e.message.split('\n')[0]);
		}
		console.log(`${problems.length ? 'FAIL' : 'ok  '} ${mode.name} /${path}`);
		for (const p of problems) console.log(`       ${p}`);
		failures += problems.length;
		await page.close();
	}
	await context.close();
}
await browser.close();
await server.close();
process.exit(failures ? 1 : 0);
