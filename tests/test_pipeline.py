import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.fingraph.train_baseline import time_aware_split
from ml.fingraph.train_lgbm_features import add_derived_features


def test_time_aware_split_no_step_leakage() -> None:
    df = pd.DataFrame(
        {
            "step": [10, 2, 8, 4, 6, 1, 9, 3, 7, 5],
            "amount": [100.0] * 10,
            "isFraud": [0, 1, 0, 0, 1, 0, 0, 0, 1, 0],
        }
    )
    train_df, val_df, test_df = time_aware_split(df)

    assert len(train_df) == 6
    assert len(val_df) == 2
    assert len(test_df) == 2
    assert train_df["step"].max() <= val_df["step"].min()
    assert val_df["step"].max() <= test_df["step"].min()


def test_add_derived_features_math() -> None:
    df = pd.DataFrame(
        {
            "oldbalanceOrg": [500.0],
            "newbalanceOrig": [100.0],
            "oldbalanceDest": [200.0],
            "newbalanceDest": [600.0],
            "amount": [400.0],
        }
    )
    out = add_derived_features(df)

    assert out.loc[0, "balance_diff_orig"] == 400.0
    assert out.loc[0, "balance_diff_dest"] == 400.0
    assert abs(out.loc[0, "amount_to_old_orig_ratio"] - (400.0 / 501.0)) < 1e-9

from ml.fingraph.train_lgbm_graph import add_graph_features


def test_add_graph_features_no_leakage() -> None:
    train_df = pd.DataFrame(
        {
            "nameOrig": ["C_TRAIN", "C_TRAIN"],
            "nameDest": ["M_TRAIN", "M_OTHER"],
            "amount": [100.0, 250.0],
        }
    )
    val_df = pd.DataFrame(
        {
            "nameOrig": ["C_TRAIN"],
            "nameDest": ["M_TRAIN"],
            "amount": [999.0],
        }
    )
    test_df = pd.DataFrame(
        {
            "nameOrig": ["C_UNSEEN"],
            "nameDest": ["M_TRAIN"],
            "amount": [500.0],
        }
    )

    tr_out, _, te_out = add_graph_features(train_df, val_df, test_df)

    # Train counts/sums must reflect train_df only (ignore val/test amounts)
    assert tr_out.loc[0, "orig_tx_count"] == 2.0
    assert tr_out.loc[0, "orig_outflow_sum"] == 350.0

    # Unseen test sender defaults to 0.0; seen receiver reflects train_df only
    assert te_out.loc[0, "orig_tx_count"] == 0.0
    assert te_out.loc[0, "dest_inflow_count"] == 1.0
    assert te_out.loc[0, "dest_inflow_sum"] == 100.0

from scripts.correlate_alerts import score_fingraph_risk


def test_score_fingraph_risk_bounds() -> None:
    df = pd.DataFrame(
        {
            "step": list(range(1, 31)),
            "type": ["TRANSFER", "CASH_OUT", "PAYMENT", "CASH_IN", "DEBIT"] * 6,
            "amount": [1000.0 * (i + 1) for i in range(30)],
            "nameOrig": [f"C{i % 10}" for i in range(30)],
            "nameDest": [f"M{i % 8}" for i in range(30)],
            "oldbalanceOrg": [5000.0 * (i + 1) for i in range(30)],
            "newbalanceOrig": [4000.0 * (i + 1) for i in range(30)],
            "oldbalanceDest": [2000.0 * (i + 1) for i in range(30)],
            "newbalanceDest": [3000.0 * (i + 1) for i in range(30)],
            "isFraud": [1 if i in (7, 22) else 0 for i in range(30)],
        }
    )

    scores = score_fingraph_risk(df, seed=42)
    assert scores.shape == (len(df),)
    assert not pd.isna(scores).any()
    assert (scores >= 0.0).all() and (scores <= 1.0).all()

from scripts.review_queue import review_case


def test_review_case_updates_disposition(tmp_path: Path) -> None:
    queue_file = tmp_path / "investigation_queue.csv"
    pd.DataFrame(
        {
            "case_id": ["CASE-001", "CASE-002"],
            "combined_priority": [0.91, 0.72],
            "hitl_status": ["PENDING_REVIEW", "PENDING_REVIEW"],
        }
    ).to_csv(queue_file, index=False)

    updated = review_case(
        queue_csv=queue_file,
        case_id="CASE-001",
        status="escalated",
        analyst="analyst-lead",
        note="Correlated high transfer + flow anomaly",
    )

    row = updated[updated["case_id"] == "CASE-001"].iloc[0]
    assert row["hitl_status"] == "ESCALATED"
    assert row["reviewer"] == "analyst-lead"
    assert row["review_note"] == "Correlated high transfer + flow anomaly"
