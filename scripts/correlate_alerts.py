from pathlib import Path
import numpy as np
import pandas as pd


def main(
    paysim_csv: Path = Path("data/sample/paysim_sample.csv"),
    sentinel_csv: Path = Path("data/synthetic/sentinel_flows.csv"),
    out_csv: Path = Path("data/processed/investigation_queue.csv"),
    top_n: int = 25,
    seed: int = 42,
) -> None:
    rng = np.random.default_rng(seed)

    tx_df = pd.read_csv(paysim_csv).copy()
    flows_df = pd.read_csv(sentinel_csv).copy()

    # Simple risk heuristic score for FinGraph alerts (0.0 to 1.0)
    risky_type = tx_df["type"].isin(["TRANSFER", "CASH_OUT"]).astype(float)
    amt_norm = np.clip(tx_df["amount"] / max(float(tx_df["amount"].quantile(0.99)), 1.0), 0.0, 1.0)
    tx_df["fingraph_risk"] = np.round(0.45 * risky_type + 0.55 * amt_norm, 4)

    # Sentinel anomaly score from flow features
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

    # Take top FinGraph candidate transactions and attach a correlated Sentinel flow record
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

    print("=== NEXSUS Alert Correlation Complete ===")
    print(f"Queue saved to : {out_csv} ({len(queue_df)} cases)")
    print(queue_df[["case_id", "tx_type", "amount", "fingraph_risk", "sentinel_risk", "combined_priority", "hitl_status"]].head(5).to_string(index=False))


if __name__ == "__main__":
    main()
