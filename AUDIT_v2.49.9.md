# v2.49.9 Release Audit — Allocation

## Scope
- Added the Allocation workspace to both navigation shells, including direct URL `/?tab=allocation`.
- Added an editable branch/model planning worksheet using the existing raw SCM inventory records. Users can filter, enter whole-unit quantities, use imported Suggested Transfer references, view projected DoI, add remarks, and set an optional week-start date.
- Added draft-only import compatible with the original allocation sample/template; blank downloadable template and Excel export with area summary. Unknown branch/model lines are marked as unmatched instead of assigned invented stock data.
- Added independent JSON persistence, optimistic revision checks, existing cloud mirroring hooks and Clear Data integration. Legacy delivery endpoints and truck scheduling remain retired.
- No change to bundled workbook, aging database, archived delivery files, existing business formulas or no-login access model.

## Validation
- 52 Python tests passed (full existing/new suite).
- New tests cover the 206-line original allocation sample (3 unmatched), export/import round-trip, whole-quantity validation, duplicate rejection, projected DoI, formula-safe Excel text, HTTP import preview, save/load, stale revision rejection, cross-site mutation rejection, template/export workbook validity, and Clear Data reset.
- Python compile and JavaScript syntax validation passed.
- DOM smoke test passed with the actual baseline catalog and sample: quantity edit, save, reload, filters, import and unmatched indicators.
- Headless Chromium with the real local Flask app passed deep-link navigation, tab switching, quantity entry, persistence, Excel download, real multipart upload, unmatched filtering, and 390px mobile layout. No browser JavaScript errors; desktop and mobile screenshots were visually checked. Tailwind and Chart.js were supplied locally during the test rather than fetched from the CDN.

## Scope limitations and deployment
- Only one active plan is saved, optionally labeled by a week-start date; export previous plans to retain history.
- The plan is not an inventory reservation, physical stock transfer, supplier purchase order, or actual delivery tracker. Warehouse availability and execution must be verified by the distribution team.
- Existing private-network/no-login limitation remains. Cloud-backed durability still depends on existing deployment configuration. No live production deployment was performed.
- Back up your operational uploads and deployment configuration; replace the source files without overwriting the operational state directory with the bundled baseline. Run `run_windows.bat` locally or redeploy the updated files. Confirm `/health` reports `2.49.9`; hard refresh the browser.
