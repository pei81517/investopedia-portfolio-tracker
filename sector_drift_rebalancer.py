import csv
from datetime import date
from pathlib import Path
import yfinance as yf

TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
BASE_DIR = Path("/Users/pei/investopedia-tracker")
HISTORY_FILE = BASE_DIR / "daily_history.csv"
TRADES_FILE = BASE_DIR / "trades .csv"
FALLBACK_TRADES_FILE = BASE_DIR / "trades.csv"
OUTPUT_FILE = BASE_DIR / "rebalance_plan.csv"

# Policy targets (sum to 1.00 including cash)
TARGET_WEIGHTS = {
    "VOO": 0.45,    # Core
    "VT": 0.30,     # Core
    "NVDA": 0.075,  # Satellite
    "GOOGL": 0.075, # Satellite
    "CASH": 0.10,   # Cash buffer
}
DRIFT_THRESHOLD = 0.05  # 5.0 percentage points


def parse_float(value, default=0.0):
    if value is None or value == "":
        return default
    try:
        return float(str(value).replace("$", "").replace(",", "").strip())
    except ValueError:
        return default


def load_roles(trades_path: Path) -> dict[str, str]:
    roles = {"VOO": "Core", "VT": "Core", "NVDA": "Satellite", "GOOGL": "Satellite"}
    path = trades_path if trades_path.exists() else FALLBACK_TRADES_FILE
    if not path.exists():
        return roles
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            ticker = (row.get("ticker") or row.get("symbol") or "").strip().upper()
            role = (row.get("role") or "").strip()
            if ticker in roles and role:
                roles[ticker] = role
    return roles


def load_latest_history(history_path: Path) -> dict:
    if not history_path.exists():
        raise FileNotFoundError(f"Missing {history_path}")
    with history_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{history_path} has no rows.")
    return rows[-1]


def fetch_latest_prices(tickers: list[str], fallback_row: dict) -> dict[str, float]:
    prices = {}
    try:
        data = yf.download(tickers, period="5d", auto_adjust=True, progress=False)
        close = data["Close"] if "Close" in data else data
        for t in tickers:
            series = close[t].dropna() if hasattr(close, "columns") else close.dropna()
            if len(series) > 0:
                prices[t] = float(series.iloc[-1])
    except Exception:
        pass

    for t in tickers:
        if t not in prices or prices[t] <= 0:
            shares = parse_float(fallback_row.get(f"{t}_shares"), 0.0)
            weight = parse_float(fallback_row.get(f"{t}_weight"), 0.0)
            acct = parse_float(fallback_row.get("account_value"), 100000.0)
            prices[t] = (weight * acct / shares) if shares > 0 else 0.0
    return prices


def build_rebalance_plan():
    latest = load_latest_history(HISTORY_FILE)
    roles = load_roles(TRADES_FILE)
    prices = fetch_latest_prices(TICKERS, latest)

    acct_value = parse_float(latest.get("account_value"), 100000.0)
    cash = parse_float(latest.get("cash"), 0.0)
    cash_wt = cash / acct_value if acct_value > 0 else 0.0

    current_weights = {}
    for t in TICKERS:
        raw_wt = parse_float(latest.get(f"{t}_weight"), 0.0)
        # Support either 0-1 decimals or 0-100 percentages
        current_weights[t] = raw_wt / 100.0 if raw_wt > 1.0 else raw_wt

    invested_total = sum(current_weights.values())
    invested_norm = {
        t: (w / invested_total if invested_total > 0 else 0.0)
        for t, w in current_weights.items()
    }

    print(f"Account Value: ${acct_value:,.2f} | Cash: ${cash:,.2f} ({cash_wt*100:.1f}%)")
    print("Ticker | Role      | Total Wt | Invested Wt | Target Wt | Drift   | Action")
    print("-" * 78)

    plan_rows = []
    run_date = date.today().isoformat()
    remaining_cash = cash

    # First pass: compute sells to free cash before buying
    sells_and_holds = []
    buys = []

    for t in TICKERS:
        cur_wt = current_weights[t]
        tgt_wt = TARGET_WEIGHTS[t]
        drift = cur_wt - tgt_wt
        target_dollars = tgt_wt * acct_value
        current_dollars = cur_wt * acct_value
        diff_dollars = target_dollars - current_dollars
        price = prices[t]

        if abs(drift) < DRIFT_THRESHOLD:
            action = "HOLD"
            est_shares = 0
            est_dollars = 0.0
        elif diff_dollars < 0 and price > 0:
            action = "SELL"
            est_shares = int(abs(diff_dollars) // price)
            est_dollars = -(est_shares * price)
        elif diff_dollars > 0 and price > 0:
            action = "BUY"
            est_shares = int(diff_dollars // price)
            est_dollars = est_shares * price
        else:
            action = "HOLD"
            est_shares = 0
            est_dollars = 0.0

        record = {
            "date": run_date,
            "ticker": t,
            "role": roles[t],
            "current_wt": round(cur_wt, 4),
            "invested_wt": round(invested_norm[t], 4),
            "target_wt": round(tgt_wt, 4),
            "drift_pct": round(drift * 100, 2),
            "action": action,
            "est_shares": -est_shares if action == "SELL" else est_shares,
            "est_dollars": round(est_dollars, 2),
            "_price": price,
        }
        if action == "BUY":
            buys.append(record)
        else:
            remaining_cash -= est_dollars  # est_dollars is negative for SELL
            sells_and_holds.append(record)

    # Cap buys to respect cash buffer target
    max_spendable = max(0.0, remaining_cash - TARGET_WEIGHTS["CASH"] * acct_value)
    for rec in buys:
        price = rec["_price"]
        if price <= 0 or max_spendable <= 0:
            rec["action"] = "HOLD"
            rec["est_shares"] = 0
            rec["est_dollars"] = 0.0
            continue
        affordable_shares = min(rec["est_shares"], int(max_spendable // price))
        if affordable_shares <= 0:
            rec["action"] = "HOLD"
            rec["est_shares"] = 0
            rec["est_dollars"] = 0.0
        else:
            spent = affordable_shares * price
            max_spendable -= spent
            rec["est_shares"] = affordable_shares
            rec["est_dollars"] = round(spent, 2)

    all_records = sells_and_holds + buys
    all_records.sort(key=lambda r: TICKERS.index(r["ticker"]))

    for r in all_records:
        print(
            f"{r['ticker']:<6} | {r['role']:<9} | "
            f"{r['current_wt']*100:>6.1f}%  | {r['invested_wt']*100:>10.1f}%  | "
            f"{r['target_wt']*100:>8.1f}% | {r['drift_pct']:>+6.1f}% | "
            f"{r['action']} ({r['est_shares']} sh, ${r['est_dollars']:+,.2f})"
        )
        plan_rows.append({k: v for k, v in r.items() if not k.startswith("_")})

    fieldnames = [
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
    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(plan_rows)

    print(f"\nSaved {OUTPUT_FILE}")


if __name__ == "__main__":
    build_rebalance_plan()