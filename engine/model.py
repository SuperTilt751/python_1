"""Shared dashboard labels and report definitions."""

from colorsys import hls_to_rgb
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
DEFAULT_OMS = tuple(name for name in REPORTS if name.startswith("OMS "))
CASH = tuple(name for name in REPORTS[1:] if name not in DEFAULT_OMS)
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

# Stable keys keep old Parquet snapshots compatible when labels or scope change.
def report_order(names):
    issues = {name for name in names if name.startswith("OMS ")}
    legacy = [name for name in DEFAULT_OMS if name in issues]
    return (REPORTS[0], *legacy, *sorted(issues.difference(legacy)), *CASH)


def report_colour(name):
    if name in COLOUR:
        return COLOUR[name]
    # Keep a code's colour stable even if a subsequent refresh adds another issue.
    hue = (int(name[-2:]) * 137.508) % 360
    rgb = hls_to_rgb(hue / 360, .39, .64)
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)
