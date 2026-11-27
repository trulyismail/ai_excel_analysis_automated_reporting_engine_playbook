# Production checklist

Prepared 27 November 2026. Local implementation verified; production deployment awaits a client VPS and domain.

1. **Scope: drafted.** CLIENT_SCOPE.md records inputs and KPI formulas. Client sign-off, owners and historical files are pending.
2. **Accounts/domain: pending.** Use client-owned Google/Groq accounts. Follow the runbook for SPF, DKIM and DMARC on a custom domain; Gmail addresses use Google domain authentication.
3. **VPS: instructions prepared.** Apply and verify SSH keys, firewall and auto-updates on the chosen host.
4. **Deployment: files prepared.** deploy/ contains venv instructions, systemd services/timers and Caddy configuration. Linux execution and validation are pending.
5. **Controls: implemented and tested.** Authentication, password hashing, session invalidation, login throttling, body/upload limits, queue cap, recipient allowlist, error handling and persistent AI caps.
6. **Accuracy: local tests passed.** 65 automated tests and browser upload verification passed. Real client reconciliation, target-host load and reboot tests remain pending.
7. **Handover: documents prepared.** HANDOVER.md covers walkthrough and credential rotation. Google consent, inbox checks, actual handover and development-key rotation remain pending.
8. **Operations: partially ready.** Local backup integrity and automated restore tests passed. Timers and readiness probes are prepared. Encrypted offsite backups, external alerts, host restore drill and maintenance ownership remain pending.
9. **Support: template prepared.** HANDOVER.md lists decisions required. No support agreement has been signed.

AI defaults: 1,000 requests/day, 10,000/month and 20,000,000 tokens/month. Usage begins at tracker activation and covers this installation only. Provider snapshots are last observed response headers, not billing balances. Calculated reports still complete at the AI cap.
