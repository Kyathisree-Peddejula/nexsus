# NEXSUS Experiment & Results Log

Rule: Log exact dataset versions, split strategies, random seeds, thresholds, and actual measured results only. Never pre-fill target numbers.

| Date | Phase / Component | Experiment / Run ID | Dataset & Version | Split & Seed | Key Metric / Finding | Notes |
|---|---|---|---|---|---|---|
| 2026-11-27 | M0 / M1 | exp-000-eda | PaySim sample (pending real CSV or local sample) | Sample inspection (seed=42) | Pending first run | Loaded sample and checked schema, missing values, and class balance |
| 2026-11-27 | M2 / FinGraph | exp-001-rules-baseline | paysim_sample.csv (20k rows) | Full sample rule (seed=42) | Precision=0.0264, Recall=0.5638, PR-AUC=0.0122 | Flagged 2,006 alerts (53 TP, 1953 FP, 41 FN) |
| 2026-11-27 | M2 / FinGraph | exp-002-logreg-baseline | paysim_sample.csv (20k rows) | Time split 60/20/20 (seed=42) | Test PR-AUC=0.0313 (val-thr=0.9937, P=0.0000, R=0.0000) | Ranking improved over rules PR-AUC 0.0122; high val threshold missed test positives |
| 2026-11-27 | M2 / FinGraph | exp-003-lgbm-basic | paysim_sample.csv (20k rows) | Time split 60/20/20 (seed=42) | Test PR-AUC=0.0232, Precision@50=0.0200 (val-thr=0.0007, P=0.0135, R=0.0500) | Added SHAP explanations; scale_pos_weight kept raw probs small |
| 2026-11-27 | M2 / FinGraph | exp-004-lgbm-derived-feats | paysim_sample.csv (20k rows) | Time split 60/20/20 (seed=42) | Test PR-AUC=0.0188, Precision@50=0.0000 (val-thr=0.0003, P=0.0173, R=0.1500) | Recall rose to 0.1500 (3 TP) but PR-AUC dipped vs basic LightGBM (0.0232) |
| 2026-11-29 | M3 / Sentinel | exp-005-sentinel-iforest | sentinel_flows.csv (10k rows) | Full sample (seed=42) | Precision=1.0000, Recall=1.0000, PR-AUC=1.0000 | Clean synthetic separation across bytes_out, pkts_out, failed_logins |
| 2026-11-29 | M2 / FinGraph | exp-006-lgbm-graph-feats | paysim_sample.csv (20k rows) | Time split 60/20/20 (seed=42) | Test PR-AUC=0.0188, Precision@50=0.0000 (val-thr=0.0003, P=0.0173, R=0.1500) | Unchanged vs exp-004; sparse account overlap across time splits leaves most test entity counts at 0 |
