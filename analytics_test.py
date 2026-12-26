import csv
import math
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "daily_history.csv"
TRADES_CLEAN = BASE_DIR / "trades.csv"
TRADES_SPACED = BASE_DIR / "trades .csv"
NEG_LOG_FILE = BASE_DIR / "negotiations_log.csv"
TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]


def parse_float(value: str | None, default: float = 0.0) -> float:
    if value is None:
        return default
    cleaned = value.replace("NZ$", "").replace("$", "").replace(",", "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def load_history(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: (r.get("date") or "").strip())
    return rows


def compute_portfolio_metrics(rows: list[dict[str, str]]) -> dict:
    if not rows:
        return {"days": 0}

    values = []
    for r in rows:
        val = parse_float(r.get("account_value"), default=-1.0)
        if val > 0:
            values.append(val)

    if not values:
        return {"days": 0}

    returns = [
        (values[i] - values[i - 1]) / values[i - 1]
        for i in range(1, len(values))
        if values[i - 1] > 0
    ]

    start_v = values[0]
    end_v = values[-1]
    total_ret_pct = ((end_v - start_v) / start_v * 100.0) if start_v > 0 else 0.0

    peak = values[0]
    max_dd_pct = 0.0
    for v in values:
        if v > peak:
            peak = v
        if peak > 0:
            dd = (peak - v) / peak * 100.0
            if dd > max_dd_pct:
                max_dd_pct = dd

    vol_pct = 0.0
    sharpe = 0.0
    if len(returns) >= 2:
        mean_r = sum(returns) / len(returns)
        var_r = sum((x - mean_r) ** 2 for x in returns) / (len(returns) - 1)
        std_r = math.sqrt(var_r)
        vol_pct = std_r * math.sqrt(252) * 100.0
        if std_r > 0:
            sharpe = (mean_r / std_r) * math.sqrt(252)

    latest = rows[-1]
    shares = {t: parse_float(latest.get(f"{t}_sh"), default=0.0) for t in TICKERS}

    return {
        "days": len(values),
        "start_date": (rows[0].get("date") or "").strip(),
        "end_date": (latest.get("date") or "").strip(),
        "start_value": start_v,
        "end_value": end_v,
        "total_ret_pct": total_ret_pct,
        "max_dd_pct": max_dd_pct,
        "ann_vol_pct": vol_pct,
        "sharpe_rf0": sharpe,
        "shares": shares,
    }


def compute_negotiation_metrics(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None

    decisions: dict[str, int] = {}
    offers = []
    for r in rows:
        dec = (r.get("decision") or "unknown").strip()
        decisions[dec] = decisions.get(dec, 0) + 1
        raw_offer = (r.get("buyer_offer_nzd") or "").strip()
        if raw_offer:
            offer = parse_float(raw_offer, default=-1.0)
            if offer >= 0:
                offers.append(offer)

    return {
        "events": len(rows),
        "avg_offer_nzd": (sum(offers) / len(offers)) if offers else 0.0,
        "decisions": decisions,
    }


def main() -> None:
    print("=== Portfolio Analytics Summary ===")
    if not TRADES_CLEAN.exists() and TRADES_SPACED.exists():
        print("Warning: 'trades .csv' found without 'trades.csv' — export trades.csv first.")
    elif TRADES_CLEAN.exists() and TRADES_SPACED.exists():
        print("Warning: duplicate 'trades .csv' still exists alongside trades.csv.")

    history_rows = load_history(HISTORY_FILE)
    metrics = compute_portfolio_metrics(history_rows)

    if metrics.get("days", 0) == 0:
        print("No valid rows in daily_history.csv yet. Run daily_tracker.py first.")
    else:
        print(f"Window       : {metrics['start_date']} -> {metrics['end_date']} ({metrics['days']} pts)")
        print(
            f"Account      : ${metrics['start_value']:,.2f} -> ${metrics['end_value']:,.2f} "
            f"({metrics['total_ret_pct']:+.2f}%)"
        )
        print(f"Max Drawdown : {metrics['max_dd_pct']:.2f}%")
        print(f"Ann. Vol     : {metrics['ann_vol_pct']:.2f}% | Sharpe (rf=0): {metrics['sharpe_rf0']:.2f}")
        sh_str = ", ".join(f"{t}={metrics['shares'][t]:.4f}" for t in TICKERS)
        print(f"Latest Shares: {sh_str}")

    neg = compute_negotiation_metrics(NEG_LOG_FILE)
    if neg:
        print("\n=== Negotiation Telemetry (Simulation Module) ===")
        print(
            f"Events: {neg['events']} | Avg Offer: NZ${neg['avg_offer_nzd']:.2f} | "
            f"Decisions: {neg['decisions']}"
        )


if __name__ == "__main__":
    main()