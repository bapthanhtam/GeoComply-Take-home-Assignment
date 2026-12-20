"""
Data-quality checks for the transactions table.

Each check answers one question: is this value physically or technically
possible? A failed check marks a data error, not a fraud signal.

Rules:
- Bad values are reported, never corrected (the CSV files are left untouched).
- A bad field only blocks the calculations that use it; the row itself is kept.
- Loading never crashes on a malformed new row: non-numeric values become NaN
  and are then reported by `find_issues`.
"""
import ipaddress
import re
from pathlib import Path

import pandas as pd

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", re.IGNORECASE)
MAC_ANY_SEP_RE = re.compile(r"^([0-9A-F]{2}[:-]){5}[0-9A-F]{2}$", re.IGNORECASE)
UUID_RE = re.compile(
    r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$", re.IGNORECASE
)
NUMERIC_COLUMNS = ["amount_vnd", "latitude", "longitude"]


def _to_float(value):
    """Return value as float, or None if it is missing or not a number."""
    if value is None or pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def is_valid_latitude(lat) -> bool:
    """Latitude must be a number between -90 and 90."""
    value = _to_float(lat)
    return value is not None and -90 <= value <= 90


def is_valid_longitude(lon) -> bool:
    """Longitude must be a number between -180 and 180."""
    value = _to_float(lon)
    return value is not None and -180 <= value <= 180


def is_valid_ipv4(ip) -> bool:
    """Each of the 4 parts of an IPv4 address must be 0-255."""
    try:
        ipaddress.IPv4Address(str(ip))
        return True
    except ValueError:
        return False


def normalize_device_id(device_id):
    """
    Return a canonical form of a device id so the same device always matches.

    Upper-cases the id and writes MAC addresses with ':' (so 'a8-20-66-58-8d-41'
    becomes 'A8:20:66:58:8D:41'). Unknown formats are only stripped and
    upper-cased. Returns None for a missing id.
    """
    if device_id is None or pd.isna(device_id):
        return None
    s = str(device_id).strip().upper()
    if MAC_ANY_SEP_RE.match(s):
        s = s.replace("-", ":")
    return s


def device_id_type(device_id) -> str:
    """Return 'mac', 'uuid' or 'unknown' (expects a normalized id)."""
    s = str(device_id)
    if MAC_RE.match(s):
        return "mac"
    if UUID_RE.match(s):
        return "uuid"
    return "unknown"


def find_issues(row) -> list:
    """List every data-quality problem in one transaction row."""
    issues = []

    if _to_float(row["latitude"]) is None:
        issues.append("latitude missing or not a number")
    elif not is_valid_latitude(row["latitude"]):
        issues.append(f"latitude out of range: {row['latitude']}")

    if _to_float(row["longitude"]) is None:
        issues.append("longitude missing or not a number")
    elif not is_valid_longitude(row["longitude"]):
        issues.append(f"longitude out of range: {row['longitude']}")

    if pd.isna(row["ip_address"]):
        issues.append("missing IP")
    elif not is_valid_ipv4(row["ip_address"]):
        issues.append(f"invalid IPv4: {row['ip_address']}")

    device_key = normalize_device_id(row["device_id"])
    if device_key is None:
        issues.append("missing device id")
    elif device_id_type(device_key) == "unknown":
        issues.append(f"unrecognised device id: {row['device_id']}")

    if pd.isna(row["time_gmt7"]):
        issues.append("time missing or not parseable")

    amount = _to_float(row["amount_vnd"])
    if amount is None:
        issues.append("amount missing or not a number")
    elif amount <= 0:
        issues.append(f"non-positive amount: {row['amount_vnd']}")

    return issues


def load_transactions(path) -> pd.DataFrame:
    """
    Read the transactions CSV without crashing on malformed rows.

    - IPs and device ids are kept as text.
    - `time_gmt7` is parsed to datetime; unparseable values become NaT.
    - Amount, latitude and longitude are made numeric; non-numbers become NaN.
    - Adds `device_key`: the normalized device id used for matching
      (the original `device_id` column is kept unchanged).
    """
    df = pd.read_csv(path, dtype={"ip_address": str, "device_id": str})
    df["time_gmt7"] = pd.to_datetime(
        df["time_gmt7"], format="%Y-%m-%d %H:%M", errors="coerce"
    )
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["device_key"] = df["device_id"].map(normalize_device_id)
    return df


def load_customers(path) -> pd.DataFrame:
    """Read the customers CSV and add `usual_device_key` (normalized)."""
    df = pd.read_csv(path, dtype=str)
    df["usual_device_key"] = df["usual_device"].map(normalize_device_id)
    return df


def flag_invalid(df: pd.DataFrame) -> pd.DataFrame:
    """Add an 'issues' list column and a 'has_issue' flag to each row."""
    out = df.copy()
    out["issues"] = out.apply(find_issues, axis=1)
    out["has_issue"] = out["issues"].str.len() > 0
    return out


def find_table_issues(txns: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    """
    Checks that need the whole table, not one row.

    - duplicate `txn_id` (every copy is listed);
    - `customer` not found in the customers table.

    Returns one row per problem with columns `txn_id` and `issue`
    (empty when there is no problem).
    """
    problems = []
    for txn_id in txns.loc[txns["txn_id"].duplicated(keep=False), "txn_id"]:
        problems.append({"txn_id": txn_id, "issue": "duplicate txn_id"})

    known = set(customers["customer"])
    unknown = txns.loc[~txns["customer"].isin(known)]
    for _, row in unknown.iterrows():
        problems.append(
            {"txn_id": row["txn_id"], "issue": f"unknown customer: {row['customer']}"}
        )
    return pd.DataFrame(problems, columns=["txn_id", "issue"])


if __name__ == "__main__":
    data_dir = Path(__file__).resolve().parents[1] / "data"
    txns = load_transactions(data_dir / "transactions.csv")
    customers = load_customers(data_dir / "customers.csv")
    flagged = flag_invalid(txns)
    print("Row-level issues:")
    print(flagged.loc[flagged["has_issue"], ["txn_id", "customer", "issues"]].to_string(index=False))
    print("\nTable-level issues:")
    table_issues = find_table_issues(txns, customers)
    print(table_issues.to_string(index=False) if len(table_issues) else "none")
