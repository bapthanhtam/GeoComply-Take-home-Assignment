"""
Part 2: new detection signals that neither Rule A nor Rule B catches.

Main signal (S1) - shared device across accounts:
    the device of this transaction was used on ANOTHER customer's account
    earlier, within `window_days`. Rules A and B only look inside one account,
    so they cannot see this. In the case, device A8:20:66:58:8D:41 appears on
    Thao's account on Sep 5 and on Lan's account on Sep 19.

Supplementary signal (S2) - card-testing burst:
    a customer makes at least `min_small` small charges (<= `small_amount`)
    within `window_minutes`; the burst and the next transactions inside the
    window are flagged. It still works if the ring adapts to S1 by using a
    fresh device per victim. In the case: Lan #17-#19 (10k, 10k, 20k at Steam
    in 5 minutes), then #20 (4.8M).

Both signals only use transactions BEFORE (or at) the current one, as a
real-time system would.
"""
import pandas as pd


def shared_device_signal(txns: pd.DataFrame, window_days: float = 30) -> pd.DataFrame:
    """
    S1: flag a transaction whose device was used on another customer's
    account in the previous `window_days`.

    Adds columns:
    - device_seen_on_others: sorted list of other customers who used this
      device earlier within the window (empty if none);
    - shared_device_flag: True when that list is not empty.

    Rows with a missing device or time are never flagged.
    """
    out = txns.copy()
    window = pd.Timedelta(days=window_days)
    seen_on_others = []
    for _, row in out.iterrows():
        device, time, customer = row["device_key"], row["time_gmt7"], row["customer"]
        if pd.isna(device) or pd.isna(time):
            seen_on_others.append([])
            continue
        earlier = out[
            (out["device_key"] == device)
            & (out["customer"] != customer)
            & (out["time_gmt7"] < time)
            & (out["time_gmt7"] >= time - window)
        ]
        seen_on_others.append(sorted(set(earlier["customer"])))
    out["device_seen_on_others"] = seen_on_others
    out["shared_device_flag"] = out["device_seen_on_others"].str.len() > 0
    return out


def card_testing_signal(
    txns: pd.DataFrame,
    small_amount: float = 50_000,
    min_small: int = 3,
    window_minutes: float = 30,
) -> pd.DataFrame:
    """
    S2: flag a transaction when the same customer made at least `min_small`
    small charges (amount <= `small_amount`) in the `window_minutes` up to and
    including this transaction.

    This flags the charge that completes the burst AND any transaction
    (of any amount) that follows inside the window, such as the large purchase
    after a card test.

    Adds columns: small_txns_in_window, card_testing_flag.
    """
    out = txns.copy()
    window = pd.Timedelta(minutes=window_minutes)
    is_small = out["amount_vnd"] <= small_amount
    counts = []
    for _, row in out.iterrows():
        time = row["time_gmt7"]
        if pd.isna(time):
            counts.append(0)
            continue
        in_window = (
            (out["customer"] == row["customer"])
            & (out["time_gmt7"] <= time)
            & (out["time_gmt7"] > time - window)
        )
        counts.append(int((in_window & is_small).sum()))
    out["small_txns_in_window"] = counts
    out["card_testing_flag"] = out["small_txns_in_window"] >= min_small
    return out
