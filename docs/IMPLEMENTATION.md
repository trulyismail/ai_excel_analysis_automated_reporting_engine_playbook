> Historical implementation snapshot. For the current Next.js frontend, see [README.md](README.md) and [STRUCTURE.md](STRUCTURE.md). Test counts below predate the frontend migration.

# Implementation status

Working single-business local pilot: authenticated upload, explicit input mapping, Decimal calculations, optional Groq commentary, HTML reports, persistent jobs/history, retention, source hashing, configuration snapshots, and process-isolated worker jobs with a configurable ten-minute limit.

Gmail now defaults to OAuth with Web client credentials, state/session binding, PKCE, offline refresh, account verification, minimum send and email-identity scopes, and reconnect status. App Password SMTP is an explicit fallback. No Calendar or inbox-read scope. Tokens remain in ignored .env per the project's credential policy; client and token values are never returned by readiness APIs. Production host access controls remain necessary.

42 automated tests passed, including OAuth failures and duplicate-prevention behavior. A real browser test passed the isolated-worker flow with external services disabled. A 100,000-row synthetic calculation completed correctly in 21.46 seconds. See CLIENT_READINESS.md for evidence, demo procedure, limitations and remaining acceptance requirements. See GOOGLE_SETUP.md for credentials and Google publishing requirements.

No real emails or paid AI calls were made. Client data, live service connections and deployment validation are still outstanding.
