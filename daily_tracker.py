import csv
import math
from datetime import date
from pathlib import Path
import yfinance as yf

TICKERS = ["VOO", "VT", "NVDA", "GOOGL"]
BASE_DIR = Path("/Users/pei/investopedia-tracker")
TRADES_FILE = BASE_DIR / "trades . csv"
HISTORY_FILE = BASE_DIR / "daily_history.csv"
STARTING_CASH = 100000.0

FIELDNAMES = [
    "date",
    "account_value",
    "cash",
    "VOO_shares",
    "VT_shares",
    "NVDA_shares",
    "GOOGL_shares",
    "VOO_weight",
    "VT_weight",
    "NVDA_weight",
    "GOOGL_weight",
    "daily_return_pct",
]


def parse_float(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    cleaned = str(val).strip().replace("$", "").replace(",", "").replace("%", "")
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def normalize_row(row: dict[str, str]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for k, v in row.items():
        if k is None:
            continue
        clean_key = k.replace("\ufeff", "").strip().lower()
        normalized[clean_key] = (v or "").strip()
    return normalized


def load_positions_and_cash(trades_path: Path) -> tuple[dict[str, float], float]:
    shares = {t: 0.0 for t in TICKERS}
    cash = STARTING_CASH
    if not trades_path.exists():
        
        return shares, cash

    with trades_path.open(newline="", encoding="utf-8-sig") as f:
        rows = [normalize_row(r) for r in csv.DictReader(f)]

   

    for row in rows:
        ticker = (row.get("ticker") or row.get("symbol") or "").strip().upper()
        side = (row.get("side") or row.get("action") or "").strip().lower()
        qty = parse_float(row.get("shares") or row.get("quantity"), 0.0)
        price = parse_float(
            row.get("entry_price") or row.get("price") or row.get("fill_price"),
            0.0,
        )
        fee = parse_float(row.get("fee") or row.get("commission"), 0.0)

        if ticker not in shares or qty <= 0:
            continue
        if side in {"sell", "s"}:
            shares[ticker] -= qty
            cash += qty * price - fee
        else:
            shares[ticker] += qty
            cash -= qty * price + fee

    return shares, cash


def fetch_prices(tickers: list[str]) -> dict[str, float]:
    data = yf.download(tickers, period="5d", auto_adjust=True, progress=False)
    close = data["Close"]
    prices: dict[str, float] = {}
    for t in tickers:
        series = close[t].dropna() if hasattr(close, "__getitem__") else close.dropna()
        val = float(series.iloc[-1])
        if math.isnan(val) or val <= 0:
            raise ValueError(f"Invalid latest price for {t}")
        prices[t] = val
    return prices


def load_history_rows(history_path: Path) -> list[dict[str, str]]:
    if not history_path.exists():
        return []
    with history_path.open(newline="", encoding="utf-8-sig") as f:
        return [normalize_row(r) for r in csv.DictReader(f)]


def main() -> None:
    today_str = date.today().isoformat()
    shares, cash = load_positions_and_cash(TRADES_FILE)
    prices = fetch_prices(TICKERS)

    positions_val = {t: shares[t] * prices[t] for t in TICKERS}
    account_value = cash + sum(positions_val.values())
    weights = {
        t: (positions_val[t] / account_value) if account_value > 0 else 0.0
        for t in TICKERS
    }

    rows = load_history_rows(HISTORY_FILE)
    prev_val = parse_float(rows[-1].get("account_value"), 0.0) if rows else 0.0
    daily_return_pct = ((account_value / prev_val) - 1.0) * 100.0 if prev_val > 0 else 0.0

    new_row = {
        "date": today_str,
        "account_value": f"{account_value:.2f}",
        "cash": f"{cash:.2f}",
        "VOO_shares": f"{shares['VOO']:.4f}",
        "VT_shares": f"{shares['VT']:.4f}",
        "NVDA_shares": f"{shares['NVDA']:.4f}",
        "GOOGL_shares": f"{shares['GOOGL']:.4f}",
        "VOO_weight": f"{weights['VOO']:.4f}",
        "VT_weight": f"{weights['VT']:.4f}",
        "NVDA_weight": f"{weights['NVDA']:.4f}",
        "GOOGL_weight": f"{weights['GOOGL']:.4f}",
        "daily_return_pct": f"{daily_return_pct:+.2f}",
    }

    updated_rows = [r for r in rows if (r.get("date") or "").strip() != today_str]
    updated_rows.append(new_row)

    with HISTORY_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for r in updated_rows:
            writer.writerow({k: r.get(k, "") for k in FIELDNAMES})

    print(
        f"Logged {today_str} -> Account: ${account_value:,.2f} | "
        f"Cash: ${cash:,.2f} | Ret: {daily_return_pct:+.2f}%"
    )
    for t in TICKERS:
        print(
            f"  {t:5}: {shares[t]:8.4f} sh @ ${prices[t]:7.2f} "
            f"(wt {weights[t]*100:5.1f}%)"
        )


if __name__ == "__main__":
    main()