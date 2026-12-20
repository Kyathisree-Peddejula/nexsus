# NEXSUS v2.0 — Evaluation & Ablation Report

| Experiment | Split / Seed | Primary Metric | Observed Result | Notes |
|---|---|---|---|---|
| FinGraph: Logistic Regression | 12000 / 4000 / 4000 | PR-AUC | 0.0313 | Val thresh 0.9937; Precision 0.0000, Recall 0.0000 |
| FinGraph: LightGBM + Features | 12000 / 4000 / 4000 | PR-AUC | 0.0188 | Val thresh 0.0003; Precision 0.0173, Recall 0.1500 |
| FinGraph: LightGBM + Graph | 12000 / 4000 / 4000 | PR-AUC | 0.0188 | Matched tabular features on current sample run |
| FinGraph: LightGBM + SHAP | Test split | PR-AUC | 0.0232 | Val thresh 0.0007; Precision@50 0.0200 |
| Sentinel: IsolationForest | 10,000 rows (200 anom.) | PR-AUC | 1.0000 | See `data/processed/sentinel_anomaly_comparison.json` |
| Correlation: Scenario Check | Generated scenarios | Link F1 | See JSON | `generate_scenarios` printed 0/10 links; inspect `correlation_eval.json` |
| Investigator & Policy Tests | pytest suite | Pass rate | 13/13 passed | Policy blocks and verification active |
