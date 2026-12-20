# GeoComply Take-home Assignment: Account Takeover at GeoTech

Data Analyst intern case study. In September 2020 a customer (Thao) reported unknown
transactions on her statement; two other customers (Minh, Lan) were flagged by the bank in the
same month. The task is to work out what actually happened, how it could be detected, and how
an AI assistant could help an analyst investigate faster.

- **Part 1: Read the evidence.** Verdict per transaction, data errors vs fraud signals, links
  between the three cases, and code to support the answers.
- **Part 2: Detection design.** Choose between two rules under a review capacity of 300
  transactions/day, and add a new signal as a Python function.
- **Part 3: AI investigation agent.** Design only: review of a flawed agent summary, agent
  flow, tools, grounding check, system prompt, tests and metrics.

**The answers, assumptions and agent flow diagram are in [Report.pdf](Report.pdf).**

## Approach

1. **Question the data before trusting it.** Each field is checked at two levels: *invalid*
   (the value cannot exist) and *implausible* (the value exists but is unlikely, e.g. a
   payment in the open ocean). Bad values are flagged, never corrected, and excluded only
   from the calculations that use them.
2. **Build evidence per transaction.** Distance and implied speed from the customer's
   previous valid transaction, distance from home, usual device or not, and links across
   customers (shared devices, IPs and /24 networks) found with DuckDB SQL.
3. **Turn the findings into detection.** Precision, recall and expected fraud caught for the
   two rules under the review capacity, plus two new signals from Part 1: a device shared
   across customers and a card-testing burst.

All calculations live in `src/` with unit tests; the notebooks only load data, call these
functions and show the results.

## Repository structure

```
├── Report.pdf                    write-up: answers, assumptions, agent flow (Part 1–3)
├── README.md
├── requirements.txt
├── data/
│   ├── customers.csv             3 customers (home city, usual device)
│   └── transactions.csv          21 transactions, as given (errors left in on purpose)
├── src/
│   ├── data_quality.py           loading, validity checks, land/ocean plausibility check
│   ├── geo.py                    haversine distance, implied speed, distance from home
│   ├── links.py                  DuckDB SQL: shared devices, IPs, /24 networks, device history
│   ├── evidence.py               one row of evidence per transaction
│   ├── rules.py                  Part 2: rule metrics, review-capacity scenarios, Rule B
│   └── signals.py                Part 2: shared-device and card-testing signals
├── notebooks/
│   ├── part1_evidence.ipynb      Part 1 outputs: data quality, travel, SQL, evidence table
│   └── part2_detection.ipynb     Part 2 outputs: rule comparison, new signals on the case
└── tests/                        unit tests for every module in src/ (pytest)
```

## How to run

Requires **Python 3.12** (tested with 3.12.5).

**1. Create a virtual environment and install the dependencies**

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**2. Run the unit tests** (from the repository root)
```
python -m pytest -v
```

**3. Run the data-quality checks from the command line**
```
python -m src.data_quality
```
Prints invalid values, implausible values and table-level issues (duplicate `txn_id`,
unknown customer).

**4. Open the notebooks**

Open `notebooks/part1_evidence.ipynb` and then `notebooks/part2_detection.ipynb` in VS Code
or Jupyter, select the `.venv` kernel and choose *Run All*. The notebooks are committed with
their outputs, so they can also be read directly on GitHub.

### Re-running with new data

To test a new transaction without editing the CSV, add it to `NEW_ROWS` in the loading cell
of a notebook (all values as text, same columns as `transactions.csv`), then *Run All*:

```python
NEW_ROWS = [
    {"txn_id": "22", "customer": "Lan", "time_gmt7": "2020-09-21 09:00",
     "amount_vnd": "1500000", "vendor": "Apple", "latitude": "38.8973",
     "longitude": "-77.0375", "ip_address": "156.33.242.13",
     "device_id": "A8:20:66:58:8D:41"},
]
```

Every check, distance, SQL link and signal is recomputed for the new row. Malformed values
(blank fields, text in a number field, out-of-range coordinates) are reported as data issues
instead of stopping the notebook. Alternatively, append rows to `data/transactions.csv` and
re-run.

## Data notes

- All times in `transactions.csv` are Vietnam time (GMT+7), wherever the transaction happened.
- Some values in the data are wrong on purpose (e.g. a latitude of −92.25, an IP with an
  octet above 255). They are detected in code, not fixed in the file.
