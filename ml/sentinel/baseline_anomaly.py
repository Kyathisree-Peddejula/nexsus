from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, precision_score, recall_score


def generate_synthetic_flows(out_csv: Path, n_rows: int = 10000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n_anom = max(int(n_rows * 0.02), 1)
    n_norm = n_rows - n_anom

    norm_df = pd.DataFrame(
        {
            "src_ip": [f"10.0.{rng.integers(1, 20)}.{rng.integers(1, 254)}" for _ in range(n_norm)],
            "dst_ip": [f"172.16.{rng.integers(1, 10)}.{rng.integers(1, 254)}" for _ in range(n_norm)],
            "bytes_out": np.round(rng.lognormal(mean=8.0, sigma=0.7, size=n_norm), 2),
            "pkts_out": rng.integers(5, 120, size=n_norm),
            "failed_logins": rng.poisson(lam=0.1, size=n_norm),
            "is_anomaly": np.zeros(n_norm, dtype=int),
        }
    )

    anom_df = pd.DataFrame(
        {
            "src_ip": [f"10.0.{rng.integers(1, 20)}.{rng.integers(1, 254)}" for _ in range(n_anom)],
            "dst_ip": [f"198.51.100.{rng.integers(1, 50)}" for _ in range(n_anom)],
            "bytes_out": np.round(rng.lognormal(mean=12.2, sigma=0.6, size=n_anom), 2),
            "pkts_out": rng.integers(250, 2000, size=n_anom),
            "failed_logins": rng.poisson(lam=8.0, size=n_anom),
            "is_anomaly": np.ones(n_anom, dtype=int),
        }
    )

    df = pd.concat([norm_df, anom_df], ignore_index=True)
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)
    return df


def main(csv_path: Path = Path("data/synthetic/sentinel_flows.csv"), seed: int = 42) -> None:
    df = generate_synthetic_flows(csv_path, n_rows=10000, seed=seed)
    feat_cols = ["bytes_out", "pkts_out", "failed_logins"]
    X = df[feat_cols].astype(float)
    y_true = df["is_anomaly"].to_numpy(dtype=int)

    iso = IsolationForest(n_estimators=200, contamination=0.02, random_state=seed)
    iso.fit(X)

    # Higher score means more anomalous
    anomaly_score = -iso.decision_function(X)
    y_pred = (iso.predict(X) == -1).astype(int)

    pr_auc = average_precision_score(y_true, anomaly_score)
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)

    print("=== Sentinel IsolationForest Baseline ===")
    print(f"Rows evaluated : {len(df):,} (anomalies: {int(y_true.sum()):,})")
    print(f"Precision      : {precision:.4f}")
    print(f"Recall         : {recall:.4f}")
    print(f"PR-AUC         : {pr_auc:.4f}")


if __name__ == "__main__":
    main()
