from ml.fingraph.evaluate_task1 import (
    DROP_COLS,
    build_numeric_feature_matrix,
    make_synthetic_paysim,
    time_aware_split_60_20_20,
)


def test_fingraph_split_no_overlap_and_fraud_present():
    df = make_synthetic_paysim(n_rows=12000, seed=42)
    filtered = df[df["type"].isin(("TRANSFER", "CASH_OUT"))].copy()
    train_df, val_df, test_df = time_aware_split_60_20_20(filtered, "step")

    assert len(train_df) > 0 and len(val_df) > 0 and len(test_df) > 0
    assert int(train_df["isFraud"].sum()) > 0
    assert int(val_df["isFraud"].sum()) > 0
    assert int(test_df["isFraud"].sum()) > 0

    assert set(train_df.index).isdisjoint(set(test_df.index))

    X_train, X_val, X_test, cols = build_numeric_feature_matrix(train_df, val_df, test_df)
    for leaked in DROP_COLS:
        assert leaked not in cols
    assert "errorBalanceOrig" in cols
    assert "errorBalanceDest" in cols
    assert len(X_train) == len(train_df)
    assert len(X_val) == len(val_df)
    assert len(X_test) == len(test_df)