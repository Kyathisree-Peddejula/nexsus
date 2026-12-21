from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    recall_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.fingraph.explain import EXPLANATION_CAVEAT, explain_predictions
from ml.fingraph.rules_baseline import score_rules_baseline

DROP_COLS = {"isFraud", "isFlaggedFraud", "nameOrig", "nameDest"}
ALLOWED_TYPES = ("TRANSFER", "CASH_OUT")

DATASET_CARD_NOTE = (
    "PaySim is a simulated mobile-money dataset. Filtering to TRANSFER and CASH_OUT "
    "is documented and removes types with zero fraud in PaySim. Balance-consistency "
    "features (errorBalanceOrig, errorBalanceDest) can reflect simulation artefacts "
    "and should be interpreted with caution."
)


def add_balance_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["errorBalanceOrig"] = (
        out["newbalanceOrig"].astype(float)
        + out["amount"].astype(float)
        - out["oldbalanceOrg"].astype(float)
    )
    out["errorBalanceDest"] = (
        out["oldbalanceDest"].astype(float)
        + out["amount"].astype(float)
        - out["newbalanceDest"].astype(float)
    )
    return out


def sample_keep_all_fraud(
    df: pd.DataFrame, max_rows: int | None, seed: int
) -> pd.DataFrame:
    if max_rows is None or len(df) <= max_rows:
        return df.copy()
    fraud_df = df[df["isFraud"] == 1]
    non_fraud_df = df[df["isFraud"] == 0]
    keep_non_fraud = max(0, max_rows - len(fraud_df))
    sampled_non_fraud = non_fraud_df.sample(
        n=min(keep_non_fraud, len(non_fraud_df)), random_state=seed
    )
    return pd.concat([fraud_df, sampled_non_fraud], ignore_index=True)


def time_aware_split_60_20_20(
    df: pd.DataFrame, time_col: str = "step"
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ordered = (
        df.sort_values([time_col]).reset_index(drop=True)
        if time_col in df.columns
        else df.reset_index(drop=True)
    )
    n = len(ordered)
    train_end = max(1, int(n * 0.60))
    val_end = max(train_end + 1, int(n * 0.80))
    val_end = min(val_end, max(train_end + 1, n - 1))
    return (
        ordered.iloc[:train_end].copy(),
        ordered.iloc[train_end:val_end].copy(),
        ordered.iloc[val_end:].copy(),
    )


def precision_at_k(y_true: np.ndarray, scores: np.ndarray, k: int) -> float:
    if len(y_true) == 0:
        return 0.0
    k_eff = min(k, len(y_true))
    order = np.argsort(-scores)[:k_eff]
    return float(np.mean(y_true[order]))


def recall_at_budget(y_true: np.ndarray, scores: np.ndarray, budget: int) -> float:
    total_pos = int(np.sum(y_true == 1))
    if total_pos == 0 or len(y_true) == 0:
        return 0.0
    b_eff = min(budget, len(y_true))
    order = np.argsort(-scores)[:b_eff]
    return float(np.sum(y_true[order] == 1) / total_pos)


def pick_val_threshold(y_val: np.ndarray, val_scores: np.ndarray) -> float:
    if np.sum(y_val == 1) == 0 or np.sum(y_val == 0) == 0:
        return 0.5
    precisions, recalls, thresholds = precision_recall_curve(y_val, val_scores)
    if len(thresholds) == 0:
        return 0.5
    f1 = (2 * precisions[:-1] * recalls[:-1]) / np.maximum(
        precisions[:-1] + recalls[:-1], 1e-12
    )
    best_idx = int(np.argmax(f1))
    return float(thresholds[best_idx])


def build_numeric_feature_matrix(
    train_df: pd.DataFrame, val_df: pd.DataFrame, test_df: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    tr = add_balance_features(train_df)
    va = add_balance_features(val_df)
    te = add_balance_features(test_df)

    cat_cols = [c for c in ("type",) if c in tr.columns]
    if cat_cols:
        tr_cat = pd.get_dummies(tr[cat_cols], columns=cat_cols, drop_first=False)
        va_cat = pd.get_dummies(va[cat_cols], columns=cat_cols, drop_first=False).reindex(
            columns=tr_cat.columns, fill_value=0
        )
        te_cat = pd.get_dummies(te[cat_cols], columns=cat_cols, drop_first=False).reindex(
            columns=tr_cat.columns, fill_value=0
        )
    else:
        tr_cat = va_cat = te_cat = pd.DataFrame(index=tr.index)

    num_cols = [
        c
        for c in tr.select_dtypes(include=[np.number]).columns
        if c not in DROP_COLS
    ]

    X_train = pd.concat(
        [tr[num_cols].astype(float).reset_index(drop=True), tr_cat.astype(float).reset_index(drop=True)],
        axis=1,
    ).fillna(0.0)
    X_val = pd.concat(
        [va[num_cols].astype(float).reset_index(drop=True), va_cat.astype(float).reset_index(drop=True)],
        axis=1,
    ).fillna(0.0)
    X_test = pd.concat(
        [te[num_cols].astype(float).reset_index(drop=True), te_cat.astype(float).reset_index(drop=True)],
        axis=1,
    ).fillna(0.0)

    return X_train, X_val, X_test, list(X_train.columns)


def eval_model_dict(
    name: str,
    y_test: np.ndarray,
    test_scores: np.ndarray,
    threshold: float,
    budget: int,
    train_sec: float,
) -> dict[str, Any]:
    preds = (test_scores >= threshold).astype(int)
    cm = confusion_matrix(y_test, preds, labels=[0, 1]).tolist()
    prevalence = float(np.mean(y_test)) if len(y_test) else 0.0
    return {
        "model": name,
        "threshold": round(float(threshold), 6),
        "prevalence_random_pr_auc": round(prevalence, 6),
        "pr_auc": round(float(average_precision_score(y_test, test_scores)), 6)
        if np.sum(y_test == 1) > 0
        else 0.0,
        "precision_at_50": round(precision_at_k(y_test, test_scores, 50), 6),
        "precision_at_100": round(precision_at_k(y_test, test_scores, 100), 6),
        "recall_at_budget": round(recall_at_budget(y_test, test_scores, budget), 6),
        "review_budget": int(budget),
        "recall_at_threshold": round(float(recall_score(y_test, preds, zero_division=0)), 6),
        "confusion_matrix_tn_fp_fn_tp": cm,
        "train_time_sec": round(float(train_sec), 4),
    }


def make_synthetic_paysim(n_rows: int = 12000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    types = rng.choice(
        ["PAYMENT", "TRANSFER", "CASH_OUT", "DEBIT", "CASH_IN"],
        size=n_rows,
        p=[0.30, 0.20, 0.25, 0.10, 0.15],
    )
    step = np.sort(rng.integers(1, 200, size=n_rows))
    amount = rng.lognormal(mean=10.0, sigma=1.2, size=n_rows)
    old_orig = rng.uniform(0, 500000, size=n_rows)
    old_dest = rng.uniform(0, 500000, size=n_rows)
    new_orig = np.maximum(0.0, old_orig - amount)
    new_dest = old_dest + amount
    is_fraud = np.zeros(n_rows, dtype=int)

    mask = np.isin(types, ["TRANSFER", "CASH_OUT"]) & (amount > 150000)
    fraud_idx = np.where(mask)[0]
    if len(fraud_idx) > 0:
        chosen = rng.choice(fraud_idx, size=min(len(fraud_idx), max(30, n_rows // 120)), replace=False)
        is_fraud[chosen] = 1
        new_orig[chosen] = old_orig[chosen]

    return pd.DataFrame(
        {
            "step": step,
            "type": types,
            "amount": amount,
            "nameOrig": [f"C{i}" for i in rng.integers(1, 5000, size=n_rows)],
            "oldbalanceOrg": old_orig,
            "newbalanceOrig": new_orig,
            "nameDest": [f"M{i}" for i in rng.integers(1, 5000, size=n_rows)],
            "oldbalanceDest": old_dest,
            "newbalanceDest": new_dest,
            "isFraud": is_fraud,
            "isFlaggedFraud": np.zeros(n_rows, dtype=int),
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=str, default="")
    parser.add_argument("--max-rows", type=int, default=250000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--out", type=str, default="docs/evaluation/fingraph_eval.json")
    args = parser.parse_args()

    if args.csv and Path(args.csv).exists():
        raw_df = pd.read_csv(args.csv)
        dataset_name = f"PaySim ({Path(args.csv).name})"
        is_synthetic = False
    else:
        raw_df = make_synthetic_paysim(seed=args.seed)
        dataset_name = "PaySim-like synthetic fallback (no local CSV supplied)"
        is_synthetic = True

    type_summary = (
        raw_df.groupby("type")["isFraud"].agg(["count", "sum"]).to_dict(orient="index")
        if "type" in raw_df.columns
        else {}
    )
    print("=== PaySim Type vs isFraud (Before Filter) ===")
    for k, v in type_summary.items():
        print(f"  {k}: rows={int(v['count'])}, fraud={int(v['sum'])}")

    filtered_df = (
        raw_df[raw_df["type"].isin(ALLOWED_TYPES)].copy()
        if "type" in raw_df.columns
        else raw_df.copy()
    )
    sampled_df = sample_keep_all_fraud(filtered_df, args.max_rows, args.seed)
    train_df, val_df, test_df = time_aware_split_60_20_20(sampled_df, "step")

    y_train = train_df["isFraud"].astype(int).to_numpy()
    y_val = val_df["isFraud"].astype(int).to_numpy()
    y_test = test_df["isFraud"].astype(int).to_numpy()

    print(
        f"Splits (train/val/test): {len(y_train)}/{len(y_val)}/{len(y_test)} | "
        f"fraud={int(y_train.sum())}/{int(y_val.sum())}/{int(y_test.sum())} | "
        f"test_prevalence={float(np.mean(y_test)):.6f}"
    )

    X_train, X_val, X_test, feature_cols = build_numeric_feature_matrix(
        train_df, val_df, test_df
    )

    t0 = time.perf_counter()
    rules_val = score_rules_baseline(val_df)
    rules_thr = pick_val_threshold(y_val, rules_val)
    rules_test = score_rules_baseline(test_df)
    rules_res = eval_model_dict(
        "rules_baseline", y_test, rules_test, rules_thr, args.budget, time.perf_counter() - t0
    )

    t0 = time.perf_counter()
    lr = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000, class_weight="balanced", random_state=args.seed),
    )
    lr.fit(X_train, y_train)
    lr_val = lr.predict_proba(X_val)[:, 1]
    lr_thr = pick_val_threshold(y_val, lr_val)
    lr_test = lr.predict_proba(X_test)[:, 1]
    lr_res = eval_model_dict(
        "logistic_regression", y_test, lr_test, lr_thr, args.budget, time.perf_counter() - t0
    )

    t0 = time.perf_counter()
    pos_n = max(int(np.sum(y_train == 1)), 1)
    neg_n = max(int(np.sum(y_train == 0)), 1)
    lgbm = LGBMClassifier(
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=31,
        subsample_for_bin=50000,
        scale_pos_weight=neg_n / pos_n,
        random_state=args.seed,
        verbose=-1,
    )
    lgbm.fit(X_train, y_train)
    lgbm_val = lgbm.predict_proba(X_val)[:, 1]
    lgbm_thr = pick_val_threshold(y_val, lgbm_val)
    lgbm_test = lgbm.predict_proba(X_test)[:, 1]
    lgbm_res = eval_model_dict(
        "lightgbm_fingraph", y_test, lgbm_test, lgbm_thr, args.budget, time.perf_counter() - t0
    )

    top_order = np.argsort(-lgbm_test)[: min(10, len(lgbm_test))]
    top_X = X_test.iloc[top_order]
    shap_records = explain_predictions(lgbm, top_X, top_k=5)
    for rec, idx in zip(shap_records, top_order):
        rec["test_row_index"] = int(idx)
        rec["score"] = round(float(lgbm_test[idx]), 6)
        rec["is_fraud_actual"] = int(y_test[idx])

    models = [rules_res, lr_res, lgbm_res]
    for m in models:
        print(
            f"{m['model']}: pr_auc={m['pr_auc']:.4f} "
            f"(prev={m['prevalence_random_pr_auc']:.4f}) "
            f"p@50={m['precision_at_50']:.4f} p@100={m['precision_at_100']:.4f} "
            f"rec@budget={m['recall_at_budget']:.4f} thr={m['threshold']:.4f} "
            f"cm={m['confusion_matrix_tn_fp_fn_tp']}"
        )

    payload = {
        "model_name": "fingraph_comparison",
        "dataset_name": dataset_name,
        "is_synthetic_or_sample": is_synthetic or (args.max_rows is not None and len(filtered_df) > args.max_rows),
        "documented_filter": {"allowed_types": list(ALLOWED_TYPES), "type_summary_before_filter": type_summary},
        "dropped_columns": sorted(DROP_COLS),
        "features": feature_cols,
        "dataset_card_note": DATASET_CARD_NOTE,
        "explanation_caveat": EXPLANATION_CAVEAT,
        "split": "time_aware_60_20_20_by_step",
        "random_seed": args.seed,
        "row_counts": {
            "raw_rows": int(len(raw_df)),
            "filtered_rows": int(len(filtered_df)),
            "sampled_rows": int(len(sampled_df)),
            "train_rows": int(len(y_train)),
            "val_rows": int(len(y_val)),
            "test_rows": int(len(y_test)),
            "train_fraud": int(np.sum(y_train == 1)),
            "val_fraud": int(np.sum(y_val == 1)),
            "test_fraud": int(np.sum(y_test == 1)),
        },
        "models": models,
        "top_test_shap_explanations": shap_records,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()