# Dataset Card: Sentinel Synthetic Network Flows

- **Dataset Name:** Sentinel Network Flow Telemetry (Synthetic)
- **Current File Used:** data/synthetic/sentinel_flows.csv (10,000 rows, 200 injected anomalies, seed=42)
- **Task:** Unsupervised network anomaly scoring (IsolationForest) to enrich transaction fraud alerts during cross-domain correlation
- **Features:** src_ip, dst_ip, ytes_out, pkts_out, ailed_logins, is_anomaly
- **Known Limitations & Ethics:**
  - Fully synthetic data generated with well-separated normal and anomalous distributions (PR-AUC = 1.0000 on baseline); real network traffic exhibits heavier overlap and concept drift
  - Cross-domain links between PaySim accounts and Sentinel IP flows are synthetic correlation stubs for workflow demonstration
  - Anomaly scores are advisory signals for analyst triage, not standalone proof of compromise
