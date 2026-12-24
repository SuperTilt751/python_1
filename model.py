"""Business rules for the simulation and its stored snapshots."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = (
    "Unique eTR",
    "OMS 67",
    "OMS 10",
    "OMS 12",
    "Chase",
    "Chase CAD",
    "Internal",
    "HSBC Internal",
)
CASH = REPORTS[4:]
METRICS = ("Count", "Indexed", "Aged count", "Aged %")
UNASSIGNED = "Unassigned"
REGIONS = ("All", "Toronto", "New York", UNASSIGNED)
COLOURS = (
    "#1b5bd7",
    "#008275",
    "#cd6119",
    "#7e48c8",
    "#cc3e66",
    "#89710b",
    "#168db8",
    "#505f78",
)
COLOUR = dict(zip(REPORTS, COLOURS))
DESCRIPTIONS = dict(
    zip(
        REPORTS,
        (
            "Transaction requirements",
            "Closings and amendments",
            "Limit discrepancies",
            "FMD discrepancies",
            "Cash reconciliation",
            "Cash reconciliation",
            "Cash reconciliation",
            "Cash reconciliation",
        ),
    )
)
DEMO = json.loads((ROOT / "config/demo.json").read_text(encoding="utf-8"))


def clean(value):
    return " ".join(value.split()).casefold()


def roster(day, cfg=DEMO):
    """Resolve synthetic employee names and aliases when creating history only."""
    assignments = {
        clean(m): team for team, names in cfg["members"].items() for m in names
    }
    for move in cfg["transfers"]:
        assignments[clean(move["member"])] = move[
            "after" if day >= move["effective"] else "before"
        ]
    for alias, name in cfg["aliases"].items():
        assignments[clean(alias)] = assignments.get(clean(name), UNASSIGNED)
    return assignments
