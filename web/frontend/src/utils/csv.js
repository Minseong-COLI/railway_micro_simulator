/**
 * Download array of objects as CSV.
 * @param {Object[]} rows
 * @param {string} filename
 * @param {string[]} [columns] — explicit column order. If omitted, uses Object.keys of first row.
 */
export function downloadCSV(rows, filename, columns) {
  if (!rows || rows.length === 0) return;
  const cols = columns || Object.keys(rows[0]);
  const header = cols.join(',');
  const body = rows.map((r) =>
    cols.map((c) => {
      const v = r[c] ?? '';
      const s = String(v);
      return s.includes(',') || s.includes('"') || s.includes('\n')
        ? `"${s.replace(/"/g, '""')}"`
        : s;
    }).join(',')
  ).join('\n');
  const csv = '\uFEFF' + header + '\n' + body; // BOM for Excel Korean
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}
