# Strategy

A trend-following system for an exchange-listed gold futures contract,
constrained to the venue's day session. This document describes the
**design philosophy and the research process** behind it. It stays at the
level of reasoning: the parameter values are in `gdvt_strategy.py`, the
corrected results are in the [README](../README.md#backtest), and the
production configuration is not published. The *reasoning* is the
transferable part; that's what's here.

> **Correction, December 2026.** The backtest behind "How the design was
> chosen" and "Cost modeling" had two errors: the daily trend filter was
> warmed up with prices from after the test period began, and the day session
> was cut at the wrong hours. With both fixed the chosen design shows no edge
> (Sharpe 0.27, t = 0.4), and the in-sample/out-of-sample agreement it was
> chosen on turns out to have been produced by the first error. Those two
> sections have been rewritten. The design reasoning is unchanged; what it
> lacks is evidence that it works.

---

## Design philosophy

The system was built around one observation about its scoring environment:
**consistency was rewarded more than raw P&L**. When risk-adjusted return is
what counts, the highest-leverage decision isn't a cleverer entry — it's
removing your largest source of variance. For an overnight-sensitive
commodity, that source is the gap. So the design's first principle was
*never hold through one*: day-session only, flat before the close, every
day.

Everything else followed from wanting a small number of high-quality
directional trades rather than a lot of activity:

1. **A slow daily trend regime gate.** A daily-timeframe trend filter
   decides whether the system is allowed to be long, short, or flat at all.
   It is intentionally slow — a regime classifier, not a trade trigger — so
   that intraday noise can't flip it.

2. **Intraday breakout entries.** When the regime gate is open, entries
   come from price breaking out of its recent range on an intraday bar, in
   the direction the regime permits. Breakouts are a natural fit for a
   trend system: they only fire when the market is actually moving.

3. **Volatility-targeted sizing.** Position size scales inversely with
   recent instrument volatility, targeting a roughly constant risk
   contribution per trade. In generic form,

   $$
   \text{size} \;\propto\; \frac{\sigma_{\text{target}}}{\sigma_{\text{instrument}}}
   $$

   so quiet markets get larger positions and volatile ones smaller, holding
   book-level risk approximately steady. Sizing is additionally capped by a
   margin ceiling and a hard maximum lot count.

4. **ATR-scaled stops.** A tight initial stop limits damage on an immediate
   adverse move; a wider trailing stop lets winners run. Both are scaled to
   recent average true range so they breathe with the market rather than
   sitting at fixed distances.

5. **A hard wall-clock exit.** Positions are force-flattened before session
   close on a wall-clock timer — not on a bar event — because the final
   in-session bar may never "close" within the session on an illiquid
   product.

The lookback lengths, multipliers, volatility target, and caps are in
`gdvt_strategy.py`. In every backtest here the lot cap binds at one lot, so
the volatility-targeted sizing never comes into play.

## How the design was chosen

The final design was not the first one tried. Several variants were compared
on a multi-year sample cut chronologically into an older 70% and a recent
30%.

At the time, the comparison read as the standard cautionary tale: variants
that looked best on the older data fell apart on the recent data, and the one
kept — a slower, simpler trend gate — was the one whose two results agreed
(0.99 and 0.95). That agreement was taken as evidence that the edge was
structural rather than fit to noise.

That reading was wrong, for two reasons that are worth more than the original
lesson.

1. **The agreement was manufactured by a look-ahead.** The trend filter was
   warmed up with the whole daily price file, which ran to the end of the
   sample, before the first test bar. Its state at every point therefore
   depended on prices that had not happened yet. Given only past data, the
   kept variant scores −0.82 on the older 70% and 1.64 on the recent 30% — no
   agreement at all — and it makes exactly the same trades as the faster
   filter it was preferred to.
2. **The hold-out was not held out.** Every variant was judged on the same
   recent 30%, and the winner was picked by that judgement. A slice that has
   been used to choose is no longer evidence for the thing chosen.

> **The transferable lesson, revised.** A close match between in-sample and
> out-of-sample results is evidence only if nothing in the pipeline has seen
> the out-of-sample data: not the person choosing, and not an indicator's
> warm-up. The check that would have caught this is mechanical. Cut the data
> off at an earlier date, re-run, and require every trade before the cut to
> be unchanged. It is now `tests/test_no_lookahead.py`.

Opening-range-breakout and shorter-horizon momentum variants were also
tested and discarded. `compare_variants.py` prints the corrected comparison
for the variants it covers; none of them shows a positive result on both
parts of the sample.

## Cost modeling

The backtest carries explicit execution costs: exchange fees, transaction
tax, and an allowance for slippage. In the corrected backtest those costs
take 63% of the gross profit, and **each tick of slippage per side takes
about 0.13 off a Sharpe that is only 0.40 before any slippage** (0.40, 0.27
and 0.14 with zero, one and two ticks). Gross performance flatters; only the
net number pays. Any backtest quoted without realistic costs should be
treated as an upper bound, not an estimate.

## The proxy-data caveat

Clean historical bars for the exact traded contract were not available, so
the backtest used a closely correlated global gold proxy. The two products
are correlated but not identical — spread, liquidity, trading hours, and
microstructure all differ, and none of those differences appear in a proxy
backtest. This caveat turned out to be the most important one of all (see
the live-deployment notes), and it should sit on top of every result in
this document.

## Directions for a future iteration

Stated as general directions rather than tuned recipes:

- **Match the signal horizon to the product's liquidity.** A breakout
  system needs the market to actually traverse a range within the signal
  window. On a thin product that rarely happens on an hourly horizon;
  either a slower horizon (cleaner, fewer signals) or a faster one with a
  wider channel may fit better. Decide this *after* measuring how often the
  live product really trades.
- **Consider a slope-based regime test** instead of a crossover, to respond
  to major reversals sooner without adding a tunable parameter.
- **Add a liquidity filter on session entry**, skipping sessions where the
  prior day showed too few real trades — so the system doesn't sit live
  through dead markets.
