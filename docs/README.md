# Ledger - Excel sales reporting pilot

> Updated sign-in and handover: see [Google sign-in and private workspaces](PRIVATE_WORKSPACES.md). Google accounts now have isolated personal workspaces; password sign-in retains the original administrator workspace. Older single-business descriptions below apply to that legacy workspace.

The frontend uses Next.js, React and TypeScript in `frontend/`, with Reports, AI Usage and Operations views and a self-hosted Manrope font. FastAPI and the Python worker retain the reporting engine. The Python-rendered interface remains available on port 8000 for compatibility. See [deployment runbook](../deploy/PRODUCTION_RUNBOOK.md), `CLIENT_SCOPE.md` and `HANDOVER.md` for deployment preparation and client acceptance requirements. No VPS has been deployed yet.

A WAT workflow for authenticated Excel uploads, deterministic sales calculations, optional Groq commentary, and Gmail OAuth delivery (with optional SMTP fallback). The shared operating rules remain in CLAUDE.md; AGENTS.md points Codex to them.

## Start locally (Windows PowerShell)

` .\run.ps1 ` starts Ledger or reuses a healthy preview already running from this project. Use ` .\run.ps1 -Restart ` to reload code or configuration. ` .\stop-preview.ps1 ` stops the web server, worker and Next.js frontend, including child processes. Incomplete previews are recovered automatically. An unrelated application using port 8000 or 3000 is reported with its PID and is left running. Preview logs are in `.tmp/`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m tools.create_sample
cd frontend
npm ci
cd ..
.\run.ps1
```

Run commands from the project root. Install Node.js 20.9+ (Node 24 recommended) as well as Python. Open http://127.0.0.1:3000. Use APP_USER and APP_PASSWORD from your local .env. A random password and session secret were generated during setup; neither is printed in logs. Keep run.ps1 running; Ctrl+C stops the web service and its worker and Next.js frontend. Alternatively run `.venv/Scripts/python.exe -m app.worker` and `.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000` in separate terminals. Run exactly one worker per database.

For a fresh machine, install Python 3.12, run `py -3.12 -m venv .venv`, copy .env.example to .env, and fill APP_PASSWORD and a random SESSION_SECRET of at least 32 characters. Generate a secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

To stop the background preview started during setup, run `./stop-preview.ps1`. After editing .env, stop the preview and run `./run.ps1` to load the new values.

## Configuration

Fill .env, never commit secrets:

- GROQ_API_KEY: your Groq API key; GROQ_MODEL defaults to openai/gpt-oss-20b.
- GMAIL_ADDRESS: the Gmail account that sends reports.
- GMAIL_AUTH_MODE: oauth (default), or app_password for the optional SMTP fallback.
- GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET: Google Web application OAuth credentials.
- GOOGLE_REDIRECT_URI: exact registered callback, http://127.0.0.1:3000/auth/google/callback locally.
- GOOGLE_REFRESH_TOKEN: stored automatically after Connect Gmail; do not share it.
- GMAIL_APP_PASSWORD: used only in app_password mode.
- REPORT_RECIPIENT_EMAIL: authorized report recipient. Configure your test inbox first.
- EMAIL_PROVIDER: gmail. OAuth uses the Gmail send API; optional SMTP uses TLS on port 465. No delivery webhook is needed.
- APP_USER, APP_PASSWORD, SESSION_SECRET: local application access.
- COOKIE_SECURE: false only for localhost HTTP; true behind production HTTPS.
- REPORT_CURRENCY: USD for the fictional sample; set to your agreed single currency before real analysis.
- DATA_DIR: persistent SQLite storage (default data/); UPLOAD_DIR may override disposable uploads.

Missing AI credentials produce an accurate deterministic report with an explicit notice. Missing email configuration leaves the report available in the app. No paid API calls or external emails were made in automated tests. AI and email providers currently support Groq and Gmail only.

## Input contract

The fictional `.tmp/sample_sales.xlsx` contains a Sales sheet with Date, Product, Revenue, Cost, Quantity and Order ID. Blue cells are inputs. No real customer data is included.

Required headings: Date, Product, Revenue, Cost. Optional: Quantity, Order ID. Data begins after the configured header row. Update config/sales.json only after checking a representative workbook and confirming row meaning, taxes, discounts, returns, currency, and cost definitions. The UI describes the default pilot profile.

Limit: .xlsx, 50 MB compressed, 500 MB expanded, 500,000 rows, 200 columns. Macros and external workbook links are rejected. Formula inputs require saved calculated values; missing required values block analysis. Recalculate and save in Excel first. Cached formula freshness cannot be independently guaranteed.

Complete months must be explicitly listed in config/sales.json before month-over-month comparisons are enabled. Reports do not combine separate uploads. Product-level gross loss and configured revenue-change thresholds generate review items, not causal claims.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests isolate their database, uploads and API settings. Known sample totals: revenue 430.00, cost 290.00, gross profit 140.00, margin 32.56%, units 95 and average order value 107.50. External service calls are mocked. Test your real workbook against independently verified totals before client acceptance.

## Operations and deployment

Use a private single-host deployment with persistent storage, one web process, one worker, and an HTTPS reverse proxy. Set COOKIE_SECURE=true. Configure the proxy with a 52 MB request-body cap and login rate limiting; the application additionally enforces a 50 MB file limit and per-process login limits. Do not expose the development HTTP server directly to the internet. Supervise both processes with restart policies. Watch worker heartbeat, processing errors and Gmail acceptance, reconnect and uncertain-send states.

Back up data/reports.sqlite3 through SQLite's backup API (or stop both processes before copying the database and its WAL files). Protect backups as business data and expire them according to the same retention policy. On restore, start one worker; interrupted analysis is requeued and interrupted sends require reconciliation. Secrets must be restored separately.

Uploads are removed after processing and aged out after 24 hours. Jobs expire after 30 days while the worker runs. Logs contain no workbook rows or API keys. Reports live in persistent data/, not disposable .tmp/.

Email retry retains the original report and recipient and uses a stable Message-ID for tracing. Neither Gmail send API nor SMTP guarantees application-level deduplication. Only definite failures, reconnected authorization or unconfigured sends can be manually retried; uncertain sends require checking Gmail Sent and the recipient inbox first. No automatic send retries. Accepted means Gmail accepted the message, not that it reached the inbox.

## Project structure

- workflows/analyze_sales.md: operating procedure and acceptance criteria.
- tools/: workbook analysis and fictional sample generator.
- frontend/: Next.js App Router, React components, TypeScript contracts and CSS.
- app/: Python API, worker, persistence, providers, email template and compatibility UI.
- docs/: setup, scope, acceptance and handover guides.
- config/sales.json: explicit workbook mapping and comparison thresholds.
- tests/: deterministic validation, web access, worker recovery and provider failure tests.

## Remaining acceptance work

Supply the representative workbook, confirm business definitions, configure Groq and Gmail, validate actual inbox delivery, and measure the 90-second processing target on the intended host. This is a working local pilot, not yet a validated production deployment or a general-purpose spreadsheet interpreter.

## Gmail credentials

See [GOOGLE_SETUP.md](GOOGLE_SETUP.md). OAuth is now the default; fill GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI and GMAIL_ADDRESS, then use Connect / reconnect Gmail. The application stores the refresh token after consent. App Password SMTP is an explicit fallback, not the default.

Run `.venv/Scripts/python.exe -m tools.check_setup` for a secret-free, offline configuration check. See [CLIENT_READINESS.md](CLIENT_READINESS.md) for demo and production acceptance criteria.

## Reliability boundaries

Each upload snapshots its column mapping and currency and records a SHA-256 hash. Later profile edits cannot silently change queued jobs. Request bodies are bounded before multipart parsing. Each production worker job runs in a separate process with a configurable ten-minute limit, and the supervisor maintains its heartbeat while processing. Interrupted sends remain uncertain rather than being automatically duplicated. SQLite connections explicitly close after transactions.

This remains a single-business pilot with one administrator and one sender account. OAuth consent is not application login. It is not a multi-tenant SaaS product. Live Google/Groq tests, the user's actual workbook, a backup restoration drill and HTTPS hosting validation remain required before client acceptance.

## Larger workbooks

Defaults in .env: MAX_UPLOAD_MB=50, MAX_DATA_ROWS=500000, MAX_EXPANDED_MB=500, JOB_TIMEOUT_SECONDS=600. Restart after changes. The interface and parser use these same settings. Set any deployed proxy body limit at least 2 MB above MAX_UPLOAD_MB for multipart overhead. Request bodies spool to disk after 1 MB and input hashes stream from disk. Large workbooks still consume parser memory and may take longer; a larger accepted limit is not an end-to-end speed guarantee.

The original client-test-pack records the old 10 MB / 100,000-row boundaries: its 100,001-row and just-over-10-MB fixtures no longer exceed the new default limits.

## AI budgets and usage

Defaults: AI_DAILY_REQUEST_LIMIT=1000, AI_MONTHLY_REQUEST_LIMIT=10000, AI_MONTHLY_TOKEN_LIMIT=20000000, AI_MAX_OUTPUT_TOKENS=1200. Change .env and restart to adjust. Atomic reservations prevent concurrent requests from bypassing the caps. Confirmed Groq usage replaces the reserved estimate when supplied; failed or uncertain calls retain a conservative allowance. If a budget is reached, AI is skipped and calculations still complete.

Periods reset using APP_TIMEZONE (Africa/Lagos). Groq rate-limit headers are displayed as a timestamped last-observed snapshot, not remaining credits or billing balance. Calls before this tracker was installed are not reconstructed. Groq organization limits may be lower than the app limits. Backups restore the usage ledger too: reconcile usage since a restored backup before resuming AI calls.

## Production preparation and operations

The explicit EMAIL_RECIPIENT_ALLOWLIST is checked at send time, including saved retry payloads. Application login supports scrypt password hashes and persistent rate limiting; password changes invalidate sessions after configuration reload. Unauthenticated uploads are rejected before multipart buffering. A bounded processing queue limits pending jobs.

Production startup requires APP_PASSWORD_HASH, secure cookies, an HTTPS callback and a recipient allowlist. Run tools.rotate_login locally to set a new password without displaying it. A pre-existing development plaintext password may remain locally until rotation; remove it at handover. Use new client-owned credentials for deployment.

Run `python -m tools.backup` for a verified local SQLite backup and `python -m tools.monitor` for a health probe. Provided systemd timers schedule these operations. External alert routing and encrypted offsite backup still require client setup. The Operations page shows a local backup timestamp, not a claim of disaster-recovery readiness.

## Frontend development

`run.ps1` starts all three processes. For separate terminals, run the Python worker, Uvicorn on 8000, and `npm run dev` from `frontend/`. Build with `npm run build`; validate TypeScript with `npm run typecheck`. Next.js proxies `/api`, Google OAuth, sample downloads and full HTML reports to FastAPI. No provider credentials go to the browser.

Use the same public origin for login and OAuth. For the new local frontend, register `http://127.0.0.1:3000/auth/google/callback` in Google Cloud and set GOOGLE_REDIRECT_URI to that value in `.env`. Existing Google settings are not automatically changed.

See [project structure](STRUCTURE.md) for retained files and cleanup decisions. The dated test counts in acceptance documents describe the earlier Python UI; revalidate deployment and live email delivery before handover.
