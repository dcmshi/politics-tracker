// Checks the JSON files in static/data/ (and the samples) against src/lib/data/types.ts.
//   npm run validate-data             check every file that exists
//   npm run validate-data -- --schema also write the schemas to schema/, for use from Python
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
	rmSync(`${root}/schema`, { recursive: true, force: true });
	mkdirSync(`${root}/schema`);
	// explore/*/years/* -> explore.any.years.any.schema.json. tests/conftest.py reads the names back.
	const nameOf = (key) => key.replaceAll('/', '.').replaceAll('*', 'any');
	for (const [key, schema] of Object.entries(files)) writeFileSync(`${root}/schema/${nameOf(key)}.schema.json`, JSON.stringify(schema, null, '\t') + '\n');
	console.log(`Wrote ${Object.keys(files).length} schemas to web/schema/`);
}

const ajv = new Ajv({ allErrors: true, allowUnionTypes: true, strict: false });
/** Paths of the JSON files in a folder and the folders in it, with forward slashes. */
const jsonIn = (dir) => (existsSync(dir) ? readdirSync(dir, { recursive: true }).map((f) => f.replaceAll('\\', '/')).filter((f) => f.endsWith('.json')) : []);
const checks = new Map();
let bad = 0;
let good = 0;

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
console.log(`${good} files match the contract${bad ? `; ${bad} do not` : ''}.`);
process.exit(bad ? 1 : 0);
