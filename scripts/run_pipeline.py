import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.fingraph.train_lgbm_graph import main as run_fingraph_graph
from ml.sentinel.baseline_anomaly import main as run_sentinel_anomaly
from scripts.correlate_alerts import main as run_correlate_alerts


def main() -> None:
    print("=== [1/4] Running FinGraph LightGBM + Graph Features ===")
    run_fingraph_graph()

    print("\n=== [2/4] Running Sentinel Baseline Anomaly Model ===")
    run_sentinel_anomaly()

    print("\n=== [3/4] Correlating FinGraph + Sentinel Alerts ===")
    run_correlate_alerts()

    print("\n=== [4/4] Running Pytest Verification Suite ===")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(result.returncode)

    print("\n=== NEXSUS End-to-End Pipeline Complete ===")


if __name__ == "__main__":
    main()
