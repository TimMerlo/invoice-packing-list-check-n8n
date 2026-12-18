# Invoice vs Packing List Check: n8n + Claude + Supabase

Compares a commercial invoice with its packing list **before** the shipment goes to customs, and reports every difference. Claude reads the PDFs; plain code does all the checking. All data in this repository is fake.

## Demo video (1:37)

https://github.com/user-attachments/assets/33d7f7ef-25d4-4787-853c-55a2d2acb817

Upload an invoice and a packing list: Claude reads both,
and n8n lists every mismatch before customs.
Automation developed by Teymur Adigozalov. Fake data, AI voice.

## The problem

Every export shipment of aircraft parts travels with a commercial invoice and a packing list, and customs expects the two to agree. When a quantity, a weight, a part number or an HS code is different, the shipment can be held at customs or stopped at the cargo terminal. Then the documents have to be corrected, signed and sent again, and the shipment misses its flight.

Today someone compares the two documents line by line by hand. It is slow and easy to get wrong, especially when there are many lines and several boxes, and it is usually done under time pressure just before cut-off.

## The solution

1. A form takes two PDFs: the commercial invoice and the packing list.
2. **Claude reads both documents** and returns one fixed JSON structure. It is told to copy values exactly as printed and never to correct or calculate anything.
3. **Code does every check**, so the result is repeatable and easy to explain:
   - the packing list refers to this invoice number,
   - every line: quantity x unit price = amount, and the lines add up to the invoice total,
   - every part number has the same quantity on both documents (nothing missing, nothing extra),
   - number of packages and gross/net weights agree (the boxes add up to the totals; tolerance 0.5 kg, set in Config),
   - every line has an HS code and a country of origin.
4. The result is `ok`, `warnings` or `mismatch`, with a clear list of problems. It is shown on the form page, sent to Telegram and saved in Supabase.

Example: the result page for the `02_quantity_weight_mismatch` sample pair.

![Result page](docs/result_page.png)

## The workflow

![n8n workflow](docs/n8n_workflow_canvas.png)

## Design choices

- **LLM for reading, code for checking.** The model never decides whether something matches.
- **Never silent.** If Claude cannot read the documents, the status is `extraction_failed` and the report still goes out.
- **Tested without n8n.** `tests/run_checks.js` runs the real check code from the workflow on the sample cases.
- **Retries** on every network step.

## Try it with fake data

Three document pairs are in `sample/pdf/`:

| Pair | What is wrong | Expected result |
|---|---|---|
| `01_match` | nothing | ok |
| `02_quantity_weight_mismatch` | one quantity differs, an extra item on the packing list, wrong total gross weight | mismatch, 4 errors |
| `03_invoice_errors` | wrong line amount, missing HS code, missing origin, wrong invoice reference | mismatch, 3 errors, 1 warning |

1. Run `sql/01_document_checks.sql` in the Supabase SQL Editor.
2. Import `n8n/Invoice_PackingList_Check_workflow.json` into n8n and connect credentials: Anthropic API, Supabase API, Telegram API.
3. Fill in the project URL and Telegram chat ID in the node **Config (edit me)**.
4. Open the form (`/form/doc-check`), upload a pair and submit.

Offline test of the checks: `node tests/run_checks.js`

The sample PDFs are generated from `sample/src/` (`make_samples.py`, then `make_pdfs.js`).

## Results

Measured from real runs of this workflow on the three fake document pairs (Claude Haiku 5.5 reading the PDFs):

| Pair | Result | Problems found |
|---|---|---|
| `01_match` | ok | none |
| `02_quantity_weight_mismatch` | mismatch, 4 errors | quantity 6 vs 5, extra item on the packing list, boxes add up to 64.0 kg but the total says 66.0 kg, invoice 64.0 kg vs packing list 66.0 kg |
| `03_invoice_errors` | mismatch, 3 errors, 1 warning | wrong invoice reference, 10 x 38.50 is not 358.00, missing HS code, missing country of origin (warning) |

- **Accuracy:** in all three runs the result matched the expected result exactly: every planted error was found, and there were no false alarms.
- **Run time:** about 14 seconds from upload to report, for two PDFs.
- **Cost:** about USD 0.001 per check (about 4,500 input and 1,200 output tokens, Claude Haiku 5.5).

This is a small demo test, not a benchmark. Clean, computer-made PDFs are the easy case; scanned documents still need testing.


## What I would add next

- Read the documents straight from the shipment email (Gmail or Outlook trigger).
- Check HS codes against the customs tariff, not only the format.
- A larger test set of real-style documents, including scanned ones.

---

Developed by **Teymur Adigozalov** · [GitHub profile](https://github.com/TimMerlo)
