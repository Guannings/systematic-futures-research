"""A backtest must not change its past when the data gets longer.

For each study the same check is made: run on the full file, run again on the
file cut off at an earlier date, and require everything before the cut to be
identical. If a signal ever reads a price from after the bar it trades on, the
two runs differ and the test fails. That is how the gold trend filter's
look-ahead (corrected December 2026) shows up, and a second test confirms the
check really does fail on the code as it was first published.

Truncation cannot see a fill at the wrong price, which was the index study's
error, so the last tests check directly that entry and exit days are priced at
the open.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import gdvt_backtest as gb
import idx_trend_backtest as it

REPO = Path(__file__).resolve().parent.parent
GOLD = REPO / "gold-donchian"
CUT = pd.Timestamp("2025-03-03")          # an arbitrary date inside the sample


@pytest.fixture(scope="module")
def truncated_gold(tmp_path_factory):
    """Copies of the two gold files that stop the day before CUT."""
    folder = tmp_path_factory.mktemp("gold")
    hourly = pd.read_csv(GOLD / "gold_1h.csv")
    hourly[pd.to_datetime(hourly["datetime"]) < CUT].to_csv(folder / "gold_1h.csv", index=False)
    daily = pd.read_csv(GOLD / "gold_daily.csv")
    daily[pd.to_datetime(daily["datetime"]) < CUT].to_csv(folder / "gold_daily.csv", index=False)
    return folder


def gold_trades(folder, **kwargs):
    result = gb.run_backtest(str(folder / "gold_1h.csv"), starting_equity=31_250.0,
                             daily_csv=str(folder / "gold_daily.csv"), **kwargs)
    trades = result["trades"]
    trades["entry_time"] = pd.to_datetime(trades["entry_time"])
    return trades


def before_cut(trades):
    # leave a day of margin: the last session before the cut is flattened by
    # the first bar of the next one, which the truncated file does not have
    early = trades[trades["entry_time"] < CUT - pd.Timedelta(days=2)]
    return early[["entry_time", "side", "entry", "exit", "net_pnl"]].reset_index(drop=True)


def test_gold_trades_before_a_date_do_not_depend_on_later_data(truncated_gold):
    full = before_cut(gold_trades(GOLD))
    cut = before_cut(gold_trades(truncated_gold))
    assert len(full) > 50
    pd.testing.assert_frame_equal(full, cut)


def test_the_published_gold_backtest_fails_that_check(truncated_gold):
    """Guard on the guard: with the trend filter warmed up on the whole daily
    file, as first published, cutting the data changes earlier trades."""
    full = before_cut(gold_trades(GOLD, utc_offset_hours=0, point_in_time=False))
    cut = before_cut(gold_trades(truncated_gold, utc_offset_hours=0, point_in_time=False))
    assert not full.equals(cut)


def test_gold_session_is_the_exchange_day_session():
    """The session filter must run on exchange-local time, not on the file's UTC stamps."""
    raw = pd.read_csv(GOLD / "gold_1h.csv")
    bars = gb.filter_day_session(gb.load_bars(str(GOLD / "gold_1h.csv")))
    # 08:45-13:45 exchange-local, on hourly bars stamped at the start of the hour
    assert sorted(bars["datetime"].dt.hour.unique()) == [9, 10, 11, 12, 13]
    # those are the bars stamped 01:00-05:00 in the UTC file
    kept_utc = bars["datetime"] - pd.Timedelta(hours=gb.EXCHANGE_UTC_OFFSET_HOURS)
    assert sorted(kept_utc.dt.hour.unique()) == [1, 2, 3, 4, 5]
    assert set(kept_utc) <= set(pd.to_datetime(raw["datetime"]))
    # as first published the filter kept 09:00-13:00 of the UTC stamps instead
    old = gb.filter_day_session(gb.load_bars(str(GOLD / "gold_1h.csv"), utc_offset_hours=0))
    assert set(old["datetime"]).isdisjoint(set(kept_utc))


def test_gold_warmup_stops_before_the_first_test_bar():
    daily = gb.load_daily(str(GOLD / "gold_daily.csv"))
    first = gb.filter_day_session(gb.load_bars(str(GOLD / "gold_1h.csv")))["datetime"].iloc[0].date()
    seed = gb.daily_bars_before(daily, first)
    assert len(seed) >= 400                       # enough history for EMA(400)
    assert max(b.timestamp.date() for b in seed) < first
    assert len(seed) < len(daily)                 # the rest of the file is the future


@pytest.mark.parametrize("fill", ["open", "close"])
def test_index_returns_before_a_date_do_not_depend_on_later_data(monkeypatch, fill):
    _, full, _ = it.build(fill=fill)
    raw = it._raw()
    cut_date = raw["date"].iloc[len(raw) // 2]
    monkeypatch.setattr(it, "_raw", lambda: raw[raw["date"] < cut_date].reset_index(drop=True))
    _, cut, _ = it.build(fill=fill)
    assert len(cut) > 500
    pd.testing.assert_series_equal(full.loc[cut.index], cut)


def test_index_position_is_decided_before_the_day_it_trades(monkeypatch):
    """Changing one day's close must not change the position held that day, nor
    any return before it."""
    raw = it._raw()
    df, base, _ = it.build(fill="open")
    day = df["date"].iloc[400]
    bumped = raw.copy()
    bumped.loc[bumped["date"] == day, "close"] *= 1.05
    monkeypatch.setattr(it, "_raw", lambda: bumped)
    df2, moved, _ = it.build(fill="open")
    assert df2.loc[df2["date"] == day, "pos"].iloc[0] == df.loc[df["date"] == day, "pos"].iloc[0]
    assert moved.loc[:day].iloc[:-1].equals(base.loc[:day].iloc[:-1])     # nothing earlier moves


def test_index_entry_and_exit_days_are_priced_at_the_open():
    """A position decided before the open is traded at the open: the entry day
    earns open-to-close and the exit day earns the previous close to the open."""
    df, _, _ = it.build(fill="open")
    df = df.iloc[1:]                                   # the first row has no known previous position
    prev_pos = df["pos"].shift(1)
    prev_close = df["close"].shift(1)
    rows = df.index[1:]
    entry = rows[(prev_pos[rows] == 0) & (df.loc[rows, "pos"] == 1)]
    leave = rows[(prev_pos[rows] == 1) & (df.loc[rows, "pos"] == 0)]
    hold = rows[(prev_pos[rows] == 1) & (df.loc[rows, "pos"] == 1)]
    flat = rows[(prev_pos[rows] == 0) & (df.loc[rows, "pos"] == 0)]
    assert len(entry) > 20 and len(leave) > 20

    np.testing.assert_allclose(df.loc[entry, "gross"], df.loc[entry, "close"] / df.loc[entry, "open"] - 1)
    np.testing.assert_allclose(df.loc[leave, "gross"], df.loc[leave, "open"] / prev_close[leave] - 1)
    np.testing.assert_allclose(df.loc[hold, "gross"], df.loc[hold, "close"] / prev_close[hold] - 1)
    assert (df.loc[flat, "gross"] == 0).all()

    # as first published, an entry day was credited with the whole move from the
    # previous close, which could not be earned by trading at the open
    published, _, _ = it.build(fill="close")
    assert not np.allclose(published.loc[entry, "gross"],
                           df.loc[entry, "close"] / df.loc[entry, "open"] - 1)


def test_open_fills_differ_from_close_fills_only_on_days_the_position_changes():
    df, r_open, flips = it.build(fill="open")
    _, r_close, _ = it.build(fill="close")
    changed = ~np.isclose(r_open.values, r_close.values)
    # an entry day and the day after an exit are the only days the fill price matters
    assert changed.sum() > 0
    assert set(np.flatnonzero(changed)) <= set(np.flatnonzero(flips > 0))
