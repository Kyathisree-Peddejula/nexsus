from __future__ import annotations
import json
from pathlib import Path

def main() -> None:
    out_dir = Path("data")
    out_dir.mkdir(parents=True, exist_ok=True)
    demo_cases = {
        "CASE-001": {
            "case_id": "CASE-001",
            "title": "Synthetic payment + flow correlation (DEMO)",
            "incident_ids": ["INC-001", "INC-002"],
            "entities": [
                {"entity": "198.51.100.42", "type": "ip", "synthetic": True},
                {"entity": "ACCT-9001", "type": "account", "synthetic": False},
            ],
        }
    }
    (out_dir / "demo_cases.json").write_text(json.dumps(demo_cases, indent=2), encoding="utf-8")
    print(f"Seeded {len(demo_cases)} synthetic demo case(s) into {out_dir / 'demo_cases.json'}")

if __name__ == "__main__":
    main()
