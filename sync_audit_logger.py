import csv
import hashlib
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MANIFEST_FILE = BASE_DIR / "sync_manifest.csv"
TRADES_CLEAN = BASE_DIR / "trades.csv"
TRADES_SPACED = BASE_DIR / "trades .csv"

TRACKED_FILES = [
    "daily_tracker.py",
    "analytics_test.py",
    "sector_drift_rebalancer.py",
    "signal_engine.py",
    "risk_stress_check.py",
    "walkforward_backtest.py",
    "marketplace_copilot.py",
    "sync_audit_logger.py",
    "trades.csv",
    "daily_history.csv",
    "rebalance_plan.csv",
    "signals_report.csv",
    "risk_stress_report.csv",
    "backtest_summary.csv",
    "inventory.csv",
    "negotiations_log.csv",
]
FIELDNAMES = [
    "uploaded_utc",
    "local_time",
    "timezone",
    "date_key",
    "file_count",
    "total_bytes",
    "batch_sha256",
    "missing_files",
    "notes",
]


def detect_local_tz() -> tuple[datetime, str]:
    now_local = datetime.now().astimezone()
    tz_name = now_local.tzname() or "LOCAL"
    offset = now_local.utcoffset()
    offset_hours = offset.total_seconds() / 3600.0 if offset else 0.0
    if offset_hours == 13.0:
        tz_name = "Pacific/Auckland (NZDT)"
    elif offset_hours == 8.0:
        tz_name = "Asia/Shanghai (CST/HKT)"
    return now_local, tz_name


def compute_batch_fingerprint(paths: list[Path]) -> tuple[int, str, list[str]]:
    hasher = hashlib.sha256()
    total_bytes = 0
    missing: list[str] = []

    for p in paths:
        if not p.exists():
            missing.append(p.name)
            continue
        data = p.read_bytes()
        total_bytes += len(data)
        hasher.update(p.name.encode("utf-8"))
        hasher.update(data)

    return total_bytes, hasher.hexdigest()[:12], missing


def main() -> None:
    now_local, tz_label = detect_local_tz()
    now_utc = datetime.now(timezone.utc)
    date_key = now_local.strftime("%Y-%m-%d")

    paths = [BASE_DIR / name for name in TRACKED_FILES]
    present_count = sum(1 for p in paths if p.exists())
    total_bytes, fingerprint, missing = compute_batch_fingerprint(paths)

    notes = []
    if TRADES_SPACED.exists() and not TRADES_CLEAN.exists():
        notes.append("missing trades.csv (only 'trades .csv' found)")
    elif TRADES_SPACED.exists():
        notes.append("duplicate 'trades .csv' present")
    if missing:
        notes.append(f"missing={','.join(missing[:4])}")

    row = {
        "uploaded_utc": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "local_time": now_local.strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": tz_label,
        "date_key": date_key,
        "file_count": str(present_count),
        "total_bytes": str(total_bytes),
        "batch_sha256": fingerprint,
        "missing_files": ";".join(missing),
        "notes": " | ".join(notes) if notes else "clean_batch",
    }

    file_exists = MANIFEST_FILE.exists()
    with MANIFEST_FILE.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)

    print(
        f"Logged upload audit -> {row['uploaded_utc']} | "
        f"Local: {row['local_time']} ({tz_label})"
    )
    print(
        f"Files present: {present_count}/{len(TRACKED_FILES)} | "
        f"Bytes: {total_bytes:,} | SHA: {fingerprint}"
    )
    if notes:
        print(f"Audit flags: {row['notes']}")


if __name__ == "__main__":
    main()