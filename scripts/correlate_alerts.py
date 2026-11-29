import sys
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.fingraph.train_lgbm_graph import build_features, time_aware_split


def score_fingraph_risk(tx_df: pd.DataFrame, seed: int = 42) -> np.ndarray:
    if "isFraud" in tx_df.columns and "step" in tx_df.columns and len(tx_df) >= 20:
        train_df, val_df, test_df = time_aware_split(tx_df)
        if train_df["isFraud"].nunique() > 1:
            X_train, X_val, X_test = build_features(train_df, val_df, test_df)
            y_train = train_df["isFraud"].to_numpy(dtype=int)

            pos_count = max(int(y_train.sum()), 1)
            neg_count = max(int((y_train == 0).sum()), 1)
            model = lgb.LGBMClassifier(
                n_estimators=200,
                learning_rate=0.05,
                num_leaves=31,
                scale_pos_weight=neg_count / pos_count,
                random_state=seed,
                verbose=-1,
            )
            model.fit(X_train, y_train)

            ordered = tx_df.sort_values("step").reset_index(drop=True)
            X_full, _, _ = build_features(ordered, ordered.iloc[:0].copy(), ordered.iloc[:0].copy())
            probs_ordered = model.predict_proba(X_full)[:, 1]
            scores = pd.Series(probs_ordered, index=ordered.index).reindex(tx_df.index).to_numpy(dtype=float)
            return np.round(np.clip(scores, 0.0, 1.0), 4)

    risky_type = tx_df["type"].isin(["TRANSFER", "CASH_OUT"]).astype(float)
    amt_norm = np.clip(tx_df["amount"] / max(float(tx_df["amount"].quantile(0.99)), 1.0), 0.0, 1.0)
    return np.round(0.45 * risky_type + 0.55 * amt_norm, 4)


def main(
    paysim_csv: Path = Path("data/sample/paysim_sample.csv"),
    sentinel_csv: Path = Path("data/synthetic/sentinel_flows.csv"),
    out_csv: Path = Path("data/processed/investigation_queue.csv"),
    top_n: int = 25,
    seed: int = 42,
) -> None:
    tx_df = pd.read_csv(paysim_csv).copy()
    flows_df = pd.read_csv(sentinel_csv).copy()

    tx_df["fingraph_risk"] = score_fingraph_risk(tx_df, seed=seed)

    anom_df = flows_df[flows_df["is_anomaly"] == 1].reset_index(drop=True)
    if anom_df.empty:
        anom_df = flows_df.copy()

    anom_df["sentinel_risk"] = np.round(
        np.clip(
            0.4 * (anom_df["failed_logins"] / max(float(anom_df["failed_logins"].max()), 1.0))
            + 0.35 * (anom_df["bytes_out"] / max(float(anom_df["bytes_out"].max()), 1.0))
            + 0.25 * (anom_df["pkts_out"] / max(float(anom_df["pkts_out"].max()), 1.0)),
            0.0,
            1.0,
        ),
        4,
    )

    candidates = tx_df.sort_values("fingraph_risk", ascending=False).head(top_n).reset_index(drop=True)
    sampled_flows = anom_df.sample(n=len(candidates), replace=True, random_state=seed).reset_index(drop=True)

    queue_df = pd.DataFrame(
        {
            "case_id": [f"CASE-{i+1:03d}" for i in range(len(candidates))],
            "step": candidates["step"],
            "tx_type": candidates["type"],
            "amount": candidates["amount"],
            "nameOrig": candidates["nameOrig"],
            "nameDest": candidates["nameDest"],
            "isFraud_ground_truth": candidates["isFraud"],
            "fingraph_risk": candidates["fingraph_risk"],
            "src_ip": sampled_flows["src_ip"],
            "dst_ip": sampled_flows["dst_ip"],
            "failed_logins": sampled_flows["failed_logins"],
            "sentinel_risk": sampled_flows["sentinel_risk"],
            "combined_priority": np.round(
                0.6 * candidates["fingraph_risk"] + 0.4 * sampled_flows["sentinel_risk"], 4
            ),
            "hitl_status": "PENDING_REVIEW",
        }
    ).sort_values("combined_priority", ascending=False).reset_index(drop=True)

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    queue_df.to_csv(out_csv, index=False)

    print("=== NEXSUS Alert Correlation Complete (LightGBM FinGraph Risk) ===")
    print(f"Queue saved to : {out_csv} ({len(queue_df)} cases)")
    print(
        queue_df[
            ["case_id", "tx_type", "amount", "fingraph_risk", "sentinel_risk", "combined_priority", "hitl_status"]
        ]
        .head(5)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
