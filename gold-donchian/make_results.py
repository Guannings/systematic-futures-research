"""
Regenerate the committed backtest outputs.

    python make_results.py

Writes, next to this file:
  gdvt_backtest_equity_corrected.csv   equity curve of the corrected backtest
  gdvt_backtest_trades_corrected.csv   its trade log
  gdvt_backtest_summary.csv            corrected vs as first published: full
                                       sample, first 70% / last 30% of the
                                       bars, 0 / 1 / 2 ticks of slippage, and
                                       each of the two errors fixed alone
  gdvt_backtest_equity.png             both equity curves

"As first published" re-runs the backtest with the two errors corrected in
December 2026 left in (see gdvt_backtest.py). The older files
gdvt_backtest_equity_v6.csv and gdvt_backtest_trades_v6.csv are that run on
data pulled one week earlier; they are kept as the record of what was
published.
"""
from __future__ import annotations
import math
from pathlib import Path

import pandas as pd

import gdvt_backtest as gb

HERE = Path(__file__).resolve().parent
H1, DAILY = str(HERE / "gold_1h.csv"), str(HERE / "gold_daily.csv")
START_EQUITY = 31_250.0          # one lot at 50% margin use; every trade is one lot
IS_FRAC = 0.70                   # same split as compare_variants.py

RUNS = {
    "corrected": {},
    "as first published": {"utc_offset_hours": 0, "point_in_time": False},
    # one error fixed at a time, to show which of the two did what
    "trend filter fixed only": {"utc_offset_hours": 0},
    "session hours fixed only": {"point_in_time": False},
}
HEADLINE_RUNS = ("corrected", "as first published")
SAMPLES = {
    "full": None,
    "first 70%": (0.0, IS_FRAC),
    "last 30%": (IS_FRAC, 1.0),
}


def daily_returns(equity: pd.DataFrame) -> pd.Series:
    eq = equity.set_index(pd.to_datetime(equity["datetime"]))["equity"].resample("1D").last().dropna()
    return eq.pct_change().dropna()


def summarise(run: str, sample: str, slippage_ticks: int, result: dict) -> dict:
    r = daily_returns(result["equity"])
    m, tr = result["metrics"], result["trades"]
    return {
        "run": run,
        "sample": sample,
        "slippage_ticks_per_side": slippage_ticks,
        "sharpe": r.mean() / r.std() * math.sqrt(252),
        "t_stat": r.mean() / r.std() * math.sqrt(len(r)),
        "total_return_pct": m["total_return_pct"],
        "max_drawdown_pct": m["max_drawdown_pct"],
        "trades": int(m["n_trades"]),
        "long_trades": int((tr["side"] > 0).sum()),
        "short_trades": int((tr["side"] < 0).sum()),
        "gross_pnl": tr["gross_pnl"].sum(),
        "costs": tr["fees"].sum(),
        "first_bar": str(result["equity"]["datetime"].iloc[0]),
        "last_bar": str(result["equity"]["datetime"].iloc[-1]),
    }


def run(run_name: str, sample: str = "full", slippage_ticks: int = 1) -> dict:
    default = gb.SLIPPAGE_USD_PER_SIDE
    gb.SLIPPAGE_USD_PER_SIDE = float(slippage_ticks)      # one tick = USD 1 per lot per side
    try:
        return gb.run_backtest(H1, starting_equity=START_EQUITY, daily_csv=DAILY,
                               bar_slice=SAMPLES[sample], **RUNS[run_name])
    finally:
        gb.SLIPPAGE_USD_PER_SIDE = default


def build_summary() -> tuple[pd.DataFrame, dict]:
    rows, full = [], {}
    for run_name in RUNS:
        for sample in SAMPLES:
            result = run(run_name, sample)
            rows.append(summarise(run_name, sample, 1, result))
            if sample == "full":
                full[run_name] = result
    for run_name in HEADLINE_RUNS:
        for ticks in (0, 2):
            rows.append(summarise(run_name, "full", ticks, run(run_name, "full", ticks)))
    return pd.DataFrame(rows), full


def main():
    summary, full = build_summary()
    corrected, published = full["corrected"], full["as first published"]

    corrected["equity"].to_csv(HERE / "gdvt_backtest_equity_corrected.csv", index=False)
    corrected["trades"].to_csv(HERE / "gdvt_backtest_trades_corrected.csv", index=False)
    summary.to_csv(HERE / "gdvt_backtest_summary.csv", index=False, float_format="%.6f")
    print(summary.drop(columns=["first_bar", "last_bar"]).round(2).to_string(index=False))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for result, label, color in (
            (published, "as first published (trend filter saw future prices; wrong session hours)", "#b0b0b0"),
            (corrected, "corrected", "#1b6ca8")):
        eq = result["equity"].set_index(pd.to_datetime(result["equity"]["datetime"]))["equity"]
        eq = eq.resample("1D").last().dropna()
        ax.plot(eq.index, eq / START_EQUITY * 100 - 100, color=color, linewidth=1.8, label=label)
    bars = gb.load_bars(H1)
    split = bars["datetime"].iloc[int(len(bars) * IS_FRAC)]
    ax.axvline(split, color="0.4", linewidth=0.8, linestyle="--")
    ax.annotate("first 70% | last 30%", xy=(split, ax.get_ylim()[0]), xytext=(0, 6),
                textcoords="offset points", ha="center", va="bottom", fontsize=8, color="0.3")
    ax.axhline(0, color="0.4", linewidth=0.8)
    ax.set_ylabel("Return on starting equity (%)")
    ax.set_title("Gold day-session trend strategy, one lot, net of modeled costs")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left", frameon=True)
    fig.tight_layout()
    fig.savefig(HERE / "gdvt_backtest_equity.png", dpi=160)
    plt.close(fig)
    print("wrote the equity and trade CSVs, the summary and gdvt_backtest_equity.png")


if __name__ == "__main__":
    main()
