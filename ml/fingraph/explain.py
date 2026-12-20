from typing import Any
import numpy as np
import pandas as pd
import shap

EXPLANATION_CAVEAT = 'SHAP reflects model feature contributions relative to baseline, not causal proof of fraud.'

def explain_predictions(model: Any, X: pd.DataFrame, top_k: int = 5) -> list[dict[str, Any]]:
    if X.empty:
        return []
    explainer = shap.TreeExplainer(model)
    shap_vals = explainer.shap_values(X)
    if isinstance(shap_vals, list):
        vals = np.asarray(shap_vals[1] if len(shap_vals) > 1 else shap_vals[0], dtype=float)
    else:
        arr = np.asarray(shap_vals, dtype=float)
        vals = arr[:, :, 1] if arr.ndim == 3 else arr

    explanations: list[dict[str, Any]] = []
    feature_names = list(X.columns)
    for row_idx in range(len(X)):
        row_shap = vals[row_idx]
        order = np.argsort(-np.abs(row_shap))[:top_k]
        top_features = []
        for feat_idx in order:
            sv = float(row_shap[feat_idx])
            fname = feature_names[feat_idx]
            fval = X.iloc[row_idx, feat_idx]
            top_features.append({
                'feature': fname,
                'value': None if pd.isna(fval) else (float(fval) if isinstance(fval, (int, float, np.number)) else str(fval)),
                'shap_value': round(sv, 6),
                'direction': 'increases_risk' if sv > 0 else ('decreases_risk' if sv < 0 else 'neutral'),
            })
        explanations.append({
            'top_features': top_features,
            'caveat': EXPLANATION_CAVEAT,
        })
    return explanations
