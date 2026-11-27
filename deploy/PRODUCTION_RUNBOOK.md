# Production deployment runbook

> Updated sign-in and handover: see [Google sign-in and private workspaces](../docs/PRIVATE_WORKSPACES.md). Google accounts now have isolated personal workspaces; password sign-in retains the original administrator workspace. Older single-business descriptions below apply to that legacy workspace.

Status: prepared for one business and one administrator. No VPS or domain has been provided; host actions have not been performed. Local tests do not certify a production host.

## Scope and accounts

Complete ../docs/CLIENT_SCOPE.md, obtain real historical workbooks and approved expected results, and name the client owner. Use client-owned Google Cloud/Gmail and Groq accounts. Resolve Google's production OAuth publishing/verification or eligible internal Workspace configuration: external Testing-mode refresh tokens for Gmail scopes can expire after seven days.

For an @gmail.com sender, Google controls SPF/DKIM/DMARC. Do not add records for a domain you do not own. For a client-owned business domain, follow the selected email provider's exact SPF/DKIM instructions, use only one SPF record, and establish DMARC monitoring before enforcing a policy after all legitimate senders align. Record DNS verification and account ownership. No domain or account has been purchased or created here.

## Host baseline

Use a supported Ubuntu LTS host. Start with at least 4 GB RAM for this single-worker deployment, then measure representative workloads. Give a non-root administrator SSH key access. Verify a second working key-based SSH session and provider recovery access before removing password/root SSH login. Do not put private keys in this repository.

Review the existing provider and host firewall before applying changes. Allow the actual SSH port and TCP 80/443; keep ports 3000 and 8000 private. Enable unattended security updates, time synchronization, disk alerts and an agreed patch/reboot window. These changes must be performed and verified on the actual VPS; they have not been executed locally.

## Install application and credentials

Install Node.js 24 LTS, Python 3.12 with venv support and Caddy from official packages. Create a dedicated system user `ledger` with no interactive login. Put reviewed root-owned code at `/opt/ledger`; the service account must not be able to modify application code or the virtual environment. Create ledger-owned directories `/var/lib/ledger`, `/var/lib/ledger/uploads`, `/var/backups/ledger` and `/etc/ledger`, with mode 0700.

Create `/opt/ledger/.venv` with Python 3.12 and install `requirements.lock.txt`. Do not copy developer `.env`, data, virtual environment or backup artifacts as production data. Install `.env.example` as `/etc/ledger/.env`, owned by ledger with mode 0600, then fill it locally. Do not overwrite an existing configured file during upgrades.

Set `APP_ENV=production`, `COOKIE_SECURE=true`, `DATA_DIR=/var/lib/ledger`, `UPLOAD_DIR=/var/lib/ledger/uploads`, a fresh `SESSION_SECRET`, the approved sender/recipient/allowlist, and an exact HTTPS OAuth callback for the real domain. Provider credentials must belong to the client. Run admin tools with `LEDGER_ENV_FILE=/etc/ledger/.env` so they use the correct credential file.

Run `python -m tools.rotate_login` from the installed venv as the ledger user with that environment. It securely prompts for a new password, stores its hash and removes the plaintext password field. Transfer the password through the client's password manager. The web service needs write access to `/etc/ledger` for atomic refresh-token updates; the worker needs only read access.

Build the frontend from `/opt/ledger/frontend` with `npm ci` and `npm run build` before enabling services. Create `.next/cache` and grant ledger write access to that directory only. Verify the Node executable path in `ledger-frontend.service`. Keep frontend code and dependencies read-only.

## Systemd and Caddy

Review and copy the supplied `ledger-*.service` and `ledger-*.timer` files to `/etc/systemd/system`. Validate them with `systemd-analyze verify`, reload systemd, and enable/start `ledger-web`, `ledger-worker` and `ledger-frontend`. The units use a dedicated account, read-only code, narrow writable paths, memory limits, restrictive file permissions and restart policies. One web process and one worker on a single host are supported; do not share SQLite across hosts.

Point domain A/AAAA records at the host and verify both address families. Configure `LEDGER_DOMAIN` and `ACME_EMAIL` in the Caddy systemd environment. Install the supplied Caddyfile, validate it with the same environment using `caddy validate`, then start/reload Caddy. Use a current Caddy release supporting `request_body`. Caddy manages HTTPS certificates when DNS and ports are correct.

The proxy request limit is 52 MiB, allowing 2 MiB multipart overhead above the 50 MiB workbook limit. Keep it aligned when changing app limits. Access logging is deliberately disabled so callback authorization codes are not logged. If adding access logs, redact OAuth callback query parameters first. Verify HTTPS, cookies, login/logout, rejected uploads, recipient restrictions and OAuth against the public domain.

Enable `ledger-backup.timer` and `ledger-monitor.timer`. Verify service status and `/health/ready`; the health endpoint reports only ready/unavailable. These files have been prepared locally, not validated by a live Linux service manager.

## Backups and restore

The backup timer runs around 02:15 UTC (03:15 Africa/Lagos), with up to five minutes of jitter. It creates integrity-checked SQLite backups and retains 14 days locally by default. Run `ledger-backup.service` once manually and inspect its journal and the Operations page.

Local backups are not offsite disaster recovery. Configure encrypted offsite copies in a client-owned service, an agreed retention policy and failure alerts. Protect `/etc/ledger/.env` separately through approved encrypted secret storage. Disposable upload originals are intentionally excluded. Backups contain reports, usage counters and short-lived OAuth state, so treat them as business data.

Restore drill: stop web and worker services; preserve the current database plus WAL/SHM as a separate rollback copy; restore a verified backup to a fresh staging location; run `PRAGMA integrity_check`; verify expected jobs and usage. Install the restored database owned by ledger, mode 0600. Remove stale WAL/SHM only after services are stopped and the rollback copy is verified. Never combine restored data with an old live WAL. Restart, test report access and recovery, and reconcile uncertain email sends before retrying.

Restoring an older database also restores older usage counters. Reconcile subsequent Groq usage or temporarily lower app limits before enabling calls. Record the recovered point, restore duration and owner.

## Monitoring and maintenance

The monitor timer checks web/worker readiness every minute and exits nonzero on failure, recorded in systemd/journald. This does not send alerts. Configure a client-owned external uptime monitor for the public `/health/ready` endpoint, with an agreed alert recipient. Monitor disk, memory, service restarts, failed backups and revoked Google consent. Trigger an outage and verify that an alert actually reaches the responsible person.

Daily automated: health probes and backups. Weekly operator review: failures, uncertain sends, quota reservations, disk growth and backup delivery. Monthly: staged updates, account/consent review and representative reconciliation. Quarterly: restore drill, access review and support-scope review. Agree an earlier maintenance window for urgent security updates.

## Acceptance and handover

Use ../docs/CLIENT_READINESS.md and ../docs/HANDOVER.md. Record real workbook comparisons, authorized Gmail/Outlook delivery and mobile checks, a four-upload queue test and an actual VPS reboot/recovery test. Rotate development application credentials, session secret and reused provider keys, reconnect OAuth and revoke developer access. The support agreement requires real parties and signatures; no agreement is executed by these files.

References: [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy), [Caddy body limit](https://caddyserver.com/docs/caddyfile/directives/request_body), [systemd sandboxing](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html), [Google OAuth](https://developers.google.com/identity/protocols/oauth2).
