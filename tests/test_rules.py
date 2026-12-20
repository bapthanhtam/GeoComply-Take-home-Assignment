from pathlib import Path

import pandas as pd
import pytest

from src.data_quality import load_transactions
from src.rules import (
    RULE_A,
    RULE_B,
    adjust_for_reporting,
    combine_rules,
    expected_caught,
    overlap_scenarios,
    review_strategies,
    rule_b_flags,
    rule_metrics,
)

DATA = Path(__file__).resolve().parents[1] / "data" / "transactions.csv"


# --- metrics from the assignment numbers ---------------------------------

def test_rule_a_metrics():
    m = rule_metrics(RULE_A["flagged"], RULE_A["true_pos"])
    assert m["precision"] == pytest.approx(0.10)
    assert m["recall"] == pytest.approx(0.75)
    assert m["lift"] == pytest.approx(25)
    assert m["false_pos"] == 1_350


def test_rule_b_metrics():
    m = rule_metrics(RULE_B["flagged"], RULE_B["true_pos"])
    assert m["precision"] == pytest.approx(0.36)
    assert m["recall"] == pytest.approx(0.45)
    assert m["lift"] == pytest.approx(90)


def test_expected_caught_with_capacity():
    assert expected_caught(1_500, 150, capacity=300) == pytest.approx(30)
    assert expected_caught(250, 90, capacity=300) == pytest.approx(90)  # all of B fits
    assert expected_caught(0, 0, capacity=300) == 0


def test_overlap_scenarios_respect_bounds():
    s = overlap_scenarios()
    # the union cannot exceed all 200 frauds, so at least 40 frauds are shared
    assert s["least overlap"]["both_true_pos"] == 40
    assert s["most overlap"]["both_true_pos"] == 90
    assert s["independent"]["both_true_pos"] == pytest.approx(67.5)
    for both in s.values():
        assert 40 <= both["both_true_pos"] <= 90
        assert both["both_flagged"] <= RULE_B["flagged"]


def test_combine_rules_union_stays_within_limits():
    table = combine_rules()
    union = table[table["rule"] == "A or B"]
    assert union["true_pos"].between(150, 200).all()
    assert union["flagged"].between(1_500, 1_750).all()
    most = union[union["scenario"] == "most overlap"].iloc[0]
    assert most["flagged"] == 1_500 and most["true_pos"] == 150  # B inside A


def test_review_strategies():
    table = review_strategies().set_index(["scenario", "strategy"])
    assert table.loc[("independent", "A only"), "fraud_caught"] == pytest.approx(30)
    assert table.loc[("independent", "B only"), "fraud_caught"] == pytest.approx(90)
    assert table.loc[("independent", "B only"), "reviews_used"] == 250
    b_then_a = table.xs("B, then A-only", level="strategy")
    assert (b_then_a["reviews_used"] == 300).all()
    assert b_then_a["fraud_caught"].between(90, 95).all()


def test_reporting_same_rate_raises_precision_not_recall():
    full = adjust_for_reporting(250, 90, 200, report_rate=1.0)
    half = adjust_for_reporting(250, 90, 200, report_rate=0.5)
    assert full["precision"] == pytest.approx(0.36)
    assert half["precision"] == pytest.approx(0.72)
    assert half["recall"] == pytest.approx(full["recall"])


def test_reporting_rule_catching_unreported_fraud():
    # the rule's catches are reported more often than average -> real recall is lower
    m = adjust_for_reporting(250, 90, 200, report_rate=0.5, rule_report_rate=1.0)
    assert m["recall"] == pytest.approx(90 / 400)


def test_reporting_precision_is_capped():
    assert adjust_for_reporting(100, 90, 200, report_rate=0.5)["precision"] == 1.0


def test_reporting_recall_is_capped():
    # 150 / 0.3 = 500 real catches > 400 real frauds: inconsistent rates, capped
    assert adjust_for_reporting(1_500, 150, 200, report_rate=0.5, rule_report_rate=0.3)["recall"] == 1.0


# --- Rule B on transactions ------------------------------------------------

def make_txns(rows):
    """Typed transactions from (txn_id, customer, time, amount, vendor, device_key) tuples."""
    return pd.DataFrame([
        {"txn_id": t, "customer": c, "time_gmt7": pd.Timestamp(tm), "amount_vnd": a,
         "vendor": v, "device_key": d}
        for t, c, tm, a, v, d in rows
    ])


def test_rule_b_fires_on_textbook_case():
    txns = make_txns([
        (1, "A", "2020-09-01 10:00", 100_000, "Shop", "DEV1"),
        (2, "A", "2020-09-02 10:00", 100_000, "Shop", "DEV1"),
        (3, "A", "2020-09-03 10:00", 500_000, "Apple", "DEV2"),  # 5x, new device, new vendor
    ])
    out = rule_b_flags(txns).set_index("txn_id")
    assert out["rule_b"].tolist() == [False, False, True]
    assert out.loc[3, "amount_vs_prior_avg"] == pytest.approx(5)


def test_rule_b_needs_all_three_conditions():
    txns = make_txns([
        (1, "A", "2020-09-01 10:00", 100_000, "Shop", "DEV1"),
        (2, "A", "2020-09-02 10:00", 500_000, "Apple", "DEV1"),  # known device
        (3, "A", "2020-09-03 10:00", 900_000, "Shop", "DEV3"),   # known vendor
    ])
    assert not rule_b_flags(txns)["rule_b"].any()


def test_rule_b_first_transaction_has_no_average():
    out = rule_b_flags(make_txns([(1, "A", "2020-09-01 10:00", 9_000_000, "X", "D")]))
    assert pd.isna(out.loc[0, "prior_avg_amount"])
    assert not out.loc[0, "rule_b"]


def test_rule_b_misses_every_transaction_in_the_case():
    out = rule_b_flags(load_transactions(DATA)).set_index("txn_id")
    assert not out["rule_b"].any()
    # Lan #20: amount is 150x her average and the vendor is new, but the device
    # was already "seen" during the card test (#17-#19)
    assert out.loc[20, "amount_vs_prior_avg"] > 100
    assert out.loc[20, "is_first_vendor"]
    assert not out.loc[20, "is_new_device"]
    # Thao: the ramp-up of fraud raises her own average, so no step exceeds 3x
    thao = out[out["customer"] == "Thao"]
    assert thao["amount_vs_prior_avg"].max() < 3
