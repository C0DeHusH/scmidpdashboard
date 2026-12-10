# SCM IDP Dashboard v2.49.8 — Complete application authentication removal

## Scope and implementation
Based on the supplied v2.49.7 AUTH_DOI_FIX archive. This release does not simulate an authenticated account or silently log users in; the application authentication subsystem is removed.

- `app.py`: removed session signing, credential validation, login/logout/session routes, role checks, session CSRF tokens and protected-route decorators. Bootstrap and health no longer expose application roles. Direct `/api/clear-data` is added; the existing typed CLEAR DATA confirmation and cross-site browser mutation guard remain. Older operational `/admin/` URLs are retained only as compatibility aliases or retired Delivery endpoints; these do not impose authentication.
- `dashboard/auth.py`, `templates/login.html`: deleted. `dashboard/aging/routes.py`: removed role checks and session-based flash messages. Old Aging import links still redirect to the unified import dialog.
- `templates/index.html`, `templates/aging/base.html`, `_unified_import_modal.html`: removed access cards, Guest/Admin indicators, login/logout controls and conditional visibility of data operations. Clear Data is available from both workspaces.
- `static/js/dashboard-app.js`, `aging-shell.js`, `unified-import.js`, `static/aging/js/app.js`: removed session verification and re-login redirects, credential-specific request options and role-dependent event bindings. Updated asset version parameters on modified scripts and styles.
- `dashboard/metrics.py`: bootstrap no longer depends on a role; its cache no longer varies by access mode.
- `setup_windows.ps1`, `render.yaml`, `README.md`, `VERCEL_DEPLOYMENT.md`: credential-free application setup and deployment guidance. Existing `.env` is preserved. Cloud storage service credentials are unchanged and are not user authentication.

## Responsiveness
Management and Branch Request Simulator data are loaded on demand, when their tab is first opened, rather than requesting both during every Executive Dashboard startup. In-flight requests are shared, successfully loaded views are retained, failed Management loading clears its busy state, and a later visit can retry initial failures. Card animation layout reads are batched; repeated PHP currency formatting reuses a single formatter. No measured browser speedup is claimed.

## Retained behavior
- Prior full-precision Projected New DOI calculation, sales fallback, whole-day rounding, and N/A for non-positive demand.
- Unified import validation, export functions, management edits, and Motorcycle Aging.
- Delivery Plan remains retired. No changes to bundled operational workbook, database, saved state or sample files; byte-for-byte comparison against input archive confirmed this.

## Verification
- 49 tests discovered, 46 passed, 3 skipped because Flask/python-dotenv were unavailable in the execution environment.
- Python compilation, all application JavaScript syntax checks, and Jinja template parsing/rendering checks passed. Rendered main and Aging shells contain the direct Clear Data controls and no login/logout or role badges.
- Workbook-wide Branch Request regression tests, Python/JavaScript DOI parity and Excel export validation passed.
- Live Flask HTTP integration tests (direct import and save, direct reset and DOI export) are included but were not run. Live browser behavior, actual performance and cloud deployment remain unverified.

## Deployment and security
This build is intended only for a trusted private network or local workstation. Anyone who can reach it can view, replace, export, modify and delete shared operational data. Typed confirmation is not authorization. Do not expose it on a public URL. If hosting-provider access protection displays a separate sign-in page, that is outside this application; changing application source will not remove it.

Back up current operational data and deployment configuration. Replace the source tree, including deleting obsolete `dashboard/auth.py` and `templates/login.html`; preserve current operational state rather than overwriting it with the packaged baseline. Start locally with `run_windows.bat` or redeploy the updated source, and check `/health` for version `2.49.8`. Hard-refresh once to avoid stale assets. No application credentials are needed. Verify the three integration tests and normal workflow before relying on the release in production.
