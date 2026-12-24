"""Human-readable import checks for the refresh owner, separate from the dashboard."""

from collections import Counter


def review(log, check, sample):
    totals = log["totals"]
    mode = "Check only" if check else "Manual import"
    lines = [
        "LENDING SERVICES  /  IMPORT REVIEW    v0.2.1",
        "",
        f"{mode}    |    {log['as_of']}    |    "
        + ("Sample workbooks" if sample else "Excel workbooks"),
        f"Workbook    {log['workbook']}",
        f"Report folder ({log['folder_origin']})    {log['source_folder']}",
        f"Cash minimum    {log['cash_min']:,.2f} in absolute account currency units",
        "",
        "ROW RECONCILIATION",
        "",
    ]
    for label, field in [
        ("Read", "read"),
        ("Outside OMS 67, 10 and 12", "other_issue"),
        ("Below cash minimum", "below_threshold"),
        ("Invalid eTR key or date", "invalid_etr"),
        ("Eligible before eTR deduplication", "accepted"),
        ("Repeated eTR keys", "repeated_key"),
        ("Unassigned eligible rows", "unassigned"),
    ]:
        lines.append(f"{label:<42} {totals.get(field, 0):>8,}")
    lines += ["", "OUTSTANDING BY REPORT", ""]
    for name, value in log["outstanding"].items():
        lines.append(f"{name:<42} {value:>8,}")
    lines += ["", "SOURCE WORKSHEETS    eligible / read", ""]
    for s in log["sources"]:
        lines.append(
            f"{s.get('accepted', 0):>6,} / {s.get('read', 0):<6,}  {s['file']}    {s['tab']}"
        )
    lines += ["", "REVIEW NOTICES", ""]
    for message, n in Counter(w["reason"] for w in log["warnings"]).items():
        lines.append(f"{n:>6,}    {message}")
    if not log["warnings"]:
        lines.append("No exceptions reported.")
    lines += [
        "",
        "A file date alert does not change the reporting date. Where an explicit",
        "assignment conflicts with roster membership, the explicit assignment wins.",
        "Consult the adjacent JSON log for individual source rows and employee details.",
    ]
    return "\n".join(lines) + "\n"
