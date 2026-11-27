> Historical boundary fixtures: this pack was created for 10 MB / 100,000 rows. The app now defaults to 50 MB / 500,000 rows, so cases 21 and 23 are within the new limits.

# Fictional client acceptance test pack

These are invented USD sales records, not real historical client files. They help rehearse the demo and test implementation behavior. Actual client acceptance still requires 3-5 real workbooks and independently approved business definitions.

## Which files to upload

The current app accepts .xlsx only. Upload files from xlsx/. CSV copies in csv/ are for inspection, future CSV support or external tools. They will currently be rejected by the upload form. Do not simply rename CSV to .xlsx. CSV cannot preserve sheet names, formatting or workbook corruption.

Start with xlsx/01_historical_01_valid.xlsx. Expected totals: revenue 430.00, cost 290.00, gross profit 140.00, margin 32.56%, units 95.00, average order value 107.50. Repeat with files 02-05 and compare EVERY metric with expected_results.csv. Blank expected optional values mean unavailable, not zero. All monetary inputs are fictional USD line totals. Set REPORT_CURRENCY=USD and restart before testing if your app uses another currency.

Read me sheets explain the input conventions. Blue cells are editable. Altering a fixture invalidates its supplied expected results. expected_results.csv contains frozen oracle results; it is not an input workbook.

## Cases

| Files | Purpose | Expected behavior |
|---|---|---|
| 01-05 historical | Five independent known-result datasets | Pass; reconcile all KPIs |
| 06 empty sheet | Headers without records | Reject clearly |
| 07 missing cost | Required column absent | Reject clearly |
| 08 extra columns | Region/channel added | Pass; ignore extras |
| 09 wrong date | Invalid date string | Reject clearly |
| 10 duplicates | One exact duplicate | Retain it and warn; totals include duplicate |
| 11 negative returns | Signed return and loss-making product | Pass; negative-profit product flagged |
| 12 blank cost | Required numeric cell empty | Reject clearly |
| 13 French headers | Different header language | Reject with current profile; translation is not automatic |
| 14 wrong sheet | Data sheet named Ventes | Reject; CSV counterpart cannot reproduce this condition |
| 15 text number | Words in revenue | Reject clearly |
| 16 zero revenue | Zero revenue, nonzero cost | Pass; margin unavailable |
| 17 no optional fields | No Quantity / Order ID | Pass; units and AOV unavailable |
| 18 monthly drop | Complete fictional February/March | See threshold note below |
| 19 load batch 1-4 | Four valid workbooks | Four independent queued reports |
| 20 large 100000 rows | Supported upper row limit | Pass; revenue 1,000,000.00, cost 600,000.00, profit 400,000.00 |
| 21 100001 rows | Exceeds row limit | Reject clearly |
| 22 corrupted file | Intentionally broken Excel archive | Reject as unreadable; Excel itself cannot open it |
| 23 over 10 MB | Valid workbook padded past upload limit | Reject at upload before parsing |

## Threshold behavior and limits

File 18 has February revenue 600 and March revenue 320: a 46.67% decline. With the CURRENT default profile, comparisons are unavailable because complete_months is empty. This is intentional.

monthly_comparison_profile.json is an optional test configuration, not an upload file. In an isolated test copy, use it as config/sales.json BEFORE submitting file 18; the March decline should be flagged. The generator separately verifies this behavior without changing the app configuration.

The implemented threshold concerns month-over-month TOTAL revenue. Product revenue dropping more than 20% WEEK over WEEK is not implemented. Do not claim this case passes until that capability is specified and built. French column mapping and report-language selection are likewise not automatic.

## Tests that need more than a spreadsheet

- AI failure: use valid file 01 in an isolated test environment with a deliberately invalid Groq credential. Calculations should remain available with an AI-unavailable notice. Never change production credentials for a demo failure test.
- Gmail failure: use valid file 01 with isolated invalid/revoked OAuth credentials, or mocked provider failures. The report must remain available with not_configured, needs_reconnect, failed or uncertain according to the failure. No automatic resend on uncertainty. Default Gmail delivery uses OAuth API; SMTP applies only to the optional App Password mode.
- Email rendering: run file 01 with authorized Gmail and Outlook test recipients, one at a time. Check inbox, spam, desktop and mobile. Record actual arrival; accepted is not delivered. Do not use malformed files to test successful delivery.
- Queue load: open four tabs and submit each 19_load_batch file once, quickly. One worker processes jobs sequentially. Verify four distinct report IDs, correct per-file totals, and no duplicated email per submission. The form accepts one workbook at a time.
- Worker restart: interrupt analysis in an isolated environment, restart and check recovery. During an ambiguous send, expect uncertain status and manual reconciliation.
- VPS reboot: needs a deployed VPS and configured process supervision. Reboot, sign in again and verify the web service, worker, database and queued-job recovery. The local run.ps1 script alone does not install boot-time services.

## Acceptance evidence

Use acceptance_log.csv to record expected versus actual metrics, pass/fail, report ID, inbox checks, timestamps and evidence. verification.json records only the local parser/metric checks performed while generating this pack. It is not proof of live AI, email, queue concurrency or VPS reboot success.

Use client_intake.csv to collect the client's real schema, formulas, recipients, language, cadence, sensitivity and retention rules. Never enter passwords, OAuth secrets or API keys in that sheet.

## One-hour handover rehearsal

- 0-10 min: explain input requirements and which figures Python calculates.
- 10-25 min: upload a valid file and reconcile totals together.
- 25-35 min: upload missing-column file 07, explain the error and show corrected file 01.
- 35-45 min: review AI limitations, delivery status and recovery steps.
- 45-55 min: let the operator upload and inspect a report independently.
- 55-60 min: review support contacts, retention, access and outstanding acceptance items.

Final acceptance must use approved client data, not just these fictional fixtures.
