// Checks the JSON files in static/data/ (and the samples) against src/lib/data/types.ts.
//   npm run validate-data             check every file that exists
//   npm run validate-data -- --schema also write the schemas to static/schema/: published with the site, and used from Python
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Ajv } from 'ajv';
import { createGenerator } from 'ts-json-schema-generator';

const root = fileURLToPath(new URL('..', import.meta.url));
/** {key: schema} for a type that maps file paths to the shape of their contents. */
function schemasOf(type) {
	const schema = createGenerator({ path: `${root}/src/lib/data/types.ts`, type, skipTypeCheck: true }).createSchema(type);
	const { [type]: map, ...all } = schema.definitions;
	/** A definition and every definition it uses. */
	const used = (name, found = {}) => {
		if (name in found) return found;
		found[name] = all[name];
		for (const [, other] of JSON.stringify(all[name]).matchAll(/"#\/definitions\/([^"]+)"/g)) used(decodeURIComponent(other), found);
		return found;
	};
	return Object.fromEntries(
		Object.entries(map.properties).map(([key, { $ref }]) => [key, { $schema: schema.$schema, $ref, definitions: used(decodeURIComponent($ref.split('/').pop())) }])
	);
}
/** Every data file: a path in which each * stands for one name -> the schema of its contents. */
const files = { ...schemasOf('PageDataMap'), ...schemasOf('FileDataMap') };
const schemaOf = (path) => Object.entries(files).find(([key]) => new RegExp(`^${key.replaceAll('*', '[^/]+')}$`).test(path))?.[1];

if (process.argv.includes('--schema')) {
	rmSync(`${root}/static/schema`, { recursive: true, force: true });
	mkdirSync(`${root}/static/schema`);
	// explore/*/years/* -> explore.any.years.any.schema.json. tests/conftest.py reads the names back.
	const nameOf = (key) => key.replaceAll('/', '.').replaceAll('*', 'any');
	for (const [key, schema] of Object.entries(files)) writeFileSync(`${root}/static/schema/${nameOf(key)}.schema.json`, JSON.stringify(schema, null, '\t') + '\n');
	console.log(`Wrote ${Object.keys(files).length} schemas to web/static/schema/`);
}

const ajv = new Ajv({ allErrors: true, allowUnionTypes: true, strict: false });
/** Paths of the JSON files in a folder and the folders in it, with forward slashes. */
const jsonIn = (dir) => (existsSync(dir) ? readdirSync(dir, { recursive: true }).map((f) => f.replaceAll('\\', '/')).filter((f) => f.endsWith('.json')) : []);
const checks = new Map();
let bad = 0;
let good = 0;

/** What a chart needs of its block beyond the right types: a wrong order or a mixed count draws without an error. */
function chartProblems(value, at = '') {
	if (!value || typeof value !== 'object') return [];
	const found = Object.entries(value).flatMap(([key, inner]) => chartProblems(inner, `${at}/${key}`));
	if (Array.isArray(value) || !value.grain) return found;
	const datesOf = (line) => line.points.map((p) => p[0]);
	const lines = [value.nominal, value.real_per_capita, value.series].filter(Array.isArray).flat();
	for (const line of lines) {
		if (datesOf(line).some((d, i, all) => i > 0 && d <= all[i - 1])) found.push(`${at}: the dates of "${line.key}" do not ascend`);
	}
	if (value.nominal && value.real_per_capita && String(value.nominal.map((l) => l.key)) !== String(value.real_per_capita.map((l) => l.key)))
		found.push(`${at}: the per-person view has other lines than the total`);
	if (value.series) {
		// These parts are added up, so they must cover the same periods, be counted one way and not be negative.
		if (new Set(value.series.map((l) => String(datesOf(l)))).size > 1) found.push(`${at}: stacked parts cover different dates`);
		if (value.series.some((l) => l.points.some((p) => p[1] < 0))) found.push(`${at}: a stacked part is negative`);
		if (new Set((value.sources ?? []).map((s) => s.basis?.label)).size > 1) found.push(`${at}: stacked parts are counted in more than one way`);
	}
	return found;
}

/** @param schema undefined when nothing on the site reads the file */
function checkFile(path, schema, sample) {
	const problems = [];
	const size = statSync(`${root}/${path}`).size;
	try {
		const data = JSON.parse(readFileSync(`${root}/${path}`, 'utf8'));
		if (!schema) problems.push('no page uses this file name');
		else {
			if (!checks.has(schema)) checks.set(schema, ajv.compile(schema));
			const check = checks.get(schema);
			if (!check(data)) problems.push(...check.errors.slice(0, 10).map((e) => `${e.instancePath || '/'} ${e.message} ${JSON.stringify(e.params)}`));
			problems.push(...chartProblems(data).slice(0, 10));
			if (data.meta?.is_sample !== sample) problems.push(`meta.is_sample should be ${sample}`);
		}
	} catch (e) {
		problems.push(`not valid JSON: ${e.message}`);
	}
	if (size > 2e6) console.log(`note  ${path} is ${(size / 1e6).toFixed(1)} MB; aim for under 2 MB`);
	// Only top-level files are named one by one: there are hundreds below them.
	if (problems.length || path.split('/').length < 5) console.log(`${problems.length ? 'FAIL' : 'ok  '}  ${path}`);
	for (const p of problems) console.log(`        ${p}`);
	if (problems.length) bad++;
	else good++;
}

for (const [folder, sample] of [['static/data', false], ['static/data/sample', true]]) {
	for (const file of jsonIn(`${root}/${folder}`)) {
		if (sample || !file.startsWith('sample/')) checkFile(`${folder}/${file}`, schemaOf(file.slice(0, -5)), sample);
	}
}
/** What the catalogue, llms.txt and llms-full.txt say is published, against what is. */
function checkCatalogue() {
	const problems = [];
	const at = (path) => `${root}/static${path}`;
	const patternOf = (path) => new RegExp(`^${path.replaceAll('.', '\\.').replace(/\{\w+\}/g, '[^/]+')}$`);
	const published = jsonIn(at('/data')).filter((f) => !f.startsWith('sample/') && f !== 'index.json').map((f) => `/data/${f}`);
	const { site, files: listed } = JSON.parse(readFileSync(at('/data/index.json'), 'utf8'));
	const counted = new Set();
	const summaries = new Set();
	for (const { path, schema, summary, summary_parts, files, bytes } of listed) {
		const found = published.filter((f) => patternOf(path).test(f));
		found.forEach((f) => counted.add(f));
		const size = found.reduce((sum, f) => sum + statSync(at(f)).size, 0);
		if (found.length !== files || size !== bytes) problems.push(`${path} is listed as ${files} files of ${bytes} bytes; there are ${found.length} of ${size}`);
		const texts = [summary, ...summary_parts.map((part) => part.path)];
		texts.forEach((text) => summaries.add(text));
		for (const other of [schema, ...texts]) if (other && !existsSync(at(other))) problems.push(`${path} names ${other}, which does not exist`);
	}
	for (const f of published) if (!counted.has(f)) problems.push(`${f} is not in the catalogue`);
	for (const f of readdirSync(at('/summaries'), { recursive: true }).map((f) => `/summaries/${f.replaceAll('\\', '/')}`))
		if (f.endsWith('.md') && !summaries.has(f)) problems.push(`${f} is not in the catalogue`);
	// Links in brackets, and addresses written out.
	for (const file of ['/llms.txt', '/llms-full.txt'])
		for (const [address] of readFileSync(at(file), 'utf8').matchAll(new RegExp(`${site.replaceAll('.', '\\.')}/[^\\s)<{]+\\.\\w+(?![^\\s)]*[<{])`, 'g')))
			if (!existsSync(at(address.slice(site.length)))) problems.push(`${file} links to ${address}, which does not exist`);
	console.log(`${problems.length ? 'FAIL' : 'ok  '}  the catalogue and the files for language models list what is published`);
	for (const p of problems) console.log(`        ${p}`);
	if (problems.length) console.log('        Run the export again: uv run python -m export');
	return problems.length === 0;
}
const complete = checkCatalogue();
console.log(`${good} files match the contract${bad ? `; ${bad} do not` : ''}.`);
process.exit(bad || !complete ? 1 : 0);
