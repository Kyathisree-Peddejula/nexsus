import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.app.correlation.engine import correlate_events
from backend.app.schemas.event import EntityRef, SharedEvent


def generate_scenario_dataset(
    n_true_pairs: int = 10,
    n_decoys: int = 15,
    window_minutes: int = 60,
    seed: int = 42,
) -> tuple[list[SharedEvent], set[tuple[str, str]]]:
    rng = random.Random(seed)
    base_time = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
    events: list[SharedEvent] = []
    expected_pairs: set[tuple[str, str]] = set()

    for idx in range(n_true_pairs):
        t_start = base_time + timedelta(hours=idx * 3)
        offset_min = rng.randint(1, max(2, window_minutes - 5))
        dev_id = f"D-SYN-{idx + 1:03d}"
        e1_id = f"ev-true-{idx + 1:03d}-a"
        e2_id = f"ev-true-{idx + 1:03d}-b"

        events.append(
            SharedEvent(
                event_id=e1_id,
                domain="fraud",
                event_type="suspicious_transfer",
                event_time=t_start,
                entity_refs=[EntityRef(entity_type="device", canonical_value=dev_id, is_synthetic=True)],
                model_name="fingraph-lgb",
                model_version="v1",
                score=0.91,
                risk_level="high",
                evidence_refs=[f"txn-{idx + 1:04d}"],
                dataset_id="synthetic-scenario-v1",
            )
        )
        events.append(
            SharedEvent(
                event_id=e2_id,
                domain="network",
                event_type="anomalous_flow",
                event_time=t_start + timedelta(minutes=offset_min),
                entity_refs=[EntityRef(entity_type="device", canonical_value=dev_id, is_synthetic=True)],
                model_name="sentinel-ae",
                model_version="v1",
                score=0.86,
                risk_level="high",
                evidence_refs=[f"flow-{idx + 1:04d}"],
                dataset_id="synthetic-scenario-v1",
            )
        )
        pair = tuple(sorted((e1_id, e2_id)))
        expected_pairs.add(pair)

    for d_idx in range(n_decoys):
        t_decoy = base_time + timedelta(minutes=rng.randint(0, n_true_pairs * 180))
        events.append(
            SharedEvent(
                event_id=f"ev-decoy-{d_idx + 1:03d}-a",
                domain="fraud",
                event_type="high_amount_tx",
                event_time=t_decoy,
                entity_refs=[EntityRef(entity_type="device", canonical_value=f"D-DEC-A-{d_idx + 1:03d}", is_synthetic=True)],
                model_name="fingraph-lgb",
                model_version="v1",
                score=0.85,
                risk_level="high",
                evidence_refs=[f"dec-txn-{d_idx + 1:04d}"],
                dataset_id="synthetic-scenario-v1",
            )
        )
        events.append(
            SharedEvent(
                event_id=f"ev-decoy-{d_idx + 1:03d}-b",
                domain="network",
                event_type="port_scan",
                event_time=t_decoy + timedelta(minutes=rng.randint(1, 20)),
                entity_refs=[EntityRef(entity_type="device", canonical_value=f"D-DEC-B-{d_idx + 1:03d}", is_synthetic=True)],
                model_name="sentinel-if",
                model_version="v1",
                score=0.78,
                risk_level="medium",
                evidence_refs=[f"dec-flow-{d_idx + 1:04d}"],
                dataset_id="synthetic-scenario-v1",
            )
        )

    return events, expected_pairs


def score_correlation(predicted_cases: list[dict], expected_pairs: set[tuple[str, str]], total_possible_pairs: int) -> dict:
    pred_pairs: set[tuple[str, str]] = set()
    for case in predicted_cases:
        ids = sorted(case.get("incident_ids", []))
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                pred_pairs.add((ids[i], ids[j]))

    tp = len(pred_pairs & expected_pairs)
    fp = len(pred_pairs - expected_pairs)
    fn = len(expected_pairs - pred_pairs)
    non_linked_total = max(1, total_possible_pairs - len(expected_pairs))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    false_corr_rate = fp / non_linked_total

    return {
        "predicted_links": len(pred_pairs),
        "expected_links": len(expected_pairs),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_correlation_rate": round(false_corr_rate, 4),
    }


def run_ablation(window_minutes: int = 60, seed: int = 42) -> list[dict]:
    events, expected = generate_scenario_dataset(window_minutes=window_minutes, seed=seed)
    n = len(events)
    total_pairs = n * (n - 1) // 2

    no_corr = score_correlation([], expected, total_pairs)
    no_corr["mode"] = "baseline_no_correlation"

    entity_only_cases = correlate_events(events, window_minutes=10_000_000)
    entity_only = score_correlation(entity_only_cases, expected, total_pairs)
    entity_only["mode"] = "ablation_shared_entity_only"

    window_cases = correlate_events(events, window_minutes=window_minutes)
    window_res = score_correlation(window_cases, expected, total_pairs)
    window_res["mode"] = f"shared_entity_and_{window_minutes}m_window"

    return [no_corr, entity_only, window_res]


if __name__ == "__main__":
    summary = run_ablation()
    out_path = Path("data/processed/correlation_eval.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
