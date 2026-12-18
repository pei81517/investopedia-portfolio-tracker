import csv
from datetime import datetime
from pathlib import Path
import random
import yfinance as yf
from analytics_test import (
    analyze_positions,
    calculate_alpha,
    calculate_annualized_sharpe,
    calculate_annualized_volatility,
    calculate_beta,
    calculate_correlation_matrix,
    calculate_ewma_volatility,
    calculate_max_drawdown,
    calculate_risk_contributions,
    calculate_var_cvar,
    detect_volatility_regime,
    optimize_erc_weights,
    optimize_max_sharpe_weights,
    run_monte_carlo_simulation,
)

STARTING_CASH = 100000.00
TRADES_FILES = ["trades .csv", "trades.csv"]
LOG_FILE = "daily_history.csv"
BENCHMARK_TICKER = "SPY"
STOP_LOSS_PCT = -15.0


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


def load_trades(csv_candidates):
    """Load trade rows from trades.csv (or 'trades .csv'), supporting common column names."""
    path = next((Path(p) for p in csv_candidates if Path(p).exists()), None)
    if path is None:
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
                entry_price = (
                    float(raw_entry.replace("$", "").replace(",", ""))
                    if raw_entry
                    else 0.0
                )
            except ValueError:
                continue
            trades.append(
                {
                    "ticker": ticker,
                    "shares": shares,
                    "entry_price": entry_price,
                }
            )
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


def upsert_daily_history(csv_path, date_str, total_value, cash, holdings_value):
    """Update today's row if it already exists, otherwise append a new daily snapshot."""
    path = Path(csv_path)
    fieldnames = ["date", "total_value", "cash", "holdings_value"]
    rows = []
    if path.exists() and path.stat().st_size > 0:
        with path.open(mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if (row.get("date") or "").strip() != date_str:
                    rows.append(
                        {
                            "date": (row.get("date") or "").strip(),
                            "total_value": (row.get("total_value") or "").strip(),
                            "cash": (row.get("cash") or "").strip(),
                            "holdings_value": (row.get("holdings_value") or "").strip(),
                        }
                    )

    rows.append(
        {
            "date": date_str,
            "total_value": f"{total_value:.2f}",
            "cash": f"{cash:.2f}",
            "holdings_value": f"{holdings_value:.2f}",
        }
    )

    with path.open(mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def get_daily_returns(ticker, period="3mo"):
    """Fetch recent daily decimal returns for a ticker."""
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
    random.seed(42)
    trades = load_trades(TRADES_FILES)
    pos_shares = {}
    pos_cost = {}

    for t in trades:
        ticker = t["ticker"]
        shares = t["shares"]
        entry = t["entry_price"]
        pos_shares[ticker] = pos_shares.get(ticker, 0.0) + shares
        pos_cost[ticker] = pos_cost.get(ticker, 0.0) + (shares * entry)

    total_cost = sum(pos_cost.values())
    holdings_value = 0.0
    holdings_summary = []

    print("=== Portfolio Holdings ===")
    for ticker, shares in pos_shares.items():
        price = get_latest_price(ticker)
        if price is None:
            print(f"{ticker}: {shares:g} shares | price unavailable")
            continue
        pos_value = shares * price
        holdings_value += pos_value
        avg_entry = pos_cost[ticker] / shares if shares > 0 else 0.0
        holdings_summary.append(
            {
                "ticker": ticker,
                "shares": shares,
                "entry_price": avg_entry,
                "current_price": price,
            }
        )
        print(f"{ticker}: {shares:g} shares @ ${price:.2f} = ${pos_value:,.2f}")

    cash = max(0.0, STARTING_CASH - total_cost)
    total_value = cash + holdings_value
    today_str = datetime.now().strftime("%Y-%m-%d")

    upsert_daily_history(LOG_FILE, today_str, total_value, cash, holdings_value)

    history_values = load_portfolio_values(LOG_FILE)
    daily_returns = [
        (history_values[i] - history_values[i - 1]) / history_values[i - 1]
        for i in range(1, len(history_values))
        if history_values[i - 1] != 0
    ]

    worst_dd = calculate_max_drawdown(history_values)
    ann_vol = calculate_annualized_volatility(daily_returns)
    sharpe = calculate_annualized_sharpe(daily_returns)
    ewma_vol = calculate_ewma_volatility(daily_returns)
    risk_var = calculate_var_cvar(daily_returns, total_value, confidence=0.95)

    bench_returns = get_daily_returns(BENCHMARK_TICKER, period="1mo")
    n_obs = min(len(daily_returns), len(bench_returns))
    beta = (
        calculate_beta(daily_returns[-n_obs:], bench_returns[-n_obs:])
        if n_obs >= 2
        else 0.0
    )

    port_ret_pct = ((total_value - STARTING_CASH) / STARTING_CASH) * 100.0
    bench_cum = 1.0
    for r in bench_returns[-n_obs:]:
        bench_cum *= 1.0 + r
    bench_ret_pct = (bench_cum - 1.0) * 100.0 if n_obs >= 1 else 0.0
    alpha = calculate_alpha(port_ret_pct, bench_ret_pct, beta)

    analyzed = analyze_positions(
        holdings_summary, total_value, stop_loss_pct=STOP_LOSS_PCT
    )

    print("\n=== Position Weights & Stop-Loss (-15%) ===")
    for item in analyzed:
        flag = " [STOP-LOSS ALERT]" if item["stop_alert"] else ""
        print(
            f"{item['ticker']:<6} | Weight: {item['weight_pct']:5.1f}% | "
            f"P&L: {item['pnl_pct']:+6.2f}% | "
            f"Value: ${item['market_value']:,.2f}{flag}"
        )

    print("\n=== Portfolio Summary & Tail Risk ===")
    print(f"Cash:                  ${cash:,.2f}")
    print(f"Holdings Value:        ${holdings_value:,.2f}")
    print(f"Total Value:           ${total_value:,.2f}")
    print(f"Worst Drawdown:        {worst_dd:.2f}%")
    print(f"Annualized Volatility: {ann_vol:.2f}%")
    print(f"EWMA Volatility:       {ewma_vol:.2f}%")
    print(f"Annualized Sharpe:     {sharpe:.2f}")
    print(f"Beta ({BENCHMARK_TICKER}):         {beta:.2f}")
    print(f"Alpha ({BENCHMARK_TICKER}):        {alpha:.2f}%")
    print(
        f"95% Parametric VaR:    -${risk_var['param_var_usd']:,.2f} "
        f"(-{risk_var['param_var_pct']:.2f}%)"
    )
    print(
        f"95% Historical VaR:    -${risk_var['hist_var_usd']:,.2f} "
        f"(-{risk_var['hist_var_pct']:.2f}%)"
    )
    print(
        f"95% Expected Shortfall:-${risk_var['cvar_usd']:,.2f} "
        f"(-{risk_var['cvar_pct']:.2f}%)"
    )

    tracked_tickers = sorted(pos_shares.keys()) if pos_shares else ["VOO", "VT", "NVDA", "GOOGL"]
    returns_map = {t: get_daily_returns(t, period="3mo") for t in tracked_tickers}
    corr = calculate_correlation_matrix(returns_map)

    print("\n=== 3-Month Return Correlation Matrix ===")
    header = "        " + "".join(f"{t:>8}" for t in tracked_tickers)
    print(header)
    for t1 in tracked_tickers:
        row_str = f"{t1:<8}" + "".join(f"{corr[t1][t2]:>8.2f}" for t2 in tracked_tickers)
        print(row_str)

    weights_map = {
        item["ticker"]: item["weight_pct"] / 100.0
        for item in analyzed
        if item["ticker"] in returns_map
    }
    if not weights_map and tracked_tickers:
        eq_w = 1.0 / len(tracked_tickers)
        weights_map = {t: eq_w for t in tracked_tickers}

    mc = run_monte_carlo_simulation(
        returns_by_ticker=returns_map,
        weights_by_ticker=weights_map,
        current_value=total_value,
        horizon_days=20,
        num_sims=2000,
        stop_loss_pct=STOP_LOSS_PCT,
    )

    print("\n=== 20-Day Correlated Monte Carlo (2,000 Paths) ===")
    print(f"Expected Terminal Value: ${mc['expected_value']:,.2f}")
    print(f"MC 95% Horizon VaR:      -${mc['mc_var_95_usd']:,.2f}")
    print(f"MC 95% Horizon CVaR:     -${mc['mc_cvar_95_usd']:,.2f}")
    print(f"Prob. of -15% Breach:    {mc['prob_stop_loss_pct']:.1f}%")

    aligned_len = min(len(returns_map[t]) for t in tracked_tickers)
    ordered_series = [returns_map[t][-aligned_len:] for t in tracked_tickers]
    ordered_weights = [weights_map.get(t, 0.0) for t in tracked_tickers]
    cov_mat = [[0.0] * len(tracked_tickers) for _ in range(len(tracked_tickers))]
    for i in range(len(tracked_tickers)):
        for j in range(len(tracked_tickers)):
            mi = sum(ordered_series[i]) / aligned_len
            mj = sum(ordered_series[j]) / aligned_len
            cov_mat[i][j] = sum(
                (ordered_series[i][k] - mi) * (ordered_series[j][k] - mj)
                for k in range(aligned_len)
            ) / max(1, aligned_len - 1)

    risk_shares = calculate_risk_contributions(cov_mat, ordered_weights)
    opt_weights = optimize_max_sharpe_weights(returns_map, max_weight=0.50)

    print("\n=== Risk Attribution & Max-Sharpe Rebalance Targets ===")
    for idx, t in enumerate(tracked_tickers):
        cur_w = ordered_weights[idx] * 100.0
        risk_pct = risk_shares[idx] * 100.0
        tgt_w = opt_weights.get(t, 0.0) * 100.0
        delta_usd = (opt_weights.get(t, 0.0) - ordered_weights[idx]) * total_value
        action = "BUY " if delta_usd > 25 else ("SELL" if delta_usd < -25 else "HOLD")
        print(
            f"{t:<6} | Cur Wt: {cur_w:5.1f}% | Risk Share: {risk_pct:5.1f}% | "
            f"Target Wt: {tgt_w:5.1f}% | {action} ${abs(delta_usd):,.2f}"
        )

    regime = detect_volatility_regime(daily_returns)
    erc_weights = optimize_erc_weights(cov_mat, tracked_tickers)

    print("\n=== Volatility Regime & Equal Risk Contribution (Risk Parity) ===")
    print(
        f"Market Regime: {regime['regime']} "
        f"(Fast/Base Vol Ratio: {regime['ratio']:.2f}x | "
        f"Shock Scale: {regime['shock_multiplier']:.2f}x)"
    )
    erc_w_list = [erc_weights.get(t, 0.0) for t in tracked_tickers]
    erc_rc = calculate_risk_contributions(cov_mat, erc_w_list)
    for idx, t in enumerate(tracked_tickers):
        cur_w = ordered_weights[idx] * 100.0
        tgt_w = erc_weights.get(t, 0.0) * 100.0
        rc_after = erc_rc[idx] * 100.0
        delta_usd = (erc_weights.get(t, 0.0) - ordered_weights[idx]) * total_value
        action = "BUY " if delta_usd > 25 else ("SELL" if delta_usd < -25 else "HOLD")
        print(
            f"{t:<6} | Cur Wt: {cur_w:5.1f}% | ERC Target: {tgt_w:5.1f}% | "
            f"ERC Risk Share: {rc_after:5.1f}% | {action} ${abs(delta_usd):,.2f}"
        )

    mc_regime = run_monte_carlo_simulation(
        returns_by_ticker=returns_map,
        weights_by_ticker=weights_map,
        current_value=total_value,
        horizon_days=20,
        num_sims=2000,
        stop_loss_pct=STOP_LOSS_PCT,
        shock_multiplier=regime["shock_multiplier"],
    )
    mc_stress = run_monte_carlo_simulation(
        returns_by_ticker=returns_map,
        weights_by_ticker=weights_map,
        current_value=total_value,
        horizon_days=20,
        num_sims=2000,
        stop_loss_pct=STOP_LOSS_PCT,
        shock_multiplier=1.5,
    )
    mc_erc = run_monte_carlo_simulation(
        returns_by_ticker=returns_map,
        weights_by_ticker=erc_weights,
        current_value=total_value,
        horizon_days=20,
        num_sims=2000,
        stop_loss_pct=STOP_LOSS_PCT,
        shock_multiplier=1.5,
    )

    print("\n=== Regime-Scaled & Stress-Test 20-Day Monte Carlo ===")
    print(
        f"Current Portfolio ({regime['shock_multiplier']:.2f}x vol): "
        f"95% VaR -${mc_regime['mc_var_95_usd']:,.2f} | "
        f"CVaR -${mc_regime['mc_cvar_95_usd']:,.2f} | "
        f"-15% Breach: {mc_regime['prob_stop_loss_pct']:.1f}%"
    )
    print(
        f"Current Portfolio (1.50x stress): "
        f"95% VaR -${mc_stress['mc_var_95_usd']:,.2f} | "
        f"CVaR -${mc_stress['mc_cvar_95_usd']:,.2f} | "
        f"-15% Breach: {mc_stress['prob_stop_loss_pct']:.1f}%"
    )
    print(
        f"ERC Portfolio     (1.50x stress): "
        f"95% VaR -${mc_erc['mc_var_95_usd']:,.2f} | "
        f"CVaR -${mc_erc['mc_cvar_95_usd']:,.2f} | "
        f"-15% Breach: {mc_erc['prob_stop_loss_pct']:.1f}%"
    )


if __name__ == "__main__":
    run_daily_check()