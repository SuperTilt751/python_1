"""Build one portable, offline HTML file from the simulated Parquet archive."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from plotly.offline import get_plotlyjs

from engine.aggregate import aggregate
from engine.metrics import catalogue, load_snapshots
from engine.model import ROOT


def build(source, target):
    files = catalogue(source)
    if not files:
        raise ValueError(f"No dated snapshots found in {source}")
    df = load_snapshots(files.values())
    if set(df.date.dt.date) != set(files):
        raise ValueError("Snapshot dates do not match the archive calendar.")
    render_html(df, target, "Simulated data")


def render_html(df, target, kind):
    data = aggregate(df)
    data["kind"] = kind
    data["cashMin"] = sorted(map(float, df.cash_min.unique()))
    text = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    web = ROOT / "web"

    def read(name):
        return (web / name).read_text(encoding="utf-8")

    html = (
        read("index.html")
        .replace("@@CSS@@", read("theme.css"))
        .replace("@@LOGIC@@", read("metrics.js"))
        .replace("@@APP@@", read("dashboard.js"))
        .replace("@@PLOTLY@@", get_plotlyjs())
        .replace("@@DATA@@", text)
    )
    if target.suffix.lower() != ".html":
        raise ValueError("Output must have an .html extension.")
    target.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=target.parent, delete=False
    ) as tmp:
        tmp.write(html)
    pending = Path(tmp.name)
    try:
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    print(f"Built {target} from {len(data['days'])} snapshots.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "demo_history")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "Demo.html")
    args = parser.parse_args()
    build(args.source, args.output)
