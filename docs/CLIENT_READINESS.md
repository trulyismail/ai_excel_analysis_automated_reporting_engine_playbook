# Demo and client acceptance

> Updated sign-in and handover: see [Google sign-in and private workspaces](PRIVATE_WORKSPACES.md). Google accounts now have isolated personal workspaces; password sign-in retains the original administrator workspace. Older single-business descriptions below apply to that legacy workspace.

## Verified locally

- 65 automated tests cover arithmetic, validation, file limits, duplicate submissions, HTML escaping, database closure, profile snapshots, source tampering, restart recovery, retention, SMTP failures, OAuth state/session binding, expired state, single-use state, wrong-account rejection, token revocation, send ambiguity and secret-free readiness.
- A headless Edge test passed login, sample download, upload, an isolated worker process, finished report, provenance and mobile width without JavaScript errors. Real external services were disabled.
- The synthetic 100,000-row workbook (2,270,952 bytes) calculated in 21.46 seconds on this development machine. Expected revenue 1,000,000.00 and gross profit 400,000.00 matched. This is not an end-to-end latency guarantee.

## Four-minute demo preparation

1. Generate the fictional workbook with `python -m tools.create_sample` and use Download fictional demo workbook. Its profile is explicitly labeled fictional; do not present it as client data.
2. Configure OAuth using GOOGLE_SETUP.md, connect the sender account and set the recipient to an authorized test inbox. Configure Groq separately.
3. Run a full rehearsal: upload, validate revenue 430.00 / cost 290.00 / gross profit 140.00 / margin 32.56%, review AI wording, and check the actual recipient inbox. Gmail accepted is not evidence of inbox delivery.
4. Open a completed rehearsal report before the demonstration as a fallback. Clearly say when showing a prior result. Keep the worker and application online.
5. During the demo: show the completed report, upload the sample, watch progress, then show the incoming email. If an external service fails, show the explicit status and retained deterministic report instead of implying success.

## Required before real client acceptance

- Inspect the actual workbook and independently reconcile totals. Confirm line-versus-order granularity, discounts, tax, refunds, cost basis, currency, optional fields, formula freshness and complete reporting periods. Update the profile and test fixtures accordingly.
- Validate real Groq summaries for unsupported claims. Numerical tables are deterministic; prose remains AI-generated and requires evaluation on representative cases.
- Complete real OAuth consent, token refresh, revoked-token reconnect and authorized test-email delivery. Google external Testing refresh tokens can expire after seven days for these scopes. Resolve publishing/verification or eligible internal Workspace deployment before promising unattended use.
- Deploy HTTPS with secure cookies, protected secrets, restricted service account filesystem permissions, supervised single web/worker processes and persistent storage. Redact callback query parameters from proxy logs.
- Prove backup restore in the target environment, interruption recovery and retention cleanup. Configure monitoring for stalled workers, failed jobs, needs_reconnect and uncertain sends.
- Measure end-to-end time using representative client workbooks and actual API latency against the 90-second target. Large-file limits and the configurable ten-minute worker limit are guardrails, not a performance promise.
- Agree who can access reports and which email recipients are authorized. This build supports one business, one administrator and one sender. Separate tenants, role-based users and encrypted per-tenant credential storage are outside this pilot.

## Current limitations

No real Google authorization, live email delivery, Groq call, client workbook validation, or production deployment has been performed by the agent. No Calendar integration is included. OAuth improves authentication but does not by itself make calculations, email delivery, operations or deployment production-ready. Neither Gmail SMTP nor the Gmail send API provides application-level idempotency; uncertain sends need manual reconciliation.

## Design and operations verification ? 27 November 2026

Desktop and mobile views use self-hosted Manrope. Browser checks passed login, three mobile layouts without overflow, upload, worker completion and the known 430.00 revenue result, with external providers disabled. Tests also cover concurrent AI quotas, login throttling, recipient restrictions and backup restoration. A local database backup passed its integrity check. Linux deployment remains pending. See PRODUCTION_CHECKLIST.md and ../deploy/PRODUCTION_RUNBOOK.md.
