import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, recall_score
from sklearn.preprocessing import StandardScaler

from ml.sentinel.train_autoencoder import score_autoencoder, train_autoencoder

def recall_at_fixed_fpr(y_true: np.ndarray, scores: np.ndarray, target_fpr: float = 0.05) -> tuple[float, float]:
    normal_mask = (y_true == 0)
    if np.sum(normal_mask) == 0 or np.sum(y_true == 1) == 0:
        return 0.0, 0.0
    normal_scores = scores[normal_mask]
    thresh = float(np.quantile(normal_scores, 1.0 - target_fpr))
    preds = (scores >= thresh).astype(int)
    rec = float(recall_score(y_true, preds, zero_division=0))
    return round(rec, 4), round(thresh, 6)

def evaluate_anomaly_model(name: str, y_test: np.ndarray, scores: np.ndarray, threshold: float, train_sec: float, target_fpr: float = 0.05) -> dict:
    preds = (scores >= threshold).astype(int)
    rec_fpr, fpr_thresh = recall_at_fixed_fpr(y_test, scores, target_fpr=target_fpr)
    false_alerts = int(np.sum((preds == 1) & (y_test == 0)))
    return {
        'model': name,
        'pr_auc': round(float(average_precision_score(y_test, scores)), 4) if np.sum(y_test == 1) > 0 else 0.0,
        'recall_at_fpr_0.05': rec_fpr,
        'fpr_0.05_threshold': fpr_thresh,
        'val_threshold': round(float(threshold), 6),
        'false_alerts_at_val_thresh': false_alerts,
        'train_time_sec': round(float(train_sec), 4),
        'note': 'Anomaly scores flag deviations from learned normal baseline, not guaranteed zero-day proof.',
    }

def compare_detectors(normal_df: pd.DataFrame, test_df: pd.DataFrame, label_col: str = 'is_attack', seed: int = 42) -> list[dict]:
    feat_cols = [c for c in normal_df.select_dtypes(include=[np.number]).columns if c != label_col]
    X_norm_all = normal_df[feat_cols].fillna(0.0).to_numpy(dtype=float)
    split_idx = max(1, int(len(X_norm_all) * 0.8))
    X_norm_train = X_norm_all[:split_idx]
    X_norm_val = X_norm_all[split_idx:] if split_idx < len(X_norm_all) else X_norm_train

    scaler = StandardScaler()
    X_norm_train_s = scaler.fit_transform(X_norm_train)
    X_norm_val_s = scaler.transform(X_norm_val)

    X_test_s = scaler.transform(test_df[feat_cols].fillna(0.0).to_numpy(dtype=float))
    y_test = test_df[label_col].astype(int).to_numpy()

    t0 = time.perf_counter()
    iso = IsolationForest(n_estimators=100, contamination='auto', random_state=seed)
    iso.fit(X_norm_train_s)
    iso_train_sec = time.perf_counter() - t0
    iso_val_scores = -iso.decision_function(X_norm_val_s)
    iso_val_thresh = float(np.quantile(iso_val_scores, 0.95)) if len(iso_val_scores) > 0 else 0.0
    iso_test_scores = -iso.decision_function(X_test_s)

    ae_model, ae_val_thresh, ae_train_sec = train_autoencoder(X_norm_train_s, X_norm_val_s, epochs=35, batch_size=32, seed=seed)
    ae_test_scores = score_autoencoder(ae_model, X_test_s)

    return [
        evaluate_anomaly_model('isolation_forest', y_test, iso_test_scores, iso_val_thresh, iso_train_sec),
        evaluate_anomaly_model('pytorch_autoencoder', y_test, ae_test_scores, ae_val_thresh, ae_train_sec),
    ]

if __name__ == '__main__':
    rng = np.random.default_rng(42)
    n_norm = 200
    normal_df = pd.DataFrame({
        'pkt_rate': rng.normal(50.0, 8.0, n_norm),
        'byte_rate': rng.normal(4000.0, 600.0, n_norm),
        'flow_duration': rng.normal(1.2, 0.3, n_norm),
    })
    test_norm = pd.DataFrame({
        'pkt_rate': rng.normal(50.0, 8.0, 60),
        'byte_rate': rng.normal(4000.0, 600.0, 60),
        'flow_duration': rng.normal(1.2, 0.3, 60),
        'is_attack': np.zeros(60, dtype=int),
    })
    test_atk = pd.DataFrame({
        'pkt_rate': rng.normal(240.0, 35.0, 20),
        'byte_rate': rng.normal(25000.0, 4000.0, 20),
        'flow_duration': rng.normal(0.05, 0.02, 20),
        'is_attack': np.ones(20, dtype=int),
    })
    test_df = pd.concat([test_norm, test_atk], ignore_index=True)
    metrics = compare_detectors(normal_df, test_df)
    out_dir = Path('data/processed')
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'sentinel_anomaly_comparison.json').write_text(json.dumps(metrics, indent=2), encoding='utf-8')
    print(json.dumps(metrics, indent=2))
