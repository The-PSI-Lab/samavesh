import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const [, , folder, modules] = process.argv;
const resolveRuntime = createRequire(path.join(modules, "resolver.cjs"));
const { Workbook, SpreadsheetFile } = await import(
  pathToFileURL(resolveRuntime.resolve("@oai/artifact-tool")).href
);
const tables = JSON.parse(await fs.readFile(path.join(folder, "report-tables.json"), "utf8"));
const book = Workbook.create();
for (const [name, rows] of Object.entries(tables)) {
  const sheet = book.worksheets.add(name);
  const columns = rows[0].length;
  for (let offset = 0; offset < rows.length; offset += 500) {
    const block = rows.slice(offset, offset + 500).map(row =>
      row.map(value => typeof value === "string" && value.startsWith("=") ? "'" + value : value));
    sheet.getRangeByIndexes(offset, 0, block.length, columns).values = block;
  }
  const header = sheet.getRangeByIndexes(0, 0, 1, columns);
  header.format = { fill: "#173A56", font: { bold: true, color: "#FFFFFF" }, rowHeight: 34, wrapText: true };
  for (let col = 0; col < columns; col += 1) {
    const label = String(rows[0][col]).toLowerCase();
    const width = name === "Executive summary" ? (col === 0 ? 48 : 82) :
      /notes|error|source|input value|actual|expected|correction|reproduction|screenshot|changed/.test(label) ? 40 : 24;
    sheet.getRangeByIndexes(0, col, rows.length, 1).format.columnWidth = width;
  }
  sheet.freezePanes.freezeRows(1);
}
const output = await SpreadsheetFile.exportXlsx(book);
await output.save(path.join(folder, "SAMAVESH_Validation_Report.xlsx"));
const preview = await book.render({ sheetName: "Executive summary", range: "A1:B14", scale: 1, format: "png" });
await fs.writeFile(path.join(folder, "workbook-preview.png"), new Uint8Array(await preview.arrayBuffer()));
