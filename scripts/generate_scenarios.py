from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def generate_scenarios(seed: int = 42, n_per_scenario: int = 250) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    specs = [
        ("normal_baseline", 0.01, 0.01, 0.0, "BENIGN"),
        ("fingraph_only_fraud", 0.25, 0.02, 0.02, "FIN_ONLY"),
        ("sentinel_only_anomaly", 0.02, 0.30, 0.02, "SENTINEL_ONLY"),
        ("coordinated_campaign", 0.35, 0.35, 0.30, "CORRELATED_ATTACK"),
        ("noisy_overlap", 0.12, 0.14, 0.08, "AMBIGUOUS"),
    ]
    scenarios: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for name, fraud_p, anom_p, corr_p, expected_label in specs:
        corr_mask = rng.random(n_per_scenario) < corr_p
        fraud_mask = corr_mask | (rng.random(n_per_scenario) < fraud_p)
        anom_mask = corr_mask | (rng.random(n_per_scenario) < anom_p)
        for i in range(n_per_scenario):
            f_flag = int(fraud_mask[i])
            a_flag = int(anom_mask[i])
            rows.append(
                {
                    "scenario": name,
                    "expected_label": expected_label,
                    "event_id": f"{name}_{i:04d}",
                    "fraud_alert": f_flag,
                    "anomaly_alert": a_flag,
                    "correlated_truth": int(f_flag and a_flag and corr_mask[i]),
                    "amount": float(rng.exponential(180000 if f_flag else 2500)),
                    "bytes_out": float(rng.exponential(45000 if a_flag else 2200)),
                    "failed_logins": int(rng.poisson(6 if a_flag else 0.2)),
                    "is_synthetic_scenario": True,
                }
            )
        scenarios.append(
            {
                "name": name,
                "expected_label": expected_label,
                "rows": n_per_scenario,
                "fraud_rate": round(float(fraud_mask.mean()), 4),
                "anomaly_rate": round(float(anom_mask.mean()), 4),
                "correlated_rate": round(float(corr_mask.mean()), 4),
            }
        )

    df = pd.DataFrame(rows)
    pred = ((df["fraud_alert"] == 1) & (df["anomaly_alert"] == 1)).astype(int)
    truth = df["correlated_truth"].astype(int)
    tp = int(((pred == 1) & (truth == 1)).sum())
    fp = int(((pred == 1) & (truth == 0)).sum())
    fn = int(((pred == 0) & (truth == 1)).sum())
    return {
        "suite_name": "nexsus_correlation_scenarios",
        "is_synthetic": True,
        "data_honesty_badge": "SYNTHETIC SCENARIO SUITE",
        "random_seed": seed,
        "total_events": int(len(df)),
        "scenarios": scenarios,
        "co_occurrence_rule_eval": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(tp / (tp + fp), 4) if (tp + fp) else 0.0,
            "recall": round(tp / (tp + fn), 4) if (tp + fn) else 0.0,
        },
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-per-scenario", type=int, default=250)
    parser.add_argument("--out-json", default="docs/evaluation/correlation_eval.json")
    parser.add_argument("--out-csv", default="data/synthetic/correlation_scenarios.csv")
    args = parser.parse_args()

    payload = generate_scenarios(args.seed, args.n_per_scenario)
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    rng = np.random.default_rng(args.seed)
    flat = [
        {
            "scenario": s["name"],
            "expected_label": s["expected_label"],
            "event_id": f"{s['name']}_{i:04d}",
            "is_synthetic_scenario": True,
            "seed": args.seed,
            "jitter_ms": float(rng.normal(120, 35)),
        }
        for s in payload["scenarios"]
        for i in range(s["rows"])
    ]
    out_csv = Path(args.out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(flat).to_csv(out_csv, index=False)
    print("SCENARIOS:", len(payload["scenarios"]), "RULE_EVAL:", payload["co_occurrence_rule_eval"])
    print("Wrote", out_json, "and", out_csv)


if __name__ == "__main__":
    main()
