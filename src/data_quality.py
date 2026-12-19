"""
Data-quality checks for transactions table.
Each check answers one question: is this value physically or technically
possible? A failed check marks a data error, not a fraud signal.
"""
import ipaddress
import re
from pathlib import Path

import pandas as pd

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", re.IGNORECASE)
UUID_RE = re.compile(
    r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$", re.IGNORECASE
)


def is_valid_latitude(lat) -> bool:
    """Latitude must be a number between -90 and 90."""
    return bool(pd.notna(lat) and -90 <= float(lat) <= 90)


def is_valid_longitude(lon) -> bool:
    """Longitude must be a number between -180 and 180."""
    return bool(pd.notna(lon) and -180 <= float(lon) <= 180)


def is_valid_ipv4(ip) -> bool:
    """Each of the 4 parts of an IPv4 address must be 0-255."""
    try:
        ipaddress.IPv4Address(str(ip))
        return True
    except ValueError:
        return False


def device_id_type(device_id) -> str:
    """Return 'mac', 'uuid' or 'unknown'."""
    s = str(device_id)
    if MAC_RE.match(s):
        return "mac"
    if UUID_RE.match(s):
        return "uuid"
    return "unknown"


def find_issues(row) -> list:
    """List every data-quality problem in one transaction row."""
    issues = []
    if not is_valid_latitude(row["latitude"]):
        issues.append(f"latitude out of range: {row['latitude']}")
    if not is_valid_longitude(row["longitude"]):
        issues.append(f"longitude out of range: {row['longitude']}")
    if not is_valid_ipv4(row["ip_address"]):
        issues.append(f"invalid IPv4: {row['ip_address']}")
    if device_id_type(row["device_id"]) == "unknown":
        issues.append(f"unrecognised device id: {row['device_id']}")
    if pd.isna(row["time_gmt7"]):
        issues.append("time not parseable")
    if not row["amount_vnd"] > 0:
        issues.append(f"non-positive amount: {row['amount_vnd']}")
    return issues


def load_transactions(path) -> pd.DataFrame:
    """Read the CSV, keeping IPs and device ids as text."""
    df = pd.read_csv(path, dtype={"ip_address": str, "device_id": str})
    df["time_gmt7"] = pd.to_datetime(
        df["time_gmt7"], format="%Y-%m-%d %H:%M", errors="coerce"
    )
    return df


def flag_invalid(df: pd.DataFrame) -> pd.DataFrame:
    """Add an 'issues' list column and a 'has_issue' flag to each row."""
    out = df.copy()
    out["issues"] = out.apply(find_issues, axis=1)
    out["has_issue"] = out["issues"].str.len() > 0
    return out


if __name__ == "__main__":
    data_path = Path(__file__).resolve().parents[1] / "data" / "transactions.csv"
    flagged = flag_invalid(load_transactions(data_path))
    print(flagged.loc[flagged["has_issue"], ["txn_id", "customer", "issues"]].to_string(index=False))