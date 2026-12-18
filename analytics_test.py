import math
import random


def calculate_max_drawdown(portfolio_values):
    """Return worst peak-to-trough percentage drawdown (negative or 0.0)."""
    if not portfolio_values:
        return 0.0
    peak = portfolio_values[0]
    worst_dd = 0.0
    for val in portfolio_values:
        if val > peak:
            peak = val
        if peak > 0:
            dd = ((val - peak) / peak) * 100.0
            if dd < worst_dd:
                worst_dd = dd
    return worst_dd


def calculate_annualized_volatility(daily_returns, trading_days=252):
    """Return annualized volatility as a percentage."""
    n = len(daily_returns)
    if n < 2:
        return 0.0
    mean_r = sum(daily_returns) / n
    var_r = sum((r - mean_r) ** 2 for r in daily_returns) / (n - 1)
    return math.sqrt(max(0.0, var_r)) * math.sqrt(trading_days) * 100.0


def calculate_ewma_volatility(daily_returns, lambda_decay=0.94, trading_days=252):
    """Return EWMA annualized volatility as a percentage."""
    if not daily_returns:
        return 0.0
    ewma_var = daily_returns[0] ** 2
    for r in daily_returns[1:]:
        ewma_var = lambda_decay * ewma_var + (1.0 - lambda_decay) * (r ** 2)
    return math.sqrt(max(0.0, ewma_var)) * math.sqrt(trading_days) * 100.0


def calculate_annualized_sharpe(daily_returns, risk_free_annual=0.04, trading_days=252):
    """Return annualized Sharpe ratio using daily excess returns."""
    n = len(daily_returns)
    if n < 2:
        return 0.0
    rf_daily = risk_free_annual / trading_days
    excess = [r - rf_daily for r in daily_returns]
    mean_ex = sum(excess) / n
    var_ex = sum((x - mean_ex) ** 2 for x in excess) / (n - 1)
    std_ex = math.sqrt(max(0.0, var_ex))
    if std_ex == 0:
        return 0.0
    return (mean_ex / std_ex) * math.sqrt(trading_days)


def calculate_beta(portfolio_returns, benchmark_returns):
    """Return CAPM beta of portfolio returns relative to benchmark returns."""
    n = min(len(portfolio_returns), len(benchmark_returns))
    if n < 2:
        return 0.0
    p_slice = portfolio_returns[-n:]
    b_slice = benchmark_returns[-n:]
    mean_p = sum(p_slice) / n
    mean_b = sum(b_slice) / n
    cov = sum((p_slice[i] - mean_p) * (b_slice[i] - mean_b) for i in range(n))
    var_b = sum((b_slice[i] - mean_b) ** 2 for i in range(n))
    if var_b == 0:
        return 0.0
    return cov / var_b


def calculate_alpha(portfolio_return_pct, benchmark_return_pct, beta, rf_pct=4.0):
    """Return Jensen's alpha in percentage points."""
    return portfolio_return_pct - (rf_pct + beta * (benchmark_return_pct - rf_pct))


def analyze_positions(holdings, total_portfolio_value, stop_loss_pct=-15.0):
    """Compute weight %, unrealized P&L %, market value, and stop-loss alert flag."""
    results = []
    for pos in holdings:
        shares = pos.get("shares", 0.0)
        entry = pos.get("entry_price", 0.0)
        price = pos.get("current_price", 0.0)
        mkt_val = shares * price
        weight_pct = (mkt_val / total_portfolio_value * 100.0) if total_portfolio_value > 0 else 0.0
        pnl_pct = ((price - entry) / entry * 100.0) if entry > 0 else 0.0
        stop_alert = pnl_pct <= stop_loss_pct
        results.append(
            {
                "ticker": pos.get("ticker", ""),
                "shares": shares,
                "entry_price": entry,
                "current_price": price,
                "market_value": mkt_val,
                "weight_pct": weight_pct,
                "pnl_pct": pnl_pct,
                "stop_alert": stop_alert,
            }
        )
    return results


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


def cholesky_lower(matrix):
    """Compute lower-triangular Cholesky factor L such that L @ L.T ≈ matrix."""
    n = len(matrix)
    lower = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            dot_sum = sum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                diag = max(1e-12, matrix[i][i] - dot_sum)
                lower[i][j] = math.sqrt(diag)
            else:
                denom = lower[j][j]
                lower[i][j] = (matrix[i][j] - dot_sum) / denom if denom > 0 else 0.0
    return lower


def sample_standard_normal(rng):
    """Box-Muller transform for a standard normal N(0, 1) draw."""
    u1 = max(1e-12, rng.random())
    u2 = rng.random()
    return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


def run_monte_carlo_simulation(
    returns_by_ticker,
    weights_by_ticker,
    current_value,
    horizon_days=20,
    num_sims=2000,
    stop_loss_pct=-15.0,
    seed=42,
):
    """Simulate correlated multi-asset paths and return terminal risk stats."""
    tickers = [t for t in sorted(weights_by_ticker.keys()) if t in returns_by_ticker]
    if not tickers or current_value <= 0:
        return {
            "expected_value": current_value,
            "mc_var_95_usd": 0.0,
            "mc_cvar_95_usd": 0.0,
            "prob_stop_loss_pct": 0.0,
        }

    aligned_len = min(len(returns_by_ticker[t]) for t in tickers)
    if aligned_len < 5:
        return {
            "expected_value": current_value,
            "mc_var_95_usd": 0.0,
            "mc_cvar_95_usd": 0.0,
            "prob_stop_loss_pct": 0.0,
        }

    series = [returns_by_ticker[t][-aligned_len:] for t in tickers]
    weights = [weights_by_ticker[t] for t in tickers]
    m = len(tickers)
    means = [sum(s) / aligned_len for s in series]

    cov_matrix = [[0.0] * m for _ in range(m)]
    for i in range(m):
        for j in range(i, m):
            cov = sum(
                (series[i][k] - means[i]) * (series[j][k] - means[j])
                for k in range(aligned_len)
            ) / (aligned_len - 1)
            cov_matrix[i][j] = cov
            cov_matrix[j][i] = cov

    chol = cholesky_lower(cov_matrix)
    rng = random.Random(seed)
    terminal_values = []
    breach_count = 0
    stop_floor = current_value * (1.0 + stop_loss_pct / 100.0)

    for _ in range(num_sims):
        val = current_value
        breached = False
        for _ in range(horizon_days):
            z = [sample_standard_normal(rng) for _ in range(m)]
            correlated_shocks = [
                means[i] + sum(chol[i][j] * z[j] for j in range(i + 1))
                for i in range(m)
            ]
            port_step_ret = sum(weights[i] * correlated_shocks[i] for i in range(m))
            val = max(0.0, val * (1.0 + port_step_ret))
            if val <= stop_floor:
                breached = True
        terminal_values.append(val)
        if breached:
            breach_count += 1

    losses = [max(0.0, current_value - tv) for tv in terminal_values]
    losses.sort()
    tail_idx = max(0, int(0.95 * len(losses)) - 1)
    mc_var_95 = losses[tail_idx]
    tail_slice = losses[tail_idx:]
    mc_cvar_95 = sum(tail_slice) / len(tail_slice) if tail_slice else 0.0

    return {
        "expected_value": sum(terminal_values) / len(terminal_values),
        "mc_var_95_usd": mc_var_95,
        "mc_cvar_95_usd": mc_cvar_95,
        "prob_stop_loss_pct": (breach_count / num_sims) * 100.0,
    }


def calculate_risk_contributions(cov_matrix, weights):
    """Return each asset's fractional contribution to total portfolio variance (sums to 1.0)."""
    m = len(weights)
    if m == 0:
        return []
    sigma_w = [
        sum(cov_matrix[i][j] * weights[j] for j in range(m))
        for i in range(m)
    ]
    port_var = sum(weights[i] * sigma_w[i] for i in range(m))
    if port_var <= 1e-16:
        return [1.0 / m for _ in range(m)]
    return [(weights[i] * sigma_w[i]) / port_var for i in range(m)]


def project_onto_simplex(v):
    """Euclidean projection of vector v onto the probability simplex {w >= 0, sum(w) = 1}."""
    n = len(v)
    if n == 0:
        return []
    u = sorted(v, reverse=True)
    cssv = 0.0
    rho = -1
    for j in range(n):
        cssv += u[j]
        t = (cssv - 1.0) / (j + 1)
        if u[j] - t > 0:
            rho = j
    theta = (sum(u[: rho + 1]) - 1.0) / (rho + 1)
    return [max(0.0, x - theta) for x in v]


def optimize_max_sharpe_weights(
    returns_by_ticker,
    risk_free_annual=0.04,
    steps=400,
    lr=0.05,
    max_weight=0.50,
):
    """Find long-only, capped weights maximizing annualized Sharpe via projected gradient ascent."""
    tickers = sorted(returns_by_ticker.keys())
    m = len(tickers)
    if m == 0:
        return {}
    aligned_len = min(len(returns_by_ticker[t]) for t in tickers)
    if aligned_len < 5:
        return {t: 1.0 / m for t in tickers}

    series = [returns_by_ticker[t][-aligned_len:] for t in tickers]
    rf_daily = risk_free_annual / 252.0
    excess_means = [(sum(s) / aligned_len) - rf_daily for s in series]

    cov_matrix = [[0.0] * m for _ in range(m)]
    for i in range(m):
        for j in range(i, m):
            m_i = sum(series[i]) / aligned_len
            m_j = sum(series[j]) / aligned_len
            cov = sum(
                (series[i][k] - m_i) * (series[j][k] - m_j)
                for k in range(aligned_len)
            ) / (aligned_len - 1)
            if i == j:
                cov += 1e-8
            cov_matrix[i][j] = cov
            cov_matrix[j][i] = cov

    w = [1.0 / m for _ in range(m)]
    best_w = list(w)
    best_sharpe = -1e9

    for _ in range(steps):
        mu_p = sum(w[i] * excess_means[i] for i in range(m))
        sigma_w = [
            sum(cov_matrix[i][j] * w[j] for j in range(m))
            for i in range(m)
        ]
        var_p = max(1e-12, sum(w[i] * sigma_w[i] for i in range(m)))
        std_p = math.sqrt(var_p)
        sharpe = (mu_p / std_p) * math.sqrt(252.0)

        if sharpe > best_sharpe:
            best_sharpe = sharpe
            best_w = list(w)

        denom = var_p * std_p
        grad = [
            (excess_means[i] * var_p - mu_p * sigma_w[i]) / denom
            for i in range(m)
        ]
        candidate = [min(max_weight, w[i] + lr * grad[i]) for i in range(m)]
        w = project_onto_simplex(candidate)

    return {tickers[i]: best_w[i] for i in range(m)}

def detect_volatility_regime(daily_returns, short_lambda=0.90, long_window=60):
    """Compare fast EWMA vol to baseline realized vol to classify market regime."""
    n = len(daily_returns)
    if n < 10:
        return {"regime": "NORMAL", "ratio": 1.0, "shock_multiplier": 1.0}

    fast_vol = calculate_ewma_volatility(daily_returns, lambda_decay=short_lambda)
    baseline_slice = daily_returns[-min(n, long_window) :]
    base_vol = calculate_annualized_volatility(baseline_slice)

    ratio = (fast_vol / base_vol) if base_vol > 1e-9 else 1.0
    if ratio >= 1.25:
        return {"regime": "HIGH_VOL", "ratio": ratio, "shock_multiplier": min(1.5, ratio)}
    elif ratio <= 0.80:
        return {"regime": "LOW_VOL", "ratio": ratio, "shock_multiplier": max(0.8, ratio)}
    return {"regime": "NORMAL", "ratio": ratio, "shock_multiplier": 1.0}


def optimize_erc_weights(cov_matrix, tickers, steps=500, lr=0.05):
    """
    Equal Risk Contribution (Risk Parity) via multiplicative gradient updates.
    Finds long-only weights summing to 1 so every asset contributes 1/N of portfolio variance.
    """
    m = len(tickers)
    if m == 0:
        return {}
    if m == 1:
        return {tickers[0]: 1.0}

    target_rc = 1.0 / m
    w = [1.0 / m for _ in range(m)]

    for _ in range(steps):
        rc = calculate_risk_contributions(cov_matrix, w)
        # Scale each weight inversely to its current risk-share overshoot
        updated = [max(1e-6, w[i] * ((target_rc / max(1e-6, rc[i])) ** lr)) for i in range(m)]
        total_w = sum(updated)
        w = [x / total_w for x in updated]

    return {tickers[i]: w[i] for i in range(m)}
if __name__ == "__main__":
    sample_hist = [100000.0, 101200.0, 99800.0, 102500.0]
    sample_rets = [
        (sample_hist[i] - sample_hist[i - 1]) / sample_hist[i - 1]
        for i in range(1, len(sample_hist))
    ]
    print("EWMA Vol (%):", round(calculate_ewma_volatility(sample_rets), 2))