# Investopedia Portfolio Tracker & Pure-Python Risk Engine

A modular, pure-Python portfolio tracker and quantitative risk engine built for the **Investopedia Stock Simulator** (`VOO`, `VT`, `NVDA`, `GOOGL`) with automated CSV logging and regime-aware stress testing.

## Architecture
- `daily_tracker.py`: Fetches market data via `yfinance`, loads trade history from `trades.csv`, upserts daily snapshots in `daily_history.csv`, computes portfolio diagnostics, and prints rebalancing + stress-test reports.
- `analytics_test.py`: Zero-external-math-dependency quantitative library implementing risk attribution, optimization, regime detection, and Cholesky Monte Carlo simulation.
- `trades.csv` & `daily_history.csv`: Simulated trade ledger and daily portfolio valuation history.

## Quantitative Methods
- **Tail Risk & Volatility**: Realized annualized volatility, EWMA volatility, max drawdown, CAPM beta/alpha vs. `SPY`, and 95% Parametric VaR, Historical VaR, and Expected Shortfall (CVaR).
- **Correlated Monte Carlo**: Lower-triangular Cholesky decomposition with Box-Muller normal draws over a 20-day horizon (2,000 paths), tracking `-15%` stop-loss breach probability.
- **Portfolio Optimization & Attribution**: Euler variance risk contributions, simplex-projected Max-Sharpe weights, and Equal Risk Contribution (Risk Parity) via multiplicative gradient updates.
- **Regime Detection & Stress Testing**: Fast-vs-baseline volatility ratio (`NORMAL`, `LOW_VOL`, `HIGH_VOL`) feeding `shock_multiplier` directly into simulations, plus side-by-side `1.50x` stress comparisons.

## Key Engineering Takeaway (Latest Stress Run)
In a `1.50x` volatility stress test, shifting from current weights to Equal Risk Contribution (Risk Parity) is **not** automatically safer:
- Current portfolio (`1.00x` vol): 95% VaR `-$12,580.26` | CVaR `-$14,746.67` | `-15%` breach `2.7%`
- Current portfolio (`1.50x` stress): 95% VaR `-$17,274.00` | CVaR `-$20,358.20` | `-15%` breach `14.2%`
- ERC portfolio (`1.50x` stress): 95% VaR `-$20,496.29` | CVaR `-$24,011.80` | `-15%` breach `23.5%`

Because Risk Parity equalizes variance shares rather than capping downside tails, tilting toward higher-volatility names (`NVDA`, `GOOGL`) can amplify stressed drawdowns.

## Environment & Workflow
- Built in **Thonny (Python 3)** on macOS with `yfinance`.
- Market check & sync routine aligns with US trading hours (**03:30–10:00 NZDT**), updating `trades.csv` and `daily_history.csv` before committing snapshots.

## Limitations & Disclaimer
Educational simulation only—not financial advice. Paper trading excludes live slippage, liquidity constraints, taxes, and behavioral drawdowns.
