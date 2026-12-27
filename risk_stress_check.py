import csv
import json
import math
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "daily_history.csv"
CACHE_FILE = BASE_DIR / "prices_cache.json"
SIGNALS_FILE = BASE_DIR / "signals_report.csv"
OUTPUT_FILE = BASE_DIR / "risk_stress_report.csv"

TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
FALLBACK_PRICES = {
    "VOO": 680.68,
    "VT": 150.92,
    "NVDA": 141.83,
    "GOOGL": 292.91,
}
SHOCK_SCENARIOS = {
    "covid_2020_replay": {"VOO": -0.34, "VT": -0.35, "NVDA": -0.31, "GOOGL": -0.30},
    "rates_tech_2022": {"VOO": -0.25, "VT": -0.26, "NVDA": -0.58, "GOOGL": -0.42},
    "ai_semis_correction": {"VOO": -0.10, "VT": -0.09, "NVDA": -0.32, "GOOGL": -0.16},
    "corr_spike_tail": {"VOO": -0.18, "VT": -0.19, "NVDA": -0.38, "GOOGL": -0.27},
}
ASSET_VOLS = {
    "VOO": 0.16,
    "VT": 0.15,
    "NVDA": 0.46,
    "GOOGL": 0.28,
}
FIELDNAMES = [
    "date",
    "scenario",
    "shock_type",
    "portfolio_impact_pct",
    "est_pnl_usd",
    "stressed_account_usd",
    "cash_buffer_ratio",
    "status",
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


def load_latest_state() -> tuple[float, float, dict[str, float]]:
    shares = {t: 0.0 for t in TICKERS}
    account_value = 100_000.0
    cash = 100_000.0

    if HISTORY_FILE.exists():
        with HISTORY_FILE.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        if rows:
            rows.sort(key=lambda r: (r.get("date") or "").strip())
            latest = rows[-1]
            account_value = parse_float(latest.get("account_value"), 100_000.0)
            cash = parse_float(latest.get("cash"), account_value)
            for t in TICKERS:
                shares[t] = parse_float(latest.get(f"{t}_sh"), 0.0)

    return account_value, cash, shares


def load_prices() -> dict[str, float]:
    prices = dict(FALLBACK_PRICES)
    if CACHE_FILE.exists():
        try:
            raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            for t in TICKERS:
                val = float(raw.get(t, prices[t]))
                if val > 0:
                    prices[t] = val
        except Exception:
            pass
    return prices


def load_signal_weights() -> dict[str, float] | None:
    if not SIGNALS_FILE.exists():
        return None
    with SIGNALS_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None
    weights: dict[str, float] = {}
    for r in rows:
        t = (r.get("ticker") or "").strip().upper()
        if t in TICKERS:
            weights[t] = parse_float(r.get("tilt_wt"), 0.0)
    total = sum(weights.values())
    if total <= 0:
        return None
    return {t: weights.get(t, 0.0) / total for t in TICKERS}


def parametric_var_cvar(weights: dict[str, float], account_value: float) -> list[dict[str, str]]:
    # Pairwise correlation proxy (higher across equities during stress)
    rho = 0.65
    var_p = 0.0
    for i, ti in enumerate(TICKERS):
        wi = weights[ti]
        vi = ASSET_VOLS[ti] / math.sqrt(252.0)
        var_p += (wi * vi) ** 2
        for j in range(i + 1, len(TICKERS)):
            tj = TICKERS[j]
            wj = weights[tj]
            vj = ASSET_VOLS[tj] / math.sqrt(252.0)
            var_p += 2.0 * wi * wj * rho * vi * vj

    daily_sigma = math.sqrt(max(var_p, 0.0))
    run_date = date.today().isoformat()
    out = []
    for label, z, cvar_mult in [
        ("var_95_1d", 1.645, 1.253),
        ("cvar_99_1d", 2.326, 1.145),
    ]:
        shock_pct = -(z * cvar_mult) * daily_sigma * 100.0
        pnl = account_value * (shock_pct / 100.0)
        stressed = account_value + pnl
        out.append(
            {
                "date": run_date,
                "scenario": label,
                "shock_type": "parametric",
                "portfolio_impact_pct": f"{shock_pct:+.2f}",
                "est_pnl_usd": f"{pnl:+.2f}",
                "stressed_account_usd": f"{stressed:.2f}",
                "cash_buffer_ratio": "n/a",
                "status": "WARN" if abs(shock_pct) > 4.0 else "PASS",
            }
        )
    return out


def main() -> None:
    run_date = date.today().isoformat()
    account_value, cash, shares = load_latest_state()
    prices = load_prices()

    pos_vals = {t: shares[t] * prices[t] for t in TICKERS}
    total_pos = sum(pos_vals.values())
    if total_pos > 0:
        weights = {t: pos_vals[t] / account_value for t in TICKERS}
        weight_mode = "actual_positions"
    else:
        weights = load_signal_weights() or {
            "VOO": 0.40,
            "VT": 0.30,
            "NVDA": 0.15,
            "GOOGL": 0.15,
        }
        weight_mode = "signal_tilts_proxy"

    rows: list[dict[str, str]] = []
    print(f"=== Risk Stress Check ({run_date}) | Weights: {weight_mode} ===")
    print(f"Account: ${account_value:,.2f} | Positions: ${total_pos:,.2f} | Cash: ${cash:,.2f}\n")

    for name, shocks in SHOCK_SCENARIOS.items():
        impact_pct = sum(weights[t] * shocks[t] for t in TICKERS) * 100.0
        pnl = account_value * (impact_pct / 100.0)
        stressed = max(account_value + pnl, 0.0)
        loss_abs = abs(min(pnl, 0.0))
        buffer_ratio = (cash / loss_abs) if loss_abs > 0 else 99.9
        status = "BREACH" if impact_pct <= -20.0 else ("WATCH" if impact_pct <= -10.0 else "PASS")

        rows.append(
            {
                "date": run_date,
                "scenario": name,
                "shock_type": "historical_replay",
                "portfolio_impact_pct": f"{impact_pct:+.2f}",
                "est_pnl_usd": f"{pnl:+.2f}",
                "stressed_account_usd": f"{stressed:.2f}",
                "cash_buffer_ratio": f"{buffer_ratio:.2f}" if loss_abs > 0 else "inf",
                "status": status,
            }
        )
        print(
            f"  {name:<20} | {impact_pct:>+6.2f}% | PnL ${pnl:>+9.2f} | "
            f"Buffer {buffer_ratio:>5.2f}x | {status}"
        )

    tail_rows = parametric_var_cvar(weights, account_value)
    rows.extend(tail_rows)
    for tr in tail_rows:
        print(
            f"  {tr['scenario']:<20} | {tr['portfolio_impact_pct']:>7}% | "
            f"PnL ${tr['est_pnl_usd']:>9} | {tr['status']}"
        )

    with OUTPUT_FILE.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved {OUTPUT_FILE}")


if __name__ == "__main__":
    main()