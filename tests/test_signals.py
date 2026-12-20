from pathlib import Path

import pandas as pd

from src.data_quality import load_transactions
from src.signals import card_testing_signal, shared_device_signal

DATA = Path(__file__).resolve().parents[1] / "data" / "transactions.csv"


def make_txns(rows):
    """Typed transactions from (txn_id, customer, time, amount, device_key) tuples."""
    return pd.DataFrame([
        {"txn_id": t, "customer": c, "time_gmt7": pd.Timestamp(tm), "amount_vnd": a, "device_key": d}
        for t, c, tm, a, d in rows
    ])


# --- S1: shared device across accounts --------------------------------------

def test_device_seen_earlier_on_another_account_is_flagged():
    txns = make_txns([
        (1, "Thao", "2020-09-05 20:40", 2_000_000, "DEV"),
        (2, "Lan", "2020-09-19 20:31", 10_000, "DEV"),
    ])
    out = shared_device_signal(txns).set_index("txn_id")
    assert not out.loc[1, "shared_device_flag"]  # first sighting: nothing earlier
    assert out.loc[2, "shared_device_flag"]
    assert out.loc[2, "device_seen_on_others"] == ["Thao"]


def test_same_customer_reusing_a_device_is_not_flagged():
    txns = make_txns([
        (1, "Lan", "2020-09-01 10:00", 1, "DEV"),
        (2, "Lan", "2020-09-02 10:00", 1, "DEV"),
    ])
    assert not shared_device_signal(txns)["shared_device_flag"].any()


def test_sighting_older_than_window_is_ignored():
    txns = make_txns([
        (1, "Thao", "2020-08-01 10:00", 1, "DEV"),
        (2, "Lan", "2020-09-19 10:00", 1, "DEV"),  # 49 days later
    ])
    assert not shared_device_signal(txns, window_days=30)["shared_device_flag"].any()
    assert shared_device_signal(txns, window_days=60)["shared_device_flag"].iloc[1]


def test_missing_device_is_never_flagged():
    txns = make_txns([
        (1, "Thao", "2020-09-01 10:00", 1, None),
        (2, "Lan", "2020-09-02 10:00", 1, None),
    ])
    assert not shared_device_signal(txns)["shared_device_flag"].any()


def test_real_data_shared_device():
    out = shared_device_signal(load_transactions(DATA)).set_index("txn_id")
    assert set(out.index[out["shared_device_flag"]]) == {8, 17, 18, 19, 20}
    assert out.loc[17, "device_seen_on_others"] == ["Thao"]  # from Thao #2 on Sep 5
    assert out.loc[8, "device_seen_on_others"] == ["Lan"]    # Lan #17-#19 minutes earlier
    assert not out.loc[2, "shared_device_flag"]               # first sighting


# --- S2: card-testing burst --------------------------------------------------

def test_burst_completes_on_third_small_charge_and_flags_the_follow_up():
    txns = make_txns([
        (1, "Lan", "2020-09-19 20:31", 10_000, "DEV"),
        (2, "Lan", "2020-09-19 20:33", 10_000, "DEV"),
        (3, "Lan", "2020-09-19 20:36", 20_000, "DEV"),
        (4, "Lan", "2020-09-19 20:50", 4_800_000, "DEV"),
    ])
    out = card_testing_signal(txns).set_index("txn_id")
    assert out["card_testing_flag"].tolist() == [False, False, True, True]
    assert out.loc[4, "small_txns_in_window"] == 3


def test_small_charges_spread_out_are_not_a_burst():
    txns = make_txns([
        (1, "Lan", "2020-09-19 08:00", 10_000, "DEV"),
        (2, "Lan", "2020-09-19 12:00", 10_000, "DEV"),
        (3, "Lan", "2020-09-19 18:00", 10_000, "DEV"),
    ])
    assert not card_testing_signal(txns)["card_testing_flag"].any()


def test_bursts_are_counted_per_customer():
    txns = make_txns([
        (1, "Lan", "2020-09-19 20:31", 10_000, "D1"),
        (2, "Thao", "2020-09-19 20:32", 10_000, "D2"),
        (3, "Minh", "2020-09-19 20:33", 10_000, "D3"),
    ])
    assert not card_testing_signal(txns)["card_testing_flag"].any()


def test_real_data_card_testing():
    out = card_testing_signal(load_transactions(DATA)).set_index("txn_id")
    assert set(out.index[out["card_testing_flag"]]) == {19, 20}
