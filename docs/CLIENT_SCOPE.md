# Client scope and ownership record

> Updated sign-in and handover: see [Google sign-in and private workspaces](PRIVATE_WORKSPACES.md). Google accounts now have isolated personal workspaces; password sign-in retains the original administrator workspace. Older single-business descriptions below apply to that legacy workspace.

Status: implementation baseline written; client approval pending. One business, one administrator and one authorized Gmail sender.

## Input contract

`.xlsx` only; 50 MB compressed, 500 MB expanded, 500,000 rows and 200 columns maximum. One configured data sheet and header row per upload. Current profile: Sales sheet, row 1, Date / Product / Revenue / Cost; optional Quantity / Order ID. Profile and currency are snapshotted at submission.

Rows represent line transactions, and amounts are line totals. Dates are Excel dates or ISO YYYY-MM-DD. Numbers are numeric values, not currency-formatted strings. One declared currency per report; USD for fictional demos. Client must approve tax, discount, return and cost-basis semantics. Mixed-currency conversion, multi-sheet consolidation, automatic header translation and CSV uploads are outside the current contract.

Duplicates are retained with a warning. Missing required data blocks analysis. Formulas require saved calculated values; cache freshness cannot be guaranteed independently. Macros and external workbook links are rejected.

## KPIs

| KPI | Definition |
|---|---|
| Revenue | Sum of signed line revenue |
| Cost | Sum of signed line cost |
| Gross profit | Revenue minus cost; excludes other expenses unless included in the source cost |
| Gross margin | Gross profit / revenue x 100; unavailable at zero revenue |
| Units | Sum of signed Quantity; unavailable if column absent |
| Average order value | Revenue / distinct Order ID count; unavailable if column absent |
| Product/month breakdown | Same revenue, cost and profit aggregation within each group |

Money rounds half-up to two decimals. The demo reverses revenue, cost and quantity for returns while retaining the original order ID. Review items: negative product gross profit and absolute monthly total revenue changes of at least 20%, only for declared complete adjacent months. Weekly product-level anomaly detection is not implemented.

AI interprets aggregate metrics; Python calculates them. Report language is English. Suggestions are not established causal explanations.

## Client decisions and ownership

- Client/business name and acceptance signer: PENDING.
- Data owner, classification and approved external processing: PENDING.
- Sender: protected GMAIL_ADDRESS setting; client ownership to be confirmed.
- Recipients: explicit EMAIL_RECIPIENT_ALLOWLIST; primary REPORT_RECIPIENT_EMAIL. Retry payloads preserve the original recipient and are rechecked against the current allowlist.
- Cadence: manual uploads; peak volume and delivery SLA to be agreed.
- Hosting region, support owner and maintenance window: PENDING.
- Retention baseline: uploads after processing / within 24 hours; reports 30 days; AI usage metadata 90 days; local backups 14 days.
- Approved historical files and independently verified KPI results: PENDING.
- Final scope approval and date: PENDING.

The generated 20,117-row workbook is fictional. It is not proof of correct treatment of a real client's business data.
