// Checks the JSON files in static/data/ (and the samples) against src/lib/data/types.ts.
//   npm run validate-data             check every file that exists
//   npm run validate-data -- --schema also write schema/<page>.schema.json, for use from Python
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Ajv } from 'ajv';
import { createGenerator } from 'ts-json-schema-generator';

const root = fileURLToPath(new URL('..', import.meta.url));
const schema = createGenerator({
	path: `${root}/src/lib/data/types.ts`,
	type: 'PageDataMap',
	skipTypeCheck: true
}).createSchema('PageDataMap');
const pages = Object.keys(schema.definitions.PageDataMap.properties);
const schemaFor = (page) => ({
	$schema: schema.$schema,
	$ref: schema.definitions.PageDataMap.properties[page].$ref,
	definitions: Object.fromEntries(Object.entries(schema.definitions).filter(([k]) => k !== 'PageDataMap'))
});

if (process.argv.includes('--schema')) {
	mkdirSync(`${root}/schema`, { recursive: true });
	for (const p of pages) writeFileSync(`${root}/schema/${p}.schema.json`, JSON.stringify(schemaFor(p), null, '\t') + '\n');
	console.log(`Wrote ${pages.length} schemas to web/schema/`);
}

const ajv = new Ajv({ allErrors: true, allowUnionTypes: true, strict: false });
let bad = 0;
for (const [folder, sample] of [['static/data', false], ['static/data/sample', true]]) {
	const dir = `${root}/${folder}`;
	if (!existsSync(dir)) continue;
	for (const file of readdirSync(dir).filter((f) => f.endsWith('.json'))) {
		const problems = [];
		const page = file.slice(0, -5);
		const size = statSync(`${dir}/${file}`).size;
		try {
			const data = JSON.parse(readFileSync(`${dir}/${file}`, 'utf8'));
			if (!pages.includes(page)) problems.push('no page uses this file name');
			else {
				const check = ajv.compile(schemaFor(page));
				if (!check(data)) problems.push(...check.errors.slice(0, 10).map((e) => `${e.instancePath || '/'} ${e.message} ${JSON.stringify(e.params)}`));
				if (data.meta?.is_sample !== sample) problems.push(`meta.is_sample should be ${sample} in ${folder}`);
			}
		} catch (e) {
			problems.push(`not valid JSON: ${e.message}`);
		}
		if (size > 2e6) console.log(`note  ${folder}/${file} is ${(size / 1e6).toFixed(1)} MB; aim for under 2 MB`);
		console.log(`${problems.length ? 'FAIL' : 'ok  '}  ${folder}/${file}`);
		for (const p of problems) console.log(`        ${p}`);
		bad += problems.length ? 1 : 0;
	}
}
process.exit(bad ? 1 : 0);
