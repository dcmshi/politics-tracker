export type CsvValue = string | number | boolean | null | undefined;

function cell(v: CsvValue): string {
	if (v === null || v === undefined) return '';
	let text = String(v);
	// Published text is untrusted: stop spreadsheets from running it as a formula.
	if (typeof v === 'string' && /^[=+\-@\t\r]/.test(text)) text = `'${text}`;
	return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function downloadCsv(filename: string, header: string[], rows: CsvValue[][]) {
	// The byte-order mark makes Excel read accents correctly.
	const body = '\uFEFF' + [header, ...rows].map((r) => r.map(cell).join(',')).join('\r\n');
	const url = URL.createObjectURL(new Blob([body], { type: 'text/csv;charset=utf-8' }));
	const a = document.createElement('a');
	a.href = url;
	a.download = filename.endsWith('.csv') ? filename : `${filename}.csv`;
	a.click();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const slug = (text: string) =>
	text
		.toLowerCase()
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-|-$/g, '');
