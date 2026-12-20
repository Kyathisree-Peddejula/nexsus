import json
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.fingraph.explain import explain_predictions
from ml.fingraph.rules_baseline import score_rules_baseline

def precision_at_k(y_true: np.ndarray, scores: np.ndarray, k: int = 20) -> float:
    if len(y_true) == 0:
        return 0.0
    k_eff = min(k, len(y_true))
    top_idx = np.argsort(-scores)[:k_eff]
    return float(np.mean(y_true[top_idx]))

def evaluate_scores(name: str, y_true: np.ndarray, scores: np.ndarray, threshold: float = 0.5, k: int = 20) -> dict:
    preds = (scores >= threshold).astype(int)
    return {
        'model': name,
        'pr_auc': round(float(average_precision_score(y_true, scores)), 4) if np.sum(y_true) > 0 else 0.0,
        'precision_at_k': round(precision_at_k(y_true, scores, k=k), 4),
        'precision': round(float(precision_score(y_true, preds, zero_division=0)), 4),
        'recall': round(float(recall_score(y_true, preds, zero_division=0)), 4),
    }

def run_comparison(df: pd.DataFrame, target_col: str = 'isFraud', time_col: str = 'step', seed: int = 42, k: int = 20) -> dict:
    ordered = df.sort_values(time_col).reset_index(drop=True) if time_col in df.columns else df.reset_index(drop=True)
    split_idx = max(1, int(len(ordered) * 0.8))
    train_df = ordered.iloc[:split_idx].copy()
    test_df = ordered.iloc[split_idx:].copy()
    if test_df.empty:
        test_df = train_df.copy()

    feature_cols = [c for c in train_df.select_dtypes(include=[np.number]).columns if c != target_col]
    X_train = train_df[feature_cols].fillna(0.0)
    y_train = train_df[target_col].astype(int).to_numpy()
    X_test = test_df[feature_cols].fillna(0.0)
    y_test = test_df[target_col].astype(int).to_numpy()

    rules_scores = score_rules_baseline(test_df)
    results = [evaluate_scores('rules_baseline', y_test, rules_scores, threshold=0.5, k=k)]

    if len(np.unique(y_train)) > 1:
        lr_clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, class_weight='balanced', random_state=seed))
        lr_clf.fit(X_train, y_train)
        lr_scores = lr_clf.predict_proba(X_test)[:, 1]
        results.append(evaluate_scores('logistic_regression_baseline', y_test, lr_scores, threshold=0.5, k=k))

        lgb_clf = lgb.LGBMClassifier(n_estimators=100, learning_rate=0.05, random_state=seed, verbose=-1)
        lgb_clf.fit(X_train, y_train)
        lgb_scores = lgb_clf.predict_proba(X_test)[:, 1]
        results.append(evaluate_scores('lightgbm_fingraph', y_test, lgb_scores, threshold=0.5, k=k))
        sample_explanations = explain_predictions(lgb_clf, X_test.head(min(5, len(X_test))), top_k=5)
    else:
        sample_explanations = []

    return {'metrics': results, 'sample_explanations': sample_explanations}

if __name__ == '__main__':
    sample_data = pd.DataFrame({
        'step': np.arange(1, 51),
        'amount': np.linspace(100, 350000, 50),
        'oldbalanceOrg': np.linspace(500, 350000, 50),
        'newbalanceOrig': np.where(np.arange(50) % 7 == 0, 0.0, np.linspace(400, 100000, 50)),
        'isFraud': ((np.arange(50) % 7 == 0) & (np.arange(50) > 10)).astype(int),
    })
    out = run_comparison(sample_data)
    out_dir = Path('data/processed')
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'fingraph_baselines_shap.json').write_text(json.dumps(out, indent=2), encoding='utf-8')
    print(json.dumps(out['metrics'], indent=2))
