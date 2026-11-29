from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    precision_score,
    recall_score,
)
from sklearn.preprocessing import StandardScaler


def time_aware_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ordered = df.sort_values("step").reset_index(drop=True)
    n = len(ordered)
    train_end = int(n * 0.60)
    val_end = int(n * 0.80)
    return ordered.iloc[:train_end].copy(), ordered.iloc[train_end:val_end].copy(), ordered.iloc[val_end:].copy()


def build_basic_features(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    num_cols = ["step", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
    cat_cols = ["type"]

    train_cat = pd.get_dummies(train_df[cat_cols], columns=cat_cols, drop_first=False)
    val_cat = pd.get_dummies(val_df[cat_cols], columns=cat_cols, drop_first=False).reindex(
        columns=train_cat.columns, fill_value=0
    )
    test_cat = pd.get_dummies(test_df[cat_cols], columns=cat_cols, drop_first=False).reindex(
        columns=train_cat.columns, fill_value=0
    )

    scaler = StandardScaler()
    train_num = scaler.fit_transform(train_df[num_cols].astype(float))
    val_num = scaler.transform(val_df[num_cols].astype(float))
    test_num = scaler.transform(test_df[num_cols].astype(float))

    X_train = np.hstack([train_num, train_cat.to_numpy(dtype=float)])
    X_val = np.hstack([val_num, val_cat.to_numpy(dtype=float)])
    X_test = np.hstack([test_num, test_cat.to_numpy(dtype=float)])
    return X_train, X_val, X_test


def pick_best_threshold(y_val: np.ndarray, val_probs: np.ndarray) -> float:
    precisions, recalls, thresholds = precision_recall_curve(y_val, val_probs)
    if len(thresholds) == 0:
        return 0.5
    f1_scores = 2 * (precisions[:-1] * recalls[:-1]) / np.maximum(precisions[:-1] + recalls[:-1], 1e-12)
    best_idx = int(np.argmax(f1_scores))
    return float(thresholds[best_idx])


def main(csv_path: Path = Path("data/sample/paysim_sample.csv"), seed: int = 42) -> None:
    df = pd.read_csv(csv_path)
    train_df, val_df, test_df = time_aware_split(df)

    X_train, X_val, X_test = build_basic_features(train_df, val_df, test_df)
    y_train = train_df["isFraud"].to_numpy(dtype=int)
    y_val = val_df["isFraud"].to_numpy(dtype=int)
    y_test = test_df["isFraud"].to_numpy(dtype=int)

    clf = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)
    clf.fit(X_train, y_train)

    val_probs = clf.predict_proba(X_val)[:, 1]
    best_threshold = pick_best_threshold(y_val, val_probs)

    test_probs = clf.predict_proba(X_test)[:, 1]
    test_pred = (test_probs >= best_threshold).astype(int)

    test_precision = precision_score(y_test, test_pred, zero_division=0)
    test_recall = recall_score(y_test, test_pred, zero_division=0)
    test_pr_auc = average_precision_score(y_test, test_probs)
    test_cm = confusion_matrix(y_test, test_pred)

    print("=== FinGraph Logistic Regression Baseline (Test Set) ===")
    print(f"Split sizes (train/val/test): {len(y_train)} / {len(y_val)} / {len(y_test)}")
    print(f"Chosen val threshold        : {best_threshold:.4f}")
    print(f"Test Precision              : {test_precision:.4f}")
    print(f"Test Recall                 : {test_recall:.4f}")
    print(f"Test PR-AUC                 : {test_pr_auc:.4f}")
    print("Test Confusion Matrix [TN, FP; FN, TP]:")
    print(test_cm)


if __name__ == "__main__":
    main()
