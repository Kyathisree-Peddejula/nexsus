from pathlib import Path
import numpy as np
import pandas as pd


def create_fallback_sample(out_csv: Path, n_rows: int = 20000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    tx_types = ["PAYMENT", "TRANSFER", "CASH_OUT", "DEBIT", "CASH_IN"]
    probs = [0.34, 0.08, 0.35, 0.01, 0.22]

    step = rng.integers(1, 745, size=n_rows)
    tx_type = rng.choice(tx_types, size=n_rows, p=probs)
    amount = np.round(rng.lognormal(mean=10.5, sigma=1.4, size=n_rows), 2)
    old_org = np.round(rng.exponential(scale=120000, size=n_rows), 2)
    new_org = np.maximum(0.0, np.round(old_org - amount, 2))
    old_dest = np.round(rng.exponential(scale=150000, size=n_rows), 2)
    new_dest = np.round(old_dest + amount, 2)

    orig_ids = [f"C{rng.integers(100000000, 999999999)}" for _ in range(n_rows)]
    dest_ids = [
        f"M{rng.integers(100000000, 999999999)}" if t == "PAYMENT" else f"C{rng.integers(100000000, 999999999)}"
        for t in tx_type
    ]

    fraud_eligible = np.isin(tx_type, ["TRANSFER", "CASH_OUT"]) & (amount > 50000)
    is_fraud = np.where(fraud_eligible & (rng.random(n_rows) < 0.025), 1, 0)
    is_flagged_fraud = np.where((tx_type == "TRANSFER") & (amount > 200000), 1, 0)

    df = pd.DataFrame(
        {
            "step": step,
            "type": tx_type,
            "amount": amount,
            "nameOrig": orig_ids,
            "oldbalanceOrg": old_org,
            "newbalanceOrig": new_org,
            "nameDest": dest_ids,
            "oldbalanceDest": old_dest,
            "newbalanceDest": new_dest,
            "isFraud": is_fraud,
            "isFlaggedFraud": is_flagged_fraud,
        }
    )
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False)
    return df


def run_eda(sample_rows: int = 20000, seed: int = 42) -> None:
    sample_path = Path("data/sample/paysim_sample.csv")
    report_path = Path("docs/evaluation/paysim_eda_summary.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)

    if sample_path.exists():
        df = pd.read_csv(sample_path)
        source_note = f"Loaded existing sample {sample_path} ({len(df):,} rows)"
    else:
        df = create_fallback_sample(sample_path, n_rows=sample_rows, seed=seed)
        source_note = (
            f"Generated local placeholder sample ({sample_path}, {len(df):,} rows). "
            "Replace with real PaySim rows once downloaded."
        )

    missing_total = int(df.isnull().sum().sum())
    dup_count = int(df.duplicated().sum())
    fraud_count = int(df["isFraud"].sum())
    fraud_rate = float(df["isFraud"].mean() * 100)

    by_type = (
        df.groupby("type", dropna=False)
        .agg(count=("amount", "count"), fraud_count=("isFraud", "sum"), mean_amount=("amount", "mean"))
        .reset_index()
    )

    lines = [
        "# PaySim Exploratory Data Analysis (One-Page Summary)",
        "",
        f"- **Source:** {source_note}",
        f"- **Rows & Columns:** {df.shape[0]:,} rows × {df.shape[1]} columns",
        f"- **Step range:** {df['step'].min()} to {df['step'].max()}",
        f"- **Missing values:** {missing_total}",
        f"- **Duplicate rows:** {dup_count}",
        f"- **Fraud count & rate:** {fraud_count:,} / {len(df):,} ({fraud_rate:.3f}%)",
        "",
        "## Breakdown by Transaction Type",
        "",
        "| Type | Rows | Fraud Count | Mean Amount |",
        "|---|---:|---:|---:|",
    ]
    for _, row in by_type.iterrows():
        lines.append(
            f"| {row['type']} | {int(row['count']):,} | {int(row['fraud_count']):,} | {row['mean_amount']:,.2f} |"
        )

    lines.extend(
        [
            "",
            "## Key Takeaways Before Modelling",
            "",
            "- Fraud is heavily imbalanced, so accuracy alone is not enough.",
            "- Use time-aware splits (step) rather than random shuffling.",
            "- Next step: write the PaySim dataset card and build FinGraph baselines.",
        ]
    )

    report_path.write_text("\n".join(lines), encoding="utf-8")
    print("EDA complete! Summary written to:", report_path)
    print(f"Rows: {len(df):,} | Fraud rows: {fraud_count:,} ({fraud_rate:.3f}%)")


if __name__ == "__main__":
    run_eda()
