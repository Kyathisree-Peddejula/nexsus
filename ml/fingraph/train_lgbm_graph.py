from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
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


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["balance_diff_orig"] = out["oldbalanceOrg"] - out["newbalanceOrig"]
    out["balance_diff_dest"] = out["newbalanceDest"] - out["oldbalanceDest"]
    out["amount_to_old_orig_ratio"] = out["amount"] / (out["oldbalanceOrg"].abs() + 1.0)
    return out


def add_graph_features(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Fit entity aggregates strictly on train_df to prevent leakage
    orig_stats = train_df.groupby("nameOrig")["amount"].agg(["count", "sum"])
    dest_stats = train_df.groupby("nameDest")["amount"].agg(["count", "sum"])

    orig_count_map = orig_stats["count"].to_dict()
    orig_sum_map = orig_stats["sum"].to_dict()
    dest_count_map = dest_stats["count"].to_dict()
    dest_sum_map = dest_stats["sum"].to_dict()

    out_splits = []
    for part in (train_df, val_df, test_df):
        p = part.copy()
        p["orig_tx_count"] = p["nameOrig"].map(orig_count_map).fillna(0.0).astype(float)
        p["orig_outflow_sum"] = p["nameOrig"].map(orig_sum_map).fillna(0.0).astype(float)
        p["dest_inflow_count"] = p["nameDest"].map(dest_count_map).fillna(0.0).astype(float)
        p["dest_inflow_sum"] = p["nameDest"].map(dest_sum_map).fillna(0.0).astype(float)
        out_splits.append(p)

    return out_splits[0], out_splits[1], out_splits[2]


def build_features(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tr_d = add_derived_features(train_df)
    va_d = add_derived_features(val_df)
    te_d = add_derived_features(test_df)

    tr, va, te = add_graph_features(tr_d, va_d, te_d)

    num_cols = [
        "step",
        "amount",
        "oldbalanceOrg",
        "newbalanceOrig",
        "oldbalanceDest",
        "newbalanceDest",
        "balance_diff_orig",
        "balance_diff_dest",
        "amount_to_old_orig_ratio",
        "orig_tx_count",
        "orig_outflow_sum",
        "dest_inflow_count",
        "dest_inflow_sum",
    ]
    cat_cols = ["type"]

    train_cat = pd.get_dummies(tr[cat_cols], columns=cat_cols, drop_first=False)
    val_cat = pd.get_dummies(va[cat_cols], columns=cat_cols, drop_first=False).reindex(
        columns=train_cat.columns, fill_value=0
    )
    test_cat = pd.get_dummies(te[cat_cols], columns=cat_cols, drop_first=False).reindex(
        columns=train_cat.columns, fill_value=0
    )

    X_train = pd.concat([tr[num_cols].astype(float).reset_index(drop=True), train_cat.reset_index(drop=True)], axis=1)
    X_val = pd.concat([va[num_cols].astype(float).reset_index(drop=True), val_cat.reset_index(drop=True)], axis=1)
    X_test = pd.concat([te[num_cols].astype(float).reset_index(drop=True), test_cat.reset_index(drop=True)], axis=1)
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

    print("=== FinGraph LightGBM + Graph Entity Features (Test Set) ===")
    print(f"Chosen val threshold : {best_thr:.4f}")
    print(f"Test Precision       : {precision_score(y_test, test_pred, zero_division=0):.4f}")
    print(f"Test Recall          : {recall_score(y_test, test_pred, zero_division=0):.4f}")
    print(f"Test PR-AUC          : {average_precision_score(y_test, test_probs):.4f}")
    print(f"Test Precision@50    : {precision_at_k(y_test, test_probs, k=50):.4f}")
    print("Test Confusion Matrix [TN, FP; FN, TP]:")
    print(confusion_matrix(y_test, test_pred))


if __name__ == "__main__":
    main()
