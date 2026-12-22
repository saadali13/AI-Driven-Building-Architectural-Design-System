# D4 Cost rates

`costs.jsonl` - 53 published rates (status `published_secondary`) from 4 contractor/property websites, June-Oct 2026, Lahore / Islamabad / Rawalpindi: grey structure, turnkey, basement, material-only, labour, material unit prices. Each row has date, city, tier and URL.
These are web-published averages, not quotes. Add your own contractor quotes:
1. Fill `quotes_template.csv` (one line per quote).
2. `python data/d4_costs/import_quotes.py` - adds them as `confirmed`; the estimator prefers confirmed rows.
Estimate: `python data/d4_costs/cost_estimate.py --sqft 2250 --city Lahore --scope grey --tier standard`
Material prices are from June 2026: replace with current dealer prices.
