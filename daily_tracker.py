import csv
import os
import yfinance as yf

TRADES_FILE = "trades . csv"
HISTORY_FILE = "daily_history.csv"
TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
STARTING_CASH = 100000.0
CASH_OVERRIDE = None  # Set a number here if you want to lock cash instead of STARTING_CASH - cost_basis


def load_positions(trades_path):
    """Loads share counts and cost basis from holdings-style trades CSV."""
    shares = {t: 0.0 for t in TICKERS}
    cost_basis = 0.0

    if not os.path.exists(trades_path):
        print(f"[!] {trades_path} not found. Using empty positions.")
        return shares, STARTING_CASH

    with open(trades_path, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ticker = (row.get("ticker") or "").strip().upper()
            if not ticker:
                continue
            qty = float(row.get("shares") or 0.0)
            entry = float(row.get("entry_price") or 0.0)
            shares[ticker] = shares.get(ticker, 0.0) + qty
            cost_basis += qty * entry

    if CASH_OVERRIDE is not None:
        cash = float(CASH_OVERRIDE)
    else:
        cash = max(STARTING_CASH - cost_basis, 0.0)
    return shares, cash


def fetch_latest_prices(tickers):
    """Fetches latest regular close prices via yfinance (auto_adjust=True)."""
    data = yf.download(
        tickers=tickers,
        period="5d",
        interval="1d",
        auto_adjust=True,
        progress=False,
    )
    closes = data["Close"]
    latest_prices = {}
    last_date = str(closes.index[-1].date())

    for t in tickers:
        series = closes[t].dropna()
        latest_prices[t] = float(series.iloc[-1])

    return last_date, latest_prices


def upsert_daily_history(history_path, date_str, total_value, cash, equity_value):
    """Updates or appends the row for date_str in daily_history.csv."""
    rows = []
    fieldnames = ["date", "total_value", "equity_value", "cash"]

    if os.path.exists(history_path):
        with open(history_path, mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames:
                fieldnames = reader.fieldnames
            for row in reader:
                if row.get("date") != date_str:
                    rows.append(row)

    new_row = {
        "date": date_str,
        "total_value": f"{total_value:.2f}",
        "equity_value": f"{equity_value:.2f}",
        "cash": f"{cash:.2f}",
    }
    rows.append(new_row)
    rows.sort(key=lambda r: r["date"])

    with open(history_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            clean_row = {k: row.get(k, "") for k in fieldnames}
            writer.writerow(clean_row)


def main():
    shares, cash = load_positions(TRADES_FILE)
    date_str, prices = fetch_latest_prices(TICKERS)

    equity_value = 0.0
    print(f"\n=== Portfolio Snapshot ({date_str}) ===")
    for t in TICKERS:
        qty = shares.get(t, 0.0)
        val = qty * prices[t]
        equity_value += val
        print(f"  {t:5s} | {qty:8.4f} sh | ${prices[t]:8.2f} | ${val:10.2f}")

    total_value = equity_value + cash
    print("-" * 46)
    print(f"  Cash:         ${cash:10.2f}")
    print(f"  Equity Value: ${equity_value:10.2f}")
    print(f"  Total Value:  ${total_value:10.2f}\n")

    upsert_daily_history(HISTORY_FILE, date_str, total_value, cash, equity_value)
    print(f"[✓] Synced {date_str} into {HISTORY_FILE}")


if __name__ == "__main__":
    main()