from pathlib import Path
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, precision_score, recall_score


def score_rules(df: pd.DataFrame, high_amount_threshold: float = 100000.0) -> pd.Series:
    """Simple transparent baseline rule: flag large TRANSFER or CASH_OUT transactions."""
    is_risky_type = df["type"].isin(["TRANSFER", "CASH_OUT"])
    is_large_amount = df["amount"] >= high_amount_threshold
    return (is_risky_type & is_large_amount).astype(int)


def run_rules_baseline(csv_path: Path = Path("data/sample/paysim_sample.csv")) -> None:
    df = pd.read_csv(csv_path)
    y_true = df["isFraud"].astype(int)
    y_pred = score_rules(df)

    # Use amount normalized by max as a simple continuous score for PR-AUC comparison
    raw_score = df["amount"] / df["amount"].max()

    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    pr_auc = average_precision_score(y_true, raw_score)
    cm = confusion_matrix(y_true, y_pred)

    print("=== FinGraph Rules Baseline Results ===")
    print(f"Rows evaluated : {len(df):,}")
    print(f"Flagged alerts : {int(y_pred.sum()):,}")
    print(f"Precision      : {precision:.4f}")
    print(f"Recall         : {recall:.4f}")
    print(f"PR-AUC         : {pr_auc:.4f}")
    print("Confusion Matrix [TN, FP; FN, TP]:")
    print(cm)


if __name__ == "__main__":
    run_rules_baseline()
