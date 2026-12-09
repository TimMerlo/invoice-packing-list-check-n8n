# Generates n8n/Invoice_PackingList_Check_workflow.json (ASCII-only JSON, safe to copy/paste anywhere)
import json, uuid, pathlib

PREPARE = r'''
// Step 1: send both PDFs to Claude. Claude only READS the documents; every check is done in code (next node).
const item = $input.first();
const files = [['COMMERCIAL INVOICE', 'Commercial_invoice'], ['PACKING LIST', 'Packing_list']];
const content = [];
const names = {};
for (const [title, key] of files) {
  const bin = (item.binary || {})[key];
  if (!bin) throw new Error(`No file was uploaded for "${key.replace('_', ' ')}".`);
  if (!/pdf/i.test(bin.mimeType || '') && !/\.pdf$/i.test(bin.fileName || '')) throw new Error(`${bin.fileName} is not a PDF.`);
  const buf = await this.helpers.getBinaryDataBuffer(0, key);
  names[key] = bin.fileName || key;
  content.push({ type: 'text', text: `Document: ${title}` });
  content.push({ type: 'document', source: { type: 'base64', media_type: 'application/pdf', data: buf.toString('base64') } });
}
content.push({ type: 'text', text:
  'You read a commercial invoice and a packing list for one export shipment.\n' +
  'Return ONLY one JSON object (no markdown, no comments). Copy values exactly as printed. Do NOT correct, calculate or fill in anything.\n' +
  'Use null for anything that is not printed. Numbers must be plain JSON numbers (no thousands separators, no currency signs).\n' +
  '{\n' +
  ' "invoice": {"invoice_no": string, "date": string, "currency": string, "buyer": string (first line of the buyer/consignee name),\n' +
  '   "lines": [{"part_no": string, "description": string, "hs_code": string or null, "origin": string or null, "qty": number, "unit_price": number, "amount": number}],\n' +
  '   "total_amount": number, "packages": number, "gross_kg": number, "net_kg": number},\n' +
  ' "packing_list": {"invoice_ref": string, "consignee": string (first line of the consignee name),\n' +
  '   "packages": [{"no": number, "gross_kg": number, "net_kg": number, "items": [{"part_no": string, "description": string, "qty": number}]}],\n' +
  '   "total_packages": number, "total_gross_kg": number, "total_net_kg": number}\n' +
  '}\n' +
  'In the packing list, a row without a box number belongs to the box above it. Weights in pounds: copy the number and add "weight_unit": "lb" to that document.'
});
return [{ json: { files: names, llm_body: { model: 'claude-haiku-5-5', max_tokens: 8000, messages: [{ role: 'user', content }] } } }];
'''

COMPARE = r'''
// Step 2: parse Claude's answer and compare the two documents. All checks are plain code: easy to test and explain.
const cfg = $('Config (edit me)').first().json;
const files = $('Prepare extraction').first().json.files;
const resp = $('Ask Claude (read documents)').first().json;

// --- checks (start) ---
function checkDocuments(inv, pl, tolKg) {
  const issues = [];
  const err = (msg) => issues.push({ severity: 'error', msg });
  const warn = (msg) => issues.push({ severity: 'warning', msg });
  const num = v => (typeof v === 'number' && isFinite(v)) ? v : (typeof v === 'string' && v.trim() !== '' && isFinite(+v.replace(/,/g, '')) ? +v.replace(/,/g, '') : null);
  const key = s => String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const r2 = v => Math.round(v * 100) / 100;
  const kg = (v, doc) => { const n = num(v); return n === null ? null : (String(doc.weight_unit || '').toLowerCase() === 'lb' ? n * 0.45359237 : n); };
  const lines = Array.isArray(inv.lines) ? inv.lines : [];
  const pkgs = Array.isArray(pl.packages) ? pl.packages : [];

  // 1) the packing list must belong to this invoice
  if (key(inv.invoice_no) && key(pl.invoice_ref) && key(inv.invoice_no) !== key(pl.invoice_ref))
    err(`Packing list refers to invoice ${pl.invoice_ref}, but the invoice number is ${inv.invoice_no}.`);
  if (!key(pl.invoice_ref)) warn('The packing list does not show an invoice reference.');
  if (key(inv.buyer) && key(pl.consignee) && key(inv.buyer) !== key(pl.consignee))
    warn(`Consignee differs: invoice "${inv.buyer}", packing list "${pl.consignee}".`);

  // 2) invoice arithmetic
  let sum = 0;
  lines.forEach((l, k) => {
    const q = num(l.qty), p = num(l.unit_price), a = num(l.amount), id = `Line ${k + 1} (${l.part_no || 'no part number'})`;
    if (a !== null) sum += a;
    if (q !== null && p !== null && a !== null && Math.abs(r2(q * p) - a) > 0.01)
      err(`${id}: ${q} x ${p.toFixed(2)} = ${r2(q * p).toFixed(2)}, but the invoice shows ${a.toFixed(2)}.`);
    const hs = String(l.hs_code || '').replace(/\s/g, '');
    if (!hs) err(`${id}: HS code is missing.`);
    else if (!/^\d{4}(\.?\d{2}){1,3}$/.test(hs)) warn(`${id}: HS code "${l.hs_code}" does not look like a valid HS code.`);
    if (!String(l.origin || '').trim()) warn(`${id}: country of origin is missing.`);
  });
  const total = num(inv.total_amount);
  if (total !== null && lines.length && Math.abs(r2(sum) - total) > 0.01)
    err(`Invoice total is ${total.toFixed(2)}, but the lines add up to ${r2(sum).toFixed(2)}.`);

  // 3) quantities per part number
  const invQty = new Map(), plQty = new Map(), label = new Map();
  for (const l of lines) { const k = key(l.part_no); if (!k) continue; invQty.set(k, (invQty.get(k) || 0) + (num(l.qty) || 0)); label.set(k, l.part_no); }
  for (const p of pkgs) for (const it of (p.items || [])) { const k = key(it.part_no); if (!k) continue; plQty.set(k, (plQty.get(k) || 0) + (num(it.qty) || 0)); if (!label.has(k)) label.set(k, it.part_no); }
  for (const [k, q] of invQty) {
    if (!plQty.has(k)) err(`${label.get(k)} is on the invoice (${q}) but not on the packing list.`);
    else if (plQty.get(k) !== q) err(`${label.get(k)}: invoice quantity ${q}, packing list quantity ${plQty.get(k)}.`);
  }
  for (const [k, q] of plQty) if (!invQty.has(k)) err(`${label.get(k)} is on the packing list (${q}) but not on the invoice.`);

  // 4) packages and weights
  const counts = [['invoice', num(inv.packages)], ['packing list total', num(pl.total_packages)], ['boxes listed in the packing list', pkgs.length || null]].filter(c => c[1] !== null);
  if (new Set(counts.map(c => c[1])).size > 1) err('Number of packages differs: ' + counts.map(c => `${c[0]} ${c[1]}`).join(', ') + '.');
  for (const [name, field, plField, invField] of [['Gross', 'gross_kg', 'total_gross_kg', 'gross_kg'], ['Net', 'net_kg', 'total_net_kg', 'net_kg']]) {
    const boxes = pkgs.map(p => kg(p[field], pl));
    const boxSum = boxes.every(v => v !== null) && boxes.length ? boxes.reduce((a, b) => a + b, 0) : null;
    const plTot = kg(pl[plField], pl), invTot = kg(inv[invField], inv);
    if (boxSum !== null && plTot !== null && Math.abs(boxSum - plTot) > tolKg)
      err(`${name} weight: the packing list total is ${plTot.toFixed(1)} kg, but the boxes add up to ${boxSum.toFixed(1)} kg.`);
    if (invTot !== null && plTot !== null && Math.abs(invTot - plTot) > tolKg)
      err(`${name} weight: invoice ${invTot.toFixed(1)} kg, packing list ${plTot.toFixed(1)} kg.`);
  }
  pkgs.forEach(p => { const g = kg(p.gross_kg, pl), n = kg(p.net_kg, pl); if (g !== null && n !== null && n > g) warn(`Box ${p.no}: net weight ${n} kg is more than gross weight ${g} kg.`); });
  const errors = issues.filter(i => i.severity === 'error').length, warnings = issues.length - errors;
  return { status: errors ? 'mismatch' : (warnings ? 'warnings' : 'ok'), errors, warnings, issues };
}
// --- checks (end) ---

const text = ((resp.content || []).find(b => b.type === 'text') || {}).text || '';
let data = null;
try { const m = text.match(/\{[\s\S]*\}/); data = JSON.parse(m ? m[0] : text); } catch (e) { data = null; }
const ok = data && data.invoice && data.packing_list;
const result = ok ? checkDocuments(data.invoice, data.packing_list, Number(cfg.weight_tolerance_kg) || 0.5)
                  : { status: 'extraction_failed', errors: 0, warnings: 0, issues: [{ severity: 'error', msg: resp.error ? `Claude call failed: ${resp.error.message || resp.error}` : 'Could not read the documents. Please check them by hand.' }] };
const inv = ok ? data.invoice : {}, pl = ok ? data.packing_list : {};
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const head = { ok: '✅ OK: documents match', warnings: '⚠️ Check: warnings only', mismatch: '❌ MISMATCH: do not ship yet', extraction_failed: '❓ Could not read the documents' }[result.status];
const list = result.issues.map(i => `${i.severity === 'error' ? '❌' : '⚠️'} ${esc(i.msg)}`);
const telegram_text = [`<b>${head}</b>`, `Invoice: ${esc(inv.invoice_no || files.Commercial_invoice)} | Packing list: ${esc(pl.invoice_ref || files.Packing_list)}`,
  `${result.errors} error(s), ${result.warnings} warning(s)`, '', ...list].join('\n').slice(0, 4000);
const completion_text = [`<b>${head}</b>`, `${result.errors} error(s), ${result.warnings} warning(s)`, '', ...list, '', 'The report was also sent to Telegram.'].join('\n');
const record = { invoice_no: inv.invoice_no || null, packing_list_ref: pl.invoice_ref || null, invoice_file: files.Commercial_invoice, packing_list_file: files.Packing_list,
  status: result.status, errors: result.errors, warnings: result.warnings, issues: result.issues, extracted: data };
return [{ json: { ...result, record, telegram_text, completion_text } }];
'''

def nid(): return str(uuid.uuid4())
def http(name, pos, url, cred, **extra):
    p = {'method': 'GET', 'url': url, 'authentication': 'predefinedCredentialType', 'nodeCredentialType': cred, 'options': {}}
    p.update(extra)
    return {'parameters': p, 'id': nid(), 'name': name, 'type': 'n8n-nodes-base.httpRequest', 'typeVersion': 4.2, 'position': pos}
def code(name, pos, js): return {'parameters': {'jsCode': js.strip()}, 'id': nid(), 'name': name, 'type': 'n8n-nodes-base.code', 'typeVersion': 2, 'position': pos}

nodes = [
 {'parameters': {'formTitle': 'Invoice vs packing list check', 'formDescription': 'Upload the commercial invoice and the packing list (PDF). The workflow compares part numbers, quantities, values, HS codes, packages and weights before the shipment goes to customs.',
   'formFields': {'values': [
     {'fieldLabel': 'Commercial invoice', 'fieldType': 'file', 'acceptFileTypes': '.pdf', 'multipleFiles': False, 'requiredField': True},
     {'fieldLabel': 'Packing list', 'fieldType': 'file', 'acceptFileTypes': '.pdf', 'multipleFiles': False, 'requiredField': True}]},
   'options': {'path': 'doc-check', 'appendAttribution': False, 'buttonLabel': 'Check documents'}},
  'id': nid(), 'name': 'Document upload form', 'type': 'n8n-nodes-base.formTrigger', 'typeVersion': 2.3, 'position': [0, 0]},
 code('Prepare extraction', [240, 0], PREPARE),
 http('Ask Claude (read documents)', [480, 0], 'https://api.anthropic.com/v1/messages', 'anthropicApi', method='POST', sendHeaders=True,
      headerParameters={'parameters': [{'name': 'anthropic-version', 'value': '2023-06-01'}]},
      sendBody=True, specifyBody='json', jsonBody='={{ JSON.stringify($json.llm_body) }}', options={'timeout': 120000}),
 {'parameters': {'assignments': {'assignments': [
     {'id': nid(), 'name': 'supabase_url', 'value': 'https://YOUR-PROJECT-REF.supabase.co', 'type': 'string'},
     {'id': nid(), 'name': 'telegram_chat_id', 'value': 'YOUR_TELEGRAM_CHAT_ID', 'type': 'string'},
     {'id': nid(), 'name': 'weight_tolerance_kg', 'value': 0.5, 'type': 'number'}]}, 'options': {}},
  'id': nid(), 'name': 'Config (edit me)', 'type': 'n8n-nodes-base.set', 'typeVersion': 3.4, 'position': [720, 0]},
 code('Compare documents', [960, 0], COMPARE),
 http('Save to Supabase', [1200, 0], "={{ $('Config (edit me)').first().json.supabase_url }}/rest/v1/document_checks", 'supabaseApi', method='POST',
      sendHeaders=True, headerParameters={'parameters': [{'name': 'Prefer', 'value': 'return=minimal'}]},
      sendBody=True, specifyBody='json', jsonBody="={{ JSON.stringify($('Compare documents').first().json.record) }}"),
 {'parameters': {'resource': 'message', 'operation': 'sendMessage', 'chatId': "={{ $('Config (edit me)').first().json.telegram_chat_id }}",
                 'text': "={{ $('Compare documents').first().json.telegram_text }}", 'additionalFields': {'parse_mode': 'HTML', 'appendAttribution': False}},
  'id': nid(), 'name': 'Send report (Telegram)', 'type': 'n8n-nodes-base.telegram', 'typeVersion': 1.2, 'position': [1440, 0]},
 {'parameters': {'operation': 'completion', 'respondWith': 'text', 'completionTitle': 'Check finished',
                 'completionMessage': "={{ $('Compare documents').first().json.completion_text }}", 'options': {}},
  'id': nid(), 'name': 'Show result', 'type': 'n8n-nodes-base.form', 'typeVersion': 2.3, 'position': [1680, 0]},
]
by = {n['name']: n for n in nodes}
# two rows of four nodes: easier to read on a narrow screen
for k, n in enumerate(nodes): n['position'] = [(k % 4) * 260, (k // 4) * 220]
# fixed webhook IDs: the form then lives at /form/doc-check (without them n8n builds a long internal URL)
by['Document upload form']['webhookId'] = '7d1c5e2a-4b8f-4f6e-9a31-d0c2f5e8b604'
by['Show result']['webhookId'] = '3e9b0f4c-8a27-4d15-b6c3-91f4a2d7e815'
by['Ask Claude (read documents)'].update(onError='continueRegularOutput', retryOnFail=True, maxTries=3, waitBetweenTries=3000)   # LLM down -> status extraction_failed, report still goes out
by['Save to Supabase'].update(onError='continueRegularOutput', retryOnFail=True, maxTries=3, waitBetweenTries=3000)            # a database hiccup must not hide the report
by['Send report (Telegram)'].update(onError='continueRegularOutput', retryOnFail=True, maxTries=3, waitBetweenTries=3000)

order = ['Document upload form', 'Prepare extraction', 'Ask Claude (read documents)', 'Config (edit me)', 'Compare documents', 'Save to Supabase', 'Send report (Telegram)', 'Show result']
conn = {a: {'main': [[{'node': b, 'type': 'main', 'index': 0}]]} for a, b in zip(order, order[1:])}
wf = {'name': 'Invoice vs Packing List Check', 'id': 'DocCheck00000001', 'nodes': nodes, 'connections': conn, 'settings': {'executionOrder': 'v1'}, 'active': False}
out = pathlib.Path(__file__).parent / 'Invoice_PackingList_Check_workflow.json'
out.write_text(json.dumps(wf, indent=2, ensure_ascii=True))
print('written', len(nodes), 'nodes')
