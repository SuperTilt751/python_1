"""Render the aggregate and restricted offline dashboards."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from plotly.offline import get_plotlyjs

from engine.aggregate import aggregate
from engine.model import ROOT


def summary_data(df):
    data = aggregate(df)
    data["cashMin"] = sorted(map(float, df.cash_min.unique()))
    return data


def render_html(df, target, kind, *, private=False, summary=None):
    # Keep detail rows out of the shared summary object.
    data = dict(summary if summary is not None else summary_data(df), kind=kind)
    if private:
        from engine.details import detail_rows
        data["entries"] = detail_rows(df, data)
    text = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    web = ROOT / "web"

    def read(name):
        return (web / name).read_text(encoding="utf-8")

    html = (
        read("index.html").replace("@@DETAILS@@", read("details.html") if private else "")
        .replace("@@CSS@@", read("theme.css"))
        .replace("@@LOGIC@@", read("metrics.js"))
        .replace("@@APP@@", (read("details.js") + "\n" if private else "") + read("dashboard.js"))
        .replace("@@PLOTLY@@", get_plotlyjs())
        .replace("@@DATA@@", text)
    )
    if private:
        html = html.replace("<title>", "<title>RESTRICTED | ", 1)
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
