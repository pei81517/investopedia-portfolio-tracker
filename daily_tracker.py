import csv
from datetime import date
from pathlib import Path
import yfinance as yf

TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
CORE_TICKERS = {"VOO", "VT"}
SATELLITE_TICKERS = {"NVDA", "GOOGL"}
STARTING_CASH = 100000.0

BASE_DIR = Path("/Users/pei/investopedia-tracker")
HISTORY_FILE = BASE_DIR / "daily_history.csv"
TRADES_FILE = BASE_DIR / "trades .csv"
FALLBACK_TRADES_FILE = BASE_DIR / "trades.csv"


def parse_float(value, default=0.0):
    if value is None or value == "":
        return default
    try:
        return float(str(value).replace("$", "").replace(",", "").strip())
    except ValueError:
        return default


def normalize_row(row: dict) -> dict:
    return {
        (k or "").strip().lower(): (v or "").strip()
        for k, v in row.items()
        if k is not None
    }


def load_positions_and_cash(trades_path: Path) -> tuple[dict[str, float], float]:
    shares = {t: 0.0 for t in TICKERS}
    cash = STARTING_CASH

    path = trades_path if trades_path.exists() else FALLBACK_TRADES_FILE
    if not path.exists():
        return shares, cash

    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = [normalize_row(r) for r in csv.DictReader(f)]

    for row in rows:
        ticker = (row.get("ticker") or row.get("symbol") or "").strip().upper()
        side = (row.get("side") or row.get("action") or "").strip().lower()
        qty = parse_float(row.get("shares") or row.get("quantity"), 0.0)
        price = parse_float(
            row.get("entry_price") or row.get("price") or row.get("fill_price"),
            0.0,
        )
        fee = parse_float(row.get("fee") or row.get("commission"), 0.0)

        if ticker not in shares or qty <= 0:
            continue

        if side in {"buy", "b"}:
            shares[ticker] += qty
            cash -= qty * price + fee
        elif side in {"sell", "s"}:
            shares[ticker] -= qty
            cash += qty * price - fee

    return shares, cash


def fetch_latest_prices(tickers: list[str]) -> dict[str, float]:
    prices = {}
    data = yf.download(tickers, period="5d", auto_adjust=True, progress=False)
    close = data["Close"] if "Close" in data else data
    for t in tickers:
        series = close[t].dropna() if hasattr(close, "columns") else close.dropna()
        if len(series) > 0:
            prices[t] = float(series.iloc[-1])
    return prices


def log_daily_snapshot():
    shares, cash = load_positions_and_cash(TRADES_FILE)
    prices = fetch_latest_prices(TICKERS)

    positions_value = sum(shares[t] * prices.get(t, 0.0) for t in TICKERS)
    account_value = cash + positions_value
    ret_pct = ((account_value - STARTING_CASH) / STARTING_CASH) * 100.0
    run_date = date.today().isoformat()

    weights = {
        t: (shares[t] * prices.get(t, 0.0) / account_value) if account_value > 0 else 0.0
        for t in TICKERS
    }
    core_weight = sum(weights[t] for t in CORE_TICKERS)
    satellite_weight = sum(weights[t] for t in SATELLITE_TICKERS)
    cash_weight = (cash / account_value) if account_value > 0 else 0.0

    row_out = {
        "date": run_date,
        "account_value": round(account_value, 2),
        "cash": round(cash, 2),
        "cash_weight": round(cash_weight, 4),
        "core_weight": round(core_weight, 4),
        "satellite_weight": round(satellite_weight, 4),
        "return_pct": round(ret_pct, 4),
    }
    for t in TICKERS:
        row_out[f"{t}_shares"] = round(shares[t], 4)
        row_out[f"{t}_price"] = round(prices.get(t, 0.0), 2)
        row_out[f"{t}_weight"] = round(weights[t], 4)

    fieldnames = list(row_out.keys())
    existing_rows = []
    if HISTORY_FILE.exists():
        with HISTORY_FILE.open(newline="", encoding="utf-8-sig") as f:
            existing_rows = [
                r for r in csv.DictReader(f) if (r.get("date") or "").strip() != run_date
            ]

    existing_rows.append(row_out)
    merged_fields = list(dict.fromkeys(
        [k for r in existing_rows for k in r.keys()] + fieldnames
    ))

    with HISTORY_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=merged_fields)
        writer.writeheader()
        writer.writerows(existing_rows)

    print(
        f"Logged {run_date} -> Account: ${account_value:,.2f} | "
        f"Cash: ${cash:,.2f} ({cash_weight*100:.1f}%) | Ret: {ret_pct:+.2f}%"
    )
    for t in TICKERS:
        print(
            f"  {t:<6}: {shares[t]:>8.4f} sh @ ${prices.get(t, 0.0):>7.2f} "
            f"(wt {weights[t]*100:>5.1f}%)"
        )


if __name__ == "__main__":
    log_daily_snapshot()