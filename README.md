# SAMAVESH

This branch starts at original GitHub revision `590a76bbd6bd726ed7de03780abd89b3ace46905`, the recorded `origin/master` tip and the common ancestor of the Sprint 4 checkout. It keeps the original homepage, equipment selection and all 18 equipment forms. The original Net CAPEX page now opens Final Plant Analysis.

## Run locally on Windows

From this checkout in PowerShell, using Python 3.11 or later:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open [SAMAVESH locally](http://127.0.0.1:5000). Use **Start Analysis** to create or open a project. Enter the plant and material information, calculate and save equipment, and open **Final Plant Analysis** to run the DCF and download the saved HTML report. The report can also be printed to PDF. Use the equipment list to edit or remove saved items. Earlier report snapshots remain available under **Saved reports**.

## Database and local sessions

SQLite creates its directory and schema on the first project-related request. The default database is `instance/projects.sqlite3`. It stores project details, equipment inputs and results, and final report snapshots. Set `SAMAVESH_DB` before launch to use a different database, such as a disposable validation database.

The application generates a session key at startup. To retain browser sessions across restarts or share sessions across workers, set `SAMAVESH_SECRET_KEY` to a strong random value through your local environment. Existing projects can always be reopened from SQLite after restarting the app. Keep session keys and databases outside version control.

## Costing configuration

A fresh GitHub clone supports manual purchase, vendor and installed costs, SQLite persistence, and plant analysis. Equipment forms show a notice when the Chapter 16 data file is absent, and the Chapter 16 option is unavailable. Stored report snapshots can still be viewed.

To enable Chapter 16, obtain a SAMAVESH-compatible coefficient JSON file from an authorized source. Place it at `instance/chapter16.json` in the checkout, or set an absolute path before launching:

```powershell
$env:SAMAVESH_CHAPTER16_DATA = 'C:\path\to\authorized\chapter16.json'
```

The file contains equipment categories keyed by route name, each with a `selector` and subtype `models` for the application. Keep licensed coefficients in the ignored `instance/` directory or outside the repository. Source data and commercial redistribution rights are separate from the application code. Use the project's stated cost index and, for currencies other than USD, the project-currency-per-USD exchange rate. Manual costs must already match the project currency and cost year.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pip install pytest playwright
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe validation/browser_check.py --original 'PATH-TO-ORIGINAL-CHECKOUT' --output 'PATH-TO-NEW-VALIDATION-DIRECTORY' --chromium 'C:\Program Files\Google\Chrome\Application\chrome.exe'
```

The browser check launches two local servers, creates a disposable validation database, exercises all 18 forms, reopens a project after restart, checks edit and remove behavior, downloads reports and runs the literature comparisons. The complete browser check and coefficient-dependent pytest cases require the authorized file. Pytest skips those cases when the file is absent and still tests the manual costing and reporting workflow.

See [costing coverage and literature validation](validation/RESULTS.md) and the [benchmark inputs](validation/lundberg-2018.json).
