import csv
from datetime import datetime
import yfinance as yf
from analytics_test import calculate_max_drawdown, load_portfolio_values

STARTING_CASH = 100000.00
TRADES_FILE = "trades .csv"
LOG_FILE = "daily_history.csv"

def run_daily_check():
    holdings = []
    total_cost = 0.0

    with open(TRADES_FILE, mode="r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ticker = row["ticker"].strip()
            shares = float(row["shares"])
            entry = float(row["entry_price"])
            role = row["role"].strip()

            stock = yf.Ticker(ticker)
            live_price = stock.fast_info["last_price"]

            cost_basis = shares * entry
            market_value = shares * live_price
            pnl = market_value - cost_basis
            pnl_pct = (pnl / cost_basis) * 100

            total_cost += cost_basis
            holdings.append({
                "ticker": ticker,
                "role": role,
                "shares": shares,
                "entry": entry,
                "live": live_price,
                "value": market_value,
                "pnl": pnl,
                "pnl_pct": pnl_pct
            })

    cash_remaining = STARTING_CASH - total_cost
    total_equity = cash_remaining + sum(h["value"] for h in holdings)
    total_return_pct = ((total_equity - STARTING_CASH) / STARTING_CASH) * 100
    today = datetime.now().strftime("%Y-%m-%d %H:%M")

    print(f"\n=== PORTFOLIO REPORT ({today}) ===")
    print(f"{'Ticker':<8}{'Role':<11}{'Shares':<8}{'Entry':<10}{'Live':<10}{'Value':<12}{'Gain/Loss'}")
    print("-" * 72)

    for h in holdings:
        print(f"{h['ticker']:<8}{h['role']:<11}{h['shares']:<8.0f}"
              f"${h['entry']:<9.2f}${h['live']:<9.2f}${h['value']:<11.2f}"
              f"${h['pnl']:+.2f} ({h['pnl_pct']:+.2f}%)")

    print("-" * 72)
    print(f"Cash Reserve:    ${cash_remaining:,.2f}")
    print(f"Total Portfolio: ${total_equity:,.2f} ({total_return_pct:+.2f}%)\n")
    history_values = load_portfolio_values(LOG_FILE)
    if history_values:
        current_dd = calculate_max_drawdown(history_values)
        print(f"Historical Max Drawdown: {current_dd:.2%}")
    # Append daily snapshot to daily_history.csv for GitHub tracking
    file_exists = False
    try:
        with open(LOG_FILE, "r"):
            file_exists = True
    except FileNotFoundError:
        pass

    with open(LOG_FILE, mode="a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["timestamp", "cash", "holdings_value", "total_value", "return_pct"])
        writer.writerow([
            today,
            round(cash_remaining, 2),
            round(total_equity - cash_remaining, 2),
            round(total_equity, 2),
            round(total_return_pct, 2)
        ])

if __name__ == "__main__":
    run_daily_check()
