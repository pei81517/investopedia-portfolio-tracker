import math


def calculate_max_drawdown(values):
    """Return worst peak-to-trough percentage drawdown (negative number, e.g. -4.71)."""
    if not values or len(values) < 2:
        return 0.0
    peak = values[0]
    max_dd = 0.0
    for val in values[1:]:
        if val > peak:
            peak = val
        if peak > 0:
            dd = ((val - peak) / peak) * 100.0
            if dd < max_dd:
                max_dd = dd
    return max_dd


def calculate_annualized_volatility(daily_returns, trading_days=252):
    """Return annualized volatility (%) from a list of decimal daily returns."""
    n = len(daily_returns)
    if n < 2:
        return 0.0
    mean_r = sum(daily_returns) / n
    variance = sum((r - mean_r) ** 2 for r in daily_returns) / (n - 1)
    daily_vol = math.sqrt(max(0.0, variance))
    return daily_vol * math.sqrt(trading_days) * 100.0


def calculate_ewma_volatility(daily_returns, lam=0.94, trading_days=252):
    """Return RiskMetrics EWMA annualized volatility (%) from decimal daily returns."""
    if not daily_returns:
        return 0.0
    ewma_var = daily_returns[0] ** 2
    for r in daily_returns[1:]:
        ewma_var = lam * ewma_var + (1.0 - lam) * (r ** 2)
    daily_vol = math.sqrt(max(0.0, ewma_var))
    return daily_vol * math.sqrt(trading_days) * 100.0


def calculate_annualized_sharpe(daily_returns, risk_free_rate=0.0, trading_days=252):
    """Return annualized Sharpe ratio (assuming decimal daily returns)."""
    n = len(daily_returns)
    if n < 2:
        return 0.0
    rf_daily = risk_free_rate / trading_days
    excess = [r - rf_daily for r in daily_returns]
    mean_ex = sum(excess) / n
    var_ex = sum((x - mean_ex) ** 2 for x in excess) / (n - 1)
    std_ex = math.sqrt(max(0.0, var_ex))
    if std_ex == 0:
        return 0.0
    return (mean_ex / std_ex) * math.sqrt(trading_days)


def calculate_beta(portfolio_returns, benchmark_returns):
    """Return portfolio beta relative to benchmark decimal returns."""
    n = min(len(portfolio_returns), len(benchmark_returns))
    if n < 2:
        return 0.0
    p = portfolio_returns[-n:]
    b = benchmark_returns[-n:]
    mean_p = sum(p) / n
    mean_b = sum(b) / n
    cov = sum((p[i] - mean_p) * (b[i] - mean_b) for i in range(n)) / (n - 1)
    var_b = sum((b[i] - mean_b) ** 2 for i in range(n)) / (n - 1)
    if var_b == 0:
        return 0.0
    return cov / var_b


def calculate_alpha(portfolio_return_pct, benchmark_return_pct, beta):
    """Return simple CAPM-style alpha (%) given percentage returns and beta."""
    return portfolio_return_pct - (beta * benchmark_return_pct)


def analyze_positions(holdings, total_portfolio_value, stop_loss_pct=-15.0):
    """Return position metrics sorted by portfolio weight descending."""
    rows = []
    for h in holdings:
        shares = h["shares"]
        entry = h["entry_price"]
        current = h["current_price"]
        market_value = shares * current
        pnl_pct = ((current - entry) / entry) * 100.0 if entry > 0 else 0.0
        weight_pct = (
            (market_value / total_portfolio_value) * 100.0
            if total_portfolio_value > 0
            else 0.0
        )
        rows.append(
            {
                "ticker": h["ticker"],
                "market_value": market_value,
                "weight_pct": weight_pct,
                "pnl_pct": pnl_pct,
                "stop_alert": pnl_pct <= stop_loss_pct,
            }
        )
    return sorted(rows, key=lambda r: r["weight_pct"], reverse=True)
def calculate_correlation_matrix(returns_by_ticker):
    """Return nested dict of pairwise Pearson correlations across tickers."""
    tickers = sorted(returns_by_ticker.keys())
    matrix = {t: {} for t in tickers}

    for i, t1 in enumerate(tickers):
        for j, t2 in enumerate(tickers):
            if i == j:
                matrix[t1][t2] = 1.0
                continue
            r1 = returns_by_ticker[t1]
            r2 = returns_by_ticker[t2]
            n = min(len(r1), len(r2))
            if n < 2:
                matrix[t1][t2] = 0.0
                continue
            s1, s2 = r1[-n:], r2[-n:]
            m1, m2 = sum(s1) / n, sum(s2) / n
            cov = sum((s1[k] - m1) * (s2[k] - m2) for k in range(n))
            den1 = math.sqrt(sum((s1[k] - m1) ** 2 for k in range(n)))
            den2 = math.sqrt(sum((s2[k] - m2) ** 2 for k in range(n)))
            matrix[t1][t2] = cov / (den1 * den2) if (den1 * den2) > 0 else 0.0

    return matrix
def calculate_var_cvar(daily_returns, portfolio_value, confidence=0.95):
    """Return Parametric VaR, Historical VaR, and Historical CVaR (as positive $ and % losses)."""
    n = len(daily_returns)
    if n < 2 or portfolio_value <= 0:
        return {
            "param_var_pct": 0.0,
            "param_var_usd": 0.0,
            "hist_var_pct": 0.0,
            "hist_var_usd": 0.0,
            "cvar_pct": 0.0,
            "cvar_usd": 0.0,
        }

    z_score = 1.64485 if abs(confidence - 0.95) < 1e-6 else 2.32635
    mean_r = sum(daily_returns) / n
    var_r = sum((r - mean_r) ** 2 for r in daily_returns) / (n - 1)
    std_r = math.sqrt(max(0.0, var_r))
    param_var = max(0.0, -(mean_r - z_score * std_r))

    sorted_rets = sorted(daily_returns)
    tail_count = max(1, int(math.floor((1.0 - confidence) * n)))
    hist_var = max(0.0, -sorted_rets[tail_count - 1])
    tail_losses = [-r for r in sorted_rets[:tail_count]]
    cvar = max(0.0, sum(tail_losses) / len(tail_losses))

    return {
        "param_var_pct": param_var * 100.0,
        "param_var_usd": param_var * portfolio_value,
        "hist_var_pct": hist_var * 100.0,
        "hist_var_usd": hist_var * portfolio_value,
        "cvar_pct": cvar * 100.0,
        "cvar_usd": cvar * portfolio_value,
    }


if __name__ == "__main__":
    sample_hist = [100000.0, 101200.0, 99800.0, 102500.0]
    sample_rets = [
        (sample_hist[i] - sample_hist[i - 1]) / sample_hist[i - 1]
        for i in range(1, len(sample_hist))
    ]
    print("EWMA Vol (%):", round(calculate_ewma_volatility(sample_rets), 2))