import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PIPELINE = [
    "daily_tracker.py",
    "analytics_test.py",
    "sector_drift_rebalancer.py",
    "signal_engine.py",
    "risk_stress_check.py",
    "walkforward_backtest.py",
    "sync_audit_logger.py",
]


def main() -> None:
    print(f"=== Full Portfolio Pipeline Update ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')}) ===\n")

    trades_clean = BASE_DIR / "trades.csv"
    trades_spaced = BASE_DIR / "trades .csv"
    if not trades_clean.exists() and trades_spaced.exists():
        print("[NOTE] 'trades .csv' found without 'trades.csv' — export clean trades.csv from trades.numbers.\n")

    results = []
    for script in PIPELINE:
        script_path = BASE_DIR / script
        if not script_path.exists():
            print(f"[SKIP] {script} (not found)")
            results.append((script, "MISSING"))
            continue

        print(f"--- Running {script} ---")
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
        )
        if proc.stdout.strip():
            print(proc.stdout.strip())
        if proc.stderr.strip():
            print(f"[STDERR] {proc.stderr.strip()}")

        status = "OK" if proc.returncode == 0 else f"FAIL ({proc.returncode})"
        results.append((script, status))
        print()

    print("=== Pipeline Summary ===")
    for script, status in results:
        print(f"  {script:<28} : {status}")

    print("\nReady to upload to GitHub (skip 'trades .csv' and '.numbers' files).")


if __name__ == "__main__":
    main()