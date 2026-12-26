import csv
from pathlib import Path

try:
    import yfinance as yf
except ImportError:
    yf = None

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "daily_history.csv"
TRADES_CLEAN = BASE_DIR / "trades.csv"
TRADES_SPACED = BASE_DIR / "trades .csv"
OUTPUT_FILE = BASE_DIR / "rebalance_plan.csv"

TARGETS = {
    "VOO": {"role": "US Core", "target_wt": 0.40},
    "VT": {"role": "Global Core", "target_wt": 0.30},
    "NVDA": {"role": "AI/Semis Tilt", "target_wt": 0.15},
    "GOOGL": {"role": "Quality Tech Tilt", "target_wt": 0.15},
}
TICKERS = list(TARGETS.keys())
FALLBACK_PRICES = {
    "VOO": 680.68,
    "VT": 150.92,
    "NVDA": 141.83,
    "GOOGL": 292.91,
}
DRIFT_THRESHOLD_PCT = 5.0
FIELDNAMES = [
    "date",
    "ticker",
    "role",
    "current_wt",
    "invested_wt",
    "target_wt",
    "drift_pct",
    "action",
    "est_shares",
    "est_dollars",
]


def parse_float(value: str | None, default: float = 0.0) -> float:
    if value is None:
        return default
    cleaned = value.replace("$", "").replace(",", "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def load_latest_history() -> dict[str, str]:
    if not HISTORY_FILE.exists():
        return {}
    with HISTORY_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {}
    rows.sort(key=lambda r: (r.get("date") or "").strip())
    return rows[-1]


def fetch_prices(tickers: list[str]) -> dict[str, float]:
    prices = dict(FALLBACK_PRICES)
    if yf is None:
        return prices
    try:
        data = yf.download(
            tickers,
            period="5d",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        if data is not None and not data.empty:
            close = data["Close"] if "Close" in data else data
            for t in tickers:
                if hasattr(close, "columns") and t in close.columns:
                    series = close[t].dropna()
                    if not series.empty:
                        prices[t] = float(series.iloc[-1])
    except Exception:
        pass
    return prices


def build_rebalance_plan() -> list[dict[str, str]]:
    latest = load_latest_history()
    if not latest:
        print("Warning: daily_history.csv is empty; run daily_tracker.py first.")
        return []

    if not TRADES_CLEAN.exists() and TRADES_SPACED.exists():
        print("Warning: 'trades .csv' found without 'trades.csv' — export trades.csv for accurate fills.")

    run_date = (latest.get("date") or "").strip()
    account_value = parse_float(latest.get("account_value"), default=100_000.0)
    cash = parse_float(latest.get("cash"), default=account_value)
    invested_value = max(account_value - cash, 0.0)
    prices = fetch_prices(TICKERS)

    shares = {t: parse_float(latest.get(f"{t}_sh"), default=0.0) for t in TICKERS}
   

    plan_rows: list[dict[str, str]] = []
    print(f"=== Sector Drift Rebalance Plan ({run_date}) ===")
    print(
        f"Account: ${account_value:,.2f} | Cash: ${cash:,.2f} | "
        f"Invested: ${invested_value:,.2f}\n"
    )

    for ticker in TICKERS:
        meta = TARGETS[ticker]
        target_wt = meta["target_wt"]
        price = prices[ticker]
        val = shares[ticker] * price

        current_wt = (val / account_value) if account_value > 0 else 0.0
        invested_wt = (val / invested_value) if invested_value > 0 else 0.0
        drift_pct = (current_wt - target_wt) * 100.0

        target_dollars = account_value * target_wt
        delta_dollars = target_dollars - val

        if abs(drift_pct) < DRIFT_THRESHOLD_PCT:
            action = "HOLD"
            est_dollars = 0.0
            est_shares = 0.0
        elif delta_dollars > 0:
            action = "BUY"
            est_dollars = delta_dollars
            est_shares = (delta_dollars / price) if price > 0 else 0.0
        else:
            action = "SELL"
            est_dollars = delta_dollars
            est_shares = (delta_dollars / price) if price > 0 else 0.0

        row = {
            "date": run_date,
            "ticker": ticker,
            "role": meta["role"],
            "current_wt": f"{current_wt:.4f}",
            "invested_wt": f"{invested_wt:.4f}",
            "target_wt": f"{target_wt:.4f}",
            "drift_pct": f"{drift_pct:+.2f}",
            "action": action,
            "est_shares": f"{est_shares:+.4f}",
            "est_dollars": f"{est_dollars:+.2f}",
        }
        plan_rows.append(row)

        print(
            f"  {ticker:<6} | cur {current_wt*100:>5.1f}% | inv {invested_wt*100:>5.1f}% | "
            f"tgt {target_wt*100:>5.1f}% | drift {drift_pct:>+6.2f}% | "
            f"{action:<4} {est_shares:>+8.4f} sh (${est_dollars:>+9.2f})"
        )

    with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(plan_rows)

    print(f"\nSaved {OUTPUT_FILE}")
    return plan_rows


if __name__ == "__main__":
    build_rebalance_plan()