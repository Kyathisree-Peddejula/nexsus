import argparse
from pathlib import Path
import pandas as pd

ALLOWED_STATUSES = {"PENDING_REVIEW", "CONFIRMED_FRAUD", "FALSE_POSITIVE", "ESCALATED"}


def review_case(
    queue_csv: Path,
    case_id: str,
    status: str,
    analyst: str = "analyst-1",
    note: str = "",
) -> pd.DataFrame:
    status_clean = status.strip().upper()
    if status_clean not in ALLOWED_STATUSES:
        raise ValueError(f"Invalid status '{status}'. Choose from {sorted(ALLOWED_STATUSES)}.")

    df = pd.read_csv(queue_csv)
    if "reviewer" not in df.columns:
        df["reviewer"] = ""
    if "review_note" not in df.columns:
        df["review_note"] = ""

    mask = df["case_id"] == case_id
    if not mask.any():
        raise KeyError(f"Case ID '{case_id}' not found in {queue_csv}.")

    df.loc[mask, "hitl_status"] = status_clean
    df.loc[mask, "reviewer"] = analyst
    df.loc[mask, "review_note"] = note
    df.to_csv(queue_csv, index=False)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Update human-in-the-loop review status for a case.")
    parser.add_argument("--queue", type=Path, default=Path("data/processed/investigation_queue.csv"))
    parser.add_argument("--case-id", required=True, help="Target case ID, e.g., CASE-020")
    parser.add_argument("--status", required=True, choices=sorted(ALLOWED_STATUSES))
    parser.add_argument("--analyst", default="analyst-1")
    parser.add_argument("--note", default="")
    args = parser.parse_args()

    df = review_case(args.queue, args.case_id, args.status, args.analyst, args.note)
    updated = df[df["case_id"] == args.case_id][
        ["case_id", "combined_priority", "hitl_status", "reviewer", "review_note"]
    ]
    print("=== Updated HITL Case ===")
    print(updated.to_string(index=False))


if __name__ == "__main__":
    main()
