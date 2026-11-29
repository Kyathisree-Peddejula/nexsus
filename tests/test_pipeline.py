import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.fingraph.train_baseline import time_aware_split
from ml.fingraph.train_lgbm_features import add_derived_features


def test_time_aware_split_no_step_leakage() -> None:
    df = pd.DataFrame(
        {
            "step": [10, 2, 8, 4, 6, 1, 9, 3, 7, 5],
            "amount": [100.0] * 10,
            "isFraud": [0, 1, 0, 0, 1, 0, 0, 0, 1, 0],
        }
    )
    train_df, val_df, test_df = time_aware_split(df)

    assert len(train_df) == 6
    assert len(val_df) == 2
    assert len(test_df) == 2
    assert train_df["step"].max() <= val_df["step"].min()
    assert val_df["step"].max() <= test_df["step"].min()


def test_add_derived_features_math() -> None:
    df = pd.DataFrame(
        {
            "oldbalanceOrg": [500.0],
            "newbalanceOrig": [100.0],
            "oldbalanceDest": [200.0],
            "newbalanceDest": [600.0],
            "amount": [400.0],
        }
    )
    out = add_derived_features(df)

    assert out.loc[0, "balance_diff_orig"] == 400.0
    assert out.loc[0, "balance_diff_dest"] == 400.0
    assert abs(out.loc[0, "amount_to_old_orig_ratio"] - (400.0 / 501.0)) < 1e-9
