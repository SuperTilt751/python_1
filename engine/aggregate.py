"""Reduce eligible entries to age distributions by snapshot and owner set."""

from collections import Counter, defaultdict

from pandas import isna

from .model import CASH, DESCRIPTIONS, METRICS, REGIONS, report_colour, report_order


def aggregate(df):
    owners = sorted(set(zip(df.region, df.manager)))
    ids = {pair: idx for idx, pair in enumerate(owners)}
    reports = report_order(df.report.unique())
    codes = {name: idx for idx, name in enumerate(reports)}
    descriptions = dict(DESCRIPTIONS)
    if "oms_label" in df:
        labels = df.loc[df.id.isna() & df.oms_label.notna(), ["report", "date", "oms_label"]]
        labels = labels.sort_values("date").drop_duplicates("report", keep="last")
        descriptions.update(zip(labels.report, labels.oms_label))
    days = []
    for day, part in df.groupby("date", sort=True):
        # Each bucket is keyed by the owners that can see that item. A zero
        # bucket still marks the report as applicable for its owner.
        buckets = [defaultdict(Counter) for _ in reports]
        etrs = defaultdict(set)
        for row in part.itertuples(index=False):
            owner = ids[row.region, row.manager]
            code = codes[row.report]
            if isna(row.id):
                buckets[code][(owner,)]  # scope marker
            elif code == 0:
                etrs[row.normalized, row.approval].add(owner)
            else:
                buckets[code][(owner,)][int(row.age)] += 1
        for (_, approval), group in etrs.items():
            buckets[0][tuple(sorted(group))][(day - approval).days] += 1
        # Sparse [age, frequency] pairs. No company names, entry IDs, amounts
        # or analyst aliases are sent to the viewer.
        payload = [
            [[group, sorted(counter.items())] for group, counter in sorted(b.items())]
            for b in buckets
        ]
        days.append([day.date().isoformat(), payload])
    return {
        "owners": owners,
        "days": days,
        "reports": reports,
        "omsIds": [codes[name] for name in reports if name.startswith("OMS ")],
        "cashIds": [codes[name] for name in CASH],
        "metrics": METRICS,
        "regions": REGIONS,
        "colors": [report_colour(name) for name in reports],
        "descriptions": [descriptions.get(name, "OMS issue") for name in reports],
    }
