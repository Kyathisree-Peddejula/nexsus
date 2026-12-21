from __future__ import annotations
import argparse, json, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, confusion_matrix, recall_score, roc_curve
from sklearn.preprocessing import StandardScaler
from ml.sentinel.train_autoencoder import score_autoencoder, train_autoencoder

LEAKAGE_COLS = {'id','label','attack_cat','is_attack','srcip','dstip','sport','dsport'}

def clean_sentinel_df(df, label_col='is_attack'):
    deduped = df.drop_duplicates().copy()
    label_candidates = [label_col, 'is_anomaly', 'label', 'anomaly', 'attack', 'is_malicious', 'malicious', 'target']
    found = next((c for c in label_candidates if c in deduped.columns), None)
    if found is None:
        raise KeyError(f'No label column found in {list(deduped.columns)}')
    s = deduped[found]
    if s.dtype.kind in 'biuf':
        y = s.astype(int).to_numpy()
    else:
        y = (~s.astype(str).str.lower().isin({'0', 'false', 'normal', 'benign', 'ok'})).astype(int).to_numpy()
    feats = [c for c in deduped.select_dtypes(include=[np.number]).columns if c.lower() not in LEAKAGE_COLS]
    return deduped[feats].fillna(0.0).astype(float), y, feats

def recall_at_fpr(y_true, scores, target_fpr=0.05):
    if np.sum(y_true == 1) == 0 or np.sum(y_true == 0) == 0:
        return 0.0, 0.5
    fpr, tpr, thr = roc_curve(y_true, scores)
    idx = np.where(fpr <= target_fpr)[0]
    if len(idx) == 0:
        return 0.0, float(thr[-1]) if len(thr) else 0.5
    best = idx[int(np.argmax(tpr[idx]))]
    return float(tpr[best]), float(thr[best])

def eval_detector(name, y_test, scores_test, thr, train_sec):
    preds = (scores_test >= thr).astype(int)
    cm = confusion_matrix(y_test, preds, labels=[0, 1]).tolist()
    pr_auc = float(average_precision_score(y_test, scores_test)) if np.sum(y_test == 1) > 0 else 0.0
    return {
        'model': name,
        'val_threshold': round(float(thr), 6),
        'pr_auc': round(pr_auc, 6),
        'recall_at_fpr_0_05': round(recall_at_fpr(y_test, scores_test, 0.05)[0], 6),
        'recall_at_val_threshold': round(float(recall_score(y_test, preds, zero_division=0)), 6),
        'false_alert_count': int(cm[0][1]),
        'confusion_matrix_tn_fp_fn_tp': cm,
        'train_time_sec': round(float(train_sec), 4),
        'investigation_note': 'PR-AUC is 1.0; verify synthetic separation or leakage.' if abs(pr_auc - 1.0) < 1e-9 else None,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--synthetic-csv', default='data/synthetic/sentinel_flows.csv')
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--out', default='docs/evaluation/sentinel_eval.json')
    args = ap.parse_args()
    df = pd.read_csv(args.synthetic_csv)
    X, y, feats = clean_sentinel_df(df)
    n = len(X); tr_end = int(n * 0.6); va_end = int(n * 0.8)
    X_tr, y_tr = X.iloc[:tr_end], y[:tr_end]
    X_va, y_va = X.iloc[tr_end:va_end], y[tr_end:va_end]
    X_te, y_te = X.iloc[va_end:], y[va_end:]
    norm_mask = (y_tr == 0)
    scaler = StandardScaler()
    X_norm_s = scaler.fit_transform(X_tr.iloc[norm_mask])
    X_va_s, X_te_s = scaler.transform(X_va), scaler.transform(X_te)
    t0 = time.perf_counter()
    iso = IsolationForest(n_estimators=200, contamination='auto', random_state=args.seed).fit(X_norm_s)
    iso_sec = time.perf_counter() - t0
    iso_thr = recall_at_fpr(y_va, -iso.decision_function(X_va_s), 0.05)[1]
    iso_res = eval_detector('isolation_forest', y_te, -iso.decision_function(X_te_s), iso_thr, iso_sec)
    split = max(1, int(len(X_norm_s) * 0.85))
    ae, _, ae_sec = train_autoencoder(X_norm_s[:split], X_norm_s[split:] if split < len(X_norm_s) else X_norm_s, epochs=25, batch_size=64, seed=args.seed)
    ae_thr = recall_at_fpr(y_va, score_autoencoder(ae, X_va_s), 0.05)[1]
    ae_res = eval_detector('pytorch_autoencoder', y_te, score_autoencoder(ae, X_te_s), ae_thr, ae_sec)
    payload = {
        'model_name': 'sentinel_anomaly_comparison',
        'dataset_name': f'SYNTHETIC DEMO ({Path(args.synthetic_csv).name})',
        'is_synthetic': True,
        'data_honesty_badge': 'SYNTHETIC DEMO DATA',
        'split': 'time_ordered_60_20_20_synthetic_demo',
        'random_seed': args.seed,
        'dropped_leakage_columns': sorted(LEAKAGE_COLS),
        'features': feats,
        'row_counts': {'train_total': int(len(y_tr)), 'train_normal_only': int(np.sum(norm_mask)), 'val_rows': int(len(y_va)), 'test_rows': int(len(y_te)), 'test_attacks': int(np.sum(y_te == 1))},
        'models': [iso_res, ae_res],
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
    }
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    for m in payload['models']: print(m)
    print('Wrote', out)

if __name__ == '__main__':
    main()
