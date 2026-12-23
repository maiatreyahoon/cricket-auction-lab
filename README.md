# Cricket Auction Lab

An offline research project for a simulated 12-contract cricket auction. Follow a paper order from a market snapshot through eligibility checks and inventory controls, or compare portfolios by their estimated chance of finishing first.

All inputs generated here are fictional. The project includes no account connection, private forecasts, real trading history or exchange execution adapter.

## Quick start

Use Python 3.11 or 3.12. Run these commands from the repository root in a fresh checkout.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
python active/verify.py
python -m unittest discover -s active/monitor
python active/replay/replay.py 128
python calibrated/study.py
python championship/forecast.py
```

Open **championship/data/valuation.html** for the 12 fair values, uncertainty intervals and gross bid/ask edges. Inspect **active/replay/replay.csv** for fill sensitivity and **active/replay/example.csv** for a sample ledger. The generator refuses to overwrite existing inputs. Run it once per checkout.

## Research workflows

Run these after quick start. The first command varies fill rates, fees, execution delays and adverse selection. The second compares rank-based sizing with expected profit, partial fills and a flat portfolio.

```sh
python championship/qualification/qualification.py championship/data 128
python championship/rank.py
```

For a finer position search and independent validation, run the following in order. Results go into **championship/results**. The two exact-count implementations use the same historical resampling assumptions. The C implementation needs a C11 compiler named cc.

```sh
python championship/optimize.py
python championship/validate.py --millions 1
python championship/current_grid.py
python championship/exact.py
```

The optional **championship/billion.py** benchmark runs a billion simulated paths across four models with fixed example portfolios. It can consume substantial CPU time.

## How it works

- **calibrated/study.py** checks the scoring equation, compares pooled, league, ridge and time-weighted estimates on rolling five-match windows, and simulates player skill and attendance. It selects a model using 2025 errors and reports 2026 separately.
- **championship/forecast.py** combines forecasts and screens for agreement. The advanced optimizer assumes the demo's four candidates, team grouping, 42 league dates and 50 displayed scores. Rival movements and unseen scores are assumptions.
- **active/auction.py** is the paper event handler. It uses fixed example forecasts separate from the research pipeline. The replay harness supplies local order callbacks. The policy tracks fills, protects manual orders, applies inventory limits and changes risk with the rival score and its age.
- **active/monitor/track.py** builds a local progress dashboard from manually entered observations. Run it with `--help` for the fields. It tracks 15 filled lots, three counterparties and two trading dates on the December 2026 schedule. **prepare.py** checks proposed score updates locally.

Bar data cannot reconstruct queue priority or identify counterparties. Forecast windows overlap. Synthetic profit, rank and fill rates do not establish live performance or confirm eligibility.

## Keeping data local

Generated data, reports, observations and local versions are ignored by default. Review staged diffs before sharing, especially if you edit source constants. Use only inputs you have permission to process and redistribute.
