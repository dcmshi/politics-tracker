// Opens every page of the built site in headless Chromium and fails on console
// errors, failed requests, requests to other sites, blank charts or sideways overflow.
//   npm run build && npm run smoke             add a folder to save screenshots there
// Set BASE_PATH to the same value used for the build.
// Needs Google Chrome, or run once: npx playwright install chromium
import { existsSync, mkdirSync, readdirSync } from 'node:fs';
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

// Software WebGL, so maps draw without a graphics card. Falls back to installed Chrome.
const args = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const browser = await chromium.launch({ args }).catch(() => chromium.launch({ args, channel: 'chrome' }));
let failures = 0;
for (const mode of [
	{ name: 'desktop-light', viewport: { width: 1440, height: 900 }, colorScheme: 'light' },
	{ name: 'phone-dark', viewport: { width: 390, height: 844 }, colorScheme: 'dark' }
]) {
	const context = await browser.newContext({ viewport: mode.viewport, colorScheme: mode.colorScheme });
	for (const path of PAGES) {
		const page = await context.newPage();
		const problems = [];
		page.on('console', (m) => ['error', 'warning'].includes(m.type()) && !/GPU stall|GL Driver/.test(m.text()) && problems.push(`console ${m.type()}: ${m.text()}`));
		page.on('crash', () => problems.push('the browser tab crashed'));
		page.on('pageerror', (e) => problems.push(`exception: ${e.message}`));
		page.on('response', (r) => r.status() >= 400 && problems.push(`HTTP ${r.status()}: ${r.url()}`));
		page.on('request', (r) => /^https?:/.test(r.url()) && !r.url().startsWith(origin) && problems.push(`request to another site: ${r.url()}`));
		try {
		await page.goto(`${origin}${base}${path ? `${path}/` : ''}`, { waitUntil: 'networkidle' });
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
		if (seen.overflow > 0) problems.push(`page is ${seen.overflow}px too wide`);
		console.log(`     ${mode.name} /${path}  "${seen.title}"  figures: ${seen.figures}  drawn on canvas: ${seen.drawn}  first figure at: ${seen.first}px  page height: ${seen.height}px`);
		if (shots) await page.screenshot({ path: `${shots}/${mode.name}-${path || 'overview'}.png`, fullPage: true });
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
