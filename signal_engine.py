import csv
import json
import math
from datetime import date
from pathlib import Path

try:
    import yfinance as yf
except ImportError:
    yf = None

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "daily_history.csv"
CACHE_FILE = BASE_DIR / "prices_cache.json"
OUTPUT_FILE = BASE_DIR / "signals_report.csv"

TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
BASE_TARGETS = {
    "VOO": 0.40,
    "VT": 0.30,
    "NVDA": 0.15,
    "GOOGL": 0.15,
}
FALLBACK_PRICES = {
    "VOO": 680.68,
    "VT": 150.92,
    "NVDA": 141.83,
    "GOOGL": 292.91,
}
FIELDNAMES = [
    "date",
    "ticker",
    "regime",
    "mom_20d_pct",
    "mom_60d_pct",
    "ann_vol_pct",
    "drawdown_pct",
    "raw_score",
    "base_wt",
    "tilt_wt",
    "signal",
]


def parse_float(value: str | None, default: float = 0.0) -> float:
    if value is None:
        return default
    cleaned = value.replace("$", "").replace(",", "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def load_portfolio_drawdown() -> float:
    if not HISTORY_FILE.exists():
        return 0.0
    with HISTORY_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    vals = [parse_float(r.get("account_value"), -1.0) for r in rows]
    vals = [v for v in vals if v > 0]
    if not vals:
        return 0.0
    peak = max(vals)
    return ((peak - vals[-1]) / peak * 100.0) if peak > 0 else 0.0


def load_close_series(tickers: list[str]) -> dict[str, list[float]]:
    series_map: dict[str, list[float]] = {t: [] for t in tickers}

    if yf is not None:
        try:
            data = yf.download(
                tickers,
                period="6mo",
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
            )
            if data is not None and not data.empty:
                close = data["Close"] if "Close" in data else data
                for t in tickers:
                    if hasattr(close, "columns") and t in close.columns:
                        s = [float(x) for x in close[t].dropna().tolist() if float(x) > 0]
                        series_map[t] = s
                    elif hasattr(close, "columns") and getattr(close.columns, "nlevels", 1) > 1:
                        for col in close.columns:
                            if t in col:
                                s = [float(x) for x in close[col].dropna().tolist() if float(x) > 0]
                                series_map[t] = s
                                break
        except Exception:
            pass

    cached: dict[str, float] = dict(FALLBACK_PRICES)
    if CACHE_FILE.exists():
        try:
            raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            for t in tickers:
                px = float(raw.get(t, cached[t]))
                if px > 0:
                    cached[t] = px
        except Exception:
            pass

    for t in tickers:
        if len(series_map[t]) < 25:
            base = cached[t]
            series_map[t] = [base * (1.0 + 0.001 * i) for i in range(65)]

    return series_map


def compute_factors(closes: list[float]) -> tuple[float, float, float]:
    mom_20 = (closes[-1] / closes[-21] - 1.0) * 100.0 if len(closes) >= 21 else 0.0
    mom_60 = (closes[-1] / closes[-61] - 1.0) * 100.0 if len(closes) >= 61 else mom_20

    rets = [
        (closes[i] - closes[i - 1]) / closes[i - 1]
        for i in range(1, len(closes))
        if closes[i - 1] > 0
    ]
    window = rets[-20:] if len(rets) >= 20 else rets
    if len(window) >= 2:
        mean_r = sum(window) / len(window)
        var_r = sum((r - mean_r) ** 2 for r in window) / (len(window) - 1)
        vol_pct = math.sqrt(var_r) * math.sqrt(252) * 100.0
    else:
        vol_pct = 20.0
    return mom_20, mom_60, vol_pct


def classify_regime(drawdown_pct: float, avg_mom_20: float) -> tuple[str, float]:
    if drawdown_pct >= 8.0 or avg_mom_20 < -3.0:
        return "RISK_OFF", 0.35
    if avg_mom_20 > 2.0 and drawdown_pct < 4.0:
        return "TREND_UP", 1.00
    return "CHOP_NEUTRAL", 0.65


def main() -> None:
    run_date = date.today().isoformat()
    drawdown_pct = load_portfolio_drawdown()
    series_map = load_close_series(TICKERS)

    factor_rows = []
    for t in TICKERS:
        m20, m60, vol_pct = compute_factors(series_map[t])
        # Risk-adjusted momentum composite (vol-penalized)
        safe_vol = max(vol_pct, 8.0)
        raw_score = (0.6 * m20 + 0.4 * m60) / (safe_vol / 15.0)
        factor_rows.append((t, m20, m60, vol_pct, raw_score))

    avg_mom_20 = sum(r[1] for r in factor_rows) / len(factor_rows)
    regime, conviction = classify_regime(drawdown_pct, avg_mom_20)

    # Bounded softmax-style tilt around BASE_TARGETS (max +/- 6% shift)
    raw_tilts = {}
    for t, _, _, _, score in factor_rows:
        bounded = max(-1.0, min(1.0, score / 10.0))
        raw_tilts[t] = BASE_TARGETS[t] + (bounded * 0.06 * conviction)

    total_tilt = sum(max(v, 0.01) for v in raw_tilts.values())
    tilt_weights = {t: max(raw_tilts[t], 0.01) / total_tilt for t in TICKERS}

    report_rows = []
    print(f"=== Signal Engine ({run_date}) | Regime: {regime} | DD: {drawdown_pct:.2f}% ===")
    for t, m20, m60, vol_pct, score in factor_rows:
        base_wt = BASE_TARGETS[t]
        tilt_wt = tilt_weights[t]
        delta_bp = (tilt_wt - base_wt) * 10000.0
        if delta_bp >= 150:
            signal = "OVERWEIGHT"
        elif delta_bp <= -150:
            signal = "UNDERWEIGHT"
        else:
            signal = "NEUTRAL"

        report_rows.append(
            {
                "date": run_date,
                "ticker": t,
                "regime": regime,
                "mom_20d_pct": f"{m20:+.2f}",
                "mom_60d_pct": f"{m60:+.2f}",
                "ann_vol_pct": f"{vol_pct:.2f}",
                "drawdown_pct": f"{drawdown_pct:.2f}",
                "raw_score": f"{score:+.3f}",
                "base_wt": f"{base_wt:.4f}",
                "tilt_wt": f"{tilt_wt:.4f}",
                "signal": signal,
            }
        )
        print(
            f"  {t:<6} | m20 {m20:>+6.2f}% | vol {vol_pct:>5.1f}% | "
            f"score {score:>+6.2f} | wt {base_wt*100:>4.1f}% -> {tilt_wt*100:>4.1f}% ({signal})"
        )

    with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(report_rows)

    print(f"\nSaved {OUTPUT_FILE}")


if __name__ == "__main__":
    main()