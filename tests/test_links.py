from pathlib import Path

import pandas as pd
import pytest

from src.data_quality import load_transactions, prepare_transactions
from src.links import (
    DEVICE_HISTORY_SQL,
    SHARED_DEVICES_SQL,
    SHARED_IP_PREFIXES_SQL,
    SHARED_IPS_SQL,
    ip_prefix,
    run_sql,
)

DATA = Path(__file__).resolve().parents[1] / "data" / "transactions.csv"


def as_records(df: pd.DataFrame, key: str) -> dict:
    """{key value: (customers, txn_ids)} with plain Python lists, for easy asserts."""
    return {
        row[key]: (list(row["customers"]), [int(t) for t in row["txn_ids"]])
        for _, row in df.iterrows()
    }


def small_txns(rows):
    """Typed transactions from (txn_id, customer, ip, device_id) tuples."""
    raw = pd.DataFrame([
        {"txn_id": str(t), "customer": c, "time_gmt7": f"2020-09-0{t} 10:00", "amount_vnd": "1",
         "vendor": "X", "latitude": "10", "longitude": "106", "ip_address": ip, "device_id": d}
        for t, c, ip, d in rows
    ])
    return prepare_transactions(raw)


@pytest.mark.parametrize(
    "ip, expected",
    [
        ("156.33.242.9", "156.33.242.0/24"),
        ("13.32.32.0", "13.32.32.0/24"),
        ("156.33.341.9", None),
        (None, None),
    ],
)
def test_ip_prefix(ip, expected):
    assert ip_prefix(ip) == expected


def test_same_device_written_differently_is_shared():
    txns = small_txns([
        (1, "A", "1.1.1.1", "A8:20:66:58:8D:41"),
        (2, "B", "2.2.2.2", "a8-20-66-58-8d-41"),
        (3, "B", "2.2.2.2", "D8:BB:2C:71:0E:5A"),
    ])
    assert as_records(run_sql(SHARED_DEVICES_SQL, txns), "device_key") == {
        "A8:20:66:58:8D:41": (["A", "B"], [1, 2]),
    }


def test_invalid_ip_is_never_matched():
    txns = small_txns([
        (1, "A", "156.33.341.9", "AA:AA:AA:AA:AA:AA"),
        (2, "B", "156.33.341.9", "BB:BB:BB:BB:BB:BB"),
    ])
    assert run_sql(SHARED_IPS_SQL, txns).empty
    assert run_sql(SHARED_IP_PREFIXES_SQL, txns).empty


# --- real data -----------------------------------------------------------

@pytest.fixture(scope="module")
def real():
    return load_transactions(DATA)


def test_real_shared_devices(real):
    assert as_records(run_sql(SHARED_DEVICES_SQL, real), "device_key") == {
        "A8:20:66:58:8D:41": (["Lan", "Thao"], [2, 8, 17, 18, 19, 20]),
    }


def test_real_shared_ips(real):
    assert as_records(run_sql(SHARED_IPS_SQL, real), "ip") == {
        "173.166.164.121": (["Minh", "Thao"], [4, 15]),
    }


def test_real_shared_ip_prefixes(real):
    assert as_records(run_sql(SHARED_IP_PREFIXES_SQL, real), "ip_prefix24") == {
        "156.33.242.0/24": (["Lan", "Thao"], [8, 17, 18, 19, 20]),
        "173.166.164.0/24": (["Minh", "Thao"], [4, 15]),
    }


def test_real_device_history_first_sighting(real):
    history = run_sql(DEVICE_HISTORY_SQL, real).set_index("device_key")
    shared = history.loc["A8:20:66:58:8D:41"]
    assert shared["first_txn_id"] == 2
    assert shared["first_customer"] == "Thao"
    assert shared["n_txns"] == 6
    assert len(history) == real["device_key"].nunique()
