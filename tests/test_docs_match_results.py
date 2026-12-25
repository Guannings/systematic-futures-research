"""The figures quoted in the documentation must be the ones the code produces.

Each expected string below is built from a fresh run, or from a committed
results file that another test here checks against a fresh run, and has to
appear in the document named. If the data is refreshed these fail until the
documents are updated, which is the point.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import idx_trend_backtest as it
import make_results as mr

REPO = Path(__file__).resolve().parent.parent
GOLD = REPO / "gold-donchian"
INDEX = REPO / "index-trend"
MINUS = "−"          # the documents use a real minus sign


def text(relative_path: str) -> str:
    return (REPO / relative_path).read_text(encoding="utf-8")


def plain(relative_path: str) -> str:
    """Document text with bold markers removed, so tables can be matched cell by cell."""
    return text(relative_path).replace("*", "")


def signed(x: float, nd: int = 2) -> str:
    """-0.82 -> '−0.82', 1.64 -> '1.64'."""
    return (MINUS if round(x, nd) < 0 else "") + f"{abs(x):.{nd}f}"


def plus(x: float, nd: int = 2) -> str:
    """-0.82 -> '−0.82', 1.64 -> '+1.64'."""
    return (MINUS if round(x, nd) < 0 else "+") + f"{abs(x):.{nd}f}"


# ---------------------------------------------------------------- gold study

@pytest.fixture(scope="module")
def gold():
    summary, full = mr.build_summary()
    return summary, full


def test_committed_gold_outputs_are_current(gold):
    summary, full = gold
    committed = pd.read_csv(GOLD / "gdvt_backtest_summary.csv")
    labels = ["run", "sample", "slippage_ticks_per_side", "trades", "long_trades",
              "short_trades", "first_bar", "last_bar"]
    assert committed[labels].astype(str).values.tolist() == summary[labels].astype(str).values.tolist()
    numbers = ["sharpe", "t_stat", "total_return_pct", "max_drawdown_pct", "gross_pnl", "costs"]
    np.testing.assert_allclose(committed[numbers].to_numpy(float),
                               summary[numbers].to_numpy(float), atol=1e-4)

    trades = pd.read_csv(GOLD / "gdvt_backtest_trades_corrected.csv")
    fresh = full["corrected"]["trades"]
    assert len(trades) == len(fresh)
    np.testing.assert_allclose(trades["net_pnl"].to_numpy(float),
                               fresh["net_pnl"].to_numpy(float), atol=1e-6)
    equity = pd.read_csv(GOLD / "gdvt_backtest_equity_corrected.csv")
    np.testing.assert_allclose(equity["equity"].to_numpy(float),
                               full["corrected"]["equity"]["equity"].to_numpy(float), atol=1e-6)


def test_gold_readme_quotes_the_summary(gold):
    summary, _ = gold
    s = summary.set_index(["run", "sample", "slippage_ticks_per_side"])
    c = lambda sample="full", ticks=1: s.loc[("corrected", sample, ticks)]
    p = lambda sample="full", ticks=1: s.loc[("as first published", sample, ticks)]

    readme = text("gold-donchian/README.md")
    rows = [
        f"| Sharpe, full sample | **{c().sharpe:.2f}** (t = {c().t_stat:.2f}) "
        f"| {p().sharpe:.2f} (t = {p().t_stat:.2f}) |",
        f"| Sharpe, first 70% of the bars | {signed(c('first 70%').sharpe)} | {signed(p('first 70%').sharpe)} |",
        f"| Sharpe, last 30% of the bars | {signed(c('last 30%').sharpe)} | {signed(p('last 30%').sharpe)} |",
        f"| Total return | {plus(c().total_return_pct, 1)}% | {plus(p().total_return_pct, 1)}% |",
        f"| Max drawdown | {signed(c().max_drawdown_pct, 1)}% | {signed(p().max_drawdown_pct, 1)}% |",
        f"| Trades (long / short) | {c().trades} ({c().long_trades} / {c().short_trades}) "
        f"| {p().trades} ({p().long_trades} / {p().short_trades}) |",
        "| Sharpe with 0 / 1 / 2 ticks of slippage "
        f"| {c(ticks=0).sharpe:.2f} / {c().sharpe:.2f} / {c(ticks=2).sharpe:.2f} "
        f"| {p(ticks=0).sharpe:.2f} / {p().sharpe:.2f} / {p(ticks=2).sharpe:.2f} |",
    ]
    one = lambda run: s.loc[(run, "full", 1)].sharpe
    rows += [
        f"| neither (as first published) | {p().sharpe:.2f} |",
        f"| session hours only | {one('session hours fixed only'):.2f} |",
        f"| trend filter only | {one('trend filter fixed only'):.2f} |",
        f"| both (corrected) | {c().sharpe:.2f} |",
    ]
    for row in rows:
        assert row in readme, row
    assert f"take {c().costs / c().gross_pnl * 100:.0f}% of the gross profit" in readme
    assert f"it made {c().total_return_pct:.1f}%" in readme

    # the descriptive facts around the table
    ctx = mr.context(gold[1]["corrected"])
    long_date = lambda d: f"{d.day} {d:%B %Y}"
    assert ctx["regime_corrected"] == {"long": ctx["sessions"], "short": 0, "neutral": 0}
    assert ctx["last_bar_entries_gross"] == 0 and ctx["published_longs_between"] == 0
    published_days = sum(ctx["regime_published"].values())
    for sentence in (
        f"{ctx['sessions']} sessions from {long_date(ctx['first_session'])} to {long_date(ctx['last_session'])}",
        f"on {ctx['regime_published']['short']} of the {published_days} test days",
        f"from {long_date(ctx['published_first_short'])} to {long_date(ctx['published_last_short'])}",
        f"{ctx['published_shorts']} short trades and not one long",
        f"gold rose {ctx['gold_change_over_shorts_pct']:.0f}%",
        f"one of the {ctx['sessions']} test days",
        f"gold itself rose {ctx['gold_change_pct']:.0f}%",
        f"{ctx['last_bar_entries']} of the {c().trades} trades are entries on that bar",
        f"{ctx['end_of_day_exits']} of the {c().trades} trades end at the end-of-day flatten",
    ):
        assert sentence in " ".join(readme.split()), sentence

    # the same headline figures where the other documents repeat them
    headline = f"**{c().sharpe:.2f}** (t = {c().t_stat:.1f})"
    split = f"{signed(c('first 70%').sharpe)} on the first 70% of the sample, {c('last 30%').sharpe:.2f} on the last 30%"
    root = text("README.md")
    assert headline in root and split in root
    for doc in ("gold-donchian/docs/STRATEGY.md", "gold-donchian/docs/EXPERIENCE.md"):
        assert f"Sharpe {c().sharpe:.2f}" in text(doc), doc


# --------------------------------------------------------------- index study

@pytest.fixture(scope="module")
def index():
    df, r, flips = it.build()
    _, published, _ = it.build(fill="close")
    return {"r": r, "published": published, "flips": flips,
            "bh": df.set_index("date")["ret"].fillna(0), "k": int(len(r) * it.IS_FRAC)}


def test_index_readme_quotes_the_backtest(index):
    r, pub, bh, k = index["r"], index["published"], index["bh"], index["k"]
    sh, m = it.sharpe, it.metrics
    rows = [
        f"| Sharpe (leverage-invariant) | {sh(r):.2f} | {sh(bh):.2f} | {sh(pub):.2f} |",
        "| Sharpe, first 70% / last 30% of the sample "
        f"| {sh(r.iloc[:k]):.2f} / {sh(r.iloc[k:]):.2f} "
        f"| {sh(bh.iloc[:k]):.2f} / {sh(bh.iloc[k:]):.2f} "
        f"| {sh(pub.iloc[:k]):.2f} / {sh(pub.iloc[k:]):.2f} |",
        f"| Annualized (1×) | {plus(m(r)['ann'], 1)}% | {plus(m(bh)['ann'], 1)}% | {plus(m(pub)['ann'], 1)}% |",
        f"| Max drawdown (1×) | {signed(m(r)['dd'], 1)}% | {signed(m(bh)['dd'], 1)}% | {signed(m(pub)['dd'], 1)}% |",
        f"| Annualized / max drawdown at 3× | {plus(m(r, 3)['ann'], 1)}% / {signed(m(r, 3)['dd'], 1)}% "
        f"| | {plus(m(pub, 3)['ann'], 1)}% / {signed(m(pub, 3)['dd'], 1)}% |",
    ]
    readme = plain("index-trend/README.md")
    for row in rows:
        assert row in readme, row
    assert f"every one of the {int(index['flips'].sum())} flips" in readme

    beta, alpha, t_alpha = it.vs_buy_and_hold()
    regression = f"a beta of {beta:.2f} and an alpha of {plus(alpha, 1)}% a year with a t-statistic of {t_alpha:.1f}"
    for doc in ("index-trend/README.md", "index-trend/index-futures/STRATEGY.md"):
        assert regression in " ".join(plain(doc).split()), doc

    root = plain("README.md")
    assert f"{sh(r):.2f}, {signed(m(r)['dd'], 1)}%; buy-and-hold is {sh(bh):.2f}, {signed(m(bh)['dd'], 1)}%" in root


def test_index_strategy_document_tables(index):
    r, bh, k = index["r"], index["bh"], index["k"]
    sh, m = it.sharpe, it.metrics
    doc = plain("index-trend/index-futures/STRATEGY.md")

    for line in (
        f"Sharpe (leverage-invariant): {sh(r):.2f}  (first 70% of the sample {sh(r.iloc[:k]):.2f}, last 30% {sh(r.iloc[k:]):.2f})",
        f"Total return: {plus(m(r)['ann'], 1)}%/yr (1×), {plus(m(r, 3)['ann'], 1)}%/yr (3× leverage)",
        f"Max drawdown: {signed(m(r)['dd'], 1)}% (1×) / {signed(m(r, 3)['dd'], 1)}% (3×)",
        f"buy-and-hold Sharpe {sh(bh):.2f} ({sh(bh.iloc[:k]):.2f}, then {sh(bh.iloc[k:]):.2f}), {plus(m(bh)['ann'], 1)}%/yr",
    ):
        assert line in doc, line

    for year in sorted(set(r.index.year)):
        rs, rb = r[r.index.year == year], bh[bh.index.year == year]
        row = (f"| {plus((1 + rs).prod() * 100 - 100, 1)}% | {plus(sh(rs))} "
               f"| {plus((1 + rb).prod() * 100 - 100, 1)}% |")
        assert any(line.startswith(f"| {year}") and row in line for line in doc.splitlines()), (year, row)

    for n in (20, 30, 50, 75, 100, 150, 200):
        _, rr, _ = it.build(trend_n=n)
        kk = int(len(rr) * it.IS_FRAC)
        row = (f"| {n} | {plus(sh(rr))} | {plus(sh(rr.iloc[:kk]))} | {plus(sh(rr.iloc[kk:]))} "
               f"| {plus(m(rr)['ann'], 1)}% | {signed(m(rr)['dd'], 1)}% |")
        assert row in doc, row

    for slip in (0.0, 0.5, 1.0, 2.0, 4.0):
        _, rr, _ = it.build(slip=slip)
        row = f"| {slip:.1f} pt | {plus(sh(rr))} | {plus(m(rr)['ann'], 1)}% |"
        assert row in doc, row


# ------------------------------------------------- cross-sectional momentum

SWEEP = INDEX / "xsec" / "xs_momentum_start_day_sweep.csv"


def read_sweep() -> pd.DataFrame:
    return pd.read_csv(SWEEP, dtype={"start_day": str})


def test_committed_momentum_sweep_is_current():
    committed = read_sweep()
    subprocess.run([sys.executable, str(INDEX / "xsec" / "test_lowturnover.py")],
                   check=True, capture_output=True)
    pd.testing.assert_frame_equal(committed, read_sweep(), check_exact=False, atol=1e-4)


def test_momentum_documents_quote_the_sweep():
    sweep = read_sweep()
    opened = sweep[sweep["fill"] == "open"]
    one = opened[opened["start_day"] != "all 20 at once"]["sharpe"]
    together = opened[opened["start_day"] == "all 20 at once"].iloc[0]
    published = sweep[(sweep["fill"] == "close") & (sweep["start_day"] == "0")].iloc[0]
    assert len(one) == 20
    # the published figure really was the best of the twenty
    assert published["sharpe"] == sweep[sweep["fill"] == "close"]["sharpe"].max()

    readme = plain("index-trend/xsec/README.md")
    rows = [
        f"| XS 20d momentum L/S | {plus(published['sharpe'])} | {plus(published['sharpe_first_70pct'])} "
        f"| {plus(published['sharpe_last_30pct'])} | {signed(published['max_drawdown_pct'], 1)}% |",
        f"| start day 0 | {plus(one.iloc[0])} |",
        f"| worst of the twenty start days | {plus(one.min())} |",
        f"| median start day | {plus(one.median())} |",
        f"| best of the twenty start days | {plus(one.max())} |",
        f"| {plus(together['sharpe'])} (IS {plus(together['sharpe_first_70pct'])}, "
        f"OOS {plus(together['sharpe_last_30pct'])}, maxDD {signed(together['max_drawdown_pct'], 1)}%, "
        f"t = {together['t_stat']:.2f}) |",
    ]
    for row in rows:
        assert row in readme, row

    root = plain("README.md")
    assert (f"{together['sharpe']:.2f} with all twenty possible start days run together "
            f"(t = {together['t_stat']:.1f}); {one.min():.2f} to {one.max():.2f} one start day at a time") in root
    for doc in ("index-trend/README.md", "index-trend/index-futures/STRATEGY.md",
                "index-trend/index-futures/RUNBOOK.md"):
        assert f"{together['sharpe']:.2f}" in plain(doc), doc
