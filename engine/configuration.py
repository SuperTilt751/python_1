"""Read the existing Operations Dashboard workbook without running or saving VBA."""

import fnmatch
import re
import warnings
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel

from .model import DEFAULT_OMS, DESCRIPTIONS, REPORTS, UNASSIGNED

SOURCES = ("eTR", "OMS", "Chase", "Chase CAD", "Internal", "Internal HSBC")
ISSUE_TABLE = "OmsIssueDefinitionsTable"


def text(x):
    return "" if x is None else " ".join(str(x).split())


def key(x):
    return text(x).casefold()


def header(x):
    return re.sub("[^a-z0-9]", "", key(x))


def yes(value):
    if key(value) not in ("yes", "no", "y", "n", "true", "false", "1", "0", ""):
        raise ValueError(f"Expected Yes/No, found {value!r}")
    return key(value) in ("yes", "y", "true", "1")


def oms_code(value, *, source=False):
    """Excel may store 07 as 7. Embedded issues retain their original spacing."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    raw = "" if value is None else str(value).strip()
    if re.fullmatch("[0-9]{1,2}", raw):
        return raw.zfill(2)
    if source and re.fullmatch("[0-9]{2}", raw[5:7]):
        return raw[5:7]
    return None


def oms_issues(tables):
    """Keep the three original codes until explicitly disabled in Excel."""
    issues = {name: (DESCRIPTIONS[name], True) for name in DEFAULT_OMS}
    seen = set()
    for row in tables.get(key(ISSUE_TABLE), []):
        active = yes(row["active"])
        value = row["issuecode"]
        if not active and not text(value):
            continue
        code = oms_code(value)
        if code is None:
            raise ValueError(f"{ISSUE_TABLE}: use an issue code from 00 to 99, found {value!r}")
        name = "OMS " + code
        if name in seen:
            raise ValueError(f"{ISSUE_TABLE}: duplicate {name}. Keep one row per code.")
        seen.add(name)
        if not active:
            issues.pop(name, None)
            continue
        label = (text(row.get("dashboardlabel")) or text(row.get("issuenature"))
                 or DESCRIPTIONS.get(name, "OMS issue"))
        flag = row.get("commentmonitoring")
        issues[name] = (label, yes(flag) if text(flag) else True)
    return issues


def number(x):
    value = text(x).replace("$", "").strip()
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", value):
        raise ValueError(f"Invalid number {x!r}")
    return Decimal(value.replace(",", ""))


def as_date(x, epoch):
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    if isinstance(x, (int, float)) and x > 0:
        parsed = from_excel(x, epoch)
        if isinstance(parsed, datetime):
            return parsed.date()
    for pattern in (
        "%Y-%m-%d",
        "%m/%d/%Y",
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%d-%b-%y",
        "%Y%m%d",
        "%Y-%m-%d %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
    ):
        try:
            return datetime.strptime(text(x), pattern).date()
        except ValueError:
            pass
    raise ValueError(f"Invalid Excel date {x!r}")


def canonical_region(x):
    region = {
        "ny": "New York",
        "newyork": "New York",
        "to": "Toronto",
        "toronto": "Toronto",
    }.get(header(x))
    if not region:
        raise ValueError(f"Unknown region {x!r}")
    return region


def report(x):
    options = {header(s): s for s in SOURCES}
    options["hsbcinternal"] = "Internal HSBC"
    if header(x) not in options:
        raise ValueError(f"Unknown report {x!r}")
    return options[header(x)]


def match(name, pattern):
    return fnmatch.fnmatchcase(key(name), key(pattern).replace("#", "[0-9]"))


def best(rules, filename):
    matches = defaultdict(set)
    for pattern, target in rules:
        if match(filename, pattern):
            matches[len(re.sub(r"[*?#\[\]]", "", pattern))].add(target)
    if not matches:
        return None
    winners = matches[max(matches)]
    if len(winners) != 1:
        raise ValueError(
            f"Ambiguous assignment or alias in {filename}: {sorted(winners)}"
        )
    return next(iter(winners))


def workbook_data(path):
    tables = {}
    settings = {}
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*extension is not supported.*")
        wb = load_workbook(path, data_only=True, keep_links=False)
    try:
        wanted = {
            key(ISSUE_TABLE),
            "teamstable",
            "memberstable",
            "sourcedefinitionstable",
            "accounttabstable",
            "fileassignmentstable",
            "aliasestable",
            "manageraliasestable",
            "fieldmappingstable",
        }
        for sheet in wb:
            if key(sheet.title) == "configuration":
                for row in sheet.iter_rows(max_row=30, max_col=20):
                    for c in row:
                        if key(c.value) in {
                            "source folder",
                            "reporting date",
                            "amount threshold",
                        }:
                            settings[key(c.value)] = sheet.cell(
                                c.row, c.column + 1
                            ).value
            for name in sheet.tables:
                if key(name) not in wanted:
                    continue
                cells = sheet[sheet.tables[name].ref]
                headings = [header(c.value) for c in cells[0]]
                if len(set(headings)) != len(headings) or "active" not in headings:
                    raise ValueError(f"Invalid headings in {name}")
                is_issues = key(name) == key(ISSUE_TABLE)
                if is_issues and "issuecode" not in headings:
                    raise ValueError(f"{ISSUE_TABLE} needs an Issue Code column")
                records = tables[key(name)] = []
                for line in cells[1:]:
                    rec = dict(zip(headings, (c.value for c in line)))
                    if is_issues or yes(rec["active"]):
                        records.append(rec)
        return settings, tables, wb.epoch
    finally:
        wb.close()


class Config:
    def __init__(self, path, day=None):
        settings, tables, epoch = workbook_data(path)
        self.issues = oms_issues(tables)
        self.outputs = {s: ({"eTR": REPORTS[0], "Internal HSBC": REPORTS[-1]}.get(s, s),)
                        for s in SOURCES}
        self.outputs["OMS"] = tuple(self.issues)
        self.day = day or as_date(settings.get("reporting date"), epoch)
        self.threshold = number(settings.get("amount threshold"))
        if self.threshold < 0:
            raise ValueError("Amount threshold cannot be negative.")
        # Keep internal whitespace in a path exactly as the Excel picker saved it.
        self.folder = str(settings.get("source folder") or "").strip()
        for name in (
            "TeamsTable",
            "MembersTable",
            "SourceDefinitionsTable",
            "AccountTabsTable",
        ):
            if key(name) not in tables:
                raise ValueError(f"Missing table {name}")
        self.teams = {}
        self.team_names = {}
        self.manager_teams = defaultdict(set)
        self.members = {}
        self.names = defaultdict(set)
        self.employee_alias = defaultdict(list)
        self.manager_alias = defaultdict(list)
        self.assignments = defaultdict(list)
        self.sources = []
        self.accounts = defaultdict(list)
        self.fields = defaultdict(dict)
        self.custom = "fieldmappingstable" in tables
        for r in tables["teamstable"]:
            tid = text(r["teamid"]).upper()
            name = key(r["teamname"])
            manager = text(r["manager"])
            if (
                not tid
                or not name
                or not manager
                or tid in self.teams
                or name in self.team_names
                or tid == UNASSIGNED.upper()
            ):
                raise ValueError(f"Duplicate, blank or invalid team {tid}")
            self.team_names[name] = tid
            self.manager_teams[key(manager)].add(tid)
            if any(not text(r.get(header(s))) for s in SOURCES):
                raise ValueError(f"Set all six Yes/No report flags for team {tid}")
            self.teams[tid] = (
                canonical_region(r["region"]),
                manager,
                {s for s in SOURCES if yes(r[header(s)])},
            )
        if not self.teams:
            raise ValueError("No active teams")
        for r in tables["memberstable"]:
            if text(r["effectivefrom"]) and self.day < as_date(
                r["effectivefrom"], epoch
            ):
                continue
            if text(r["effectiveto"]) and self.day > as_date(r["effectiveto"], epoch):
                continue
            member = key(r["memberid"])
            if not member or member in self.members or not key(r["membername"]):
                raise ValueError(f"Invalid or duplicate effective member {member}")
            self.members[member] = self.team(r["teamid"])
            self.names[key(r["membername"])].add(member)
        layouts = set()
        for r in tables["sourcedefinitionstable"]:
            src = report(r["report"])
            layout = key(r["layoutid"])
            if (
                not layout
                or layout in layouts
                or not text(r["filenamepattern"])
                or not text(r["worksheetrule"])
            ):
                raise ValueError(f"Invalid or duplicate source layout {layout}")
            layouts.add(layout)
            r["source"] = src
            r["layout"] = layout
            r["region"] = (
                None
                if key(r["regionrule"]) in ("", "both", "all")
                else canonical_region(r["regionrule"])
            )
            self.sources.append(r)
        missing = set(SOURCES) - {s["source"] for s in self.sources}
        if missing:
            raise ValueError("Missing active sources: " + ", ".join(sorted(missing)))
        for r in tables["accounttabstable"]:
            src = report(r["report"])
            tab = text(r["accounttab"])
            if not tab or key(tab) in {key(t) for t in self.accounts[src]}:
                raise ValueError(f"Invalid or duplicate tab {tab} in {src}")
            self.accounts[src].append(tab)
        for r in tables.get("fieldmappingstable", []):
            layout = key(r["layoutid"])
            field = header(r["field"])
            if not field or field in self.fields[layout]:
                raise ValueError(f"Duplicate or blank field {layout}/{field}")
            self.fields[layout][field] = r
        if self.custom and layouts - set(self.fields):
            raise ValueError(
                f"Missing FieldMappingsTable rows for {sorted(layouts - set(self.fields))}"
            )
        for r in tables.get("fileassignmentstable", []):
            team = self.team(r["teamid"])
            if (
                text(r.get("region"))
                and canonical_region(r["region"]) != self.teams[team][0]
            ):
                raise ValueError(f"File assignment region conflicts with {team}")
            self.assignments[report(r["report"])].append(
                (text(r["filenamepattern"]), team)
            )
        for r in tables.get("aliasestable", []):
            self.employee_alias[report(r["report"]), key(r["sourcevalue"])].append(
                (text(r["sourcecontext"]) or "*", key(r["memberid"]))
            )
        for r in tables.get("manageraliasestable", []):
            self.manager_alias[report(r["report"]), key(r["sourcemanager"])].append(
                (text(r["sourcecontext"]) or "*", self.team(r["teamid"]))
            )
        self.teams[UNASSIGNED] = (UNASSIGNED, UNASSIGNED, set(SOURCES))

    def team(self, token):
        tid = text(token).upper()
        if tid in self.teams:
            return tid
        if key(token) in self.team_names:
            return self.team_names[key(token)]
        raise ValueError(f"Unknown or inactive team {token!r}")

    def resolve(self, source, filename, row):
        src = source["source"]
        employee = key(row.get("employee"))
        explicit = self.team(row["team"]) if text(row.get("team")) else None
        manager = key(row.get("manager"))
        if manager:
            team = best(self.manager_alias[src, manager], filename)
            if not team:
                choices = self.manager_teams[manager]
                if len(choices) != 1:
                    raise ValueError(f"Unknown or ambiguous manager {manager}")
                team = next(iter(choices))
            if explicit and explicit != team:
                raise ValueError("Authoritative Team and Manager conflict")
            explicit = team
        observed = explicit or best(self.assignments[src], filename)
        member = best(self.employee_alias[src, employee], filename)
        if member is None:
            if employee in self.members:
                member = employee
            else:
                candidates = self.names[employee]
                local = {
                    m
                    for m in candidates
                    if (
                        self.members[m] == observed
                        if observed
                        else not source["region"]
                        or self.teams[self.members[m]][0] == source["region"]
                    )
                }
                choices = local if len(local) == 1 else candidates
                member = next(iter(choices)) if len(choices) == 1 else None
        configured = self.members.get(member)
        team = observed or configured or UNASSIGNED
        messages = []
        if not configured:
            messages.append("Unmapped employee")
        elif observed and configured != observed:
            messages.append(
                f"Team mismatch: assigned {observed}, member roster {configured}"
            )
        if src not in self.teams[team][2]:
            messages.append("Outside configured report applicability")
        return team, messages
