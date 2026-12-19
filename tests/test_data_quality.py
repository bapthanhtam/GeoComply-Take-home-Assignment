from pathlib import Path

import pytest

from src.data_quality import (
    device_id_type,
    flag_invalid,
    is_valid_ipv4,
    is_valid_latitude,
    is_valid_longitude,
    load_transactions,
)

DATA = Path(__file__).resolve().parents[1] / "data" / "transactions.csv"


@pytest.mark.parametrize(
    "lat, expected",
    [(10.77, True), (90, True), (-90, True), (-92.253425, False), (None, False)],
)
def test_latitude_range(lat, expected):
    assert is_valid_latitude(lat) == expected


@pytest.mark.parametrize(
    "lon, expected", [(106.69, True), (-180, True), (180.5, False)]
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


def test_real_data_flags_txn_7_and_9():
    flagged = flag_invalid(load_transactions(DATA))
    assert set(flagged.loc[flagged["has_issue"], "txn_id"]) == {7, 9}