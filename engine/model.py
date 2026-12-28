"""Shared dashboard labels and report definitions."""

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
