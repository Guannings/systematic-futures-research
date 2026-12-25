"""
Low-turnover, OVERNIGHT-HELD strategies (now legal: can hold positions across
days, just no night trading). These pay the spread only when rebalancing, so
they escape the tick-cost wall that killed every intraday strategy.

Return basis = close-to-close (captures the overnight drift we can now keep).
Cost charged only on rebalance turnover. Lookahead-free (signal through t-1).

Added December 2026, two checks on the 20-day long/short:
  - The rebalance cycle used to start on a fixed day. Starting it on any of the
    other 19 days is the same strategy, and the result depends a lot on which
    one is used, so it is now reported for every start day and for one
    portfolio that runs all twenty at once. The published figure was the best
    of the twenty.
  - New weights used to earn the whole close-to-close move of the rebalance
    day, which means trading at the previous close, the price the signal was
    computed from. fill="open" trades at the rebalance day's open instead.

Run from anywhere:  python test_lowturnover.py
"""
from pathlib import Path

import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
cl = pd.read_csv(HERE / "stocks_close.csv", index_col=0, parse_dates=True).dropna(axis=1, how="all")
cl = cl.dropna(how="any")
op = pd.read_csv(HERE / "stocks_open.csv", index_col=0, parse_dates=True)[cl.columns].reindex(cl.index)
ret = cl.pct_change()

def tick(p):
    if p<10: return 0.01
    if p<50: return 0.05
    if p<100: return 0.1
    if p<500: return 0.5
    if p<1000: return 1.0
    return 5.0
cost1way = cl.map(lambda p: 0.5*tick(p)/p + 0.00004)   # half-spread + tax/fee

def sh(x): return x.mean()/x.std()*np.sqrt(252) if x.std()>0 else 0
def years(idx): return (idx[-1]-idx[0]).days/365.25

def backtest(weight_fn, rebal=20, label="", long_only=False, phase=0, quiet=False, fill="close"):
    """phase: which day of the `rebal`-day cycle the rebalances fall on (0..rebal-1).

    fill="close"  as first published: on a rebalance day the new weights earn
                  the whole close-to-close move, i.e. they were traded at the
                  previous close, the price the signal was computed from.
    fill="open"   traded at the rebalance day's open: the old book earns the
                  previous close to the open, the new book the open to the close.
    """
    dates = cl.index
    held = pd.Series(0.0, index=cl.columns)
    pnl = []
    for i, d in enumerate(dates):
        traded_at_open = False
        # rebalance every `rebal` days using info through i-1
        if i % rebal == phase and i > 130:
            w = weight_fn(i)
            if w is not None:
                turn = (w - held).abs()
                c = (turn * cost1way.iloc[i]).sum()
                pnl.append((d, -c))   # cost hit on rebalance day (besides the return below)
                if fill == "open":
                    o = op.iloc[i]
                    pnl.append((d, (held * (o / cl.iloc[i-1] - 1.0)).sum()
                                   + (w * (cl.iloc[i] / o - 1.0)).sum()))
                    traded_at_open = True
                held = w
        # daily return from held weights
        if i > 0 and not traded_at_open:
            r = (held * ret.iloc[i]).sum()
            pnl.append((d, r))
    s = pd.Series(dict(pnl)) if False else pd.Series([p for _,p in pnl], index=[d for d,_ in pnl])
    s = s.groupby(s.index).sum()
    s = s.replace([np.inf,-np.inf], np.nan).dropna()
    n=len(s); k=int(n*0.7)
    if not quiet:
        print(f"  {label:<38s} NET Sh={sh(s):+.2f}  ann={s.mean()*252*100:+.1f}%  "
              f"IS={sh(s[:k]):+.2f} OOS={sh(s[k:]):+.2f}  maxDD={((1+s).cumprod()/(1+s).cumprod().cummax()-1).min()*100:.1f}%")
    return s


def start_day_sweep(weight_fn, rebal=20, fill="open"):
    """Net Sharpe (full, first 70%, last 30%) for every possible rebalance start
    day, plus the daily P&L of one portfolio that runs all of them at once with
    1/rebal of the capital each. That portfolio has no start day to be lucky with."""
    def row(label, s):
        k = int(len(s) * 0.7)
        curve = (1 + s).cumprod()
        return {"fill": fill, "start_day": label, "sharpe": sh(s),
                "sharpe_first_70pct": sh(s[:k]), "sharpe_last_30pct": sh(s[k:]),
                "max_drawdown_pct": (curve / curve.cummax() - 1).min() * 100,
                "t_stat": s.mean() / s.std() * np.sqrt(len(s))}
    rows, parts = [], []
    for phase in range(rebal):
        s = backtest(weight_fn, rebal=rebal, phase=phase, quiet=True, fill=fill)
        rows.append(row(str(phase), s))
        parts.append(s)
    combined = pd.concat(parts, axis=1).fillna(0.0).mean(axis=1)
    rows.append(row("all 20 at once", combined))
    return pd.DataFrame(rows), combined

def mom_weights(form, long_only=False, topk=None):
    def f(i):
        past = cl.iloc[i-1] / cl.iloc[i-1-form] - 1.0
        if past.isna().any(): past = past.dropna()
        if len(past) < 6: return None
        if topk:
            w = pd.Series(0.0, index=cl.columns)
            srt = past.sort_values()
            if not long_only:
                for c in srt.index[:topk]: w[c] = -1.0
            for c in srt.index[-topk:]: w[c] = +1.0
        else:
            w = past - past.mean()
            if long_only: w = w.clip(lower=0)
            w = w.reindex(cl.columns).fillna(0.0)
        s = w.abs().sum()
        return w/s if s>0 else None
    return f

print(f"{len(cl)} days, {cl.shape[1]} stocks, {cl.index[0].date()}->{cl.index[-1].date()}")
bh = ret.mean(axis=1)
print(f"\n  {'equal-weight buy&hold (beta benchmark)':<38s} Sh={sh(bh):+.2f}  ann={bh.mean()*252*100:+.1f}%")
print("\nLong-SHORT (market-neutral alpha), rebalance every 20d:")
backtest(mom_weights(60), rebal=20, label="XS momentum 60d L/S")
backtest(mom_weights(120), rebal=20, label="XS momentum 120d L/S")
backtest(mom_weights(20), rebal=20, label="XS momentum 20d L/S")
backtest(mom_weights(60, topk=4), rebal=20, label="XS mom 60d L/S extremes 4x4")
print("\nLONG-ONLY momentum (alpha + bull beta), rebalance every 20d:")
backtest(mom_weights(60, long_only=True, topk=5), rebal=20, label="long-only top-5 mom 60d")
backtest(mom_weights(120, long_only=True, topk=5), rebal=20, label="long-only top-5 mom 120d")

print("\nXS momentum 20d L/S by rebalance start day (same strategy, cycle shifted):")
sweeps = []
for fill, note in (("close", "filled at the signal close, as first published"),
                   ("open", "filled at the next open")):
    sweep, combined = start_day_sweep(mom_weights(20), rebal=20, fill=fill)
    one = sweep[sweep["start_day"] != "all 20 at once"]["sharpe"]
    k = int(len(combined) * 0.7)
    curve = (1 + combined).cumprod()
    print(f"\n  {note}:")
    print("    net Sharpe by start day:", " ".join(f"{v:+.2f}" for v in one))
    print(f"    start day 0: {one.iloc[0]:+.2f}   min {one.min():+.2f}   median {one.median():+.2f}   "
          f"mean {one.mean():+.2f}   max {one.max():+.2f}")
    print(f"    all 20 start days at once (1/20 of capital each): NET Sh={sh(combined):+.2f}  "
          f"ann={combined.mean()*252*100:+.1f}%  IS={sh(combined[:k]):+.2f} OOS={sh(combined[k:]):+.2f}  "
          f"maxDD={(curve/curve.cummax()-1).min()*100:.1f}%  "
          f"t={combined.mean()/combined.std()*np.sqrt(len(combined)):+.2f}")
    sweeps.append(sweep)
grew = cl.iloc[-1] / cl.iloc[0]
print(f"\n  universe: {int((grew > 1).sum())} of {len(grew)} names rose over the sample "
      f"(x{grew.min():.1f} to x{grew.max():.1f}), so it contains no losers")
pd.concat(sweeps, ignore_index=True).to_csv(HERE / "xs_momentum_start_day_sweep.csv",
                                            index=False, float_format="%.6f")
