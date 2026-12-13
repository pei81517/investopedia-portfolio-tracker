import math


def calculate_max_drawdown(values):
    """Calculate maximum peak-to-trough drawdown as a percentage (e.g., -12.5 for -12.5%)."""
    if not values:
        return 0.0
    peak = values[0]
    max_dd_pct = 0.0
    for v in values:
        if v > peak:
            peak = v
        if peak != 0:
            dd_pct = ((v - peak) / peak) * 100.0
            if dd_pct < max_dd_pct:
                max_dd_pct = dd_pct
    return max_dd_pct


def calculate_annualized_volatility(returns, trading_days=252):
    """Calculate annualized volatility as a percentage from daily decimal returns."""
    if len(returns) < 2:
        return 0.0
    mean_r = sum(returns) / len(returns)
    variance = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
    daily_vol = math.sqrt(variance)
    return daily_vol * math.sqrt(trading_days) * 100.0


def calculate_annualized_sharpe(returns, risk_free_annual=0.045, trading_days=252):
    """Calculate annualized Sharpe ratio from daily decimal returns."""
    if len(returns) < 2:
        return 0.0
    mean_r = sum(returns) / len(returns)
    variance = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
    if variance == 0:
        return 0.0
    daily_vol = math.sqrt(variance)
    daily_rf = (1.0 + risk_free_annual) ** (1.0 / trading_days) - 1.0
    excess_daily = mean_r - daily_rf
    return (excess_daily / daily_vol) * math.sqrt(trading_days)


def calculate_beta(portfolio_returns, benchmark_returns):
    """Calculate portfolio Beta relative to a benchmark series."""
    n = min(len(portfolio_returns), len(benchmark_returns))
    if n < 2:
        return 0.0
    p = portfolio_returns[:n]
    b = benchmark_returns[:n]
    mean_p = sum(p) / n
    mean_b = sum(b) / n
    cov = sum((p[i] - mean_p) * (b[i] - mean_b) for i in range(n)) / (n - 1)
    var_b = sum((b[i] - mean_b) ** 2 for i in range(n)) / (n - 1)
    if var_b == 0:
        return 0.0
    return cov / var_b


def calculate_alpha(
    portfolio_return_pct: float,
    benchmark_return_pct: float,
    beta: float,
    risk_free_rate_pct: float = 4.5,
) -> float:
    """Calculate Jensen's Alpha (%) over the period."""
    expected_return = risk_free_rate_pct + beta * (benchmark_return_pct - risk_free_rate_pct)
    return portfolio_return_pct - expected_return


def calculate_ewma_volatility(returns, decay=0.94, trading_days=252):
    """Calculate annualized EWMA volatility (%) using RiskMetrics decay (default 0.94)."""
    if len(returns) < 2:
        return 0.0
    variance = returns[0] ** 2
    for r in returns[1:]:
        variance = decay * variance + (1.0 - decay) * (r ** 2)
    return math.sqrt(variance) * math.sqrt(trading_days) * 100.0


if __name__ == "__main__":
    sample_values = [100000.0, 101200.0, 99800.0, 102500.0, 101900.0]
    worst_dd = calculate_max_drawdown(sample_values)
    print(f"Worst drawdown:        {worst_dd:.2f}%")

    real_returns = [
        (sample_values[i] - sample_values[i - 1]) / sample_values[i - 1]
        for i in range(1, len(sample_values))
        if sample_values[i - 1] != 0
    ]
    returns_to_use = real_returns if len(real_returns) >= 2 else [0.008, -0.004, 0.011, 0.003, -0.002]

    ann_vol = calculate_annualized_volatility(returns_to_use)
    sharpe = calculate_annualized_sharpe(returns_to_use)
    ewma_vol = calculate_ewma_volatility(returns_to_use)

    print(f"Annualized Volatility: {ann_vol:.2f}%")
    print(f"Annualized Sharpe:     {sharpe:.2f}")
    print(f"EWMA Volatility:       {ewma_vol:.2f}%")