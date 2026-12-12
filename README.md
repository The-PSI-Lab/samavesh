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

SQLite initializes on first use at `instance/projects.sqlite3`. Use `SAMAVESH_DB` to choose a separate database path for a validation run. Project costs use the selected currency and cost year. Manual values must already be in that currency and year. The application uses the stated project cost index and a user-supplied project-currency-per-USD exchange rate for Chapter 16 costing.

The local checkout contains the evaluated Chapter 16 coefficients at `instance/chapter16.json`. Source coefficients and local databases are ignored by Git. Set `SAMAVESH_CHAPTER16_DATA` to use the local file from another checkout. A checkout without the file offers manual and vendor cost inputs. The local transcriptions have been numerically verified for evaluation. Commercial redistribution rights for the source data remain unresolved.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pip install pytest playwright
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe validation/browser_check.py --original 'PATH-TO-ORIGINAL-CHECKOUT' --output 'PATH-TO-NEW-VALIDATION-DIRECTORY' --chromium 'C:\Program Files\Google\Chrome\Application\chrome.exe'
```

The browser check launches two local servers, creates a disposable validation database, exercises all 18 forms, reopens a project after restart, checks edit and remove behavior, downloads reports and runs the literature comparisons. The independent local Chapter 16 calculator can be run with a fresh `SAMAVESH_DB` path using `python -m instance.verify_chapter16 PATH-TO-OUTPUT.csv` from this checkout.

See [costing coverage and literature validation](validation/RESULTS.md) and the [benchmark inputs](validation/lundberg-2018.json).
