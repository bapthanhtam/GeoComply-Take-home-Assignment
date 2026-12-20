from pathlib import Path

import pandas as pd
import pytest

from src.data_quality import load_customers, load_transactions
from src.evidence import EVIDENCE_COLUMNS, build_evidence_table, other_customers

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def test_other_customers_excludes_self_and_missing_keys():
    customers = pd.Series(["A", "A", "B", "C"])
    keys = pd.Series(["k1", "k1", "k1", None])
    assert other_customers(customers, keys).tolist() == [["B"], ["B"], ["A"], []]


@pytest.fixture(scope="module")
def evidence():
    txns = load_transactions(DATA_DIR / "transactions.csv")
    customers = load_customers(DATA_DIR / "customers.csv")
    return build_evidence_table(txns, customers).set_index("txn_id")


def test_one_row_per_transaction_with_expected_columns(evidence):
    assert len(evidence) == 21
    assert list(evidence.reset_index().columns) == EVIDENCE_COLUMNS


def test_verdict_columns_are_left_for_the_analyst(evidence):
    for col in ["verdict", "confidence", "note_if_error_removed"]:
        assert (evidence[col] == "").all()


def test_usual_device(evidence):
    usual = set(evidence.index[evidence["is_usual_device"].fillna(False)])
    assert usual == {1, 11, 12, 13, 14, 15, 16, 21}


def test_txn_20_device_is_shared_with_thao(evidence):
    row = evidence.loc[20]
    assert not row["is_usual_device"]
    assert row["shared_device_with"] == ["Thao"]
    assert row["shared_ip_with"] == []
    assert row["shared_ip_prefix_with"] == ["Thao"]


def test_minh_15_shares_exact_ip_with_thao_4(evidence):
    assert evidence.loc[15, "shared_ip_with"] == ["Thao"]
    assert evidence.loc[4, "shared_ip_with"] == ["Minh"]
    assert evidence.loc[15, "shared_device_with"] == []


def test_invalid_ip_of_txn_9_links_to_nobody(evidence):
    assert evidence.loc[9, "shared_ip_with"] == []
    assert evidence.loc[9, "shared_ip_prefix_with"] == []


def test_data_errors_are_carried_into_the_table(evidence):
    assert evidence.loc[7, "issues"] == ["latitude out of range: -92.253425"]
    assert evidence.loc[6, "plausibility_flags"] != []
    assert pd.isna(evidence.loc[7, "km_from_home"])


def test_unknown_customer_has_unknown_usual_device():
    txns = load_transactions(DATA_DIR / "transactions.csv")
    customers = load_customers(DATA_DIR / "customers.csv")
    table = build_evidence_table(txns, customers[customers["customer"] != "Lan"])
    assert table.loc[table["customer"] == "Lan", "is_usual_device"].isna().all()
