"""Render the aggregate and restricted offline dashboards."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from plotly.offline import get_plotlyjs

from engine.aggregate import aggregate
from engine.model import ROOT
from engine.oms import activity


def summary_data(df):
    data = aggregate(df)
    data["cashMin"] = sorted(map(float, df.cash_min.unique()))
    data["oms"], data["_decisions"] = activity(df, data["owners"], data["reports"])
    return data


def render_html(df, target, kind, *, private=False, summary=None):
    # Keep detail rows out of the shared summary object.
    data = dict(summary if summary is not None else summary_data(df), kind=kind)
    decisions = data.pop("_decisions")
    if private:
        from engine.details import detail_rows
        data["entries"] = detail_rows(df, data)
        for stamp, entries in data["entries"].items():
            for entry in entries:
                if entry[0] in data["omsIds"]:
                    decision = decisions.get((stamp, str(entry[12])))
                    if decision is not None:
                        entry.append(decision)
    text = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    web = ROOT / "web"

    def read(name):
        return (web / name).read_text(encoding="utf-8-sig")

    template = read("index.html")
    if any(template.count(token) != 1 for token in
           ("@@OMS@@", "@@APP@@", "@@DETAIL_SCRIPT@@", "@@DETAILS@@", "@@DATA@@", "@@LOGIC@@", "@@PLOTLY@@", "@@CSS@@")):
        raise ValueError("Incompatible web/index.html. Restore the complete v0.5.1 web folder.")
    dashboard = read("dashboard.js")
    if "function attachDetails(" not in dashboard:
        raise ValueError("Incompatible web/dashboard.js. Restore the complete v0.5.1 web folder.")
    detail_script = ""
    if private:
        detail_script = '<script id="detail-script">\n' + read("details.js") + '\n</script>'
    html = (
        template.replace("@@DETAILS@@", read("details.html") if private else "")
        .replace("@@OMS@@", read("oms.js"))
        .replace("@@CSS@@", read("theme.css"))
        .replace("@@LOGIC@@", read("metrics.js"))
        .replace("@@DETAIL_SCRIPT@@", detail_script)
        .replace("@@APP@@", dashboard)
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
