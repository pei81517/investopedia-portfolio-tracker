import csv
from datetime import datetime
from pathlib import Path
import yfinance as yf
from analytics_test import (
    calculate_alpha,
    calculate_annualized_sharpe,
    calculate_annualized_volatility,
    calculate_beta,
    calculate_ewma_volatility,
    calculate_max_drawdown,
)

STARTING_CASH = 100000.00
TRADES_FILE = "trades.csv"
LOG_FILE = "daily_history.csv"
BENCHMARK_TICKER = "SPY"


def load_portfolio_values(csv_path):
    """Load historical portfolio total values (floats) from daily_history.csv."""
    path = Path(csv_path)
    if not path.exists():
        return []
    values = []
    with path.open(mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_val = (
                row.get("total_value")
                or row.get("portfolio_value")
                or row.get("value")
                or ""
            ).strip()
            if not raw_val:
                continue
            cleaned = raw_val.replace("$", "").replace(",", "")
            try:
                values.append(float(cleaned))
            except ValueError:
                continue
    return values


def load_trades(csv_path):
    """Load trade rows from trades.csv, supporting common column names."""
    path = Path(csv_path)
    if not path.exists():
        return []
    trades = []
    with path.open(mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ticker = (row.get("ticker") or row.get("symbol") or "").strip().upper()
            raw_shares = (row.get("shares") or row.get("quantity") or "").strip()
            raw_entry = (
                row.get("entry_price")
                or row.get("entry price")
                or row.get("price")
                or ""
            ).strip()
            if not ticker or not raw_shares:
                continue
            try:
                shares = float(raw_shares.replace(",", ""))
                entry_price = float(raw_entry.replace("$", "").replace(",", "")) if raw_entry else 0.0
            except ValueError:
                continue
            trades.append({"ticker": ticker, "shares": shares, "entry_price": entry_price})
    return trades


def get_latest_price(ticker):
    """Fetch the most recent closing price for a ticker via yfinance."""
    data = yf.Ticker(ticker).history(period="5d")
    if data is None or data.empty or "Close" not in data:
        return None
    closes = data["Close"].dropna()
    if closes.empty:
        return None
    return float(closes.iloc[-1])


def append_daily_history(csv_path, date_str, total_value, cash, holdings_value):
    """Append today's portfolio snapshot to daily_history.csv."""
    path = Path(csv_path)
    file_exists = path.exists() and path.stat().st_size > 0
    fieldnames = ["date", "total_value", "cash", "holdings_value"]
    with path.open(mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "date": date_str,
                "total_value": f"{total_value:.2f}",
                "cash": f"{cash:.2f}",
                "holdings_value": f"{holdings_value:.2f}",
            }
        )


def get_benchmark_daily_returns(ticker=BENCHMARK_TICKER, period="1mo"):
    """Fetch recent daily decimal returns for a benchmark ticker."""
    hist = yf.Ticker(ticker).history(period=period)
    if hist is None or hist.empty or "Close" not in hist:
        return []
    closes = [float(x) for x in hist["Close"].dropna().tolist()]
    return [
        (closes[i] - closes[i - 1]) / closes[i - 1]
        for i in range(1, len(closes))
        if closes[i - 1] != 0
    ]


def run_daily_check():
    trades = load_trades(TRADES_FILE)
    positions = {}
    total_cost = 0.0

    for t in trades:
        ticker = t["ticker"]
        shares = t["shares"]
        entry = t["entry_price"]
        positions[ticker] = positions.get(ticker, 0.0) + shares
        total_cost += shares * entry

    holdings_value = 0.0
    print("=== Portfolio Holdings ===")
    for ticker, shares in positions.items():
        price = get_latest_price(ticker)
        if price is None:
            print(f"{ticker}: {shares:g} shares | price unavailable")
            continue
        pos_value = shares * price
        holdings_value += pos_value
        print(f"{ticker}: {shares:g} shares @ ${price:.2f} = ${pos_value:,.2f}")

    cash = max(0.0, STARTING_CASH - total_cost)
    total_value = cash + holdings_value
    today_str = datetime.now().strftime("%Y-%m-%d")

    append_daily_history(LOG_FILE, today_str, total_value, cash, holdings_value)

    history_values = load_portfolio_values(LOG_FILE)
    if total_value not in history_values[-1:]:
        history_values.append(total_value)

    daily_returns = [
        (history_values[i] - history_values[i - 1]) / history_values[i - 1]
        for i in range(1, len(history_values))
        if history_values[i - 1] != 0
    ]

    worst_dd = calculate_max_drawdown(history_values)
    ann_vol = calculate_annualized_volatility(daily_returns)
    sharpe = calculate_annualized_sharpe(daily_returns)
    ewma_vol = calculate_ewma_volatility(daily_returns)

    bench_returns = get_benchmark_daily_returns(BENCHMARK_TICKER)
    n_obs = min(len(daily_returns), len(bench_returns))
    beta = calculate_beta(daily_returns[-n_obs:], bench_returns[-n_obs:]) if n_obs >= 2 else 0.0

    port_ret_pct = ((total_value - STARTING_CASH) / STARTING_CASH) * 100.0
    bench_cum = 1.0
    for r in bench_returns[-n_obs:]:
        bench_cum *= 1.0 + r
    bench_ret_pct = (bench_cum - 1.0) * 100.0 if n_obs >= 1 else 0.0
    alpha = calculate_alpha(port_ret_pct, bench_ret_pct, beta)

    print("\n=== Portfolio Summary ===")
    print(f"Cash:                  ${cash:,.2f}")
    print(f"Holdings Value:        ${holdings_value:,.2f}")
    print(f"Total Value:           ${total_value:,.2f}")
    print(f"Worst Drawdown:        {worst_dd:.2f}%")
    print(f"Annualized Volatility: {ann_vol:.2f}%")
    print(f"EWMA Volatility:       {ewma_vol:.2f}%")
    print(f"Annualized Sharpe:     {sharpe:.2f}")
    print(f"Beta ({BENCHMARK_TICKER}):         {beta:.2f}")
    print(f"Alpha ({BENCHMARK_TICKER}):        {alpha:.2f}%")


if __name__ == "__main__":
    run_daily_check()