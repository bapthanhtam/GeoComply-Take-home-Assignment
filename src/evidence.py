"""
Per-transaction evidence table for Part 1.

Gathers every signal from the other modules into one row per transaction, so
an analyst can read the evidence side by side. The verdict columns are left
empty on purpose: the verdict is the analyst's judgment, not the code's.
"""
import pandas as pd

from src.data_quality import device_id_type, flag_implausible, flag_invalid, is_valid_ipv4
from src.geo import add_km_from_home, add_travel_features
from src.links import ip_prefix

EVIDENCE_COLUMNS = [
    "txn_id", "customer", "time_gmt7", "amount_vnd", "vendor",
    "device_key", "device_type", "is_usual_device", "ip_address",
    "issues", "plausibility_flags",
    "km_from_home", "prev_txn_id", "km_from_prev", "hours_from_prev", "speed_kmh",
    "impossible_travel",
    "shared_device_with", "shared_ip_with", "shared_ip_prefix_with",
    "verdict", "confidence", "note_if_error_removed",
]


def other_customers(customers: pd.Series, keys: pd.Series) -> pd.Series:
    """
    For each row, the sorted list of OTHER customers that have the same key.

    A missing key (None/NaN) never matches anything.
    """
    users = {}
    for customer, key in zip(customers, keys):
        if pd.notna(key):
            users.setdefault(key, set()).add(customer)
    return pd.Series(
        [
            sorted(users[key] - {customer}) if pd.notna(key) else []
            for customer, key in zip(customers, keys)
        ],
        index=customers.index,
    )


def build_evidence_table(
    txns: pd.DataFrame,
    customers: pd.DataFrame,
    max_speed_kmh: float = 900,
    min_km: float = 100,
) -> pd.DataFrame:
    """
    One row per transaction with all Part 1 evidence (columns in EVIDENCE_COLUMNS).

    - device_type: 'mac', 'uuid' or 'unknown'
    - is_usual_device: device matches the customer's usual device (NA if the
      customer is unknown)
    - issues / plausibility_flags: invalid vs implausible values
    - km_from_home and the travel columns from `src.geo`
    - shared_*_with: other customers using the same device, the same valid IP,
      or the same /24 network of a valid IP
    - verdict, confidence, note_if_error_removed: empty, for the analyst
    """
    df = flag_implausible(flag_invalid(txns))
    df = add_travel_features(df, max_speed_kmh=max_speed_kmh, min_km=min_km)
    df = add_km_from_home(df, customers)

    usual = dict(zip(customers["customer"], customers["usual_device_key"]))
    df["device_type"] = df["device_key"].map(
        lambda key: device_id_type(key) if pd.notna(key) else "unknown"
    )
    df["is_usual_device"] = pd.array(
        [
            (key == usual[cust]) if cust in usual else pd.NA
            for cust, key in zip(df["customer"], df["device_key"])
        ],
        dtype="boolean",
    )

    valid_ip = df["ip_address"].where(df["ip_address"].map(is_valid_ipv4))
    df["shared_device_with"] = other_customers(df["customer"], df["device_key"])
    df["shared_ip_with"] = other_customers(df["customer"], valid_ip)
    df["shared_ip_prefix_with"] = other_customers(df["customer"], df["ip_address"].map(ip_prefix))

    for col in ["verdict", "confidence", "note_if_error_removed"]:
        df[col] = ""

    df = df.round({"km_from_home": 0, "km_from_prev": 0, "hours_from_prev": 2, "speed_kmh": 0})
    return df[EVIDENCE_COLUMNS].sort_values("txn_id").reset_index(drop=True)
