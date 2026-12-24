# Lending Services • Python + standalone HTML • v0.2.1

This release integrates your original macro-enabled demo10.xlsm with the manual Excel import for Option C. The person preparing the dashboard runs Python. Viewers open the one generated HTML in a desktop browser with JavaScript enabled.

## First refresh on Windows

1. Extract the entire ZIP to a writable local folder. Install Python 3.12 if needed. Run **setup.bat** once to create a local virtual environment using your configured package source.
2. Open **workbook/demo10.xlsm** in desktop Excel. On **Configuration**, scroll right to the **Choose report folder** button near H6. It sets **B6**. You can also type the path in B6. Check **B7** (reporting date), **E6** (cash threshold), active teams, member dates, aliases and account tabs. Save the workbook in .xlsm format. Python reads only the saved values. It never runs VBA or saves the workbook.
3. Put the current reporting cycle's source reports in the configured Source folder. Keep prior exports elsewhere, especially eTR exports. All six source families are required.
4. Double-click **check.bat** to use the included workbook. To use another workbook, drag it onto **check.bat**. Review the dated .check.txt summary and .check.json exceptions in **logs**. Check mode leaves the dashboard and history unchanged.
5. Drag the same workbook onto **refresh.bat** or double-click the launcher if the workbook is in **workbook**. The script reads the current files again, saves one snapshot and creates **output/LendingTrends.html**. Review the dated .txt and .json logs before sharing. Each subsequent refresh must use the intended reporting date.
6. Give viewers the generated HTML only. The project, source reports, history and logs are for the preparer. Opening the HTML does not refresh its data. Rebuild after each import and reopen the latest file.

**The Excel dashboard workbook is included in the workbook folder.** The package includes an aggregated sample result, a simulated history and automated test fixtures. The seven daily source reports and imported Parquet history are separate inputs. Keep only one Excel workbook in the workbook folder for automatic detection.

## Folder selection and Excel integration

The Excel button opens a Windows folder picker and sets the cell beside Source folder. Save after using it. The Excel Refresh button runs the existing Excel process. **refresh.bat** runs the Python process that creates the HTML. The Python check and refresh print the resolved folder and record it in the private import review.

Alternatively, drag a **reports folder** onto **check.bat** or **refresh.bat** for a one-time override. Use the same folder for both runs. This leaves the saved B6 value intact. Dragging a workbook instead selects that workbook as the configuration. If updating an older project, extract this ZIP to a fresh directory so the old .xlsx does not compete with demo10.xlsm. Existing history can be copied into the new history folder before the first refresh.

## Run from a terminal

Run commands from the project folder using an environment with the required packages. Omit the install command if already installed.

~~~shell
python -m pip install -r requirements.txt
python refresh.py --config "S:\Operations\Dashboard.xlsm" --check
python refresh.py --config "S:\Operations\Dashboard.xlsm"
~~~

For alternate input or output locations, use the same arguments for check and refresh. This example overrides the saved source folder and reporting date and writes to a dedicated workspace.

~~~shell
python refresh.py --config "S:\Operations\Dashboard.xlsm" --source "S:\Reports\2026-10-01" --date 2026-10-02 --workspace "S:\Operations\Inventory"
~~~

| Switch | Meaning |
|---|---|
| --config | Saved workbook. Without it, the script looks for exactly one .xlsx or .xlsm file in workbook. |
| --source | Overrides the Source folder. Relative paths stored in Excel resolve against the workbook folder. |
| --date | ISO reporting date override. By default the saved Reporting date controls historical ownership and aging. |
| --workspace | Parent directory for logs, history and output. Defaults to the project folder. |
| --check | Validate and calculate counts without publishing an HTML or writing history. |
| --replace | Intentionally replace an existing date. Reuses the current workbook settings, including team assignments, for that date. Other dates are preserved. |
| --sample | Use separate sample_history and sample_logs and output/Sample.html. Never combines with regular inputs. |

By default a duplicate reporting date is refused. A failed input validation leaves the previous dashboard and stored history in place. A lock file guards against overlapping runs in the same workspace. If a run was interrupted, check that no writer is active before removing a stale .refresh.lock.

## Workbook compatibility

The program reads Excel Tables by their names, so moving them within sheets is supported. It reads the cell next to each setting label near the top of Configuration.

| Workbook table | How the importer uses it |
|---|---|
| TeamsTable | Active team IDs, names, manager, region and six applicability flags. NY and TO are recognized. |
| MembersTable | Active membership with inclusive Effective From and Effective To dates. |
| SourceDefinitionsTable | Active layout ID, report, filename pattern, worksheet, header row, region rule and Multiple Files flag. |
| AccountTabsTable | Active worksheet names for Internal and Internal HSBC. Extra numeric tabs are flagged. |
| FileAssignmentsTable | Optional file-specific team assignment. |
| AliasesTable | Employee aliases by report and filename context. |
| ManagerAliasesTable | Optional aliases for explicitly mapped authoritative source managers. |
| FieldMappingsTable | When present, the active rows define each layout. Pipe-separated header aliases are searched in order. One-based column fallbacks generate notices. When absent, the importer uses the default v1.8.0 header aliases for fields needed by this dashboard. |

**Report selection.** The latest modified matching file wins for a single-file layout. For a multi-file layout, all matches are appended. Leave Multiple Files enabled for eTR. Date differences found in filenames are reported for review. These warnings do not alter the reporting date. Excel lock files and the configuration workbook are ignored. Only .xlsx and .xlsm files are supported. The importer reads saved cell values, including cached formula results. It cannot decrypt protected workbooks or recalculate formulas.

**Ownership.** Where explicitly mapped, the source team and source manager must agree. Those fields take priority over filename assignments, followed by effective roster membership. Employee lookup uses the most specific matching alias, then the literal member ID, then an unambiguous name in team or region context, then a unique global name. Unresolved ownership goes to Unassigned. An explicit team with an unknown or mismatched employee retains the explicit team and generates a notice. Tied conflicting aliases stop the refresh. Review exceptions in the logs and correct the existing Excel tables as needed. There is no automatic writeback.

**Report rules.**

- Unique eTR requires Approval Date in column A and a Single Name. Invalid or future dates and blank names are excluded with notices. Count each normalized name and calendar approval date once within the selected scope. Multiple matching managers still count the eTR once.
- OMS uses characters 6 and 7 of Issue, or a standalone two-digit code. The three dashboard categories are fixed at 67, 10 and 12, regardless of the older dashboard's tracked issues. Other codes are excluded.
- Chase, Chase CAD, Internal and Internal HSBC use the configured absolute amount minimum, inclusive. Each eligible cash row counts once. Internal account tabs roll up by report and are never deduplicated by UID.
- For OMS and cash, a valid source age in whole days takes priority. When blank, the reporting date minus the entry date supplies the age. Negative, malformed or missing required ages stop the refresh. eTR uses calendar days since approval.
- An applicable empty scope shows zero. Unavailable scopes show N/A. An actual row outside the configured team flags remains visible and is flagged. The input reports are assumed to contain the current open inventory.
- Missing layouts, required headers, account tabs and overlapping imports stop the run. An empty correctly headed worksheet generates a warning.

## Viewing and storage

**One observation** shows a bar chart and a snapshot table. With multiple observations, the dashboard plots trends. If dates fall in the same week, choose Daily. Weekly and monthly use the last available date in the selected portion of each period. Indexed uses the first displayed count as 100. A zero baseline has no index. At 30 days an entry first qualifies as aged on day 31. The CSV export contains all four metrics. Each historical snapshot keeps its original ownership.

**history/YYYY-MM-DD.parquet** contains operational details including eTR names, employee values, amounts, source coordinates and assignments. Internal row IDs identify imported rows within this snapshot only. Empty IDs mark report applicability. Keep these files and the detailed exception logs in a restricted location. The browser receives manager labels and grouped age frequencies across all scopes. It does not receive borrower names, analyst aliases, source row IDs or individual amounts. Filters do not limit access to the embedded scopes.

## Included examples and checks

- **output/Sample.html** uses all seven October 1 sample files, with a sample reporting date override of October 2, 2026 for comparison to v0.2.0. The workbook itself remains unchanged. See **Sample_review.txt** for reconciliation. The starter workbook configures two Internal tabs and two HSBC tabs. Internal tabs 1006303 and 4003752 are outside the configured list. The four-member starter roster leaves 18 sample entries unassigned and one Chase row and two Chase CAD rows fall outside team applicability. Confirm your own mappings before using the numbers. The sample has only OMS issue 07. The test suite exercises 67, 10 and 12.
- **output/Demo.html** shows 260 simulated weekdays. Run **demo.bat** or **python build.py** to regenerate it. This example reads demo_history and stays separate from Excel imports.
- **python -m unittest discover -s tests -v** runs the tests. The optional Python/JavaScript comparison uses Node.js if available. Building and viewing require no Node.js.
- **refresh.py** coordinates the live import. **engine/configuration.py** and **engine/ingestion.py** read the workbook and source reports. **engine/review.py** formats the audit summary. **engine/metrics.py** and **engine/aggregate.py** apply the calculations. **build.py** bundles the files under **web** into HTML. **simulate.py** and **config/demo.json** are only for generating simulated inputs.

This is a manual, single-writer release. Scheduled collection, transaction-level drill-through and comment monitoring remain future work. Python and browser behavior were tested on Linux. The Windows launchers have not been executed on Windows.
