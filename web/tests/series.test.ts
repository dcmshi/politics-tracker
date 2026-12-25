// What charts work out from exported points. Run with: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Point } from '../src/lib/data/types.ts';
import { farApart, longRun, pointAt, spaced, stopsOf, trailing, usualTop } from '../src/lib/charts/series.ts';

const yearly = (values: (number | null)[], first = 2010, day = '04-01'): Point[] => values.map((v, i) => [`${first + i}-${day}`, v]);
const values = (points: Point[]) => points.map((p) => p[1]);

test('an average needs a full run of periods with values', () => {
	assert.deepEqual(values(trailing(yearly([1, 2, 3, 4]), [], 2)), [null, 1.5, 2.5, 3.5]);
	assert.deepEqual(values(trailing(yearly([1, null, 3, 5]), [], 2)), [null, null, null, 4]);
});

test('an average is never taken across a change in the way of counting', () => {
	assert.deepEqual(values(trailing(yearly([1, 1, 9, 9]), ['2012-04-01'], 2)), [null, 1, null, 9]);
});

test('a long-run change starts ten years back, or at the last break', () => {
	const line = yearly(Array.from({ length: 16 }, (_, i) => i + 1));
	assert.deepEqual(longRun(line, []), { from: ['2015-04-01', 6], to: ['2025-04-01', 16], cut: false });
	assert.deepEqual(longRun(line, ['2020-04-01']), { from: ['2020-04-01', 11], to: ['2025-04-01', 16], cut: true });
	// A break that recent leaves too short a stretch: the change ends before it, as in the headline.
	assert.equal(longRun(line, ['2024-04-01'])?.to[0], '2023-04-01');
	assert.equal(longRun(yearly([1, 2]), []), null);
});

test('an extreme year is one the line came back from, not growth', () => {
	assert.equal(usualTop(yearly([1000, 100, 110, 120, 130])), 130);
	assert.equal(usualTop(yearly([100, 110, 120, 130])), null);
	assert.equal(usualTop(yearly([10, 20, 40, 80, 160, 320])), null);
});

test('only lines of very different size are drawn apart', () => {
	assert.equal(farApart([yearly([50]), yearly([1])]), true);
	assert.equal(farApart([yearly([5]), yearly([1])]), false);
	assert.equal(farApart([yearly([5])]), false);
});

test('axis marks always include the newest period', () => {
	assert.deepEqual(spaced(['a', 'b', 'c', 'd', 'e'], 3), ['a', 'c', 'e']);
	assert.equal(spaced(['a', 'b', 'c', 'd', 'e', 'f'], 3).at(-1), 'f');
});

test('years that start on different days are read together', () => {
	const federal = yearly([1, 2]);
	const toronto = yearly([3, 4], 2010, '01-01');
	assert.deepEqual(stopsOf([federal, toronto], 'year'), ['2010-04-01', '2011-04-01']);
	assert.deepEqual(pointAt(toronto, '2011-04-01', 'year'), ['2011-01-01', 4]);
	assert.equal(pointAt(toronto, '2011-04-01', 'month'), undefined);
});
