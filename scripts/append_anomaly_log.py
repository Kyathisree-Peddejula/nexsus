import json
from datetime import date
from pathlib import Path

comp_path = Path("data/processed/sentinel_anomaly_comparison.json")
log_path = Path("docs/evaluation/results_log.md")
log_path.parent.mkdir(parents=True, exist_ok=True)

if not log_path.exists():
    log_path.write_text(
        "# NEXSUS Experiment & Evaluation Results Log\n\n"
        "| Date | Component / Run | Dataset & Version | Split & Seed | Key Metrics / Notes |\n"
        "| --- | --- | --- | --- | --- |\n",
        encoding="utf-8",
    )

if comp_path.exists():
    rows = json.loads(comp_path.read_text(encoding="utf-8"))
    summary = "; ".join(
        f"{r['model']}: PR-AUC={r['pr_auc']}, Rec@FPR0.05={r['recall_at_fpr_0.05']}, "
        f"FP={r['false_alerts_at_val_thresh']}, t={r['train_time_sec']}s"
        for r in rows
    )
    with log_path.open("a", encoding="utf-8") as f:
        f.write(
            f"| {date.today().isoformat()} | Sentinel anomaly comparison | "
            f"Normal-train / mixed-test split | seed=42 (val q0.95) | {summary} |\n"
        )
    print("Logged:", summary)
else:
    print("Comparison file not found at", comp_path)
