// Checks the JSON files in static/data/ (and the samples) against src/lib/data/types.ts.
//   npm run validate-data             check every file that exists
//   npm run validate-data -- --schema also write schema/<page>.schema.json (and <page>-list), for use from Python
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Ajv } from 'ajv';
import { createGenerator } from 'ts-json-schema-generator';

const root = fileURLToPath(new URL('..', import.meta.url));
/** {key: schema} for a type that maps file or folder names to the shape of their contents. */
function schemasOf(type) {
	const schema = createGenerator({ path: `${root}/src/lib/data/types.ts`, type, skipTypeCheck: true }).createSchema(type);
	const { [type]: map, ...definitions } = schema.definitions;
	return Object.fromEntries(Object.entries(map.properties).map(([key, { $ref }]) => [key, { $schema: schema.$schema, $ref, definitions }]));
}
const pages = schemasOf('PageDataMap');
/** Folders of long lists, `<page>/<name>.json`. */
const lists = schemasOf('ListDataMap');

if (process.argv.includes('--schema')) {
	mkdirSync(`${root}/schema`, { recursive: true });
	const named = { ...pages, ...Object.fromEntries(Object.entries(lists).map(([page, schema]) => [`${page}-list`, schema])) };
	for (const [name, schema] of Object.entries(named)) writeFileSync(`${root}/schema/${name}.schema.json`, JSON.stringify(schema, null, '\t') + '\n');
	console.log(`Wrote ${Object.keys(named).length} schemas to web/schema/`);
}

const ajv = new Ajv({ allErrors: true, allowUnionTypes: true, strict: false });
const jsonIn = (dir) => (existsSync(dir) ? readdirSync(dir).filter((f) => f.endsWith('.json')) : []);
let bad = 0;

/** @param schema undefined when nothing on the site reads the file */
function checkFile(path, schema, sample) {
	const problems = [];
	const size = statSync(`${root}/${path}`).size;
	try {
		const data = JSON.parse(readFileSync(`${root}/${path}`, 'utf8'));
		if (!schema) problems.push('no page uses this file name');
		else {
			const check = ajv.compile(schema);
			if (!check(data)) problems.push(...check.errors.slice(0, 10).map((e) => `${e.instancePath || '/'} ${e.message} ${JSON.stringify(e.params)}`));
			if (data.meta?.is_sample !== sample) problems.push(`meta.is_sample should be ${sample}`);
		}
	} catch (e) {
		problems.push(`not valid JSON: ${e.message}`);
	}
	if (size > 2e6) console.log(`note  ${path} is ${(size / 1e6).toFixed(1)} MB; aim for under 2 MB`);
	console.log(`${problems.length ? 'FAIL' : 'ok  '}  ${path}`);
	for (const p of problems) console.log(`        ${p}`);
	bad += problems.length ? 1 : 0;
}

for (const [folder, sample] of [['static/data', false], ['static/data/sample', true]]) {
	for (const file of jsonIn(`${root}/${folder}`)) checkFile(`${folder}/${file}`, pages[file.slice(0, -5)], sample);
	for (const list of Object.keys(lists)) {
		for (const file of jsonIn(`${root}/${folder}/${list}`)) checkFile(`${folder}/${list}/${file}`, lists[list], sample);
	}
}
process.exit(bad ? 1 : 0);
