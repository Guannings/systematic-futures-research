# Index Trend-Hold — a day-managed, overnight-held index futures bot

# **Disclaimer and Terms of Use**

**1. Educational Purpose Only**

This software is for educational and research purposes only and was built as a
personal project by PARVAUX, a Public Finance and Economics student. It is not
intended to be a source of financial advice, and the author is not a registered
financial advisor. The algorithms, signal generators, sizing rules, and
live-trading wrappers implemented herein — EMA trend regimes, gap-momentum
entries, volatility/margin-based position sizing, and cross-sectional momentum
research — are demonstrations of well-known quantitative concepts and should not
be construed as a recommendation to buy, sell, or hold any specific security,
commodity, or derivative contract.

**2. No Financial Advice**

Nothing in this repository constitutes professional financial, legal, or tax
advice. Futures trading involves substantial risk of loss and is not suitable for
every investor. Investment decisions should be made based on your own research and
consultation with a qualified professional in your jurisdiction.

**3. Methodological and Modeling Risk**

a. **Past Performance.** Historical backtest results are not indicative of future
   results. The sample period does not characterize all regimes.

b. **Proxy Data.** Backtests run on third-party daily and hourly bars as a proxy
   for the exchange-listed contracts a live wrapper would trade. The products are
   correlated but not identical; spread, liquidity, microstructure, and
   trading-hour differences are not modeled.

c. **Cost Model.** Fees, exchange tax, and slippage are modeled at conservative
   constants and may materially exceed modeled values in illiquid conditions.

d. **Survivorship of Edges.** The README and `STRATEGY.md` deliberately document
   strategies that were tested and **rejected** (execution mirages, a lookahead
   bug, cost-wall failures). They are kept as a record of the validation process,
   not as deployable strategies.

**4. Published in Non-Functional State**

This repository is published in a deliberately non-functional state. The
live-trading path will not execute as published, by design:

a. **Proprietary broker bridge SDK omitted.** The vendor broker bridge SDK
   required for live execution is redistribution-restricted; it is excluded
   (`.gitignore`) and must be obtained from the platform provider.

b. **Account-specific parameters replaced with sample values.** The
   bridge-connection port in the live wrapper is the SDK's sample value, not a
   real account port.

c. **Live order routing disabled at the code level.** `DRY_RUN` is hard-set to
   `True`; the order-submission path is unreachable as published. This is
   intentional, not a bug.

The backtest harnesses run standalone against the included CSVs and are the only
paths intended to execute end-to-end.

**5. "AS-IS" Software Warranty**

**THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND. IN NO EVENT
SHALL THE AUTHOR BE LIABLE FOR ANY CLAIM, DAMAGES, OR OTHER LIABILITY ARISING
FROM, OUT OF, OR IN CONNECTION WITH THE SOFTWARE OR ITS USE. BY USING THIS
SOFTWARE YOU ASSUME ALL RISKS ASSOCIATED WITH YOUR TRADING, INVESTMENT, AND
HARDWARE DECISIONS, RELEASING THE AUTHOR (PARVAUX) FROM ANY LIABILITY REGARDING
YOUR FINANCIAL OUTCOMES OR SYSTEM INTEGRITY.**

---

A trend-following system for an exchange-listed **equity-index** futures contract
(mini/micro index family). Day-session order placement, **positions held
overnight**. Built on the one approach in this study that cleared costs. Its
headline numbers were corrected in December 2026; see
[Corrections](#corrections-december-2026) below.

## The honest story (this is the point of the repo)

Most of the work here is a record of edges that **looked** real and weren't.
Every intraday idea was real *gross* but died *net*, because forced daily
round-trips × the venue's wide ticks cost more than the daily alpha:

| Approach | Result | Verdict |
|---|---|---|
| Gap-continuation (cash-index proxy) | Sharpe 3–6 | execution mirage — can't trade the open; futures pre-absorb it overnight |
| Gap-continuation (real futures) | Sharpe ≈ −0.2 | coin flip |
| Gap + EMA trend filter | 3.0 → **0.1** | lookahead bug (EMA used same-day close); break-even after costs |
| Single-stock gap | none | gap is efficient; tick cost > edge |
| Cross-sectional intraday reversal | gross +2.0, **net −2.4** | killed by costs |
| **Trend-hold, overnight** | **net Sharpe 1.17** (buy-and-hold 1.13) | **selected** — clears costs; level with holding the index on Sharpe |
| Cross-sectional 20d momentum L/S | net 0.83 (t = 1.8) | positive, not established (research only) |

**The survivor:** hold a leveraged long the index while it's above its EMA(50),
carried overnight (so the spread is paid only on trend flips, not daily), exit on
the trend break. With trades filled at the next open it scores a Sharpe of 1.17
against 1.13 for simply holding the index: level on risk-adjusted return, with a
smaller maximum drawdown (−27.9% vs −31.5%) and a lower return (+17.6% vs +23.7%
a year). Its one clear win is the 2022 bear market, where it lost 12.7% against
the index's 22.4%. Full detail in
[index-futures/STRATEGY.md](index-futures/STRATEGY.md).

## Backtest (real day-session index futures, 2019–2026, net of costs)

Reproduce with `idx_trend_backtest.py` (the numbers below are its actual output):

| Metric | Trend-hold | Buy & hold | Trend-hold as first published |
|---|---|---|---|
| Sharpe (leverage-invariant) | **1.17** | 1.13 | 1.25 |
| Sharpe, first 70% / last 30% of the sample | 0.94 / 1.58 | 0.82 / 1.67 | 1.03 / 1.66 |
| Annualized (1×) | +17.6% | +23.7% | +18.8% |
| Max drawdown (1×) | −27.9% | −31.5% | −20.5% |
| Annualized / max drawdown at 3× | +52.8% / −64.5% | | +56.5% / −52.2% |
| Turnover | ~17 trend flips/yr | | |

On seven years of data the rule and the index are level on risk-adjusted return.
Regressed on the index's own daily return the rule has a beta of 0.52 and an
alpha of +5.2% a year with a t-statistic of 1.3, which is not distinguishable
from zero.

```bash
py -3.13 index-futures/idx_trend_backtest.py        # the selected trend-hold strategy
py -3.13 index-futures/idx_futures_backtest.py 2000000   # the rejected gap variants
```

## Corrections (December 2026)

Two results on this page were overstated when first published.

**Trend-hold fills.** The backtest gave each day's whole close-to-close move to a
position that could only be opened at that day's open: in effect it bought at the
previous close, the price that produced the signal. The live wrapper decides and
trades at the open, and the backtest now does the same (an entry day earns
open-to-close, an exit day earns the previous close to the open). The difference
is small per trade but falls on every one of the 117 flips: Sharpe 1.25 → 1.17,
max drawdown −20.5% → −27.9%, +18.8% → +17.6% a year. `idx_trend_backtest.py`
prints the as-published line next to the corrected one.

**What the last 30% shows.** The first version read "out-of-sample 1.66 above
in-sample 1.03" as a sign the rule was not curve-fit. Buy-and-hold scores 0.82 on
the first 70% of the sample and 1.67 on the last 30%, so the pattern is the
market's. On the last 30% the rule (1.58) is slightly behind simply holding the
index (1.67).

**Cross-sectional momentum.** The published 1.22 used one start day for the
20-day rebalance cycle, which turns out to be the best of the twenty possible
ones, and filled at the signal's own close. With all twenty start days run
together and fills at the next open it is 0.83 (t = 1.8). See
[xsec/README.md](xsec/README.md).

**Still not done.** The futures series is the unadjusted front-month contract:
the 90 roll days average −0.18% against +0.11% on other days (−16% in total).
That gap between two contracts is not P&L. It understates both the rule and
buy-and-hold and feeds false moves to the EMA, and roll costs are not charged.
The 30% slice was also used to choose between approaches, so it is not a clean
hold-out.

## Files

```
index-futures/idx_strategy.py         Pure logic — trend-hold + gap modes, sizing. No I/O.
index-futures/idx_live.py             Live wrapper — broker-bridge integration, one decision
                                      at the open, overnight hold, position persistence.
index-futures/idx_supervisor.py       Auto-restart watchdog (crash / silent drop / daily).
index-futures/idx_trend_backtest.py   IS/OOS backtest of the SELECTED trend-hold strategy.
index-futures/idx_futures_backtest.py IS/OOS backtest of the (rejected) gap variants.
index-futures/fetch_futures.py        Pulls day-session futures history (source omitted).
index-futures/test_offline.py         Offline end-to-end test (mocked broker).
index-futures/STRATEGY.md             Approach selection, decision tree, config, cost model.
index-futures/RUNBOOK.md              Operating guide.

xsec/                                 Cross-sectional momentum/reversal research (a
                                      momentum long/short that is positive but not
                                      established + the cost-wall finding).
single-stock/                         Single-stock gap study (rejected — gaps are efficient).
docs/BROKER_BRIDGE_NOTES.md           Undocumented broker-bridge behavior + defensive
                                      patterns. Useful to anyone integrating from Python.
```

## Running it live

Requires the vendor broker bridge app (Windows-only) with its Python SDK, obtained
from the platform provider (gitignored here). Then:

```powershell
py -3.13 index-futures/idx_supervisor.py
```

See [index-futures/RUNBOOK.md](index-futures/RUNBOOK.md) and
[docs/BROKER_BRIDGE_NOTES.md](docs/BROKER_BRIDGE_NOTES.md) — the bridge has a
subscription-dormancy quirk that needs a delete-and-readd ritual each session.

## License

MIT. See [../LICENSE](../LICENSE).
