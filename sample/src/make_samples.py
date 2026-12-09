# Step 1 of 2: writes tests/cases.json, the 3 fake invoice + packing list pairs (the "truth" for the offline tests).
# Step 2: make_pdfs.js turns them into PDF documents.
# All companies, part numbers and numbers are invented.
import json, copy, pathlib
here = pathlib.Path(__file__).parent
SELLER = ['Northwind Aero Parts Ltd', 'Unit 4, Demo Business Park', 'Manchester M1 1AA, United Kingdom', 'VAT: GB 000 0000 00']
BUYER = ['Caspian Demo Airlines', '1 Example Avenue', 'Baku AZ1000, Azerbaijan']
BASE = {
  'invoice': {'invoice_no': 'INV-2026-0412', 'date': '2026-12-01', 'currency': 'USD', 'incoterm': 'FCA Manchester',
    'lines': [
      {'part_no': 'NW-4471-02', 'description': 'BRAKE ASSEMBLY', 'hs_code': '8807.30', 'origin': 'GB', 'qty': 2, 'unit_price': 4250.00, 'amount': 8500.00},
      {'part_no': 'NW-2210-15', 'description': 'HYDRAULIC FILTER ELEMENT', 'hs_code': '8421.23', 'origin': 'US', 'qty': 10, 'unit_price': 38.50, 'amount': 385.00},
      {'part_no': 'NW-9034-07', 'description': 'CABIN READING LIGHT', 'hs_code': '9405.42', 'origin': 'DE', 'qty': 6, 'unit_price': 112.00, 'amount': 672.00},
      {'part_no': 'NW-5512-01', 'description': 'O-RING KIT', 'hs_code': '4016.93', 'origin': 'GB', 'qty': 20, 'unit_price': 6.75, 'amount': 135.00}],
    'total_amount': 9692.00, 'packages': 3, 'gross_kg': 64.0, 'net_kg': 51.5},
  'packing_list': {'invoice_ref': 'INV-2026-0412', 'date': '2026-12-01',
    'packages': [
      {'no': 1, 'dims_cm': '60 x 40 x 40', 'gross_kg': 41.5, 'net_kg': 34.0, 'items': [{'part_no': 'NW-4471-02', 'description': 'BRAKE ASSEMBLY', 'qty': 2}]},
      {'no': 2, 'dims_cm': '40 x 30 x 30', 'gross_kg': 14.0, 'net_kg': 11.0, 'items': [{'part_no': 'NW-2210-15', 'description': 'HYDRAULIC FILTER ELEMENT', 'qty': 10},
                                                                         {'part_no': 'NW-5512-01', 'description': 'O-RING KIT', 'qty': 20}]},
      {'no': 3, 'dims_cm': '50 x 30 x 20', 'gross_kg': 8.5, 'net_kg': 6.5, 'items': [{'part_no': 'NW-9034-07', 'description': 'CABIN READING LIGHT', 'qty': 6}]}],
    'total_packages': 3, 'total_gross_kg': 64.0, 'total_net_kg': 51.5}}

cases = {}
cases['01_match'] = copy.deepcopy(BASE)
c = copy.deepcopy(BASE)                       # packing list disagrees with the invoice
c['packing_list']['packages'][2]['items'][0]['qty'] = 5
c['packing_list']['packages'][1]['items'].append({'part_no': 'NW-7781-03', 'description': 'WASHER', 'qty': 50})
c['packing_list']['total_gross_kg'] = 66.0
cases['02_quantity_weight_mismatch'] = c
c = copy.deepcopy(BASE)                       # errors inside the invoice itself
c['invoice']['lines'][1]['amount'] = 358.00
c['invoice']['total_amount'] = 9665.00
c['invoice']['lines'][3]['hs_code'] = ''
c['invoice']['lines'][2]['origin'] = ''
c['packing_list']['invoice_ref'] = 'INV-2026-0421'
cases['03_invoice_errors'] = c

(here.parent.parent / 'tests' / 'cases.json').write_text(json.dumps({'seller': SELLER, 'buyer': BUYER, 'cases': cases}, indent=2))
print('ok', list(cases))
