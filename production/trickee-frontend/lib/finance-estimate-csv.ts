export function downloadEstimateCsv(rows: (string | number)[][], filename: string) {
  const cell = (value: string | number) => {
    const text = String(value);
    return '"' + (/^[\s]*[=+\-@]/.test(text) ? "'" + text : text).replaceAll('"', '""') + '"';
  };
  const url = URL.createObjectURL(new Blob(["\uFEFF" + rows.map((r) => r.map(cell).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");link.href = url;link.download = filename;link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
