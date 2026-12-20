import numpy as np
import pandas as pd

def score_rules_baseline(df: pd.DataFrame, high_amount_threshold: float = 200000.0) -> np.ndarray:
    amount = pd.to_numeric(df['amount'], errors='coerce').fillna(0.0) if 'amount' in df.columns else pd.Series(0.0, index=df.index)
    old_orig = pd.to_numeric(df['oldbalanceOrg'], errors='coerce') if 'oldbalanceOrg' in df.columns else pd.Series(np.nan, index=df.index)
    new_orig = pd.to_numeric(df['newbalanceOrig'], errors='coerce') if 'newbalanceOrig' in df.columns else pd.Series(np.nan, index=df.index)
    tx_type = df['type'].astype(str).str.upper() if 'type' in df.columns else pd.Series('', index=df.index)

    high_amt_flag = (amount >= high_amount_threshold).astype(float)
    drained_flag = ((old_orig > 0) & (new_orig <= 1e-6)).astype(float)
    risky_type_flag = tx_type.isin(['TRANSFER', 'CASH_OUT']).astype(float)

    raw_score = 0.45 * high_amt_flag + 0.40 * drained_flag + 0.15 * risky_type_flag
    return np.clip(raw_score, 0.0, 1.0).to_numpy(dtype=float)
