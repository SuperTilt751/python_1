"""Compute period-end inventory. Scope is applied before distinct counting."""

from datetime import date
from pathlib import Path

import pandas as pd

from .model import CASH, REPORTS, report_order


def catalogue(folder):
    return {
        date.fromisoformat(p.stem): p
        for p in sorted(Path(folder).glob("????-??-??.parquet"))
    }


def observation_dates(dates, start, end, frequency):
    groups = {}
    for day in sorted(d for d in dates if start <= d <= end):
        period = {
            "Daily": day,
            "Weekly": day.isocalendar()[:2],
            "Monthly": (day.year, day.month),
        }[frequency]
        groups[period] = day
    return list(groups.values())


def load_snapshots(paths):
    # Older snapshots lack the source_values field. Reading files individually
    # preserves the union of columns regardless of historical file order.
    return prepare(pd.concat([pd.read_parquet(p, engine="pyarrow") for p in paths],
                             ignore_index=True))


def prepare(data):
    data = data.copy()
    for col in ["date", "opened", "approval"]:
        data[col] = pd.to_datetime(data[col], errors="coerce").dt.normalize()
    data["normalized"] = data.name.fillna("").str.split().str.join(" ").str.casefold()
    etr = data.report.eq(REPORTS[0])
    valid = ~etr | (data.approval.notna() & data.normalized.ne(""))
    valid &= ~data.report.isin(CASH) | data.amount.abs().ge(data.cash_min)
    data["age"] = (data.date - data.opened.mask(etr, data.approval)).dt.days
    return data.loc[data.id.isna() | valid].copy()


def scoped(frame, region="All", managers=()):
    if region != "All":
        frame = frame.loc[frame.region.eq(region)]
    if managers:
        frame = frame.loc[frame.manager.isin(managers)]
    return frame


def trends(frame, dates, reports=None, threshold=30):
    if not isinstance(threshold, int) or threshold < 1:
        raise ValueError("Age must be a positive integer.")
    if reports is None:
        reports = report_order(frame.report.unique())
    dates = pd.DatetimeIndex(dates)
    frame = frame.loc[frame.report.isin(reports) & frame.date.isin(dates)]
    keys = ["date", "report"]
    available = frame.loc[frame.id.isna(), keys].drop_duplicates().set_index(keys)
    rows = frame.loc[frame.id.notna()]
    etr = rows.report.eq(REPORTS[0])
    unique = rows.loc[etr].drop_duplicates(["date", "normalized", "approval"])
    counted = pd.concat([rows.loc[~etr], unique], ignore_index=True)
    grouped = counted.assign(aged=counted.age.gt(threshold)).groupby(
        keys, observed=True
    )
    totals = grouped.agg(Count=("id", "size"), aged=("aged", "sum"))
    grid = pd.MultiIndex.from_product([dates, reports], names=keys)
    result = totals.reindex(available.index, fill_value=0).reindex(grid)
    result = result.rename(columns={"aged": "Aged count"})
    base = result["Count"].unstack().reindex(dates).iloc[0]
    denom = result.index.get_level_values("report").map(base).to_numpy(dtype=float)
    result["Indexed"] = result.Count.mul(100).div(
        pd.Series(denom, index=grid).replace(0, float("nan"))
    )
    result["Aged %"] = (
        result["Aged count"].mul(100).div(result.Count.replace(0, float("nan")))
    )
    return result.reset_index()


def compare(values):
    latest = values[-1]
    previous = values[-2] if len(values) > 1 else float("nan")
    delta = latest - previous
    relative = (
        100 * delta / previous if previous and pd.notna(previous) else float("nan")
    )
    return latest, previous, delta, relative
