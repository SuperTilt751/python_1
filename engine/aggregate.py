"""Reduce eligible demo entries to age distributions by snapshot and owner set."""

from collections import Counter, defaultdict

from pandas import isna

from .model import COLOURS, DESCRIPTIONS, METRICS, REGIONS, REPORTS


def aggregate(df):
    owners = sorted(set(zip(df.region, df.manager)))
    ids = {pair: idx for idx, pair in enumerate(owners)}
    codes = {name: idx for idx, name in enumerate(REPORTS)}
    days = []
    for day, part in df.groupby("date", sort=True):
        # Each bucket is keyed by the owners that can see that item. A zero
        # bucket still marks the report as applicable for its owner.
        buckets = [defaultdict(Counter) for _ in REPORTS]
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
        "reports": REPORTS,
        "metrics": METRICS,
        "regions": REGIONS,
        "colors": COLOURS,
        "descriptions": list(DESCRIPTIONS.values()),
    }
