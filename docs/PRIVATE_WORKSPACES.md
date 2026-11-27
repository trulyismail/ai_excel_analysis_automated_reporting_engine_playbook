# Google sign-in and private workspaces

This supersedes the original single-business login description for Google users. Password sign-in still opens the original administrator workspace; it does not merge existing reports into a Google account.

## Client experience

1. Open the workspace URL and choose **Continue with Google**.
2. Pick a Google account. Its first successful sign-in creates a private workspace keyed to Google's stable `sub` identity, not an email address or a client-supplied workspace ID.
3. Upload the workbook and review the report. Stay signed in for up to seven days on a personal device; uncheck that option for a one-hour session on shared devices. Sign out when finished.
4. To send reports, open Operations and connect the same Google account to Gmail. Sending consent is separate from sign-in. Reports are delivered to that account's own email address. Other recipients and shared teams are not implemented.

Any verified Google account may create a private workspace by default. An optional `GOOGLE_LOGIN_ALLOWED_EMAILS` list restricts sign-in. Identity is verified by Google's library (signature, issuer, audience and expiry), with nonce, PKCE, single-use server-side state and browser-session binding. Gmail authorization additionally checks the Google subject, so the account must match the signed-in identity.

## Configuration

- Existing `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are reused.
- `GOOGLE_LOGIN_REDIRECT_URI` may equal the already registered `GOOGLE_REDIRECT_URI` (`http://127.0.0.1:3000/auth/google/callback` locally). Separate server-side state records distinguish sign-in from Gmail connection. This avoids requiring another Google Cloud redirect URI. Alternatively register `/auth/google/login/callback` and configure that exact URI.
- `APP_LOGIN_MODE=both` retains administrator password access. Use `google` to remove password access after verifying Google login. The `password` mode disables Google sign-in.
- `APP_PUBLIC_URL` is the browser-facing HTTPS origin used by email report links. Local HTTP is accepted only for localhost/127.0.0.1 outside production.
- The callback returns to `APP_PUBLIC_URL`, preserving valid report links. Local callback port 8000 and frontend port 3000 can coexist when both use the same hostname; keep `127.0.0.1` versus `localhost` consistent so the browser sends the bound session cookie.
- `EMAIL_FROM_NAME=Ledger Reports` controls the actual message display name. The sender address is still the connected Gmail account. Sender display names do not create a custom-domain mailbox.
- `WORKSPACE_TOKEN_KEY` is an independent secret of at least 32 random characters in `.env`. It encrypts each workspace's Gmail refresh token. Back it up securely; changing or losing it requires Gmail reconnection. Local development can fall back to the session secret, but production requires the independent key.
- `COOKIE_SECURE=true` and HTTPS are required in production. Google-only deployments do not require an application password hash or global recipient allowlist. Each private workspace automatically allows delivery only to its own account.

Restart both web and worker services after updating code or configuration. A consent screen still in Google Testing mode may restrict who can authorize Gmail. Google's audience, publishing and verification requirements must be satisfied before promising public access or unattended Gmail delivery.

## Data and operation

The original database remains `DATA_DIR/reports.sqlite3`. Each Google identity gets `DATA_DIR/workspaces/<sha256-key>/reports.sqlite3`, an uploads directory, and a `.env` containing only an encrypted refresh token. Request-local context selects the database from the verified signed session; URLs and form fields cannot select workspaces. The shared registry contains only identity metadata. Web and worker processes remain trusted operators of the whole service, not separate containers per user.

The worker iterates workspaces, processing one queued job per workspace per pass. Child processes receive an explicit workspace context, including on Windows spawn. Recovery and retention run for each workspace. Each user's usage history is private; reservations also count against the shared provider budget, preventing multiple accounts from bypassing configured AI limits. The original administrator's AI totals represent the shared provider budget.

Run `.venv/Scripts/python.exe -m tools.backup` locally (the deployed equivalent uses the Linux venv). The command backs up the registry/legacy database and every private workspace database. Private backups live beneath `BACKUP_DIR/workspaces/<key>/`, with the latest encrypted `.env`. Restore the registry and each workspace database to their original paths while services are stopped, restore its `.env`, and restore the separately secured `WORKSPACE_TOKEN_KEY`. Backups do not preserve pending upload files; ask the user to re-upload interrupted work. Test restore and offsite protection before handover.

The workbook profile, server/provider configuration, deployment and maintenance remain operator-managed. This is individual private workspaces, not organization membership, team sharing, billing or per-client configurable workbook contracts. The service operator must assess capacity before public deployment.

## Email examples and validation

Run `.venv/Scripts/python.exe -m tools.preview_emails`, then open `.tmp/email-previews/index.html`. The three examples cover a monthly brief, review items/AI unavailable, and zero revenue. All examples are explicitly fictional and no message is sent. The email has inline styling, table-based structure, a hidden inbox preview, clear monetary units, a full-report link and a plain-text alternative. The detailed browser report is retained separately.

Example sender: **Ledger Reports**. Example subject: **Sales performance | 1 Oct 2026 – 31 Oct 2026 | Ledger**.

Email layout reference: [Mailchimp HTML email best practices](https://templates.mailchimp.com/getting-started/html-email-basics/). Identity reference: [Google ID token verification](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token).

Automated tests exercise two-account report/upload/usage isolation, real cryptographic token verification with local keys, rejected identity/state/nonce cases, session expiry, logout, Google-only mode, blocked open redirects and global budget enforcement. Live consent and real Gmail/Outlook rendering still require checks with authorized accounts; browser previews are not inbox delivery evidence.

Verified 27 November 2026: the production frontend build passed; the browser upload/processing/report/logout flow passed with external providers disabled; all three email examples and login were checked at desktop and mobile widths, including 320 px. The configured real Google client reached Google's sign-in screen. No user account was signed in and no test email was sent. Its existing Google consent-screen branding currently reads “Assistant Commercial”; review the Google Cloud branding before client handover.
