# PaySim Exploratory Data Analysis (One-Page Summary)

- **Source:** Generated local placeholder sample (data\sample\paysim_sample.csv, 20,000 rows). Replace with real PaySim rows once downloaded.
- **Rows & Columns:** 20,000 rows × 11 columns
- **Step range:** 1 to 744
- **Missing values:** 0
- **Duplicate rows:** 0
- **Fraud count & rate:** 94 / 20,000 (0.470%)

## Breakdown by Transaction Type

| Type | Rows | Fraud Count | Mean Amount |
|---|---:|---:|---:|
| CASH_IN | 4,465 | 0 | 100,891.69 |
| CASH_OUT | 6,991 | 73 | 93,409.31 |
| DEBIT | 226 | 0 | 86,147.97 |
| PAYMENT | 6,776 | 0 | 100,196.07 |
| TRANSFER | 1,542 | 21 | 92,921.96 |

## Key Takeaways Before Modelling

- Fraud is heavily imbalanced, so accuracy alone is not enough.
- Use time-aware splits (step) rather than random shuffling.
- Next step: write the PaySim dataset card and build FinGraph baselines.