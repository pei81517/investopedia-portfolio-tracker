import csv
import math


def load_portfolio_values(filename: str) -> list[float]:
    """Load historical portfolio total values from a CSV log file."""
    values: list[float] = []
    try:
        with open(filename, mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not row:
                    continue
                raw_val = row.get("total_value")
                if raw_val is not None and str(raw_val).strip() != "":
                    values.append(float(raw_val))
    except FileNotFoundError:
        return []
    return values


def calculate_max_drawdown(values: list[float]) -> float:
    """Calculate maximum drawdown as a percentage (e.g., -12.50 means -12.50%)."""
    if not values:
        return 0.0

    peak = values[0]
    max_dd_pct = 0.0

    for val in values:
        if val > peak:
            peak = val
        if peak > 0:
            dd_pct = ((val - peak) / peak) * 100.0
            if dd_pct < max_dd_pct:
                max_dd_pct = dd_pct

    return max_dd_pct


def calculate_annualized_volatility(returns: list[float], trading_days: int = 252) -> float:
    """Calculate annualized volatility from a list of period returns."""
    n = len(returns)
    if n < 2:
        return 0.0

    mean_ret = sum(returns) / n
    variance = sum((r - mean_ret) ** 2 for r in returns) / (n - 1)
    daily_vol = math.sqrt(variance)
    return daily_vol * math.sqrt(trading_days)


def calculate_annualized_sharpe(
    returns: list[float],
    risk_free_annual: float = 0.045,
    trading_days: int = 252,
) -> float:
    """Calculate annualized Sharpe ratio from a list of daily returns."""
    n = len(returns)
    if n < 2:
        return 0.0

    annualized_vol = calculate_annualized_volatility(returns, trading_days=trading_days)
    annualized_vol = calculate_annualized_volatility(returns, trading_days=trading_days)
    if annualized_vol == 0:
        return 0.0

    mean_daily = sum(returns) / n
    ann_return = mean_daily * trading_days
    return (ann_return - risk_free_annual) / annualized_vol

def calculate_beta(portfolio_returns: list[float], benchmark_returns: list[float]) -> float:
    """Calculate portfolio Beta relative to a market benchmark (e.g., SPY)."""
    n = min(len(portfolio_returns), len(benchmark_returns))
    if n < 2:
        return 1.0

    p_ret = portfolio_returns[-n:]
    b_ret = benchmark_returns[-n:]

    mean_p = sum(p_ret) / n
    mean_b = sum(b_ret) / n

    covariance = sum((p_ret[i] - mean_p) * (b_ret[i] - mean_b) for i in range(n)) / (n - 1)
    benchmark_variance = sum((b_ret[i] - mean_b) ** 2 for i in range(n)) / (n - 1)

    if benchmark_variance == 0:
        return 1.0
    return covariance / benchmark_variance


def calculate_alpha(
    portfolio_return_pct: float,
    benchmark_return_pct: float,
    beta: float,
    risk_free_rate_pct: float = 4.5,
) -> float:
    """Calculate Jensen's Alpha (%) over the period."""
    expected_return = risk_free_rate_pct + beta * (benchmark_return_pct - risk_free_rate_pct)
    return portfolio_return_pct - expected_return


if __name__ == "__main__":
    sample_values = [100000.0, 101200.0, 99800.0, 102500.0, 101900.0]
    worst_dd = calculate_max_drawdown(sample_values)
    print(f"Worst drawdown: {worst_dd:.2f}%")

    real_returns = [
        (sample_values[i] - sample_values[i - 1]) / sample_values[i - 1]
        for i in range(1, len(sample_values))
        if sample_values[i - 1] != 0
    ]
    returns_to_use = real_returns if len(real_returns) >= 2 else [0.008, -0.004, 0.011, 0.003, -0.002]
    ann_vol = calculate_annualized_volatility(returns_to_use)
    sharpe = calculate_annualized_sharpe(returns_to_use)
    print(f"Annualized Volatility:   {ann_vol:.2%}")
    print(f"Annualized Sharpe Ratio: {sharpe:.2f}")