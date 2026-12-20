import csv
import math
from datetime import datetime
from pathlib import Path
import yfinance as yf

BASE_DIR = Path("/Users/pei/investopedia-tracker")
REPORT_FILE = BASE_DIR / "signals_report.csv"
TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
RISK_FREE_ANNUAL = 0.042


def compute_ema(prices: list[float], span: int) -> list[float]:
    alpha = 2.0 / (span + 1)
    ema = [prices[0]]
    for p in prices[1:]:
        ema.append(alpha * p + (1.0 - alpha) * ema[-1])
    return ema


def compute_rsi(prices: list[float], period: int = 14) -> float:
    if len(prices) <= period:
        return 50.0
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    recent = deltas[-period:]
    gains = [d for d in recent if d > 0]
    losses = [-d for d in recent if d < 0]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def sharpe_ratio(daily_returns: list[float]) -> float:
    if len(daily_returns) < 2:
        return 0.0
    rf_daily = RISK_FREE_ANNUAL / 252.0
    excess = [r - rf_daily for r in daily_returns]
    mean_ex = sum(excess) / len(excess)
    std_ex = math.sqrt(sum((x - mean_ex) ** 2 for x in excess) / (len(excess) - 1))
    if std_ex == 0:
        return 0.0
    return (mean_ex / std_ex) * math.sqrt(252.0)


def backtest_ema_crossover(prices: list[float]) -> dict[str, float]:
    ema_fast = compute_ema(prices, 12)
    ema_slow = compute_ema(prices, 26)

    bh_returns = [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices))]
    strat_returns = []

    for i in range(1, len(prices)):
        # Signal decided at prior close (i - 1) to avoid look-ahead bias
        in_market = 1.0 if ema_fast[i - 1] > ema_slow[i - 1] else 0.0
        strat_returns.append(in_market * bh_returns[i - 1])

    bh_cum = math.prod(1.0 + r for r in bh_returns) - 1.0
    strat_cum = math.prod(1.0 + r for r in strat_returns) - 1.0

    return {
        "bh_return_pct": bh_cum * 100.0,
        "strat_return_pct": strat_cum * 100.0,
        "bh_sharpe": sharpe_ratio(bh_returns),
        "strat_sharpe": sharpe_ratio(strat_returns),
        "signal": "LONG" if ema_fast[-1] > ema_slow[-1] else "CASH",
    }


def main() -> None:
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    rows_out = []

    for ticker in TICKERS:
        df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True)
        closes = [float(x) for x in df["Close"].squeeze().dropna().tolist()]
        if len(closes) < 30:
            print(f"Skipping {ticker}: insufficient history.")
            continue

        rsi_val = compute_rsi(closes, 14)
        bt = backtest_ema_crossover(closes)

        row = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ticker": ticker,
            "last_close": f"{closes[-1]:.2f}",
            "rsi_14": f"{rsi_val:.2f}",
            "ema_signal": bt["signal"],
            "buy_hold_1y_pct": f"{bt['bh_return_pct']:+.2f}",
            "ema_strat_1y_pct": f"{bt['strat_return_pct']:+.2f}",
            "buy_hold_sharpe": f"{bt['bh_sharpe']:.2f}",
            "ema_strat_sharpe": f"{bt['strat_sharpe']:.2f}",
        }
        rows_out.append(row)
        print(
            f"{ticker:5s} | Close: ${row['last_close']:>7s} | RSI: {row['rsi_14']:>5s} | "
            f"Signal: {row['ema_signal']:4s} | Strat 1Y: {row['ema_strat_1y_pct']:>7s}% "
            f"(Sharpe {row['ema_strat_sharpe']})"
        )

    if rows_out:
        with REPORT_FILE.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
            writer.writeheader()
            writer.writerows(rows_out)
        print(f"\nSaved report to {REPORT_FILE}")


if __name__ == "__main__":
    main()