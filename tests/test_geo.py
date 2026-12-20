import math
from pathlib import Path

import pandas as pd
import pytest

from src.data_quality import load_customers, load_transactions
from src.geo import (
    HOME_COORDS,
    add_km_from_home,
    add_travel_features,
    haversine_km,
    implied_speed_kmh,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
HCM = HOME_COORDS["Ho Chi Minh City"]
HANOI = HOME_COORDS["Hanoi"]


def txn(txn_id, customer, time, lat, lon):
    """Minimal transaction row for travel tests."""
    return {
        "txn_id": txn_id,
        "customer": customer,
        "time_gmt7": pd.Timestamp(time),
        "latitude": lat,
        "longitude": lon,
    }


# --- haversine and speed -------------------------------------------------

def test_hcm_to_hanoi_is_about_1140_km():
    assert haversine_km(*HCM, *HANOI) == pytest.approx(1140, abs=20)


def test_same_point_is_zero_km():
    assert haversine_km(*HCM, *HCM) == 0


def test_one_degree_of_longitude_at_equator():
    assert haversine_km(0, 0, 0, 1) == pytest.approx(111.2, abs=0.1)


def test_distance_is_symmetric():
    assert haversine_km(*HCM, *HANOI) == pytest.approx(haversine_km(*HANOI, *HCM))


@pytest.mark.parametrize(
    "km, hours, expected",
    [(1000, 2, 500), (500, 0, math.inf), (0, 0, 0.0)],
)
def test_implied_speed(km, hours, expected):
    assert implied_speed_kmh(km, hours) == expected


# --- add_travel_features -------------------------------------------------

def test_first_transaction_has_no_previous():
    out = add_travel_features(pd.DataFrame([txn(1, "A", "2020-09-01 10:00", *HCM)]))
    assert pd.isna(out.loc[0, "prev_txn_id"])
    assert math.isnan(out.loc[0, "speed_kmh"])
    assert out.loc[0, "travel_note"] == "first valid transaction"


def test_customers_are_not_mixed():
    df = pd.DataFrame([
        txn(1, "A", "2020-09-01 10:00", *HCM),
        txn(2, "B", "2020-09-01 11:00", *HANOI),
    ])
    out = add_travel_features(df)
    assert out["prev_txn_id"].isna().all()
    assert not out["impossible_travel"].any()


def test_rows_are_compared_in_time_order_not_file_order():
    df = pd.DataFrame([
        txn(2, "A", "2020-09-02 10:00", *HANOI),
        txn(1, "A", "2020-09-01 10:00", *HCM),
    ])
    out = add_travel_features(df).set_index("txn_id")
    assert out.loc[2, "prev_txn_id"] == 1
    assert out.loc[2, "hours_from_prev"] == 24


def test_invalid_coordinates_are_skipped():
    df = pd.DataFrame([
        txn(1, "A", "2020-09-01 10:00", *HCM),
        txn(2, "A", "2020-09-01 11:00", -92.25, -12.57),  # invalid latitude
        txn(3, "A", "2020-09-01 12:00", *HANOI),
    ])
    out = add_travel_features(df).set_index("txn_id")
    assert math.isnan(out.loc[2, "speed_kmh"])
    assert out.loc[2, "travel_note"] == "invalid coordinates or time"
    assert out.loc[3, "prev_txn_id"] == 1
    assert out.loc[3, "hours_from_prev"] == 2


def test_zero_time_gap_with_distance_is_impossible():
    df = pd.DataFrame([
        txn(1, "A", "2020-09-01 10:00", *HCM),
        txn(2, "A", "2020-09-01 10:00", *HANOI),
    ])
    out = add_travel_features(df).set_index("txn_id")
    assert out.loc[2, "speed_kmh"] == math.inf
    assert out.loc[2, "impossible_travel"]


def test_short_distance_is_never_impossible():
    # ~1.1 km in 1 second is ~4,000 km/h, but over 1 km this is GPS noise, not travel
    df = pd.DataFrame([
        txn(1, "A", "2020-09-01 10:00:00", 10.7769, 106.7009),
        txn(2, "A", "2020-09-01 10:00:01", 10.7869, 106.7009),
    ])
    out = add_travel_features(df).set_index("txn_id")
    assert out.loc[2, "speed_kmh"] > 900
    assert not out.loc[2, "impossible_travel"]


def test_thresholds_can_be_changed():
    df = pd.DataFrame([
        txn(1, "A", "2020-09-01 10:00", *HCM),
        txn(2, "A", "2020-09-01 12:00", *HANOI),  # ~570 km/h
    ])
    assert not add_travel_features(df)["impossible_travel"].any()
    assert add_travel_features(df, max_speed_kmh=500)["impossible_travel"].any()


# --- km from home ---------------------------------------------------------

def test_km_from_home():
    df = pd.DataFrame([
        txn(1, "Lan", "2020-09-01 10:00", *HANOI),
        txn(2, "Lan", "2020-09-02 10:00", *HCM),
        txn(3, "Lan", "2020-09-03 10:00", -92.25, 0),
        txn(4, "Nobody", "2020-09-03 10:00", *HCM),
    ])
    customers = pd.DataFrame({"customer": ["Lan"], "home": ["Hanoi"]})
    out = add_km_from_home(df, customers).set_index("txn_id")
    assert out.loc[1, "km_from_home"] == 0
    assert out.loc[2, "km_from_home"] == pytest.approx(1140, abs=20)
    assert math.isnan(out.loc[3, "km_from_home"])
    assert math.isnan(out.loc[4, "km_from_home"])


# --- real data -----------------------------------------------------------

def test_real_data_impossible_travel_pairs():
    out = add_travel_features(load_transactions(DATA_DIR / "transactions.csv"))
    flagged = out.loc[out["impossible_travel"]].set_index("txn_id")["prev_txn_id"]
    # (current, previous) pairs: #2->#3, #8->#9 (Thao), #20->#21 (Lan)
    assert flagged.to_dict() == {3: 2, 9: 8, 21: 20}


def test_real_data_txn_8_skips_invalid_txn_7():
    out = add_travel_features(load_transactions(DATA_DIR / "transactions.csv")).set_index("txn_id")
    assert out.loc[8, "prev_txn_id"] == 6


def test_real_data_every_home_city_has_coordinates():
    customers = load_customers(DATA_DIR / "customers.csv")
    assert set(customers["home"]) <= set(HOME_COORDS)
