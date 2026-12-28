"""Compact positional detail records for preparer-only HTML."""
import json


def detail_rows(frame, payload):
    owners = {tuple(pair): i for i, pair in enumerate(payload["owners"])}
    rows = frame.loc[frame.id.notna()].copy()
    rows["owner"] = [owners[pair] for pair in zip(rows.region, rows.manager)]
    rows["code"] = rows.report.map(dict(zip(payload["reports"], range(len(payload["reports"])))))
    rows["key"] = rows.normalized.where(rows.code.eq(0), "")
    rows["opened"] = rows.opened.where(rows.code.ne(0), rows.approval).dt.strftime("%Y-%m-%d")
    fields = ["code", "owner", "age", "key", "opened", "analyst", "team",
              "name", "amount", "source_file", "source_tab", "source_row", "id", "source_values"]
    result = {}
    for day, group in rows.groupby("date"):
        entries = json.loads(group.reindex(columns=fields).to_json(
            orient="values", double_precision=15))
        for entry in entries:
            entry[13] = json.loads(entry[13]) if entry[13] is not None else None
        result[day.date().isoformat()] = entries
    return result
