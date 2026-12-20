from pathlib import Path

import pandas as pd
import pytest

from src.data_quality import (
    device_id_type,
    find_issues,
    find_table_issues,
    flag_implausible,
    flag_invalid,
    is_on_land,
    is_valid_ipv4,
    is_valid_latitude,
    is_valid_longitude,
    load_customers,
    load_transactions,
    normalize_device_id,
    prepare_transactions,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA = DATA_DIR / "transactions.csv"
CUSTOMERS = DATA_DIR / "customers.csv"

CSV_HEADER = "txn_id,customer,time_gmt7,amount_vnd,vendor,latitude,longitude,ip_address,device_id\n"


def make_row(**overrides) -> pd.Series:
    """A valid transaction row; pass keyword arguments to break one field."""
    row = {
        "txn_id": 1,
        "customer": "Thao",
        "time_gmt7": pd.Timestamp("2020-09-02 18:43"),
        "amount_vnd": 1_000_000,
        "vendor": "Tiki",
        "latitude": 10.77,
        "longitude": 106.69,
        "ip_address": "118.69.35.205",
        "device_id": "F4:5C:89:A3:03:A7",
    }
    row.update(overrides)
    return pd.Series(row)


# --- single-value checks -------------------------------------------------

@pytest.mark.parametrize(
    "lat, expected",
    [(10.77, True), (90, True), (-90, True), (-92.253425, False), (None, False), ("abc", False)],
)
def test_latitude_range(lat, expected):
    assert is_valid_latitude(lat) == expected


@pytest.mark.parametrize(
    "lon, expected", [(106.69, True), (-180, True), (180.5, False), (None, False)]
)
def test_longitude_range(lon, expected):
    assert is_valid_longitude(lon) == expected


@pytest.mark.parametrize(
    "ip, expected",
    [
        ("118.69.35.205", True),
        ("13.32.32.0", True),
        ("156.33.341.9", False),
        ("1.2.3", False),
    ],
)
def test_ipv4(ip, expected):
    assert is_valid_ipv4(ip) == expected


def test_device_id_type():
    assert device_id_type("F4:5C:89:A3:03:A7") == "mac"
    assert device_id_type("BE084451-3CC0-46FB-8CCE-F29D2C48B68D") == "uuid"
    assert device_id_type("not-a-device") == "unknown"


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("A8:20:66:58:8D:41", "A8:20:66:58:8D:41"),
        ("a8:20:66:58:8d:41", "A8:20:66:58:8D:41"),
        ("a8-20-66-58-8d-41", "A8:20:66:58:8D:41"),
        (" A8:20:66:58:8D:41 ", "A8:20:66:58:8D:41"),
        ("be084451-3cc0-46fb-8cce-f29d2c48b68d", "BE084451-3CC0-46FB-8CCE-F29D2C48B68D"),
        (None, None),
    ],
)
def test_normalize_device_id(raw, expected):
    assert normalize_device_id(raw) == expected


# --- row-level checks ----------------------------------------------------

def test_valid_row_has_no_issues():
    assert find_issues(make_row()) == []


@pytest.mark.parametrize(
    "overrides, expected_issue",
    [
        ({"amount_vnd": 0}, "non-positive amount: 0"),
        ({"amount_vnd": -5000}, "non-positive amount: -5000"),
        ({"amount_vnd": float("nan")}, "amount missing or not a number"),
        ({"time_gmt7": pd.NaT}, "time missing or not parseable"),
        ({"ip_address": None}, "missing IP"),
        ({"ip_address": "  "}, "missing IP"),
        ({"device_id": ""}, "missing device id"),
        ({"longitude": None}, "longitude missing or not a number"),
        ({"latitude": -92.253425}, "latitude out of range: -92.253425"),
        ({"device_id": None}, "missing device id"),
        ({"device_id": "not-a-device"}, "unrecognised device id: not-a-device"),
    ],
)
def test_find_issues_reports_each_problem(overrides, expected_issue):
    assert find_issues(make_row(**overrides)) == [expected_issue]


def test_hyphen_mac_is_not_an_issue():
    assert find_issues(make_row(device_id="f4-5c-89-a3-03-a7")) == []


# --- loading malformed new rows ------------------------------------------

def test_load_does_not_crash_on_malformed_row(tmp_path):
    csv = tmp_path / "new.csv"
    csv.write_text(
        CSV_HEADER
        + '22,Lan,2020-09-21 10:00,"1,000,000",Tiki,21.0285,105.8542,14.162.5.77,d8-bb-2c-71-0e-5a\n'
        + "23,Lan,not a time,abc,Tiki,north,105.8542,14.162.5.77,D8:BB:2C:71:0E:5A\n",
        encoding="utf-8",
    )
    df = flag_invalid(load_transactions(csv))

    assert df["amount_vnd"].isna().all()
    assert df.loc[0, "device_key"] == "D8:BB:2C:71:0E:5A"
    assert df.loc[0, "issues"] == ["amount missing or not a number"]
    assert set(df.loc[1, "issues"]) == {
        "latitude missing or not a number",
        "time missing or not parseable",
        "amount missing or not a number",
    }


def test_new_row_added_in_memory_is_typed_like_csv_rows():
    raw = pd.read_csv(DATA, dtype=str)
    new = pd.DataFrame([{
        "txn_id": "22", "customer": "Lan", "time_gmt7": "2020-09-21 10:00",
        "amount_vnd": "50000", "vendor": "Tiki", "latitude": "21.0285",
        "longitude": "105.8542", "ip_address": "14.162.5.77",
        "device_id": "d8:bb:2c:71:0e:5a",
    }])
    df = prepare_transactions(pd.concat([raw, new], ignore_index=True))

    assert len(df) == 22
    last = df.iloc[-1]
    assert last["txn_id"] == 22
    assert last["amount_vnd"] == 50000
    assert last["time_gmt7"] == pd.Timestamp("2020-09-21 10:00")
    assert last["device_key"] == "D8:BB:2C:71:0E:5A"


def test_blank_text_in_new_rows_is_treated_as_missing():
    new = pd.DataFrame([{
        "txn_id": "23", "customer": "Lan", "time_gmt7": "", "amount_vnd": " ",
        "vendor": "X", "latitude": "", "longitude": "", "ip_address": "",
        "device_id": "",
    }])
    df = flag_invalid(prepare_transactions(new))
    assert df.loc[0, "device_key"] is None or pd.isna(df.loc[0, "device_key"])
    assert set(df.loc[0, "issues"]) == {
        "latitude missing or not a number",
        "longitude missing or not a number",
        "missing IP",
        "missing device id",
        "time missing or not parseable",
        "amount missing or not a number",
    }


# --- table-level checks --------------------------------------------------

def test_find_table_issues_duplicate_and_unknown_customer():
    txns = pd.DataFrame({"txn_id": [1, 2, 2, 3], "customer": ["Thao", "Lan", "Lan", "Hung"]})
    customers = pd.DataFrame({"customer": ["Thao", "Minh", "Lan"]})
    result = find_table_issues(txns, customers)

    assert list(result.loc[result["issue"] == "duplicate txn_id", "txn_id"]) == [2, 2]
    assert list(result.loc[result["issue"].str.startswith("unknown customer"), "txn_id"]) == [3]


# --- plausibility checks -------------------------------------------------

@pytest.mark.parametrize(
    "lat, lon, expected",
    [
        (10.7769, 106.7009, True),        # Ho Chi Minh City centre
        (-30.418506, -131.569966, False),  # txn #6: open Pacific Ocean
        (0.0, -160.0, False),              # middle of the Pacific
        (0.0, 0.0, False),                 # "null island", a common GPS default
        (-92.253425, -12.568422, None),    # txn #7: invalid, so not judged
        (None, 106.7, None),
    ],
)
def test_is_on_land(lat, lon, expected):
    assert is_on_land(lat, lon) is expected


def test_valid_row_has_no_plausibility_flags():
    flagged = flag_implausible(pd.DataFrame([make_row()]))
    assert flagged.loc[0, "plausibility_flags"] == []
    assert not flagged.loc[0, "is_implausible"]


# --- real data -----------------------------------------------------------

def test_real_data_only_txn_6_is_in_the_ocean():
    flagged = flag_implausible(load_transactions(DATA))
    assert set(flagged.loc[flagged["is_implausible"], "txn_id"]) == {6}



def test_real_data_flags_txn_7_and_9():
    flagged = flag_invalid(load_transactions(DATA))
    assert set(flagged.loc[flagged["has_issue"], "txn_id"]) == {7, 9}


def test_real_data_has_no_table_issues():
    assert find_table_issues(load_transactions(DATA), load_customers(CUSTOMERS)).empty


def test_real_data_usual_devices_are_normalized():
    customers = load_customers(CUSTOMERS)
    assert customers["usual_device_key"].tolist() == customers["usual_device"].tolist()
