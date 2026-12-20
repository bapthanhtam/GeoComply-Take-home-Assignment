"""
Part 2: evaluate detection rules A and B.

Two kinds of functions:
1. Arithmetic on the daily numbers given in the assignment (precision, recall,
   review capacity, combining A and B when their overlap is unknown, and how
   customer-reported labels can distort the numbers).
2. `rule_b_flags`: Rule B applied to real transactions (the Part 1 case).

Rule A ("IP country differs from GPS country") cannot be applied to the case
data: it needs an IP-to-country lookup, which this project does not do.
"""
import pandas as pd

# Numbers given in the assignment (per day)
TOTAL_TXNS = 50_000
TOTAL_FRAUD = 200
REVIEW_CAPACITY = 300
RULE_A = {"name": "A", "flagged": 1_500, "true_pos": 150}
RULE_B = {"name": "B", "flagged": 250, "true_pos": 90}


# --- basic metrics -------------------------------------------------------

def rule_metrics(flagged, true_pos, total_fraud=TOTAL_FRAUD, total_txns=TOTAL_TXNS) -> dict:
    """
    Precision, recall and lift of a rule.

    - precision = true_pos / flagged  (share of flags that are fraud)
    - recall    = true_pos / total_fraud  (share of all fraud that is flagged)
    - lift      = precision / base fraud rate  (how much better than random)
    """
    precision = true_pos / flagged if flagged else 0.0
    base_rate = total_fraud / total_txns
    return {
        "flagged": flagged,
        "true_pos": true_pos,
        "false_pos": flagged - true_pos,
        "precision": precision,
        "recall": true_pos / total_fraud,
        "lift": precision / base_rate,
    }


def expected_caught(flagged, true_pos, capacity=REVIEW_CAPACITY) -> float:
    """
    Expected fraud caught when analysts can review only `capacity` of the flags,
    picked at random (no ranking inside the rule).
    """
    if flagged == 0:
        return 0.0
    return min(capacity, flagged) * true_pos / flagged


# --- combining A and B -----------------------------------------------------

def overlap_scenarios(a=RULE_A, b=RULE_B, total_fraud=TOTAL_FRAUD, total_txns=TOTAL_TXNS):
    """
    The overlap between A and B is not given, so return three scenarios.

    Each scenario gives how many flags (`both_flagged`) and how many frauds
    (`both_true_pos`) are caught by BOTH rules:
    - "least overlap": as few shared frauds as possible (the union cannot
      exceed all fraud) and no shared false positives;
    - "independent": the rules fire independently within fraud and within
      non-fraud (a middle estimate);
    - "most overlap": B's flags are all inside A's flags.
    """
    a_fp = a["flagged"] - a["true_pos"]
    b_fp = b["flagged"] - b["true_pos"]
    legit = total_txns - total_fraud
    shared_fraud = {
        "least overlap": max(0, a["true_pos"] + b["true_pos"] - total_fraud),
        "independent": a["true_pos"] * b["true_pos"] / total_fraud,
        "most overlap": min(a["true_pos"], b["true_pos"]),
    }
    shared_fp = {
        "least overlap": max(0, a_fp + b_fp - legit),
        "independent": a_fp * b_fp / legit,
        "most overlap": min(a_fp, b_fp),
    }
    return {
        name: {"both_flagged": shared_fraud[name] + shared_fp[name], "both_true_pos": shared_fraud[name]}
        for name in shared_fraud
    }


def combine_rules(a=RULE_A, b=RULE_B, total_fraud=TOTAL_FRAUD, total_txns=TOTAL_TXNS) -> pd.DataFrame:
    """Metrics of 'A or B' (union) and 'A and B' (intersection) under each overlap scenario."""
    rows = []
    for scenario, both in overlap_scenarios(a, b, total_fraud, total_txns).items():
        union_flagged = a["flagged"] + b["flagged"] - both["both_flagged"]
        union_tp = a["true_pos"] + b["true_pos"] - both["both_true_pos"]
        rows.append({"scenario": scenario, "rule": "A or B",
                     **rule_metrics(union_flagged, union_tp, total_fraud, total_txns)})
        rows.append({"scenario": scenario, "rule": "A and B",
                     **rule_metrics(both["both_flagged"], both["both_true_pos"], total_fraud, total_txns)})
    return pd.DataFrame(rows)


def review_strategies(a=RULE_A, b=RULE_B, capacity=REVIEW_CAPACITY,
                      total_fraud=TOTAL_FRAUD, total_txns=TOTAL_TXNS) -> pd.DataFrame:
    """
    Expected fraud caught per day with `capacity` reviews, for each strategy
    and overlap scenario.

    Strategies:
    - "A only": review a random `capacity` of A's flags;
    - "B only": review B's flags (spare reviews unused);
    - "B, then A-only": review all of B, spend what is left on a random sample
      of the flags that only A raises;
    - "A and B only": review only flags raised by both rules.
    """
    rows = []
    for scenario, both in overlap_scenarios(a, b, total_fraud, total_txns).items():
        a_only_flagged = a["flagged"] - both["both_flagged"]
        a_only_tp = a["true_pos"] - both["both_true_pos"]
        b_reviews = min(capacity, b["flagged"])
        leftover = capacity - b_reviews
        strategies = {
            "A only": (min(capacity, a["flagged"]), expected_caught(a["flagged"], a["true_pos"], capacity)),
            "B only": (b_reviews, expected_caught(b["flagged"], b["true_pos"], capacity)),
            "B, then A-only": (
                b_reviews + min(leftover, a_only_flagged),
                expected_caught(b["flagged"], b["true_pos"], capacity)
                + expected_caught(a_only_flagged, a_only_tp, leftover),
            ),
            "A and B only": (
                min(capacity, both["both_flagged"]),
                expected_caught(both["both_flagged"], both["both_true_pos"], capacity),
            ),
        }
        for strategy, (reviews, caught) in strategies.items():
            rows.append({
                "scenario": scenario,
                "strategy": strategy,
                "reviews_used": reviews,
                "fraud_caught": caught,
                "recall": caught / total_fraud,
                "precision_of_reviews": caught / reviews if reviews else 0.0,
            })
    return pd.DataFrame(rows)


# --- labels from customer reports -----------------------------------------

def adjust_for_reporting(flagged, reported_true_pos, reported_total_fraud,
                         report_rate, rule_report_rate=None) -> dict:
    """
    Precision and recall if "confirmed fraud" only counts what customers report.

    - report_rate: share of ALL real fraud that customers report.
    - rule_report_rate: share of the fraud THIS RULE flags that gets reported
      (defaults to report_rate). It differs when the rule catches a kind of
      fraud customers rarely notice, e.g. tiny card-testing charges.

    Real fraud = reported fraud / report rate. The rule's real catches are
    capped by its number of flags and by the real total fraud (so precision
    and recall never exceed 1); a capped result means the chosen rates are
    inconsistent with each other.
    """
    if rule_report_rate is None:
        rule_report_rate = report_rate
    real_total = reported_total_fraud / report_rate
    real_true_pos = min(flagged, real_total, reported_true_pos / rule_report_rate)
    return {
        "report_rate": report_rate,
        "rule_report_rate": rule_report_rate,
        "real_true_pos": real_true_pos,
        "real_total_fraud": real_total,
        "precision": real_true_pos / flagged,
        "recall": real_true_pos / real_total,
    }


# --- Rule B on real transactions -------------------------------------------

def rule_b_flags(txns: pd.DataFrame, multiplier: float = 3) -> pd.DataFrame:
    """
    Apply Rule B: new device + first purchase at this vendor + amount above
    `multiplier` x the customer's average.

    Definitions (stated as assumptions):
    - new device: the device has not appeared earlier on THIS customer's account;
      a missing device id is not counted as new;
    - first purchase at this vendor: first time for this customer;
    - average: mean amount of the customer's EARLIER transactions (what a
      real-time system knows, including earlier fraud); the first transaction
      has no average and is never flagged.

    Adds columns: is_new_device, is_first_vendor, prior_avg_amount,
    amount_vs_prior_avg, rule_b. Rows keep their original order.
    """
    out = txns.copy()
    out["is_new_device"] = False
    out["is_first_vendor"] = False
    out["prior_avg_amount"] = float("nan")
    out["amount_vs_prior_avg"] = float("nan")

    ordered = out.sort_values(["customer", "time_gmt7", "txn_id"], na_position="last")
    for _, group in ordered.groupby("customer", sort=False):
        seen_devices, seen_vendors, amounts = set(), set(), []
        for idx, row in group.iterrows():
            device = row["device_key"]
            out.at[idx, "is_new_device"] = pd.notna(device) and device not in seen_devices
            out.at[idx, "is_first_vendor"] = row["vendor"] not in seen_vendors
            if amounts:
                avg = sum(amounts) / len(amounts)
                out.at[idx, "prior_avg_amount"] = avg
                out.at[idx, "amount_vs_prior_avg"] = row["amount_vnd"] / avg
            if pd.notna(device):
                seen_devices.add(device)
            seen_vendors.add(row["vendor"])
            if pd.notna(row["amount_vnd"]):
                amounts.append(row["amount_vnd"])

    out["rule_b"] = (
        out["is_new_device"]
        & out["is_first_vendor"]
        & (out["amount_vs_prior_avg"] > multiplier)
    )
    return out
