"""
Links between customers: shared devices, shared IPs and shared IP networks.

The SQL runs in DuckDB on a view of the transactions table called `txns` with
three helper columns:
- device_key: normalized device id (same device, same key);
- ip: the IP address, or NULL if it is not a valid IPv4 (an invalid value is
  never used for matching);
- ip_prefix24: the /24 network of a valid IP, e.g. '156.33.242.0/24'.

Strength of a link (for the write-up): a shared device is a strong link; an
exact shared IP is weaker (VPN exits and proxies are shared by many people);
a shared /24 network is weaker still.
"""
import ipaddress

import duckdb
import pandas as pd

from src.data_quality import is_valid_ipv4

# Required by the assignment: devices used by more than one customer.
SHARED_DEVICES_SQL = """
SELECT device_key,
       COUNT(DISTINCT customer)         AS n_customers,
       list_sort(list(DISTINCT customer)) AS customers,
       list_sort(list(txn_id))           AS txn_ids
FROM txns
WHERE device_key IS NOT NULL
GROUP BY device_key
HAVING COUNT(DISTINCT customer) > 1
ORDER BY n_customers DESC, device_key
""".strip()

# Supplementary: exact IP addresses used by more than one customer.
SHARED_IPS_SQL = """
SELECT ip,
       COUNT(DISTINCT customer)         AS n_customers,
       list_sort(list(DISTINCT customer)) AS customers,
       list_sort(list(txn_id))           AS txn_ids
FROM txns
WHERE ip IS NOT NULL
GROUP BY ip
HAVING COUNT(DISTINCT customer) > 1
ORDER BY n_customers DESC, ip
""".strip()

# Supplementary: /24 networks used by more than one customer.
SHARED_IP_PREFIXES_SQL = """
SELECT ip_prefix24,
       COUNT(DISTINCT customer)         AS n_customers,
       list_sort(list(DISTINCT customer)) AS customers,
       list_sort(list(DISTINCT ip))       AS ips,
       list_sort(list(txn_id))           AS txn_ids
FROM txns
WHERE ip_prefix24 IS NOT NULL
GROUP BY ip_prefix24
HAVING COUNT(DISTINCT customer) > 1
ORDER BY n_customers DESC, ip_prefix24
""".strip()

# Supplementary: every device, where it was first seen and who used it.
DEVICE_HISTORY_SQL = """
SELECT device_key,
       MIN(time_gmt7)                     AS first_seen_gmt7,
       arg_min(txn_id, time_gmt7)         AS first_txn_id,
       arg_min(customer, time_gmt7)       AS first_customer,
       COUNT(*)                           AS n_txns,
       COUNT(DISTINCT customer)           AS n_customers,
       list_sort(list(DISTINCT customer)) AS customers,
       list_sort(list(txn_id))            AS txn_ids
FROM txns
WHERE device_key IS NOT NULL
GROUP BY device_key
ORDER BY first_seen_gmt7
""".strip()


def ip_prefix(ip, bits: int = 24):
    """Return the network of a valid IPv4 as text (e.g. '156.33.242.0/24'), else None."""
    if not is_valid_ipv4(ip):
        return None
    return str(ipaddress.ip_network(f"{ip}/{bits}", strict=False))


def prepare_for_sql(txns: pd.DataFrame) -> pd.DataFrame:
    """Columns the queries need, with invalid IPs replaced by NULL."""
    view = txns[["txn_id", "customer", "time_gmt7", "device_key"]].copy()
    view["ip"] = txns["ip_address"].where(txns["ip_address"].map(is_valid_ipv4))
    view["ip_prefix24"] = txns["ip_address"].map(ip_prefix)
    return view


def run_sql(sql: str, txns: pd.DataFrame) -> pd.DataFrame:
    """Run one query against the `txns` view in a fresh in-memory DuckDB."""
    con = duckdb.connect()
    try:
        con.register("txns", prepare_for_sql(txns))
        return con.execute(sql).df()
    finally:
        con.close()
