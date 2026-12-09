// Offline test: runs the real check code from the n8n workflow on the sample cases (no n8n, no Claude needed).
// Usage: node tests/run_checks.js
const fs = require('fs'), path = require('path');
const wf = JSON.parse(fs.readFileSync(path.join(__dirname, '../n8n/Invoice_PackingList_Check_workflow.json'), 'utf8'));
const js = wf.nodes.find(n => n.name === 'Compare documents').parameters.jsCode;
const src = js.slice(js.indexOf('// --- checks (start) ---'), js.indexOf('// --- checks (end) ---'));
const checkDocuments = new Function(src + '; return checkDocuments;')();
const { cases } = JSON.parse(fs.readFileSync(path.join(__dirname, 'cases.json'), 'utf8'));
const expected = {   // what a careful person finds when comparing the documents by hand
  '01_match': { status: 'ok', errors: 0, warnings: 0 },
  '02_quantity_weight_mismatch': { status: 'mismatch', errors: 4, warnings: 0 },
  '03_invoice_errors': { status: 'mismatch', errors: 3, warnings: 1 },
};
let failed = 0;
for (const [name, c] of Object.entries(cases)) {
  const r = checkDocuments(c.invoice, c.packing_list, 0.5);
  const e = expected[name], pass = r.status === e.status && r.errors === e.errors && r.warnings === e.warnings;
  if (!pass) failed++;
  console.log(`${pass ? 'PASS' : 'FAIL'} ${name}: ${r.status}, ${r.errors} error(s), ${r.warnings} warning(s)`);
  for (const i of r.issues) console.log(`     ${i.severity}: ${i.msg}`);
}
// robustness: strings with thousands separators, pounds, missing sections
const c = JSON.parse(JSON.stringify(cases['01_match']));
c.invoice.lines[0].amount = '8,500.00'; c.invoice.total_amount = '9,692.00';
c.packing_list.weight_unit = 'lb'; c.packing_list.packages.forEach(p => { p.gross_kg = +(p.gross_kg / 0.45359237).toFixed(2); p.net_kg = +(p.net_kg / 0.45359237).toFixed(2); });
c.packing_list.total_gross_kg = +(64 / 0.45359237).toFixed(2); c.packing_list.total_net_kg = +(51.5 / 0.45359237).toFixed(2);
const r = checkDocuments(c.invoice, c.packing_list, 0.5);
console.log(`${r.status === 'ok' ? 'PASS' : 'FAIL'} strings + pounds: ${r.status}`, r.issues.map(i => i.msg));
if (r.status !== 'ok') failed++;
const r2 = checkDocuments({}, {}, 0.5);
console.log(`${r2.status === 'warnings' ? 'PASS' : 'FAIL'} empty documents do not crash: ${r2.status}`);
if (r2.status !== 'warnings') failed++;
process.exit(failed ? 1 : 0);
