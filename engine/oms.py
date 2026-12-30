"""Snapshot-based OMS follow-up rules. No inference from earlier or later snapshots."""
from collections import Counter
from datetime import date, datetime, timedelta
from functools import lru_cache
import json
import pandas as pd
from .configuration import header, text
from .model import report_order

# Add non-working dates as ISO strings, e.g. ("2027-01-01",). Rebuild after changes.
HOLIDAYS = ()
CLOSED = frozenset(date.fromisoformat(s) for s in HOLIDAYS)
WINDOW = 5
MANAGED, OVERDUE, AGED_OVERDUE, REVIEW = range(4)
STATUSES = ["Managed", "Overdue", "Over 30 & overdue", "Review required"]
# Assign each record a single status. One overdue subset also counts in its parent.
GROUPS = [[MANAGED], [OVERDUE, AGED_OVERDUE], [AGED_OVERDUE], [REVIEW]]


def summary_counts(counts):
    return {label: sum(row[-1] for row in counts if row[4] in group)
            for label, group in zip(STATUSES, GROUPS)}


def working(day):
    return day.weekday() < 5 and day not in CLOSED


@lru_cache(maxsize=50000)
def deadline(start, interval):
    while interval:
        start += timedelta(days=1)
        interval -= int(working(start))
    return start


def elapsed(start, end):
    weeks, extra = divmod((end - start).days, 7)
    return (weeks * 5 + sum((start.weekday()+i) % 7 < 5 for i in range(1, extra+1))
            - sum(start < d <= end and d.weekday() < 5 for d in CLOSED))


@lru_cache(maxsize=50000)
def parsed(value):
    try:
        return datetime.fromisoformat(value).date()
    except ValueError:
        pass
    for fmt in ("%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y", "%Y%m%d"):
        for time in ("", " %H:%M:%S", " %H:%M", " %I:%M:%S %p", " %I:%M %p"):
            try:
                return datetime.strptime(value, fmt + time).date()
            except ValueError:
                pass
    return None


def assess(raw, opened, day):
    fields = {}
    for _, label, val in raw or []:
        fields.setdefault(header(label), []).append(text(val))
    def review(reason):
        return [REVIEW, "", None, reason]
    if any(len(fields.get(k, [])) != 1 for k in ("lastcomment", "lastcommentdate")):
        return review("Missing or duplicate Last Comment / Last Comment Date header")
    comment = fields["lastcomment"][0]
    timestamp = fields["lastcommentdate"][0]
    starts = fields.get("startdate", [])
    if len(starts) > 1:
        return review("Duplicate Start Date")
    start = parsed(starts[0]) if starts and starts[0] else opened
    if not start or start > day:
        return review("Invalid or future start date")
    if comment.upper() in {"#N/A", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#DIV/0!", "#NULL!"}:
        return review("Excel error in Last Comment")
    if bool(comment) != bool(timestamp):
        return review("Comment and timestamp do not match")
    if comment:
        anchor = parsed(timestamp)
        if not anchor or not start <= anchor <= day:
            return review("Invalid timestamp or outside the item's lifetime")
    else:
        anchor = start
    due = deadline(anchor, WINDOW)
    late = elapsed(due, day) if day > due else 0
    return [OVERDUE if day >= due else MANAGED, due.isoformat(), late, ""]


def activity(df, owners, reports=None):
    if reports is None:
        reports = report_order(df.report.unique())
    codes = {name: i for i, name in enumerate(reports) if name.startswith("OMS ")}
    ids = {tuple(pair): i for i, pair in enumerate(owners)}
    counts = Counter()
    records = {}
    monitored = df.report.isin(codes)
    if "oms_monitor" in df:
        # All OMS issues were monitored in pre-0.5.1 snapshots.
        monitored &= df.oms_monitor.astype("boolean").fillna(True)
    markers = df.loc[monitored & df.id.isna(), ["date", "report"]]
    coverage = {day.date().isoformat(): sorted(codes[r] for r in group.report.unique())
                for day, group in markers.groupby("date")}
    rows = df.loc[monitored & df.id.notna()]
    for row in rows.itertuples(index=False):
        day = row.date.date()
        raw = getattr(row, "source_values", None)
        values = json.loads(raw) if isinstance(raw, str) else []
        opened = None if pd.isna(row.opened) else row.opened.date()
        result = assess(values, opened, day)
        stamp = day.isoformat()
        bucket = sum(row.age > cutoff for cutoff in (30, 60, 90))
        if bucket > 0 and result[0] == OVERDUE:
            result[0] = AGED_OVERDUE
        records[stamp, str(row.id)] = result
        counts[stamp, codes[row.report], ids[row.region, row.manager], bucket, result[0]] += 1
    return {"coverage": coverage, "statuses": STATUSES, "groups": GROUPS,
            "window": WINDOW, "holidays": list(HOLIDAYS),
            "counts": [[*key, n] for key, n in counts.items()]}, records
