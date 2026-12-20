# NEXSUS v2.0 — Unified AI Fraud & Cyber Threat Intelligence Platform

NEXSUS is an end-to-end investigation platform prototype that detects suspicious financial transactions (**FinGraph**) and network anomalies/attacks (**Sentinel**), correlates related alerts into investigation cases via documented entity rules (**NetworkX**), and assists a human analyst with a bounded, evidence-cited **LangGraph** investigator behind a deterministic policy layer.

> **Core Principle:** ML models produce detection scores; graph and correlation logic connect evidence; the LLM explains retrieved evidence. The LLM does not invent detections, calculate risk scores, or execute sensitive actions.

## Datasets & Synthetic Disclosure
- **Fraud:** PaySim (first baseline), IEEE-CIS Fraud Detection (optional second experiment).
- **Network:** UNSW-NB15 (first baseline), CICIDS2017 (optional second experiment).
- **Synthetic Cross-Domain Links:** Public fraud and network datasets do **not** share real identities. Cross-domain links in the demo (such as `device: DEV-77`) are synthetic, explicitly tagged `is_synthetic: true`, and are not proof of real-world wrongdoing.

## Local Run
1. Backend: `python -m uvicorn backend.app.api.main:app --reload --host 127.0.0.1 --port 8000`
2. Frontend: `cd frontend && npm run dev`
3. Open `http://localhost:5173/`

## Security, Ethics & Limitations
- Not a production banking, identity, or intrusion-prevention system.
- High-impact actions (such as `block_ip`) are blocked outside the LLM by the policy layer.
- Risk scores are prioritization signals, not calibrated probabilities unless tested.
- SHAP describes model behavior, not causal truth.

## Docker & PostgreSQL (Optional)
- `docker-compose.yml`, `Dockerfile.backend`, and `frontend/Dockerfile` are included for containerized deployment (`postgres` + `backend` + `frontend`).
- Local development uses SQLite (`data/nexsus.db`) by default; Docker was not installed on the development workstation at the time of the final commit.
