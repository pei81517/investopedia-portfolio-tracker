import csv
from datetime import date
from pathlib import Path

try:
    import yfinance as yf
except ImportError:
    yf = None

BASE_DIR = Path(__file__).resolve().parent
TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
STARTING_CASH = 100_000.00
FALLBACK_PRICES = {
    "VOO": 680.68,
    "VT": 150.92,
    "NVDA": 141.83,
    "GOOGL": 292.91,
}
HISTORY_FIELDS = [
    "date",
    "account_value",
    "cash",
    "cash_pct",
    "ret_pct",
    "VOO_sh",
    "VT_sh",
    "NVDA_sh",
    "GOOGL_sh",
]


def resolve_trades_path() -> tuple[Path, bool]:
    clean = BASE_DIR / "trades.csv"
    spaced = BASE_DIR / "trades .csv"
    if clean.exists():
        return clean, spaced.exists()
    if spaced.exists():
        return spaced, False
    return clean, False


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


def load_positions_and_cash(trades_path: Path) -> tuple[dict[str, float], float, int]:
    shares = {t: 0.0 for t in TICKERS}
    cash = STARTING_CASH
    parsed_rows = 0

    if not trades_path.exists():
        return shares, cash, 0

    with trades_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            ticker = (norm.get("ticker") or norm.get("symbol") or "").upper()
            if ticker not in shares:
                continue

            side = (norm.get("side") or norm.get("action") or "").lower()
            qty = parse_float(
                norm.get("shares") or norm.get("quantity") or norm.get("qty")
            )
            price = parse_float(
                norm.get("price") or norm.get("fill_price") or norm.get("avg_price")
            )
            if qty <= 0:
                continue

            parsed_rows += 1
            if side in {"buy", "b"}:
                shares[ticker] += qty
                if price > 0:
                    cash -= qty * price
            elif side in {"sell", "s"}:
                shares[ticker] -= qty
                if price > 0:
                    cash += qty * price

    return shares, cash, parsed_rows


def fetch_prices(tickers: list[str]) -> dict[str, float]:
    prices = dict(FALLBACK_PRICES)
    if yf is None:
        return prices

    try:
        data = yf.download(
            tickers,
            period="5d",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        if data is not None and not data.empty:
            close = data["Close"] if "Close" in data else data
            for t in tickers:
                if hasattr(close, "columns") and t in close.columns:
                    series = close[t].dropna()
                    if not series.empty:
                        prices[t] = float(series.iloc[-1])
                elif len(tickers) == 1:
                    series = close.dropna()
                    if not series.empty:
                        prices[t] = float(series.iloc[-1])
    except Exception:
        pass

    return prices


def load_previous_account_value(history_path: Path, today_str: str) -> float | None:
    if not history_path.exists():
        return None
    with history_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    prior = [r for r in rows if (r.get("date") or "").strip() != today_str]
    if not prior:
        return None
    prior.sort(key=lambda r: r.get("date", ""))
    val = parse_float(prior[-1].get("account_value"), default=-1.0)
    return val if val > 0 else None


def upsert_daily_history(history_path: Path, record: dict[str, str]) -> None:
    existing: list[dict[str, str]] = []
    if history_path.exists():
        with history_path.open("r", encoding="utf-8-sig", newline="") as f:
            existing = list(csv.DictReader(f))

    updated = [r for r in existing if (r.get("date") or "").strip() != record["date"]]
    updated.append(record)
    updated.sort(key=lambda r: r.get("date", ""))

    with history_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HISTORY_FIELDS)
        writer.writeheader()
        for r in updated:
            writer.writerow({k: r.get(k, "") for k in HISTORY_FIELDS})


def main() -> None:
    today_str = date.today().isoformat()
    trades_path, has_duplicate_spaced = resolve_trades_path()
    history_path = BASE_DIR / "daily_history.csv"

    if has_duplicate_spaced:
        print("Warning: both trades.csv and 'trades .csv' exist; using trades.csv.")
    elif trades_path.name == "trades .csv":
        print("Warning: using 'trades .csv' — rename to trades.csv before GitHub upload.")

    shares, cash, parsed_rows = load_positions_and_cash(trades_path)
    if parsed_rows == 0:
        print(f"Warning: no valid trade rows parsed from {trades_path.name}.")

    prices = fetch_prices(TICKERS)
    positions_value = sum(shares[t] * prices[t] for t in TICKERS)
    account_value = cash + positions_value
    cash_pct = (cash / account_value * 100.0) if account_value else 0.0

    prev_value = load_previous_account_value(history_path, today_str)
    if prev_value and prev_value > 0:
        ret_pct = (account_value - prev_value) / prev_value * 100.0
    else:
        ret_pct = (account_value - STARTING_CASH) / STARTING_CASH * 100.0

    record = {
        "date": today_str,
        "account_value": f"{account_value:.2f}",
        "cash": f"{cash:.2f}",
        "cash_pct": f"{cash_pct:.1f}",
        "ret_pct": f"{ret_pct:+.2f}",
        "VOO_sh": f"{shares['VOO']:.4f}",
        "VT_sh": f"{shares['VT']:.4f}",
        "NVDA_sh": f"{shares['NVDA']:.4f}",
        "GOOGL_sh": f"{shares['GOOGL']:.4f}",
    }
    upsert_daily_history(history_path, record)

    print(
        f"Logged {today_str} -> Account: ${account_value:,.2f} | "
        f"Cash: ${cash:,.2f} ({cash_pct:.1f}%) | Ret: {ret_pct:+.2f}%"
    )
    for t in TICKERS:
        val = shares[t] * prices[t]
        wt = (val / account_value * 100.0) if account_value else 0.0
        print(f"  {t:<6}: {shares[t]:>7.4f} sh @ $ {prices[t]:>6.2f} (wt {wt:>5.1f}%)")


if __name__ == "__main__":
    main()