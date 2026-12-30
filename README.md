# SAMAVESH master workflow with Supabase

This integration uses GitHub `master` at `bed9a678` as its calculation baseline. Equipment models, cost assumptions, cash-flow formulas, and Combined Results calculations come from that revision.

With Supabase configured, use **Sign Up** or **Sign In**. Create a project under **Plant Specifications**, enter materials, and run the existing equipment analyses. On the results page, select **Save Equipment** to save the calculated item. **Add to Dashboard** saves a pending item that Combined Results calculates later. Opening **Combined Results** saves one report snapshot for the current project revision. You can reopen projects and reports from **Plant Specifications** and use **Sign Out** from any authenticated page.

Earlier feature-branch projects and reports appear in their owner's list in read-only mode. The original feature build can edit those projects because it uses their original calculation format. The configured administrator can review projects and reports across accounts at `/admin/projects`.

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

1. Before running the updated code, rerun [deploy/supabase.sql](deploy/supabase.sql) as the project database owner in the Supabase SQL Editor. It preserves saved projects and reports and adds the private `auth_sessions` table. Keep the `samavesh` schema out of the Data API's exposed schemas. Users with sessions from the previous version sign in again after upgrading.
2. For a new installation, enable password login for the restricted role. From a trusted `psql` session connected as the database owner, run `ALTER ROLE samavesh_app LOGIN;` and then `\password samavesh_app`. Use a unique random password. An existing `samavesh_app` login can keep its password. The runtime role should have neither table ownership nor `BYPASSRLS`. [Supabase psql connection guide](https://supabase.com/docs/guides/database/psql)
3. In **Authentication → Sign In / Providers**, enable **Email** and **Allow new users to sign up** if you want self-registration. Keep **Confirm Email** enabled to require email verification. In **Authentication → URL Configuration**, set the Site URL to the hosted SAMAVESH origin and add its exact `/sign-in` URL to Redirect URLs. Use custom SMTP for public confirmation emails. Copy the designated administrator's existing **User UID** from **Authentication → Users** into `SAMAVESH_ADMIN_USER_ID`. New registrations have standard user access. [Supabase Auth settings](https://supabase.com/docs/guides/auth/general-configuration) · [Redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls) · [SMTP setup](https://supabase.com/docs/guides/auth/auth-smtp)
4. In Supabase **Connect → Session pooler**, copy the host, port and database. Set the username to `samavesh_app.PROJECT_REF` and use that role's password. URL-encode reserved characters in the password. Use `sslmode=verify-full` with a trusted CA. See the Render connection example below. [Supabase connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres)

### Database permissions and project isolation

| Table | SQL grants and RLS policies for `samavesh_app` |
| --- | --- |
| `projects` | SELECT, INSERT, UPDATE |
| `equipment` | SELECT, INSERT, UPDATE, DELETE |
| `reports` | SELECT, INSERT |
| `auth_sessions` | SELECT, INSERT, DELETE |

The schema and tables are private to the server. The migration revokes access from `PUBLIC` and from the Supabase API roles `anon` and `authenticated` where present. Flask authenticates requests through Supabase Auth and scopes regular project, equipment and report access to the signed-in owner. The single admin's UUID permits read-only cross-account access through the admin routes. The shared database role can access all rows for the listed operations, so its connection string belongs only in the server environment.

Supabase access tokens are encrypted in Postgres, and the browser holds an opaque session identifier. A session lasts up to the Supabase access token's expiry, capped at one hour. Signing out deletes the server session, clears the browser cookie, and asks Supabase to sign out the current session.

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
| `SAMAVESH_PUBLIC_URL` | Optional public app origin for email confirmation redirects. Defaults to Render's `RENDER_EXTERNAL_URL` when available. |

Download the CA certificate from Supabase **Database Settings → SSL Configuration** and add it to Render **Environment → Secret Files** as `supabase-ca.crt`. Use the host shown in the Session pooler dialog. [Supabase SSL configuration](https://supabase.com/docs/guides/platform/ssl-enforcement) · [Render environment settings](https://render.com/docs/configure-environment-variables)

```text
postgresql://samavesh_app.PROJECT_REF:ROLE_PASSWORD@POOLER_HOST:5432/postgres?sslmode=verify-full&sslrootcert=/etc/secrets/supabase-ca.crt
```

When ready to deploy, have Render build the reviewed integration-branch commit. Register a test account, confirm its email if required, and sign in. Run an equipment calculation and select **Save Equipment**, then open **Combined Results**. Sign out, sign in again, and reopen the saved project. Verify that the regular account sees only its own projects and the administrator can view reports across accounts.

## Verify

Run `python -m pytest -q` in an environment with the requirements and pytest installed. Set `SAMAVESH_TEST_POSTGRES_DSN` to a disposable localhost PostgreSQL database with permission to create a schema and roles to include the integration test. The test creates the schema from the Supabase migration and expects the `samavesh` schema to be absent.
