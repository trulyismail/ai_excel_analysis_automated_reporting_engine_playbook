# Connect Gmail with Google OAuth

> Updated sign-in and handover: see [Google sign-in and private workspaces](PRIVATE_WORKSPACES.md). Google accounts now have isolated personal workspaces; password sign-in retains the original administrator workspace. Older single-business descriptions below apply to that legacy workspace.

OAuth is now the default. App Password SMTP remains available only when GMAIL_AUTH_MODE=app_password is explicitly chosen. No Calendar access is requested.

## Create Google credentials

1. Open https://console.cloud.google.com/ and create or select a project for this client.
2. Enable Gmail API in APIs & Services > Library.
3. Configure Google Auth Platform branding, audience and data access. For an external app in Testing, add the sending account as a test user. Request only https://www.googleapis.com/auth/gmail.send and https://www.googleapis.com/auth/userinfo.email. The email scope verifies that the connected account matches the configured sender; it does not read the inbox.
4. Create an OAuth client of type Web application. Add this exact authorized redirect URI for local use: http://127.0.0.1:3000/auth/google/callback. Register the actual HTTPS callback separately for deployment. localhost and 127.0.0.1 are different redirect URIs.
5. Put GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env. Set GMAIL_ADDRESS to the account you will authorize, and REPORT_RECIPIENT_EMAIL to your own inbox for acceptance testing. Keep GMAIL_AUTH_MODE=oauth.
6. Stop the preview and restart using run.ps1. Open http://127.0.0.1:3000, sign in, and select Connect / reconnect Gmail. Consent in Google using the configured sending account.
7. The callback verifies state, PKCE, requested permissions and the connected account. It stores GOOGLE_REFRESH_TOKEN in the ignored .env. Do not manually paste an access token or share your refresh token. The worker refreshes short-lived access tokens before sending.

## Before client use

Google external Testing refresh tokens for these scopes normally expire after seven days. An unattended client installation must have a suitable production publishing/verification arrangement or an eligible internal Workspace configuration. gmail.send is a sensitive scope. Requirements depend on audience and organization policy; do not promise permanent operation with a Testing-mode connection. Revoked authorization is shown as needs_reconnect, with the finished report retained.

Enable HTTPS and COOKIE_SECURE=true for public deployment. Protect .env and the database using host access controls; restrict filesystem access to the service account. Use --no-access-log (as run.ps1 does) and redact OAuth callback query strings in any reverse proxy logs. The local pilot stores secrets in .env per project rules; a shared multi-tenant product would need per-tenant encrypted credential storage and a different authorization design.

Accepted means Gmail accepted the send request, not inbox delivery. The Gmail send API does not provide application-level idempotency. A timeout or ambiguous server failure is not automatically retried; check Sent and the recipient inbox first. No inbox-read scope is requested, so this app cannot perform that reconciliation automatically.

Official references:
- https://developers.google.com/identity/protocols/oauth2/web-server
- https://developers.google.com/workspace/gmail/api/auth/scopes
- https://developers.google.com/identity/protocols/oauth2

## Optional local fallback

For one controlled account, set GMAIL_AUTH_MODE=app_password, GMAIL_ADDRESS and GMAIL_APP_PASSWORD. Enable Google 2-Step Verification and generate an App Password. This path does not need GOOGLE_CLIENT_ID. OAuth is recommended for the client pilot.
