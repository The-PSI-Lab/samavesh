# SAMAVESH

The frontend follows the deployed SAMAVESH site and GitHub revision `59e3126982d41d4232c16c3992a47cd46c95aa0c`, including the homepage, equipment selection, original form sections, Net CapEx navigation, and light/dark theme.

## Run locally on Windows

From this checkout in PowerShell, using Python 3.11 or later:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open [SAMAVESH locally](http://127.0.0.1:5000). Use **Start Analysis** to create or open a project, then follow the existing screens through **See Results** and **Proceed to Net CapEx**. Select a cost basis in CAPEX and the applicable energy treatment in OPEX. Additional inputs appear in those panels when relevant. A priced material or product requires its annual mass. Enter zero for an unused stream.

**See Results** shows the equipment cost and annual operating details. Save the equipment from that page. Under **Net CapEx**, calculate and save the plant report to view its economic summary, cash-flow schedule and six interactive charts. The downloaded HTML report includes the charts and can be opened offline. The equipment forms' **Financial Analysis** inputs set plant-wide assumptions when the equipment is saved. The default currency is USD and the default operating schedule is 8,000 hours per year.

## Database and local sessions

For local use without Supabase settings, SQLite creates its directory and schema on the first project-related request. The default database is `instance/projects.sqlite3`. It stores project details, equipment inputs and results, and final report snapshots. Set `SAMAVESH_DB` before launch to use a different local database, such as a disposable validation database.

The application generates a session key at startup. To retain browser sessions across restarts or share sessions across workers, set `SAMAVESH_SECRET_KEY` to a strong random value through your local environment. Existing projects can always be reopened from SQLite after restarting the app. Keep session keys and databases outside version control.

## Supabase on Render

On Render, Flask saves project details, materials, equipment inputs and outputs, and report revisions directly to Supabase Postgres. The app requires Supabase sign-in for project pages and scopes access to the authenticated account. The designated admin can review all projects and saved reports at `/admin/projects`. Browsing that dashboard does not change the active project or edit anyone's records. Hosted equipment previews use the browser's Print dialog. The simulated print-approval mailbox is available only when running locally without Supabase.

### Prepare Supabase

1. In the Supabase SQL Editor, run [deploy/supabase.sql](deploy/supabase.sql) as the project database owner. Run it for a fresh setup or an existing SAMAVESH database. It preserves saved rows, enables row-level security (RLS) on all three tables, and reapplies its policies and grants in one transaction. Keep the `samavesh` schema out of the Data API's exposed schemas.
2. For a new installation, enable password login for the restricted role. From a trusted `psql` session connected as the database owner, run `ALTER ROLE samavesh_app LOGIN;` and then `\password samavesh_app`. Use a unique random password. An existing `samavesh_app` login can keep its password. The runtime role should have neither table ownership nor `BYPASSRLS`. [Supabase psql connection guide](https://supabase.com/docs/guides/database/psql)
3. In **Authentication → Users**, create a confirmed email/password account for each approved user and the designated administrator. Copy the designated administrator's **User UID** into `SAMAVESH_ADMIN_USER_ID`. Use **Authentication → Sign In / Providers** to turn off public sign-ups for a lab-only rollout. [Supabase Auth settings](https://supabase.com/docs/guides/auth/general-configuration)
4. In Supabase **Connect → Session pooler**, copy the host, port and database. Set the username to `samavesh_app.PROJECT_REF` and use that role's password. URL-encode reserved characters in the password. Use `sslmode=verify-full` with a trusted CA. See the Render connection example below. [Supabase connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres)

### Database permissions and project isolation

| Table | SQL grants and RLS policies for `samavesh_app` |
| --- | --- |
| `projects` | SELECT, INSERT, UPDATE |
| `equipment` | SELECT, INSERT, UPDATE, DELETE |
| `reports` | SELECT, INSERT |

The schema and tables are private to the server. The migration revokes access from `PUBLIC` and from the Supabase API roles `anon` and `authenticated` where present. Flask authenticates requests through Supabase Auth and scopes regular project, equipment and report access to the signed-in owner. The single admin's UUID permits read-only cross-account access through the admin routes. The shared database role can access all rows for the listed operations, so its connection string belongs only in the server environment.

If a save reports `new row violates row-level security policy for table "projects"`, check that the connection uses `samavesh_app`, rerun the migration, and inspect the table's configured policies. The migration refreshes its named policies and keeps any separately named policies, including custom restrictive policies.

### Configure the Render service

Set the following in the service's **Environment** settings. Keep secrets in Render and out of GitHub.

| Setting | Value |
| --- | --- |
| `SUPABASE_URL` | Supabase Project URL, for example `https://PROJECT_REF.supabase.co` |
| `SUPABASE_PUBLISHABLE_KEY` | The project's `sb_publishable_…` key for Supabase Auth |
| `SAMAVESH_POSTGRES_DSN` | The TLS-verified session pooler URI for `samavesh_app` |
| `SAMAVESH_SECRET_KEY` | A persistent, random Flask secret. Generate it once with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `SAMAVESH_ADMIN_USER_ID` | One Supabase Auth User UID for the administrator. Leave empty to disable the dashboard. |

Download the CA certificate from Supabase **Database Settings → SSL Configuration** and add it to Render **Environment → Secret Files** as `supabase-ca.crt`. Use the host shown in the Session pooler dialog. [Supabase SSL configuration](https://supabase.com/docs/guides/platform/ssl-enforcement) · [Render environment settings](https://render.com/docs/configure-environment-variables)

```text
postgresql://samavesh_app.PROJECT_REF:ROLE_PASSWORD@POOLER_HOST:5432/postgres?sslmode=verify-full&sslrootcert=/etc/secrets/supabase-ca.crt
```

When ready to deploy, have Render build the reviewed feature-branch commit. Sign in at `/sign-in` with regular and admin accounts. Save a demo project and plant report, then reopen them after a service restart. Verify that the regular account lists only its own projects and the admin can view both accounts' reports from **Admin projects**.

Existing SQLite projects remain in their local file. A transfer to Supabase requires a separate import that assigns each project to an Auth user. The Supabase connection does not include or enable Chapter 16 coefficient data.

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

For the hosted persistence and permissions test, set `SAMAVESH_TEST_POSTGRES_DSN` to a disposable Postgres instance on localhost. Use an account allowed to create schemas and roles. The test expects the `samavesh` schema to be absent and creates it from the same migration used in Supabase.
