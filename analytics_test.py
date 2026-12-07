import math

STOP_LOSS_THRESHOLD = -0.15
TRADING_DAYS_PER_YEAR = 252


def calculate_max_drawdown(values: list[float]) -> float:
    if not values:
        return 0.0

    peak = values[0]
    max_dd = 0.0

    for val in values:
        if val > peak:
            peak = val
        drawdown = (val - peak) / peak
        if drawdown < max_dd:
            max_dd = drawdown

    if max_dd <= STOP_LOSS_THRESHOLD:
        print(f"ALERT: Max drawdown {max_dd:.2%} hit or exceeded -15.00% stop-loss!")

    return max_dd


def calculate_annualized_volatility(daily_returns: list[float]) -> float:
    n = len(daily_returns)
    if n < 2:
        return 0.0

    mean_return = sum(daily_returns) / n
    variance = sum((r - mean_return) ** 2 for r in daily_returns) / (n - 1)
    daily_std = math.sqrt(variance)
    return daily_std * math.sqrt(TRADING_DAYS_PER_YEAR)


def calculate_annualized_sharpe(
    daily_returns: list[float], risk_free_rate: float = 0.04
) -> float:
    vol = calculate_annualized_volatility(daily_returns)
    if vol == 0.0:
        return 0.0

    mean_daily = sum(daily_returns) / len(daily_returns)
    annualized_return = mean_daily * TRADING_DAYS_PER_YEAR
    return (annualized_return - risk_free_rate) / vol


if __name__ == "__main__":
    sample_values = [100000.0, 102500.0, 98692.80, 84000.0]
    worst_dd = calculate_max_drawdown(sample_values)
    print(f"Worst drawdown: {worst_dd:.2%}")

    sample_returns = [0.008, -0.004, 0.011, 0.003, -0.002]
    ann_vol = calculate_annualized_volatility(sample_returns)
    sharpe = calculate_annualized_sharpe(sample_returns)
    print(f"Annualized Volatility: {ann_vol:.2%}")
    print(f"Annualized Sharpe Ratio: {sharpe:.2f}")