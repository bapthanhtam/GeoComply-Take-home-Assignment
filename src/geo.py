"""
Distance and implied travel speed between a customer's transactions.

Question answered: could the same person physically have made this transaction
and the previous one? If the implied speed is faster than a commercial flight,
two different people (or devices, or networks) were involved.

Decisions (stated as assumptions in the write-up):
- Each transaction is compared with the customer's previous transaction that
  has valid coordinates AND a valid time. A row with invalid coordinates or
  time gets no travel values, and the next row skips over it, so one bad GPS
  reading can neither create a fake flag nor hide a real one.
- Zero time gap: infinite speed if the distance is > 0, zero speed otherwise.
- "Impossible travel" needs speed > max_speed_kmh (default 900 km/h, about a
  commercial flight) AND distance > min_km (default 100 km), so GPS noise over
  a few minutes does not produce a fake high speed.
- The flag marks a PAIR of transactions; it does not say which one is unusual.
"""
import math

import pandas as pd

from src.data_quality import is_valid_latitude, is_valid_longitude

EARTH_RADIUS_KM = 6371.0088  # mean Earth radius

# Assumption: "home" is the city centre of the customer's home city.
HOME_COORDS = {
    "Ho Chi Minh City": (10.7769, 106.7009),
    "Hanoi": (21.0285, 105.8542),
}


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    """Great-circle distance in km between two (latitude, longitude) points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def implied_speed_kmh(km: float, hours: float) -> float:
    """Speed needed to cover `km` in `hours`; infinite if hours is 0 and km > 0."""
    if hours > 0:
        return km / hours
    return math.inf if km > 0 else 0.0


def _has_valid_place_and_time(row) -> bool:
    return (
        is_valid_latitude(row["latitude"])
        and is_valid_longitude(row["longitude"])
        and pd.notna(row["time_gmt7"])
    )


def add_travel_features(
    df: pd.DataFrame, max_speed_kmh: float = 900, min_km: float = 100
) -> pd.DataFrame:
    """
    Add travel columns comparing each transaction with the same customer's
    previous valid transaction (sorted by time).

    New columns:
    - prev_txn_id: the transaction it was compared with (NA if none)
    - km_from_prev, hours_from_prev, speed_kmh: NaN when not computed
    - impossible_travel: True if speed > max_speed_kmh and distance > min_km
    - travel_note: why values are missing ("first valid transaction",
      "invalid coordinates or time"), empty otherwise

    Rows keep their original order.
    """
    out = df.copy()
    out["prev_txn_id"] = pd.Series(pd.NA, index=out.index, dtype="Int64")
    for col in ["km_from_prev", "hours_from_prev", "speed_kmh"]:
        out[col] = float("nan")
    out["impossible_travel"] = False
    out["travel_note"] = ""

    ordered = out.sort_values(["customer", "time_gmt7", "txn_id"], na_position="last")
    for _, group in ordered.groupby("customer", sort=False):
        prev = None  # last row of this customer with valid coordinates and time
        for idx, row in group.iterrows():
            if not _has_valid_place_and_time(row):
                out.at[idx, "travel_note"] = "invalid coordinates or time"
                continue
            if prev is None:
                out.at[idx, "travel_note"] = "first valid transaction"
                prev = row
                continue

            km = haversine_km(prev["latitude"], prev["longitude"], row["latitude"], row["longitude"])
            hours = (row["time_gmt7"] - prev["time_gmt7"]).total_seconds() / 3600
            speed = implied_speed_kmh(km, hours)

            out.at[idx, "prev_txn_id"] = prev["txn_id"]
            out.at[idx, "km_from_prev"] = km
            out.at[idx, "hours_from_prev"] = hours
            out.at[idx, "speed_kmh"] = speed
            out.at[idx, "impossible_travel"] = bool(speed > max_speed_kmh and km > min_km)
            prev = row
    return out


def add_km_from_home(
    df: pd.DataFrame, customers: pd.DataFrame, home_coords: dict = HOME_COORDS
) -> pd.DataFrame:
    """
    Add `km_from_home`: distance from the customer's home city centre.

    NaN when the coordinates are invalid, the customer is unknown, or the home
    city has no entry in `home_coords`. This catches a far-away transaction
    that the previous-transaction speed misses because of a long time gap.
    """
    home_of = dict(zip(customers["customer"], customers["home"]))

    def distance(row):
        home = home_coords.get(home_of.get(row["customer"]))
        if home is None or not (
            is_valid_latitude(row["latitude"]) and is_valid_longitude(row["longitude"])
        ):
            return float("nan")
        return haversine_km(home[0], home[1], row["latitude"], row["longitude"])

    out = df.copy()
    out["km_from_home"] = out.apply(distance, axis=1)
    return out
