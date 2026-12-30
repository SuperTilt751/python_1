"""Excel file selection, field mapping, validation and snapshot preparation."""

import json
import re
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from .configuration import as_date, header, key, match, number, oms_code, text, yes
from .model import UNASSIGNED

DEFAULTS = {
    "OMS": {
        "reference": "SRF",
        "employee": "Servicing User",
        "itemdate": "Start Date",
        "agedays": "Age (days)|Age Days|Age",
        "client": "Client|Borrower",
        "issue": "Issue",
    },
    "eTR": {
        "reference": "SRF|CCMS FacId",
        "employee": "Servicing User|Admin User",
        "itemdate": "Approval Date",
        "client": "Borrower|Single Name",
        "singlename": "Single Name",
    },
    "Chase": {
        "reference": "UID",
        "employee": "Admin Name|Analyst",
        "itemdate": "POST|VALUE",
        "agedays": "Days OS|Days O|Days Outstanding",
        "amount": "AMT|AMOUNT",
        "client": "Borrower|Service Name",
    },
    "Chase CAD": {
        "reference": "ACCOUNT|UID",
        "employee": "Admin Name|Analyst",
        "itemdate": "POST|VALUE",
        "agedays": "Days O|Days OS|Days Outstanding",
        "amount": "AMOUNT|AMT",
        "client": "Service Name|Borrower",
    },
    "Internal": {
        "reference": "UID",
        "employee": "Analyst|Admin Name",
        "itemdate": "Date",
        "agedays": "Day|Days|Age Days",
        "amount": "Balance|Amount",
        "client": "Client Name|Borrower",
    },
}
DEFAULTS["Internal HSBC"] = DEFAULTS["Internal"]


def integer(value):
    n = number(value)
    if n < 0 or n != int(n):
        raise ValueError(f"Expected a non-negative whole number, found {value}")
    return int(n)


def columns(cfg, source, head, warn):
    src = source["source"]
    fields = (
        cfg.fields[source["layout"]]
        if cfg.custom
        else {
            f: {"headeraliases": aliases, "required": f == "reference"}
            for f, aliases in DEFAULTS[src].items()
        }
    )
    if src == "eTR" and "singlename" not in fields:
        fields = {**fields, "singlename": {"headeraliases": "Single Name"}}
    required = {"employee"} | (
        {"itemdate", "singlename"}
        if src == "eTR"
        else {"issue"}
        if src == "OMS"
        else {"amount"}
    )
    locations = defaultdict(list)
    for i, c in enumerate(head):
        if header(c.value):
            locations[header(c.value)].append(i)
    found = {}
    defaults = {}
    for field, m in fields.items():
        for alias in text(m.get("headeraliases")).split("|"):
            loc = locations[header(alias)]
            if len(loc) > 1:
                raise ValueError(f"Ambiguous duplicate header {alias}")
            if loc:
                found[field] = loc[0]
                break
        if field not in found:
            col = integer(m.get("columnfallback") or 0)
            if col > len(head):
                raise ValueError(f"Invalid fallback column {col}")
            if col:
                found[field] = col - 1
                warn(f"Column fallback {field} = {col}")
            elif yes(m.get("required")):
                raise ValueError(f"Missing required field {field}")
            else:
                defaults[field] = m.get("defaultvalue")
    if required - set(found):
        raise ValueError(f"Missing columns: {sorted(required - set(found))}")
    if src == "eTR" and found["itemdate"] != 0:
        raise ValueError("Approval Date must be in column A")
    if src != "eTR" and not ({"agedays", "itemdate"} & set(found)):
        raise ValueError("Missing age and entry date columns")
    return found, defaults


def plan(cfg, folder, exclude):
    files = [
        p
        for p in folder.iterdir()
        if p.is_file()
        and not p.name.startswith("~$")
        and p.suffix.lower() in (".xlsx", ".xlsm")
        and p.resolve() != exclude.resolve()
    ]
    selected = []
    for source in cfg.sources:
        pattern = text(source["filenamepattern"])
        candidates = sorted(
            (p for p in files if match(p.name, pattern)),
            key=lambda p: (p.stat().st_mtime_ns, p.name.casefold()),
            reverse=True,
        )
        if not candidates:
            raise ValueError(
                f"No file for {source['layoutid']} matching {pattern} in {folder}"
            )
        multi = yes(source["multiplefiles"])
        if multi:
            candidates.sort(key=lambda p: p.name.casefold())
        for p in candidates if multi else candidates[:1]:
            selected.append(
                (source, p, [] if multi else [q.name for q in candidates[1:]])
            )
    return selected


def source_values(head, cells):
    """Keep each original populated/header-bearing cell by column, including duplicates.

    Values are textual representations of saved Excel cell values, not formulas
    or formatting. JSON keeps the Parquet schema independent of report layout.
    """
    result = []
    for idx in range(max(len(head), len(cells))):
        label = head[idx].value if idx < len(head) else None
        value = cells[idx].value if idx < len(cells) else None
        if label is None and value is None:
            continue
        result.append([get_column_letter(idx + 1),
                       str(label) if label is not None else "",
                       str(value) if value is not None else None])
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


def ingest(cfg, folder, workbook):
    stats = Counter()
    sources = []
    notices = []
    visited = set()
    rows = []
    seen = set()

    def append(
        label,
        team,
        entry=None,
        opened=None,
        name=None,
        amount=None,
        analyst=None,
        filename=None,
        sheet=None,
        line=None,
        raw=None,
    ):
        region, manager, _ = cfg.teams[team]
        rows.append(
            {
                "date": cfg.day,
                "report": label,
                "id": entry,
                "opened": opened,
                "approval": opened if label == "Unique eTR" else None,
                "name": name,
                "amount": amount,
                "analyst": analyst,
                "team": team,
                "region": region,
                "manager": manager,
                "cash_min": float(cfg.threshold),
                "source_file": filename,
                "source_tab": sheet,
                "source_row": line,
                "source_values": raw,
            }
        )

    excluded = Counter()
    for team, (_, _, flags) in cfg.teams.items():
        for src in flags:
            for label in cfg.outputs[src]:
                append(label, team)

    def warn(reason, employee=""):
        notices.append(
            {
                "file": filename,
                "tab": sheet,
                "row": line,
                "employee": text(employee),
                "reason": reason,
            }
        )

    for source, path, ignored in plan(cfg, Path(folder), Path(workbook)):
        src = source["source"]
        filename = path.name
        sheet = ""
        line = 0

        for other in ignored:
            warn("Older matching file skipped: " + other)
        stamp = re.search(
            r"(?<!\d)(20\d{2})[-_]?([01]\d)[-_]?([0-3]\d)(?!\d)", filename
        )
        if stamp and "-".join(stamp.groups()) != str(cfg.day):
            warn("File date differs from reporting date")
        wb = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            rule = text(source["worksheetrule"])
            tabs = (
                cfg.accounts[src] if key(rule) == "configured account tabs" else [rule]
            )
            if not tabs:
                raise ValueError(f"No configured account tabs for {src}")
            if key(rule) == "configured account tabs":
                for other in set(wb.sheetnames) - set(tabs):
                    if other.isdigit():
                        warn("Numeric tab not configured: " + other)
            for tab in tabs:
                sheet = next((n for n in wb.sheetnames if key(n) == key(tab)), None)
                if not sheet:
                    raise ValueError(f"Missing worksheet {tab}")
                ident = (path.resolve(), sheet)
                if ident in visited:
                    raise ValueError("Overlapping source definitions")
                visited.add(ident)
                line = integer(source["headerrow"])
                if line < 1:
                    raise ValueError("Header Row must be positive")
                iterator = wb[sheet].iter_rows(min_row=line)
                head = next(iterator, ())
                fields, defaults = columns(cfg, source, head, warn)
                part = Counter()
                first_data = line + 1
                for line, cells in enumerate(iterator, start=first_data):
                    row = defaults.copy()
                    for f, i in fields.items():
                        c = cells[i] if i < len(cells) else None
                        if c and c.data_type == "e":
                            raise ValueError(f"Excel error in {f}")
                        row[f] = c.value if c else None
                    if not any(
                        text(row.get(f))
                        for f in (
                            "employee",
                            "reference",
                            "client",
                            "amount",
                            "itemdate",
                            "issue",
                            "singlename",
                        )
                    ):
                        continue
                    if any(
                        header(row.get(f)) in ("total", "grandtotal", "subtotal")
                        for f in ("reference", "employee", "client")
                    ):
                        continue
                    part["read"] += 1
                    name = ""
                    amount = None
                    if src == "OMS":
                        code = oms_code(row.get("issue"), source=True)
                        if code is None:
                            part["other_issue"] += 1
                            warn("Unrecognized OMS issue")
                            continue
                        label = "OMS " + code
                        if label not in cfg.issues:
                            part["other_issue"] += 1
                            excluded[code] += 1
                            continue
                    else:
                        label = cfg.outputs[src][0]
                    if src == "eTR":
                        try:
                            opened = as_date(row.get("itemdate"), wb.epoch)
                        except (ValueError, OverflowError):
                            part["invalid_etr"] += 1
                            warn("Excluded eTR: invalid Approval Date")
                            continue
                        name = text(row.get("singlename"))
                        if not name or opened > cfg.day:
                            part["invalid_etr"] += 1
                            warn(
                                "Excluded eTR: missing Single Name or future Approval Date"
                            )
                            continue
                        if (key(name), opened) in seen:
                            part["repeated_key"] += 1
                        seen.add((key(name), opened))
                    else:
                        if src != "OMS":
                            value = number(row.get("amount"))
                            if abs(value) < cfg.threshold:
                                part["below_threshold"] += 1
                                continue
                            amount = float(value)
                        if text(row.get("agedays")):
                            opened = cfg.day - timedelta(days=integer(row["agedays"]))
                        else:
                            opened = as_date(row.get("itemdate"), wb.epoch)
                            if opened > cfg.day:
                                raise ValueError("Future entry date")
                    team, messages = cfg.resolve(source, filename, row)
                    for message in messages:
                        warn(message, row.get("employee"))
                    if team == UNASSIGNED:
                        part["unassigned"] += 1
                    if src not in cfg.teams[team][2] and (team, label) not in visited:
                        append(label, team)
                        visited.add((team, label))
                    part["accepted"] += 1
                    append(
                        label,
                        team,
                        f"R{len(rows):07}",
                        opened,
                        name,
                        amount,
                        text(row["employee"]),
                        filename,
                        sheet,
                        line,
                        source_values(head, cells),
                    )
                if not part["read"]:
                    warn("Header-only sheet: no data rows")
                stats.update(part)
                sources.append(dict(file=filename, tab=sheet, report=src, **part))
        except Exception as exc:
            raise ValueError(f"{filename} / {sheet} / row {line}: {exc}") from exc
        finally:
            wb.close()
    frame = pd.DataFrame(rows)
    frame["oms_label"] = frame.report.map({k: v[0] for k, v in cfg.issues.items()})
    frame["oms_monitor"] = frame.report.map({k: v[1] for k, v in cfg.issues.items()}).astype("boolean")
    return frame, {
        "oms_issues": {k: {"label": label, "monitor": monitor}
                       for k, (label, monitor) in cfg.issues.items()},
        "excluded_oms_codes": dict(sorted(excluded.items())),
        "as_of": str(cfg.day),
        "cash_min": float(cfg.threshold),
        "sources": sources,
        "totals": dict(stats),
        "warnings": notices,
    }
