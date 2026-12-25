# GDVT — Gold Day-Session Vol-Targeted Trend

# **Disclaimer and Terms of Use**

**1. Educational Purpose Only**

This software is for educational and research purposes only and was built as
a personal project by PARVAUX, a Public Finance and Economics student. It is
not intended to be a source of financial advice, and the author is not a
registered financial advisor. The algorithms, signal generators, sizing
rules, and live-trading wrappers implemented herein — including trend
filters, breakout entries, ATR-scaled stops, and volatility-targeted
position sizing — are demonstrations of well-known quantitative concepts and
should not be construed as a recommendation to buy, sell, or hold any
specific security, commodity, or derivative contract.

**2. No Financial Advice**

Nothing in this repository constitutes professional financial, legal, or tax
advice. Investment decisions should be made based on your own research and
consultation with a qualified financial professional in your jurisdiction.
The strategies modeled in this software may not be suitable for your
specific financial situation, risk tolerance, or investment goals. Futures
trading involves substantial risk of loss and is not suitable for every
investor.

**3. Methodological and Modeling Risk**

a. **Past Performance.** Historical backtest results are not indicative of
   future results. The sample period is not long enough to characterize all
   macro regimes for gold.

b. **Proxy Data.** The backtest is run on a correlated global gold proxy as
   a stand-in for the exchange-listed contract the live wrapper would trade.
   The two products are correlated but not identical; spread, liquidity,
   microstructure, and trading-hour differences are not modeled.

c. **Cost Model.** Fees, tax, and slippage are modeled at conservative
   constants. Actual execution costs vary with order size, book depth, and
   market regime, and may materially exceed the modeled values during
   illiquid periods.

d. **Market Data.** Data fetched from third-party APIs may be delayed,
   inaccurate, incomplete, or revised after ingestion.

**4. Published in Non-Functional State**

This repository is published in a deliberately non-functional state. The
live-trading path will not execute as published, by design:

a. **Proprietary broker bridge SDK omitted.** A third-party broker bridge
   SDK required for live execution is governed by a redistribution-restricted
   license held by the platform provider. It is excluded from the repository
   (`.gitignore`) and must be obtained directly from the platform provider
   by any party seeking to operate the system.

b. **Account-specific parameters replaced with sample values.** The
   bridge-connection parameters in the live wrapper are set to sample
   values, not a real account. The script will fail at the bridge
   connection step without authentic credentials assigned to a valid
   account.

c. **Live order routing disabled at the code level.** The `DRY_RUN` flag in
   the live wrapper is hard-set to `True`. The order-submission call path is
   unreachable in the published version regardless of any other
   configuration. The disabling is intentional and is not a bug.

The backtest harness runs standalone against the included historical CSVs
and is the only path through this code intended to execute end-to-end.

**5. "AS-IS" Software Warranty**

**THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE, AND NON-INFRINGEMENT. IN NO EVENT SHALL
THE AUTHOR OR COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES, OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT, OR OTHERWISE, ARISING
FROM, OUT OF, OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.**

**BY USING THIS SOFTWARE, YOU AGREE TO ASSUME ALL RISKS ASSOCIATED WITH YOUR
INVESTMENT, TRADING, AND HARDWARE DECISIONS, RELEASING THE AUTHOR (PARVAUX)
FROM ANY LIABILITY REGARDING YOUR FINANCIAL OUTCOMES OR SYSTEM INTEGRITY.**

---

A trend-following strategy for an exchange-listed gold futures contract.
Day-session only, single product, designed to sit on its hands until gold
actually moves. A slow daily trend regime filter gates intraday breakout
entries on hourly bars. ATR-scaled stops, volatility-targeted sizing, and a
hard force-flatten before session close every day so the book never carries
overnight gap risk.

This repository documents the **design reasoning and the experience of
building and running the system**. The point is the reasoning and the
lessons, not a drop-in recipe: the parameter values are in
[`gdvt_strategy.py`](gdvt_strategy.py), the platform-level workarounds are
not published, and the results are stated below because the ones first
published were wrong. For a narrative writeup of the project and what it
taught me, see [docs/EXPERIENCE.md](docs/EXPERIENCE.md); see
[docs/STRATEGY.md](docs/STRATEGY.md) for the design philosophy and
[docs/BROKER_BRIDGE_NOTES.md](docs/BROKER_BRIDGE_NOTES.md) for the
integration lessons.

## Corrections (December 2026)

The backtest this study was first published with had two errors. Both are
fixed in [`gdvt_backtest.py`](gdvt_backtest.py) and
[`compare_variants.py`](compare_variants.py), and the result does not survive
them: the Sharpe goes from the published 0.84 to **0.27**, which is not
distinguishable from zero.

1. **The trend filter saw the future.** Before the first test bar, the daily
   EMA filter was warmed up with the whole daily price file, which runs to the
   end of the sample. The test days were then appended after it. So at every
   point in the backtest the regime depended on prices that had not happened
   yet. As published, the filter read "short" on 295 of the 600 test days, and
   the trade log shows it: from 25 January 2024 to 28 February 2025 it holds
   31 short trades and not one long, in a stretch where gold rose 41%. Warmed
   up only with days before the test starts, the filter reads "long" on every
   one of the 612 test days and the strategy takes no short trades at all.
2. **The "day session" was the wrong five hours.** The hourly file is stamped
   in UTC, and the 08:45–13:45 session filter was applied to those stamps as
   if they were exchange-local time. The backtest therefore traded 09:00–14:00
   UTC, which is the exchange's evening. Bars are now shifted to
   exchange-local time (UTC+8) before the filter.

The variant comparison was affected by the same two errors. With them fixed,
the slow filter that was chosen (EMA 100/400) and the faster one it replaced
(EMA 50/200) both read "long" on every test day and make exactly the same
trades, so the comparison no longer supports the choice. And the last 30% of
the sample was used to pick the variant, so it was never out-of-sample for it.

`python gdvt_backtest.py gold_1h.csv --daily-csv gold_daily.csv --equity 31250 --as-published`
re-runs the backtest with both errors left in, so the old numbers can be
checked. [`../tests/test_no_lookahead.py`](../tests/test_no_lookahead.py)
cuts the data off at an earlier date and requires every earlier trade to be
unchanged; it fails on the as-published version.

## Strategy in one paragraph

Trade only in the direction a slow daily trend regime allows — that's the
gate. When the gate is open, enter on an intraday breakout out of price's
recent range, size to a target portfolio volatility (capped by margin and a
hard max-lots), trail with an ATR-scaled chandelier stop, and force-flatten
before session close every day so no overnight exposure is ever carried.

The design was chosen by comparing several variants on a 70/30 split of the
sample, keeping the one whose two results agreed best. That agreement was a
product of the first error above; see
[docs/STRATEGY.md](docs/STRATEGY.md) for what the comparison shows now and
the lesson that replaces the original one.

## Backtest

![Equity curve](gdvt_backtest_equity.png)

The backtest harness runs standalone against the included historical CSVs,
on a correlated global gold proxy at hourly resolution, with fee, tax, and
one tick of slippage per side baked in. One lot, starting equity 31,250,
612 sessions from 18 December 2023 to 12 May 2026.

| | Corrected | As first published |
|---|---|---|
| Sharpe, full sample | **0.27** (t = 0.42) | 0.92 (t = 1.42) |
| Sharpe, first 70% of the bars | −0.82 | 0.93 |
| Sharpe, last 30% of the bars | 1.64 | 0.95 |
| Total return | +2.3% | +8.2% |
| Max drawdown | −6.1% | −4.4% |
| Trades (long / short) | 182 (182 / 0) | 115 (85 / 30) |
| Sharpe with 0 / 1 / 2 ticks of slippage | 0.40 / 0.27 / 0.14 | 1.01 / 0.92 / 0.84 |

"As first published" is the same code with the two errors left in, run on the
committed data. (The 0.84 this README used to quote, and the `_v6` files, came
from a data pull one week earlier.) Every row is regenerated by
[`make_results.py`](make_results.py) into
[`gdvt_backtest_summary.csv`](gdvt_backtest_summary.csv).

Fixing one error at a time shows that the trend filter is the one that
matters. The session hours change which trades are taken, not the conclusion:

| Which errors are fixed | Sharpe, full sample |
|---|---|
| neither (as first published) | 0.92 |
| session hours only | 0.58 |
| trend filter only | 0.24 |
| both (corrected) | 0.27 |

**The corrected backtest shows no edge.** A t-statistic of 0.42 is what chance
looks like. The strategy lost money over the first 70% of the sample, all of
its profit comes from the last 30%, and over the whole period it made 2.3%
while gold itself rose 132%.

**Costs decide it.** Fees, tax and slippage take 63% of the gross profit, and
each extra tick of slippage per side takes about 0.13 off a Sharpe that is
only 0.40 before any slippage. Gross performance flatters; only the net
number pays.

What the corrected backtest still does not do:

- It runs on COMEX gold bars, not on the exchange-listed contract, whose
  spread and liquidity are very different (see the next section).
- It fills at the close of the hourly bar that gave the signal. Bars are
  stamped at the start of the hour, so the last one of the session ends 15
  minutes after the session does; 11 of the 182 trades are entries on that bar
  that are flattened at the same price and only pay costs.
- Every trade is one lot (`max_lots = 1`), so the volatility-targeted sizing
  never acts, and 171 of the 182 trades end at the end-of-day flatten rather
  than at a stop.
- It is one sample of under two and a half years, used both to choose the
  design and to report it.

## The live reality

Worth stating plainly because no backtest predicted it: on the live,
illiquid day-session contract, the underlying barely traded — on many days
on the order of a single real trade per day. A breakout system needs a range
to break out of, and there was nothing to break. Over the live window the
strategy produced almost no signals — not because it was broken, but because
the market it was pointed at was functionally idle while appearing open. The
gap between a backtest on a deep, liquid proxy and a live deployment on a
thin contract is the single biggest caveat in this whole project.

## Running it live

The live wrapper expects a vendor-supplied broker bridge app to be running
on the same machine. Because that SDK ships under a restrictive license and
isn't redistributable, it is gitignored — operators must obtain their own
copy from the platform provider. As noted in the disclaimer, the published
code cannot route live orders regardless of configuration.

## Files

```
gdvt_strategy.py        Pure strategy logic (signal + sizing). No I/O.
gdvt_backtest.py        Backtest harness with fee/tax/slippage model.
gdvt_live.py            Live wrapper — broker-bridge integration, tick
                        aggregator, order routing, force-flatten, position
                        persistence. (Published in disabled state.)
gdvt_supervisor.py      Auto-restart watchdog around gdvt_live.py.
preflight_check.py      Static checks before each launch.
tick_smoke_test.py      Short tick-flow probe.
refresh_data.py         Pulls fresh proxy daily + hourly bars.

orb_strategy.py         An alternate intraday variant, tested and rejected.
compare_variants.py     70/30 comparison harness used for selection.
make_results.py         Regenerates the summary table, the corrected equity
                        curve and trade log, and the chart above.

gold_daily.csv          Daily proxy bars for trend-filter warmup.
gold_1h.csv             Hourly proxy bars for the backtest (UTC stamps).

gdvt_backtest_summary.csv            Corrected vs as first published.
gdvt_backtest_equity_corrected.csv   Equity curve of the corrected backtest.
gdvt_backtest_trades_corrected.csv   Its trade log.
gdvt_backtest_equity_v6.csv          The run that was first published, kept
gdvt_backtest_trades_v6.csv          as the record of it.

docs/STRATEGY.md              Design philosophy and the variant-selection lessons.
docs/BROKER_BRIDGE_NOTES.md   Lessons from integrating an undocumented bridge.
```

## What this project is really about

The strategy logic is roughly 10% of this codebase. The other 90% is
defensive engineering against an undocumented vendor broker bridge —
silently dormant data feeds, placeholder messages that crash naive parsers
while making health checks read green, order acknowledgements that mean
"accepted" rather than "filled," and timing logic that has to run on a
wall clock in the exchange's timezone. The portable lesson: on an obscure,
poorly-documented platform, the reliability engineering *is* the project.
See [docs/BROKER_BRIDGE_NOTES.md](docs/BROKER_BRIDGE_NOTES.md).

## Acknowledgments

Built with AI-assisted development; all design decisions, validation, and
final judgment are my own.

## License

MIT. See [LICENSE](../LICENSE).
