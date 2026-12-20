import csv
from pathlib import Path
import yfinance as yf

TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
BASE_DIR = Path("/Users/pei/investopedia-tracker")


def load_latest_weights(history_path: Path) -> dict[str, float]:
    if not history_path.exists():
        return {t: 1 / len(TICKERS) for t in TICKERS}
    with history_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {t: 1 / len(TICKERS) for t in TICKERS}
    last = rows[-1]
    weights = {}
    for t in TICKERS:
        raw = last.get(f"{t}_weight", "")
        try:
            weights[t] = float(raw)
        except (TypeError, ValueError):
            weights[t] = 0.0
    total = sum(weights.values())
    if total <= 0:
        return {t: 1 / len(TICKERS) for t in TICKERS}
    return {t: w / total for t, w in weights.items()}


def fetch_returns_and_drawdown(tickers: list[str]) -> dict[str, dict[str, float]]:
    data = yf.download(tickers, period="6mo", auto_adjust=True, progress=False)
    close = data["Close"]
    summary = {}
    for t in tickers:
        series = close[t].dropna()
        peak = series.cummax()
        drawdown = (series - peak) / peak
        ret_1m = (series.iloc[-1] / series.iloc[-22] - 1) * 100 if len(series) >= 22 else 0.0
        vol_ann = series.pct_change().dropna().std() * (252 ** 0.5) * 100
        summary[t] = {
            "last": float(series.iloc[-1]),
            "ret_1m_pct": float(ret_1m),
            "max_dd_6m_pct": float(drawdown.min() * 100),
            "ann_vol_pct": float(vol_ann),
        }
    return summary


def main() -> None:
    weights = load_latest_weights(BASE_DIR / "daily_history.csv")
    stats = fetch_returns_and_drawdown(TICKERS)

    print("Ticker | Weight | Last Price | 1M Return | 6M Max DD | Ann. Vol")
    print("-" * 68)
    weighted_dd = 0.0
    for t in TICKERS:
        w = weights[t]
        s = stats[t]
        weighted_dd += w * s["max_dd_6m_pct"]
        print(
            f"{t:6} | {w*100:5.1f}% | {s['last']:10.2f} | "
            f"{s['ret_1m_pct']:+8.2f}% | {s['max_dd_6m_pct']:8.2f}% | {s['ann_vol_pct']:7.2f}%"
        )
    print("-" * 68)
    print(f"Approx. weight-adjusted 6M drawdown exposure: {weighted_dd:.2f}%")


if __name__ == "__main__":
    main()