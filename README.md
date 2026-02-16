# Market Overreaction Screener CLI

A lightweight Python CLI to screen for potentially undervalued companies after sharp moves (possible market overreactions).

## What it checks

For each ticker, it computes a score using:

- **Low P/E** (lower is better)
- **Cash / Market Cap** (higher is better)
- **Recent price drop** over configurable lookback (bigger drop can indicate overreaction)
- **Price dislocation from 52-week high** (larger gap can indicate pessimism)

> Not investment advice. Use this as a first-pass filter only.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python screener.py \
  --tickers AAPL,MSFT,GOOGL,META,NVDA,TSLA,PYPL,INTC \
  --lookback-days 30 \
  --top 5
```

Or load from file (one ticker per line):

```bash
python screener.py --ticker-file tickers.txt --top 10
```

Optional CSV output:

```bash
python screener.py --tickers AAPL,MSFT --out results.csv
```

## Recommended workflow

1. Run broad screen on a watchlist/sector.
2. Review top names.
3. Deep dive: earnings call, guidance revisions, debt maturities, customer concentration, regulatory risk.
4. Compare with peers before acting.
