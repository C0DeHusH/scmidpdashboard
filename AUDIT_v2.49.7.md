# SCM IDP Dashboard v2.49.7 — Authentication and Branch Request DOI audit

Source: scmidpdashboard-main_v2.49.6_DIRECT_OPERATIONS.zip, supplied by the user.

## Executive findings

The bundled Raw sheet and saved active import each contain 1,850 branch/model records. Both contain 1,172 records with positive imported average daily sales (ADS) and 678 records with zero sales and no positive ADS. The latter cannot have a finite days-of-inventory projection. No positive-sales records lacked positive ADS in these two supplied workbooks; the fallback is preventive for future imports. For a one-unit request, 786 of the positive-ADS records change from the old browser preview when full ADS precision and floating-point boundary handling are applied. Example: MUTI BATANGAS, SUZUKI RAIDER150 FI BLADE, inventory 0, 90-day sales 1, request 1: old preview 91 days, corrected 90 days.

## File-level review and remediation

| File | Audit / change |
|---|---|
| app.py | Reviewed login, logout, session handshake, admin guard, cloud session key readiness, cookie flags, guest operational aliases, clear-data route, cache headers and branch request outputs. Removed known default password and credential-derived Vercel signing keys; require dedicated key on Vercel. Added bounded failed-attempt throttling, CSRF validation, safe internal redirects, session version and cross-site mutation rejection. Corrected export/print calculation and invalid quantity/unknown model handling. |
| dashboard/auth.py | New shared Admin predicate, CSRF helpers and redirect validation. Main and Aging now agree on session validity. |
| dashboard/aging/routes.py | Uses shared Admin predicate; retired delivery routes and existing open aging endpoints retain their intended policy. |
| templates/login.html | Corrected access explanation and setup message; added CSRF and return URL fields; removed unnecessary executable Tailwind CDN script from login page. |
| templates/index.html, templates/aging/base.html | Logout tokens and versioned JavaScript asset URLs. |
| static/js/dashboard-app.js | Handles session check failures explicitly; sends CSRF on clear; only redirects on explicit reauthentication response; validates request quantity; uses one projected DOI function for preview and added request rows. |
| static/js/aging-shell.js | Removed unused duplicate session preflight; sends CSRF on clear and only redirects on explicit reauthentication response. |
| dashboard/metrics.py | Keeps raw ADS precision for simulator lookup, resolves invalid ADS using known 90-day sales where possible, marks source, and avoids sorting entire matching set. Other inventory KPI and Management Order calculations are unchanged. |
| dashboard/branch_request.py | Shared server-side demand resolution and projected DOI helper. |
| dashboard/xlsx_export.py | Reviewed Branch Request report writer; it already accepts whole numeric days and N/A strings, so no code changes required. |
| templates/_unified_import_modal.html, static/js/unified-import.js, static/aging/js/app.js | Reviewed operational access and import behavior; no additional login requirement introduced. |
| setup_windows.ps1, run_windows.bat, render.yaml, README.md, VERCEL_DEPLOYMENT.md | Updated setup policy, dependency check, hosted secure-cookie configuration and deployment instructions. |
| tests/test_auth_doi_regression.py | Added precision, missing ADS, zero sales, bundled workbook, Excel output, JS/Python parity, and isolated Flask HTTP regression tests. |

## Calculation policy

Projected New DOI = ceiling(max(0, inventory + requested units) / effective ADS). Use full imported positive ADS; if unavailable/non-positive and known positive 90-day sales exist, estimate ADS = 90-day sales / 90. The 90-day basis matches the supplied workbook's positive ADS values. This is an explicit fallback policy, not a claim that missing demand is known. No sales or unavailable demand yields N/A. Near-integer floating-point noise within 1e-9 days is treated as the integer to avoid a false extra day. Positive whole-unit requests only; server validates output independently of browser. Duplicate lines retain existing per-line projection behavior.

## Verification

- `python -m unittest discover -s tests -q`: 49 discovered; 46 passed, 3 skipped because Flask was unavailable (two existing HTTP tests and one new HTTP regression).
- `python -m compileall -q app.py dashboard tests`: passed.
- `node --check` for all static JavaScript files: passed.
- New workbook-wide test checks all 1,850 records; numeric Excel output verified for the example above. Browser math function executed in Node and compared with Python.
- Flask dependency installation was not available in this execution environment. Full login/logout and API integration, browser rendering, Vercel/Render production behavior and destructive clear-data success have not been live-tested. No end-to-end production deployment or performance benchmarking was performed.

## Upgrade instructions / residual risks

1. Back up your existing application and state (.env, uploads or configured SCM_DATA_DIR, cloud data). Do not overwrite live data with the bundled baseline if it is newer.
2. Use a strong SCM_ADMIN_PASSWORD (not the retired admin123 default), and on Vercel configure a dedicated random SCM_SECRET_KEY of at least 32 characters. Keep secrets outside the repository. Render should use HTTPS and SCM_COOKIE_SECURE=1; for local HTTP only use SCM_COOKIE_SECURE=0. Sign in again after upgrading because the session policy is versioned.
3. Install requirements.txt, run `python -m unittest discover -s tests -v`, then test login, logout, session expiry, protected clear-data access (use a disposable instance), simulator, Excel and print before deploying. Run `run_windows.bat` for Windows local use.
4. Direct operations are intentionally preserved per v2.49.6: guests can view/export reports, replace shared data and edit/save plans. This is not appropriate for an unrestricted public deployment. Restrict via company VPN/network or upstream access controls. CSRF checks are not authentication. Login throttling is process-local, not shared across Vercel instances or workers; configure upstream distributed rate limiting. Flask signed-cookie sessions are not server-side revocation tokens; logout clears the browser cookie, not copies of previously issued tokens. A dedicated identity provider is preferable for public or multi-user environments.

Bundled source data, example files and active saved state have been preserved. No live records were cleared or modified. This is a scoped code audit, not a complete penetration test or certification.
