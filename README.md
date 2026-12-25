# Systematic Futures Research

A personal research framework for building and validating systematic futures
strategies on an Asian derivatives exchange. **Two fully separate studies**, one
shared engineering core, and a deliberate emphasis on the part most trading repos
hide: **cost-aware validation, including the edges that failed it.** As of
December 2026 that includes three of this repo's own headline results, which were
overstated and are corrected below.

> Independent project by **PARVAUX** (Public Finance & Economics student).
> Educational and research purposes only; **published in a non-functional state** —
> live order routing is disabled in code, account parameters are sample values, and
> the proprietary broker SDK is omitted. Full terms below; each subproject repeats
> them. Futures trading involves substantial risk of loss.

## Corrections (December 2026)

A re-check of the three results this repo led with found an error behind each.
The corrected numbers are what the documentation now reports; the published ones
stay reproducible so the difference can be checked.

| Result | As first published | Corrected | What was wrong |
|---|---|---|---|
| Gold day-session trend (Study 1), Sharpe | 0.84, "0.99 in-sample / 0.95 out-of-sample" | **0.27** (t = 0.4): −0.82 on the first 70% of the sample, 1.64 on the last 30% | The daily trend filter was warmed up with the whole price file, future included; and the day session was cut from UTC timestamps, so it was the wrong five hours |
| Index trend-hold (Study 2), Sharpe and max drawdown | 1.25, −20.5% | **1.17, −27.9%**; buy-and-hold is 1.13, −31.5% | Trades were filled at the previous day's close, the price that produced the signal; the live code trades at the next open |
| Cross-sectional 20-day momentum (Study 2), Sharpe | 1.22 | **0.83** with all twenty possible start days run together (t = 1.8); 0.29 to 1.19 one start day at a time | One start day of the 20-day rebalance cycle was reported, and it was the best of the twenty; rebalances were also filled at the signal's own close |

What this changes:

- **Gold:** the corrected backtest shows no edge. The in-sample/out-of-sample
  agreement the design was chosen on was produced by the look-ahead.
- **Index:** the trend-hold rule still clears costs, but it matches holding the
  index on risk-adjusted return instead of beating it: a smaller drawdown for a
  lower return.
- **Momentum:** positive, short of statistical significance, and measured on 22
  names that all went up.

Three statements in the text were also wrong and have been corrected: that the
validation was "lookahead-free"; that variants were selected "on out-of-sample,
never in-sample" (the last 30% of each sample was the selection set, so it is not
out-of-sample for whatever was selected); and that the index rule's better result
on the last 30% showed it was not curve-fit (buy-and-hold has the same pattern:
0.82, then 1.67).

[`tests/test_no_lookahead.py`](tests/test_no_lookahead.py) now re-runs each
backtest on a copy of the data cut off at an earlier date and requires everything
before the cut to be unchanged. It fails on the gold backtest as first published,
and it runs on every push. Details are in each study's README.

# Disclaimer and Terms of Use

**1. Educational Purpose Only.** This repository is for educational and research
purposes only and was built as a personal project by PARVAUX, a Public Finance and
Economics student. It is not a source of financial advice, and the author is not a
registered financial advisor. The strategies, signal generators, sizing rules, and
live-trading wrappers herein are demonstrations of well-known quantitative concepts
and are not a recommendation to buy, sell, or hold any security, commodity, or
derivative contract.

**2. No Financial Advice.** Nothing here constitutes professional financial, legal,
or tax advice. Futures trading involves substantial risk of loss and is not suitable
for every investor. Make investment decisions based on your own research and
consultation with a qualified professional in your jurisdiction.

**3. Methodological and Modeling Risk.**

a. **Past performance** is not indicative of future results. The sample period does
   not characterize all market regimes.

b. **Proxy data.** Backtests run on third-party daily and hourly bars as a proxy for
   the exchange-listed contracts a live wrapper would trade. The products are
   correlated but not identical; spread, liquidity, microstructure, and trading-hour
   differences are not modeled.

c. **Cost model.** Fees, exchange tax, and slippage are modeled at conservative
   constants and may materially exceed modeled values in illiquid conditions.

d. **Survivorship of edges.** These docs deliberately document strategies that were
   tested and **rejected** (execution mirages, a lookahead bug, cost-wall failures).
   They are kept as a record of the validation process, not as deployable strategies.

**4. Published in a Non-Functional State.** The live-trading path will not execute as
published, by design: (a) the proprietary broker bridge SDK is redistribution-
restricted and omitted (`.gitignore`); (b) the bridge-connection parameters are the
SDK's sample values, not a real account; and (c) `DRY_RUN` is hard-set to `True`, so
the order-submission path is unreachable regardless of configuration. This is
intentional, not a bug. The backtest harnesses run standalone against the included
CSVs and are the only paths intended to execute end-to-end.

**5. "AS-IS" Software Warranty.** THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY
OF ANY KIND, EXPRESS OR IMPLIED. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY
CLAIM, DAMAGES, OR OTHER LIABILITY ARISING FROM, OUT OF, OR IN CONNECTION WITH THE
SOFTWARE OR ITS USE. BY USING THIS SOFTWARE YOU ASSUME ALL RISKS ASSOCIATED WITH YOUR
TRADING, INVESTMENT, AND HARDWARE DECISIONS, RELEASING THE AUTHOR (PARVAUX) FROM ANY
LIABILITY REGARDING YOUR FINANCIAL OUTCOMES OR SYSTEM INTEGRITY.

## Repository layout — two independent studies

The two studies are kept in separate top-level folders. They share design lessons
and a broker-bridge integration pattern, but each is self-contained with its own
README, disclaimer, data, strategy, backtest, and live wrapper.

```
gold-donchian/    STUDY 1 — Gold day-session trend bot (Donchian breakout family).
index-trend/      STUDY 2 — Equity-index trend-hold bot + the rejected-approaches record.
  index-futures/    Strategy, live wrapper, supervisor, backtest, offline tests.
  xsec/             Cross-sectional momentum and reversal research.
  single-stock/     Single-stock gap study (rejected).
  docs/             Broker-bridge integration reference.
tests/            Look-ahead checks on the backtests (run in CI).
requirements.txt  What the backtests and tests need.
LICENSE           MIT, shared (covers the code, not the market data).
```

Start with each study's own README:
[`gold-donchian/README.md`](gold-donchian/README.md) ·
[`index-trend/README.md`](index-trend/README.md).

## Why this repo exists

Most strategy repositories show one backtest that makes money. The harder, more
honest question — *does the edge survive transaction costs, real execution, and
out-of-sample data?* — is where most ideas quietly die. This repo documents that
process end-to-end across two asset classes. The headline result is not a P&L
curve; it is a **method**, and a record of what the method rejected.

---

## STUDY 1 — `gold-donchian/`  (day-session trend following on gold futures)

A daily EMA(100/400) regime filter gating intraday Donchian-20 breakouts, ATR
stops, volatility-targeted sizing, flat by session close.

**Corrected backtest: Sharpe 0.27 with modeled costs (t = 0.4), which is no
evidence of an edge** — −0.82 on the first 70% of the sample and 1.64 on the last
30%. It was first published as 0.84, "selected over four alternatives" because it
"held its OOS Sharpe: 0.99 IS / 0.95 OOS". Both came from a trend filter that had
been fed future prices and a session window cut at the wrong hours; with those
fixed, the chosen filter and the one it replaced make the same trades.

**Live result: almost no signals** — the underlying barely traded, so the
breakout had nothing to break out of. Documented, not hidden.

Full write-up: [`gold-donchian/README.md`](gold-donchian/README.md).

---

## STUDY 2 — `index-trend/`  (what actually survives on the equity index)

A clean-sheet study that tested a sequence of intraday edges and **rejected almost
all of them on their merits:**

| Approach | Result | Verdict |
|---|---|---|
| Gap-continuation (cash-index proxy) | Sharpe 3–6 | execution mirage — the open isn't tradable; futures pre-absorb it overnight |
| Same, on real futures | Sharpe ≈ −0.2 | coin flip |
| Gap + trend filter | 3.0 → **0.1** | **lookahead bug** (EMA used the same day's close); break-even after costs |
| Single-stock gap | none | gap is efficiently priced; tick cost > edge |
| Cross-sectional intraday reversal | gross +2.0, **net −2.4** | killed by the tick-cost wall |
| **Trend-hold, held overnight** | **net Sharpe 1.17** (buy-and-hold 1.13) | **selected** — clears costs; level with holding the index on Sharpe, smaller drawdown, lower return |
| Cross-sectional 20d momentum L/S | net 0.83 (t = 1.8) | positive, not established (research) |

The survivor and the research live in
[`index-trend/index-futures/`](index-trend/index-futures) and
[`index-trend/xsec/`](index-trend/xsec).

---

## Cross-cutting themes (the actual transferable skills)

- **Validation discipline, and where it failed.** Chronological 70/30 splits and
  explicit fee/tax/slippage cost models. A same-day-close **lookahead bug** that
  inflated a Sharpe from ~0.1 to ~3 was found and corrected at the time. Three
  more errors were not found until December 2026 (see Corrections); a test that
  catches the largest of them now runs on every push. The 30% hold-out was also
  used to choose between variants, so results on it are not clean out-of-sample
  numbers.
- **Honest reporting of failure.** A gold system that fired almost no live signals
  and whose backtest edge disappeared once two errors were fixed; an intraday edge
  that was real gross and **net-negative** after costs. Both are documented as
  findings, because the negative results are the point.
- **Market-microstructure reasoning.** The recurring lesson — forced daily
  round-trips × a wide tick structure cost more than the daily alpha — is what
  motivated the overnight-hold design that finally cleared costs.
- **Production engineering.** A reusable broker-bridge integration layer, a
  supervisor/watchdog (crash, silent-feed-drop, and daily restart handling),
  atomic position persistence, and an offline end-to-end test harness (mocked
  broker) — reused across both strategies.

## Engineering notes

The strategy logic is a small fraction of the code; most of it is defensive
plumbing against undocumented broker-bridge behavior (silent subscription
dormancy, placeholder ticks, acceptance-vs-fill ambiguity, contract month codes).
Those notes — useful to anyone integrating against the same class of bridge — are
in each study's `docs/BROKER_BRIDGE_NOTES.md`.

## Reproducing the numbers

```bash
pip install -r requirements.txt
python -m pytest tests                                          # look-ahead checks
python gold-donchian/make_results.py                            # gold: corrected and as-published runs, chart
python gold-donchian/compare_variants.py 31250                  # gold: the variant comparison
python index-trend/index-futures/idx_trend_backtest.py --full   # index: every number in STRATEGY.md
python index-trend/xsec/test_lowturnover.py                     # momentum, every start day
```

Everything runs on the committed CSVs; nothing is downloaded.

## Data

The CSVs are third-party market data, kept in the repo so the backtests can be
re-run. Gold is COMEX gold futures from Yahoo Finance (`GC=F`, pulled by
`gold-donchian/refresh_data.py`) and stands in for the exchange-listed contract;
the index and stock files come from sources that are not named here. The MIT
licence covers the code, not the data.

## License

MIT. See [LICENSE](LICENSE). Each study retains its own disclaimer.
