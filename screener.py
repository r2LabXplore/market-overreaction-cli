#!/usr/bin/env python3
import argparse
import math
from typing import List

import numpy as np
import pandas as pd
import yfinance as yf


def safe_float(v):
    try:
        if v is None:
            return np.nan
        return float(v)
    except Exception:
        return np.nan


def zscore(series: pd.Series, invert: bool = False) -> pd.Series:
    s = series.astype(float)
    mean = s.mean(skipna=True)
    std = s.std(skipna=True)
    if std == 0 or np.isnan(std):
        z = pd.Series([0.0] * len(s), index=s.index)
    else:
        z = (s - mean) / std
    if invert:
        z = -z
    return z.fillna(0.0)


def load_tickers(args) -> List[str]:
    tickers = []
    if args.tickers:
        tickers.extend([t.strip().upper() for t in args.tickers.split(",") if t.strip()])
    if args.ticker_file:
        with open(args.ticker_file, "r", encoding="utf-8") as f:
            tickers.extend([line.strip().upper() for line in f if line.strip() and not line.startswith("#")])
    tickers = sorted(set(tickers))
    if not tickers:
        raise ValueError("No tickers provided. Use --tickers or --ticker-file")
    return tickers


def fetch_one(ticker: str, lookback_days: int) -> dict:
    t = yf.Ticker(ticker)
    info = t.info or {}

    market_cap = safe_float(info.get("marketCap"))
    pe = safe_float(info.get("trailingPE"))
    cash = safe_float(info.get("totalCash"))
    high_52w = safe_float(info.get("fiftyTwoWeekHigh"))

    hist = t.history(period="1y", interval="1d", auto_adjust=True)

    if hist.empty or "Close" not in hist:
        return {
            "ticker": ticker,
            "pe": pe,
            "market_cap": market_cap,
            "cash": cash,
            "cash_to_mcap": np.nan,
            "price": np.nan,
            "return_lookback": np.nan,
            "drop_from_52w_high": np.nan,
        }

    closes = hist["Close"].dropna()
    if closes.empty:
        price = np.nan
        ret = np.nan
    else:
        price = float(closes.iloc[-1])
        idx = max(0, len(closes) - 1 - lookback_days)
        old_price = float(closes.iloc[idx])
        ret = (price / old_price - 1.0) if old_price > 0 else np.nan

    if not np.isnan(high_52w) and high_52w > 0 and not np.isnan(price):
        drop_from_high = 1.0 - (price / high_52w)
    else:
        drop_from_high = np.nan

    cash_to_mcap = (cash / market_cap) if (not np.isnan(cash) and not np.isnan(market_cap) and market_cap > 0) else np.nan

    return {
        "ticker": ticker,
        "pe": pe,
        "market_cap": market_cap,
        "cash": cash,
        "cash_to_mcap": cash_to_mcap,
        "price": price,
        "return_lookback": ret,
        "drop_from_52w_high": drop_from_high,
    }


def score(df: pd.DataFrame) -> pd.DataFrame:
    # Lower PE is better => invert
    pe_score = zscore(df["pe"], invert=True)
    # Higher cash/mcap is better
    cash_score = zscore(df["cash_to_mcap"], invert=False)
    # Bigger negative return is better for overreaction hunting => invert return
    drop_score = zscore(df["return_lookback"], invert=True)
    # Bigger drop from 52w high is better
    high_gap_score = zscore(df["drop_from_52w_high"], invert=False)

    df = df.copy()
    df["score"] = (
        0.35 * pe_score
        + 0.30 * cash_score
        + 0.20 * drop_score
        + 0.15 * high_gap_score
    )
    return df.sort_values("score", ascending=False)


def fmt_pct(x):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "n/a"
    return f"{100*x:.1f}%"


def fmt_num(x):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "n/a"
    return f"{x:,.2f}"


def main():
    parser = argparse.ArgumentParser(description="Screen for possible market overreaction value setups")
    parser.add_argument("--tickers", help="Comma-separated tickers, e.g. AAPL,MSFT")
    parser.add_argument("--ticker-file", help="Path to file with one ticker per line")
    parser.add_argument("--lookback-days", type=int, default=30, help="Lookback days for recent return")
    parser.add_argument("--top", type=int, default=10, help="Show top N")
    parser.add_argument("--out", help="Optional CSV output path")
    args = parser.parse_args()

    tickers = load_tickers(args)
    rows = []
    for tk in tickers:
        try:
            rows.append(fetch_one(tk, args.lookback_days))
        except Exception as e:
            rows.append({"ticker": tk, "error": str(e)})

    df = pd.DataFrame(rows)
    if "error" not in df.columns:
        df["error"] = np.nan

    ranked = score(df)

    if args.out:
        ranked.to_csv(args.out, index=False)

    cols = [
        "ticker",
        "score",
        "pe",
        "cash_to_mcap",
        "return_lookback",
        "drop_from_52w_high",
        "error",
    ]
    ranked = ranked[cols]

    print("\nTop candidates (higher score = stronger overreaction/value signal):\n")
    shown = ranked.head(args.top)
    for _, r in shown.iterrows():
        print(
            f"{r['ticker']:>6} | score {r['score']:+.2f} | PE {fmt_num(r['pe'])} | "
            f"Cash/MCap {fmt_pct(r['cash_to_mcap'])} | "
            f"{args.lookback_days}d return {fmt_pct(r['return_lookback'])} | "
            f"Off 52w high {fmt_pct(r['drop_from_52w_high'])}"
            + (f" | ERROR: {r['error']}" if pd.notna(r['error']) else "")
        )


if __name__ == "__main__":
    main()
