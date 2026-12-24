"""Manual Excel refresh for Option C. Existing workbooks are never written."""

import argparse
import json
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from build import render_html
from engine.configuration import Config
from engine.ingestion import ingest
from engine.metrics import catalogue, load_snapshots, trends
from engine.model import ROOT
from engine.review import review


def choose_workbook():
    files = [
        p
        for p in (ROOT / "workbook").glob("*")
        if p.suffix.lower() in (".xlsx", ".xlsm") and not p.name.startswith("~$")
    ]
    if len(files) != 1:
        raise ValueError(
            "Place one configuration workbook (.xlsx or .xlsm) in workbook/ or supply --config."
        )
    return files[0]


@contextmanager
def exclusive(folder):
    lock = folder / ".refresh.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError(
            f"Refresh in progress. Check for another writer before removing {lock}"
        ) from None
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def publish(files, staging):
    """Restore earlier files on a normal publish error, including a locked HTML."""
    completed = []
    try:
        for new, target in files:
            target.parent.mkdir(exist_ok=True, parents=True)
            backup = staging / f"old_{len(completed)}"
            if target.exists():
                from shutil import copy2

                copy2(target, backup)
            new.replace(target)
            completed.append((target, backup))
    except Exception:
        for target, backup in reversed(completed):
            if backup.exists():
                backup.replace(target)
            else:
                target.unlink(missing_ok=True)
        raise


def refresh(
    workbook,
    source=None,
    day=None,
    workspace=ROOT,
    replace=False,
    check=False,
    sample=False,
):
    cfg = Config(workbook, day)
    using_saved_folder = source is None
    print(f"Workbook: {workbook}")
    if using_saved_folder:
        if not cfg.folder:
            raise ValueError(
                "Choose a report folder or enter Configuration!B6 in Excel, then save the workbook."
            )
        source = Path(cfg.folder)
        if not source.is_absolute():
            source = workbook.parent / source
    source = source.resolve()
    print(
        "Report folder ("
        + ("saved in Excel" if using_saved_folder else "override")
        + f"): {source}"
    )
    if not source.is_dir():
        raise ValueError(
            f"Source folder not found: {source}. Check the folder in Excel, save the workbook and retry. "
            "You can also drag the reports folder onto the launcher for a one-time override."
        )
    if workspace.resolve() == (ROOT / "demo_history").resolve():
        raise ValueError("Use a separate workspace.")
    workspace.mkdir(parents=True, exist_ok=True)
    stamp = cfg.day.isoformat()
    folder = workspace / ("sample_history" if sample else "history")
    logs = workspace / ("sample_logs" if sample else "logs")
    target = workspace / "output" / ("Sample.html" if sample else "LendingTrends.html")
    with exclusive(workspace), TemporaryDirectory(dir=workspace) as tmp:
        tmp = Path(tmp)
        stored = catalogue(folder)
        if cfg.day in stored and not (replace or check):
            raise ValueError(
                f"{stamp} already exists. Verify the reporting date. Use --replace only for an intentional correction."
            )
        frame, log = ingest(cfg, source, workbook)
        log["workbook"] = workbook.name
        log["source_folder"] = str(source)
        log["folder_origin"] = "saved in Excel" if using_saved_folder else "override"
        log["prior_dates"] = len(stored.keys() - {cfg.day})
        staged = tmp / (stamp + ".parquet")
        frame.to_parquet(staged, index=False, compression="zstd", engine="pyarrow")
        current = load_snapshots([staged])
        values = trends(current, [cfg.day])
        log["outstanding"] = {r.report: int(r.Count) for r in values.itertuples()}
        print(f"Reporting date {stamp}. Absolute cash threshold {cfg.threshold}.")
        print(values[["report", "Count", "Aged count"]].to_string(index=False))
        print("Rows:", log["totals"], "Review notices:", len(log["warnings"]))
        logs.mkdir(parents=True, exist_ok=True)
        audit = logs / (stamp + (".check.json" if check else ".json"))
        report = tmp / "audit.json"
        report.write_text(
            json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summary = tmp / "summary.txt"
        summary.write_text(review(log, check, sample), encoding="utf-8")
        print(f"Import review: {audit.with_suffix('.txt')}")
        if check:
            publish([(report, audit), (summary, audit.with_suffix(".txt"))], tmp)
            return log
        stored[cfg.day] = staged
        history = load_snapshots([stored[d] for d in sorted(stored)])
        if set(history.date.dt.date) != set(stored):
            raise ValueError("Snapshot calendar mismatch")
        output = tmp / "dashboard.html"
        render_html(history, output, "Sample workbooks" if sample else "Excel import")
        publish(
            [
                (staged, folder / staged.name),
                (report, audit),
                (summary, audit.with_suffix(".txt")),
                (output, target),
            ],
            tmp,
        )
        print(f"Dashboard: {target} ({len(stored)} snapshots)")
        return log


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Saved Excel dashboard workbook")
    parser.add_argument(
        "--source", type=Path, help="Override Configuration source folder"
    )
    parser.add_argument(
        "--date", type=date.fromisoformat, help="Override reporting date YYYY-MM-DD"
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=ROOT,
        help="Parent for history, logs and output",
    )
    parser.add_argument(
        "--check", action="store_true", help="Validate and write a check log only"
    )
    parser.add_argument(
        "--replace", action="store_true", help="Correct an already imported date"
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Label and isolate sample workbook imports",
    )
    args = parser.parse_args()
    try:
        refresh(
            args.config or choose_workbook(),
            args.source,
            args.date,
            args.workspace,
            args.replace,
            args.check,
            args.sample,
        )
    except KeyError as exc:
        print(
            f"Refresh stopped. Missing workbook column or setting: {exc}",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:  # noqa: BLE001 - command-line error boundary
        print(f"Refresh stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
