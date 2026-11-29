from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    precision_score,
    recall_score,
)


def time_aware_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ordered = df.sort_values("step").reset_index(drop=True)
    n = len(ordered)
    train_end = int(n * 0.60)
    val_end = int(n * 0.80)
    return ordered.iloc[:train_end].copy(), ordered.iloc[train_end:val_end].copy(), ordered.iloc[val_end:].copy()


def build_features(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    num_cols = ["step", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
    cat_cols = ["type"]

    train_cat = pd.get_dummies(train_df[cat_cols], columns=cat_cols, drop_first=False)
    val_cat = pd.get_dummies(val_df[cat_cols], columns=cat_cols, drop_first=False).reindex(
        columns=train_cat.columns, fill_value=0
    )
    test_cat = pd.get_dummies(test_df[cat_cols], columns=cat_cols, drop_first=False).reindex(
        columns=train_cat.columns, fill_value=0
    )

    X_train = pd.concat([train_df[num_cols].astype(float).reset_index(drop=True), train_cat.reset_index(drop=True)], axis=1)
    X_val = pd.concat([val_df[num_cols].astype(float).reset_index(drop=True), val_cat.reset_index(drop=True)], axis=1)
    X_test = pd.concat([test_df[num_cols].astype(float).reset_index(drop=True), test_cat.reset_index(drop=True)], axis=1)
    return X_train, X_val, X_test


def precision_at_k(y_true: np.ndarray, scores: np.ndarray, k: int = 50) -> float:
    k_eff = min(k, len(scores))
    top_idx = np.argsort(scores)[::-1][:k_eff]
    return float(np.mean(y_true[top_idx])) if k_eff > 0 else 0.0


def pick_threshold(y_val: np.ndarray, val_probs: np.ndarray) -> float:
    precisions, recalls, thresholds = precision_recall_curve(y_val, val_probs)
    if len(thresholds) == 0:
        return 0.5
    f1_scores = 2 * (precisions[:-1] * recalls[:-1]) / np.maximum(precisions[:-1] + recalls[:-1], 1e-12)
    return float(thresholds[int(np.argmax(f1_scores))])


def main(csv_path: Path = Path("data/sample/paysim_sample.csv"), seed: int = 42) -> None:
    df = pd.read_csv(csv_path)
    train_df, val_df, test_df = time_aware_split(df)
    X_train, X_val, X_test = build_features(train_df, val_df, test_df)

    y_train = train_df["isFraud"].to_numpy(dtype=int)
    y_val = val_df["isFraud"].to_numpy(dtype=int)
    y_test = test_df["isFraud"].to_numpy(dtype=int)

    pos_count = max(int(y_train.sum()), 1)
    neg_count = max(int((y_train == 0).sum()), 1)
    scale_pos_weight = neg_count / pos_count

    model = lgb.LGBMClassifier(
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=31,
        scale_pos_weight=scale_pos_weight,
        random_state=seed,
        verbose=-1,
    )
    model.fit(X_train, y_train)

    val_probs = model.predict_proba(X_val)[:, 1]
    best_thr = pick_threshold(y_val, val_probs)

    test_probs = model.predict_proba(X_test)[:, 1]
    test_pred = (test_probs >= best_thr).astype(int)

    print("=== FinGraph LightGBM Results (Test Set) ===")
    print(f"Chosen val threshold : {best_thr:.4f}")
    print(f"Test Precision       : {precision_score(y_test, test_pred, zero_division=0):.4f}")
    print(f"Test Recall          : {recall_score(y_test, test_pred, zero_division=0):.4f}")
    print(f"Test PR-AUC          : {average_precision_score(y_test, test_probs):.4f}")
    print(f"Test Precision@50    : {precision_at_k(y_test, test_probs, k=50):.4f}")
    print("Test Confusion Matrix [TN, FP; FN, TP]:")
    print(confusion_matrix(y_test, test_pred))

    # SHAP explanation for the highest-risk transaction in test set
    top_idx = int(np.argmax(test_probs))
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_test.iloc[[top_idx]])
    row_shap = shap_values[1][0] if isinstance(shap_values, list) else shap_values[0]

    contrib = sorted(
        zip(X_test.columns, X_test.iloc[top_idx].tolist(), row_shap.tolist()),
        key=lambda item: abs(item[2]),
        reverse=True,
    )[:5]

    print(f"\n=== Top 5 SHAP Features for Highest-Score Test Row #{top_idx} (score={test_probs[top_idx]:.4f}) ===")
    for feat, val, sv in contrib:
        direction = "increases_score" if sv >= 0 else "decreases_score"
        print(f"- {feat}: value={val}, shap={sv:+.4f} ({direction})")


if __name__ == "__main__":
    main()
