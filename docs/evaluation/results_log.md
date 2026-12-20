# NEXSUS Experiment & Evaluation Results Log

| Date | Component / Run | Dataset & Version | Split & Seed | Key Metrics / Notes |
| --- | --- | --- | --- | --- |
| 2026-12-05 | exp-006 FinGraph + Sentinel baseline | Existing prototype data | Fixed / logged | Initial end-to-end prototype baseline before v2.0 ablations |
| 2026-12-05 | Sentinel anomaly comparison | Normal-train / mixed-test split | seed=42 (val q0.95) | isolation_forest: PR-AUC=1.0, Rec@FPR0.05=1.0, FP=3, t=0.0721s; pytorch_autoencoder: PR-AUC=1.0, Rec@FPR0.05=1.0, FP=5, t=0.1247s |
