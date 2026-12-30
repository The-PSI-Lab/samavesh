# SAMAVESH master workflow with Supabase

This integration uses GitHub `master` at `bed9a678` as its calculation baseline. Equipment models, cost assumptions, cash-flow formulas, and Combined Results calculations come from that revision.

With Supabase configured, sign in, create a project under **Plant Specifications**, enter materials, and run the existing equipment analyses. The Dashboard stores its inputs and outputs in Postgres. Opening **Combined Results** saves one report snapshot for the current project revision. You can reopen projects and their saved reports from **Plant Specifications**. The configured administrator can review all saved projects and reports at `/admin/projects`.

Existing feature-branch records stay in the same schema and are visible to the administrator. Use the original feature build to resume calculations for those projects. The two versions use different inputs and report formats.

## Run locally

Use Python 3.11 or a compatible newer version.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Without Supabase settings the local build uses the original temporary browser session workflow. Set the same variables listed below to test Supabase locally.

## Supabase setup

### Prepare Supabase

1. In the Supabase SQL Editor, run [deploy/supabase.sql](deploy/supabase.sql) as the project database owner. Run it for a fresh setup or the existing Supabase database used by the feature branch. It preserves saved rows, enables row-level security (RLS) on all three tables, and reapplies its policies and grants in one transaction. Keep the `samavesh` schema out of the Data API's exposed schemas.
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

When ready to deploy, have Render build the reviewed integration-branch commit. Sign in at `/sign-in` with regular and admin accounts. Save a demo project and plant report, then reopen them after a service restart. Verify that the regular account lists only its own projects and the admin can view both accounts' reports from **Admin projects**.

## Verify

Run `python -m pytest -q` in an environment with the requirements and pytest installed. Set `SAMAVESH_TEST_POSTGRES_DSN` to a disposable localhost PostgreSQL database with permission to create a schema and roles to include the integration test. The test creates the schema from the Supabase migration and expects the `samavesh` schema to be absent.
