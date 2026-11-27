# Project structure

Start with [README.md](README.md). Run setup commands from the project root.

| Location | Purpose |
| --- | --- |
| `frontend/` | Next.js, React and TypeScript interface; npm lockfile pins dependencies |
| `app/` | FastAPI, authentication, persistence, providers and worker |
| `app/templates/report.html` | Shared HTML report and email template |
| `app/templates/` and `app/static/` | Retained Python compatibility UI, used by existing tests |
| `tools/` | Deterministic workbook analysis, sample generation, backup and monitoring |
| `workflows/` | WAT operating procedures |
| `config/` | Explicit sales input mapping |
| `tests/` | Isolated backend and API regression tests |
| `docs/` | Setup, scope, readiness, handover and historical implementation notes |
| `deploy/` | Service definitions, reverse proxy and deployment runbook |
| `output/` | Generated demo workbooks and acceptance test pack; retained intentionally |
| `data/`, `backups/` | Private report database and backups; never disposable |
| `.tmp/` | Regenerable samples, logs and preview artifacts; some may be used by running processes |

`AGENTS.md` and `CLAUDE.md` remain in the root so agents discover their instructions.
Secrets remain in the ignored root `.env`. Do not copy them into frontend configuration.

## Cleanup decisions

Moved the eight root project guides here and removed disposable Python caches.
Kept lockfiles, font licenses, deployment assets, test generators and the sample workbook download.
The original client test pack documents the former 10 MB / 100,000-row limits; it is historical evidence, not current boundary validation. Current limits are in settings and the setup guide.

The original implementation and readiness documents contain historical test results. They do not establish acceptance of the new Next.js UI or live email delivery. Existing Python templates are a compatibility interface, not unused files. Replacing their regression coverage is a prerequisite to removing them.

## Runtime

The browser uses Next.js on port 3000. Same-origin rewrites forward API calls and OAuth to FastAPI on private port 8000. One separate Python worker processes queued workbooks. React polls protected JSON endpoints; mutations use the existing session and CSRF checks. The public Google callback must use the same origin as the frontend login.

Framework routing follows the [Next.js rewrites documentation](https://nextjs.org/docs/app/api-reference/config/next-config-js/rewrites).
