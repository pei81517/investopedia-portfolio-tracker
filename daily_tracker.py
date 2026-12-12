import csv
from datetime import datetime
import yfinance as yf
from analytics_test import (
    calculate_alpha,
    calculate_annualized_sharpe,
    calculate_annualized_volatility,
    calculate_beta,
    calculate_max_drawdown,
    load_portfolio_values,
)

STARTING_CASH = 100000.00
TRADES_FILE = "trades .csv"
LOG_FILE = "daily_history.csv"


def run_daily_check():
    holdings = []
    total_cost = 0.0

    with open(TRADES_FILE, mode="r", newline="", encoding="utf-8") as f:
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
            pnl_pct = (pnl / cost_basis * 100) if cost_basis != 0 else 0.0

            total_cost += cost_basis
            holdings.append({
                "ticker": ticker,
                "role": role,
                "shares": shares,
                "entry": entry,
                "live": live_price,
                "value": market_value,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
            })

    total_market_value = sum(h["value"] for h in holdings)
    cash_remaining = STARTING_CASH - total_cost
    total_equity = cash_remaining + total_market_value
    total_return_pct = ((total_equity - STARTING_CASH) / STARTING_CASH) * 100
    today = datetime.now().strftime("%Y-%m-%d")

    for h in holdings:
        print(f"\n=== PORTFOLIO REPORT ({today}) ===")
        print(f"{'Ticker':<8}{'Role':<11}{'Shares':<8}{'Entry':<10}{'Live':<10}{'Value':<12}{'Gain/Loss'}")
        print("-" * 72)
        print(
            f"{h['ticker']:<8}{h['role']:<11}{h['shares']:<8.0f}"
            f"${h['entry']:<9.2f}${h['live']:<9.2f}${h['value']:<11.2f}"
            f"${h['pnl']:+.2f} ({h['pnl_pct']:+.2f}%)"
        )
        print("-" * 72)
        print(f"Cash Reserve:    ${cash_remaining:,.2f}")
        print(f"Total Portfolio: ${total_equity:,.2f} ({total_return_pct:+.2f}%)\n")

        history_values = load_portfolio_values(LOG_FILE)
        if history_values:
            current_dd = calculate_max_drawdown(history_values)
            print(f"Historical Max Drawdown: {current_dd:.2f}%")

            if current_dd <= -15.0:
                print("RISK ALERT: Max drawdown limit (-15.00%) breached!")
            elif current_dd <= -10.0:
                print("WARNING: Drawdown approaching -15.00% risk limit.")

            if len(history_values) >= 3:
                daily_returns = [
                    (history_values[i] - history_values[i - 1]) / history_values[i - 1]
                    for i in range(1, len(history_values))
                    if history_values[i - 1] != 0
                ]
                ann_vol = calculate_annualized_volatility(daily_returns)
                sharpe = calculate_annualized_sharpe(daily_returns)
                print(f"Annualized Volatility:   {ann_vol:.2%}")
                print(f"Annualized Sharpe Ratio: {sharpe:.2f}")
                spy_hist = yf.Ticker("SPY").history(period="1mo")
        if len(spy_hist) >= len(daily_returns) + 1:
            spy_closes = spy_hist["Close"].tolist()
            spy_returns = [
                (spy_closes[i] - spy_closes[i - 1]) / spy_closes[i - 1]
                for i in range(1, len(spy_closes))
            ]
            beta = calculate_beta(daily_returns, spy_returns)
            spy_period_ret = (
                (spy_closes[-1] - spy_closes[-len(history_values)])
                / spy_closes[-len(history_values)]
            ) * 100
            alpha = calculate_alpha(total_return_pct, spy_period_ret, beta)
            print(f"Portfolio Beta (vs SPY): {beta:.2f}")
            print(f"Jensen's Alpha:          {alpha:+.2f}%")
        today = datetime.now().strftime("%Y-%m-%d")
        rows = []
        try:
            with open(LOG_FILE, mode="r", newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                next(reader, None)
                for row in reader:
                    if row and row[0] != today:
                        rows.append(row)
        except FileNotFoundError:
            pass

        rows.append([today, round(total_equity, 2), round(cash_remaining, 2), round(total_return_pct, 2)])

        with open(LOG_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["date", "total_value", "cash_remaining", "return_pct"])
            writer.writerows(rows)

if __name__ == "__main__":
    run_daily_check()
