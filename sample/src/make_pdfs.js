// Step 2 of 2: builds a Word file with real tables for each fake document, then Pages exports it to PDF (macOS).
// Usage: node make_pdfs.js <path-to-jszip> <tmp-dir> <pages-export.applescript>
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const JSZip = require(process.argv[2]);
const tmp = process.argv[3], script = process.argv[4];
const { seller, buyer, cases } = JSON.parse(fs.readFileSync(path.join(__dirname, '../../tests/cases.json'), 'utf8'));
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const run = (t, o = {}) => `<w:r><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/>${o.b ? '<w:b/>' : ''}<w:sz w:val="${o.sz || 18}"/></w:rPr><w:t xml:space="preserve">${esc(t)}</w:t></w:r>`;
const para = (t, o = {}) => `<w:p><w:pPr><w:spacing w:after="${o.after ?? 0}"/>${o.right ? '<w:jc w:val="right"/>' : ''}</w:pPr>${run(t, o)}</w:p>`;
const money = v => Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function table(widths, head, rows) {
  const b = ['top', 'left', 'bottom', 'right', 'insideH', 'insideV'].map(s => `<w:${s} w:val="single" w:sz="4" w:color="444444"/>`).join('');
  const cell = (t, w, o = {}) => `<w:tc><w:tcPr><w:tcW w:w="${w}" w:type="dxa"/>${o.span ? `<w:gridSpan w:val="${o.span}"/>` : ''}${o.fill ? '<w:shd w:val="clear" w:fill="DDDDDD"/>' : ''}</w:tcPr>${para(t, o)}</w:tc>`;
  const tr = cells => `<w:tr>${cells}</w:tr>`;
  return `<w:tbl><w:tblPr><w:tblW w:w="${widths.reduce((a, c) => a + c, 0)}" w:type="dxa"/><w:tblBorders>${b}</w:tblBorders><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar></w:tblPr>` +
    `<w:tblGrid>${widths.map(w => `<w:gridCol w:w="${w}"/>`).join('')}</w:tblGrid>` +
    tr(head.map((h, k) => cell(h, widths[k], { b: true, fill: true }))) +
    rows.map(r => tr(r.map((c, k) => {
      const o = typeof c === 'object' ? c : { t: c };
      const w = widths.slice(k, k + (o.span || 1)).reduce((a, x) => a + x, 0);
      return cell(o.t, w, o);
    }))).join('') + '</w:tbl>';
}
const party = (title, lines) => para(title, { b: true }) + lines.map((l, k) => para(l, { after: k === lines.length - 1 ? 160 : 0 })).join('');
function invoiceXml(i) {
  const rows = i.lines.map((l, k) => [k + 1, l.part_no, l.description, l.hs_code, l.origin, { t: l.qty, right: true }, { t: money(l.unit_price), right: true }, { t: money(l.amount), right: true }]);
  rows.push([{ t: `TOTAL ${i.currency}`, span: 7, b: true, right: true }, { t: money(i.total_amount), b: true, right: true }]);
  return para('COMMERCIAL INVOICE', { b: true, sz: 32, after: 200 }) +
    [`Invoice No: ${i.invoice_no}`, `Date: ${i.date}`, `Currency: ${i.currency}`, `Incoterms: ${i.incoterm}`].map((t, k) => para(t, { b: k === 0, after: k === 3 ? 160 : 0 })).join('') +
    party('Seller', seller) + party('Buyer / Consignee', buyer) +
    table([400, 1500, 2900, 1000, 700, 800, 1100, 1200], ['#', 'Part No', 'Description', 'HS Code', 'Origin', 'Qty (EA)', 'Unit price', 'Amount'], rows.map(r => r.filter(c => c !== undefined)).map((r, k) => k === rows.length - 1 ? r : r)) +
    para('', { after: 120 }) + para(`Number of packages: ${i.packages}`) + para(`Total gross weight: ${i.gross_kg} kg`) + para(`Total net weight: ${i.net_kg} kg`, { after: 200 }) +
    para('We certify that this invoice is true and correct.') + para('DEMO DOCUMENT - FAKE DATA', { b: true });
}
function plXml(p) {
  const rows = [];
  for (const pk of p.packages) pk.items.forEach((it, k) => rows.push([k ? '' : pk.no, k ? '' : pk.dims_cm, it.part_no, it.description, { t: it.qty, right: true }, { t: k ? '' : pk.net_kg.toFixed(1), right: true }, { t: k ? '' : pk.gross_kg.toFixed(1), right: true }]));
  rows.push([{ t: `TOTAL: ${p.total_packages} packages`, span: 5, b: true, right: true }, { t: p.total_net_kg.toFixed(1), b: true, right: true }, { t: p.total_gross_kg.toFixed(1), b: true, right: true }]);
  return para('PACKING LIST', { b: true, sz: 32, after: 200 }) + para(`Invoice reference: ${p.invoice_ref}`, { b: true }) + para(`Date: ${p.date}`, { after: 160 }) +
    party('Shipper', seller) + party('Consignee', buyer) +
    table([600, 1600, 1500, 3100, 900, 900, 1000], ['Box', 'Dimensions (cm)', 'Part No', 'Description', 'Qty (EA)', 'Net kg', 'Gross kg'], rows) +
    para('', { after: 200 }) + para('DEMO DOCUMENT - FAKE DATA', { b: true });
}
async function docx(body, file) {
  const z = new JSZip();
  z.file('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>');
  z.file('_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>');
  z.file('word/document.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>${body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1000" w:right="800" w:bottom="1000" w:left="800" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr></w:body></w:document>`);
  fs.writeFileSync(file, await z.generateAsync({ type: 'nodebuffer' }));
}
(async () => {
  const out = path.join(__dirname, '../pdf');
  for (const [name, c] of Object.entries(cases)) for (const [kind, xml] of [['invoice', invoiceXml(c.invoice)], ['packing_list', plXml(c.packing_list)]]) {
    const d = path.join(tmp, `${name}_${kind}.docx`);
    await docx(xml, d);
    execFileSync('osascript', [script, d, path.join(out, `${name}_${kind}.pdf`)]);
    console.log('pdf', name, kind);
  }
})();
