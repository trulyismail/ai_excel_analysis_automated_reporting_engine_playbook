# Sales analysis and email reporting

## Objective and inputs
Accept an authorized .xlsx upload and deliver a validated sales report. The pilot profile is fictional and must be adapted to the user's sample before client use.

Required: `Sales` sheet, row-one headings Date, Product, Revenue, Cost. Optional: Quantity, Order ID. Each row is an order line; amounts are line totals, not unit prices. Dates use Excel dates or ISO YYYY-MM-DD. Configure currency in .env. One currency only. Returns must use the agreed sign convention for revenue and costs.

## Tools and execution
1. Start FastAPI and the single worker using `run.ps1` from the project root.
2. Sign in, upload via the form, and retain the generated job ID.
3. `tools/analyze_sales.py` validates and aggregates using Decimal. Invalid required rows block the entire analysis. Duplicate-looking rows are retained with a warning.
4. `app/services.py` sends only aggregate metrics to Groq; invalid or unavailable narratives fall back to deterministic reporting. No automatic paid-call retries.
5. The worker persists the report before delivery. Gmail (OAuth API by default; optional SMTP) receives the report with a stable Message-ID for tracing (not deduplication). No external email is sent without configured credentials and recipient.
6. Review the result and email status separately. Accepted does not mean delivered. Gmail acceptance does not confirm inbox delivery.

## Outputs and completion
The hosted application retains reports for 30 days; .tmp uploads are disposable and removed after processing or within 24 hours. A completed calculation can coexist with failed email delivery. Completion requires correct totals, clear warnings, and an accurately reported delivery state.

## Business rules
Gross profit = revenue minus cost. Gross margin = gross profit / revenue, or unavailable at zero revenue. Average order value divides revenue by distinct order IDs. Monetary outputs round half-up to two decimal places. Configure explicit complete YYYY-MM months in config/sales.json for consecutive-month comparisons; never infer completeness from transaction dates. Review negative product gross profit and absolute revenue changes of at least the configured threshold (default 20%).

## Failure handling
Worker restart requeues interrupted analysis. Interrupted sending becomes uncertain and is not automatically resent. Retry only failed/not-configured delivery through the UI; uncertain sends require checking Gmail Sent and the recipient inbox. Respect CLAUDE.md for paid retries. Fix source validation errors and upload a new submission. Do not silently remove data.

## Acceptance and lessons
Run `.venv/Scripts/python.exe -m pytest -q`. The fictional sample expects revenue 430.00, cost 290.00, gross profit 140.00, margin 32.56%, units 95, AOV 107.50. Actual client semantics and performance remain unverified until their workbook is supplied.

OAuth setup and production consent requirements are in docs/GOOGLE_SETUP.md. Queued jobs snapshot their input profile and currency and validate a source hash. The supervisor isolates each job and enforces a configurable ten-minute timeout. Never call the system production-ready until docs/CLIENT_READINESS.md acceptance checks are completed.
