// Runs the three exports on the article's practice page in a simulated browser
// (jsdom) and compares each downloaded file with the rows on screen.
//
//   npm install jsdom@<version in README.md>
//   node check-export.mjs [page.html]
//
// Exits 1 unless A and B fail and C passes, for every status in the filter.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
// Resolve jsdom from the folder you run this in, so nothing is installed here.
const { JSDOM } = createRequire(join(process.cwd(), "x.js"))("jsdom");

const page = process.argv[2] ?? new URL("practice-page.html", import.meta.url);

// A CSV reader that knows about quoted commas, quotes and line breaks.
function parseCsv(text) {
  const rows = [];
  let row = [], cell = "", inQuotes = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inQuotes) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') inQuotes = false;
      else cell += c;
    } else if (c === '"') inQuotes = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) rows.push([...row, cell]);
  return rows;
}

const { document, Event } = new JSDOM(readFileSync(page, "utf8"), { runScripts: "dangerously" }).window;
const filter = document.querySelector("#practice-status");
const cells = (row) => [...row.children].map((c) => c.textContent);

function check(name, status) {
  filter.value = status;
  filter.dispatchEvent(new Event("change"));
  const screen = [...document.querySelectorAll("#practice-rows tr")].map(cells);
  document.querySelector(`[data-export="${name}"]`).click();
  const href = document.querySelector("#practice-download").href;
  const [header, ...file] = parseCsv(decodeURIComponent(href.slice(href.indexOf(",") + 1)));

  if (header.join() !== "ID,Title,Status") return `FAIL  wrong headers: ${header.join()}`;
  const broken = file.find((row) => row.length !== header.length);
  if (broken) return `FAIL  ${broken[0]} has ${broken.length} columns, expected ${header.length}`;
  if (file.length !== screen.length) return `FAIL  ${file.length} rows in the file, ${screen.length} on screen`;
  if (JSON.stringify(file) !== JSON.stringify(screen)) return "FAIL  the values differ from the screen";
  return `PASS  ${file.length} rows match the screen`;
}

const open = Object.fromEntries(["A", "B", "C"].map((n) => [n, check(n, "Open")]));
console.log("Filter: Open");
for (const [name, result] of Object.entries(open)) console.log(`Export ${name}  ${result}`);

const everyFilter = ["All", "Open", "Closed", "Draft"].map((s) => check("C", s));
console.log(`Export C, every filter: ${everyFilter.filter((r) => r.startsWith("PASS")).length} of 4 pass`);

const expected = open.A.startsWith("FAIL") && open.B.startsWith("FAIL") && everyFilter.every((r) => r.startsWith("PASS"));
process.exit(expected ? 0 : 1);
