# Version 2.49.7 — Admin authentication and Branch Request DOI corrections

- Direct operational access is preserved from v2.49.6. Clear All Data remains Admin-only; Delivery Plan remains retired. Use upstream access protection or a trusted company network because imports, planning changes and exports are intentionally available to guests.
- Admin sign-in requires `SCM_ADMIN_PASSWORD`; the former `admin123` fallback is disabled. Vercel also requires a dedicated random `SCM_SECRET_KEY` of at least 32 characters. Existing signed-in sessions require one fresh login after upgrade. Local first-time setup generates the credentials when requested; existing deployments should update `.env` or environment variables without deleting data.
- Login and logout use session-bound CSRF protection; protected Admin writes require `X-CSRF-Token`. Unsafe cross-site browser requests are rejected. Session checks are shared with Motorcycle Aging. Failed logins are throttled per process (8 attempts in 60 seconds); production deployments should also use distributed upstream throttling.
- Branch Request calculations use full imported ADS precision and consistent ceiling rounding for preview, request list, Excel and print. When imported ADS is invalid or non-positive but 90-day unit sales are positive, ADS is estimated as sales / 90 and the UI labels it. Zero-sales models display N/A rather than a fictitious number of days. Request quantity must be a positive whole unit count when added/exported.
- See `AUDIT_v2.49.7.md` for workbook findings, file-level changes and verification limitations.

# Version 2.49.6 — Direct operational access

- All active tabs can be used without an Admin session. Branch Request Simulator: add/remove requests, select output branch, and export Excel (existing print endpoint also open). Management Order Plan: edit desktop/mobile planning fields, save shared plans, export Excel (existing print endpoint also open). Executive deck export and legacy Aging import links are also open. Unified Import remains open.
- Clear All Data remains Admin-only; the retired Delivery Plan remains disabled. Existing `/admin/` operational routes are retained as compatibility aliases of the new `/api/` routes. Guest access does not grant Admin status.
- **Security:** Anyone able to access the application can import shared data, change shared planning values (including costs, quantities and remarks), and export operational reports. Use a trusted company network, VPN or upstream authentication. Cross-site browser checks on import and plan save are not authentication.
- Existing workbook, Aging database, calculations and deployment storage behavior are retained.

# Version 2.49.5 — Direct consolidated workbook import

- Data Import is available immediately on the main dashboard and Motorcycle Aging, without an Admin login. Select the `.xlsx` workbook and click Import All Data.
- The December 7, 2026 workbook (`MC Dashbord IMPORT(8).xlsx`) is included as the bundled baseline and initial saved import; the Aging seed is synchronized to that workbook. The existing five-sheet import contract is unchanged. Source dates are retained: Raw/Reorder titles show December 7, 2026; KPI series end November 30, 2026; Aging auto-detects November 21, 2026 from the latest incoming/created date.
- Import validation, rollback, and optional cloud persistence remain in place. A successful import replaces the shared data and resets saved Management planning edits, as in earlier versions. Existing remote cloud data may take precedence on deployment; use Data Import to refresh it.
- In v2.49.5 Admin access was still required for Clear Data, protected exports and planning changes (superseded by v2.49.6). **Security:** Anyone who can reach this application can replace the shared data through Data Import. Deploy behind a trusted internal network, VPN or upstream access protection; the browser cross-site check is not authentication.

# Version 2.49.4 — Management model multi-select

Search and select multiple model names, remove selected chips individually, or clear/reset filters. Model selections are combined with OR; Brand, Class and Stock Status remain independent AND filters. Excel and print output retain the selected scope.

# Version 2.49.3 — Management search and field alignment

- Management Model uses one editable searchable dropdown with clearly separated brand, class, 3-month sales and two-decimal ADS metadata. Keyboard highlight persists across unchanged asynchronous results.
- Responsive aligned filter grid, minimum-width scrollable desktop table, matching mobile card fields and consistent remarks/total ordering with Excel.
- Desktop and mobile planning inputs stay synchronized; export is disabled while filters load to avoid stale rows. Existing import fields, calculations and saved data are preserved.

# Version 2.49.2 — Class, average daily sales and single searchable Model field

- Management Order Plan includes dedicated Class and Avg. Daily Sale (Qty) columns, including each brand worksheet.
- Branch Request Simulator displays average daily sales in the model snapshot and request preview and Excel export. ADS is displayed to two decimals without rounding the source values used for calculations.
- Both Model selectors now combine text search and dropdown selection in one keyboard-accessible field.

# Version 2.49.1 — Management Order Plan sales column

- Added a dedicated read-only `3Mo Sales Qty Total` column after Model in the Management Order Plan, using the exact imported sales field. Every brand worksheet in the Excel export includes the same numeric column. Unknown quantities remain blank in Excel and display a dash on screen. Print layout, totals and column references are aligned with the new column.

# Version 2.49.0 — Dashboard improvements

- Retired the Delivery Plan workspace and navigation (including Motorcycle Aging navigation). Legacy delivery endpoints are disabled; existing delivery files are retained for archival purposes. The existing Clear All User Data action still clears archived delivery data as explicitly described in its confirmation dialog.
- Branch Request Simulator: type to narrow the native model dropdown, select a model, and view the imported Class and 3 Months Sales (Qty). The preview and Excel download include the same sales quantity. Export resolves the selected model and brand against the active workbook.
- Area Performance: click an area ranking row to see every branch, its A/B/C stock-out percentages and underlying model records. Filter by branch, class, stock-out status, or model/brand text. Counts use the same recorded-stock-status denominator as the original area ranking.
- Management Order Plan: search by model or choose the native dropdown; each option displays model, brand, class, and 3-month sales quantity. The order table and mobile cards show the same sales reference.
- Sales quantity is imported directly from `3Mo Sales Qty Total` in the Raw (branch requests) or Reorder/Management (order planning) sheet. Missing values remain blank/unknown, not estimated from ADS. Existing input workbook format and saved planning data are retained.
- Validation: 37 core smoke tests passed, Python compilation and JavaScript syntax checks passed. Browser navigation was blocked by the execution environment, so full browser integration and live deployment still require a local check.

# SCM Inventory & Distribution Planning Control Tower — v2.48.6




## v2.48.6 Request + Management Filter Refinement

- Branch Request Status Report Excel now shows **Report Generated** as date only and no longer includes Reviewed / Approved signature fields.
- Management Order Plan Brand filtering now limits the searchable Model list to models under the selected Brand.
- Request Builder now includes Brand filtering and a type-to-search Model field.
- Removed the Management **Print Plan** and Branch Request **Print Request** buttons; Excel download remains available.

## v2.48.4 Aging Export Source-Format Fix

- Aging export controls are centralized in a dedicated Data Export strip; Live Filters and Unit-Level Traceability no longer contain duplicate Excel/CSV buttons.
- Unit Trace Excel export now captures the live Area, Branch, Model / Standard Description, unit aging band, unit search and sort values at click time.
- Filtered Excel exports open directly on the Unit Detail sheet and include Description, Color, Barcode and an Aging Action field.
- The full Export Aging Excel workbook keeps all management sheets while exporting the complete filtered Unit Detail dataset (not only the 250 visible rows).

## v2.48.2 Print Format Parity

Branch Request and Management Order Plan direct-print reports now mirror the Excel report geometry and styling. Branch Request print uses date-only report metadata and excludes the removed signature block. Management print uses the same Brand grouping, columns, totals, and portrait fit-to-width layout as the Excel workbook.

## v2.48.2 Direct Print + Branch Output Selection

Branch Request Simulator and Management Order Plan now provide both **Download Excel** and **Direct Print**. Direct Print is generated from the same server-validated business rows used by the Excel exporter, but returns a print-ready HTML document instead of creating or downloading a workbook. Branch Request queues can contain multiple branches; the user selects the exact Output Branch before Download or Print. The printed Branch Request intentionally omits Prepared / Reviewed By, Approved By, signature Date, storage notices, and request-line counters.

## v2.47.6 Component-Level Filter Refresh

Filtering is now a non-navigation interaction across the control tower. The main SCM dashboard already updated its Area, Branch, Status, Management, Reorder, Simulator and Delivery sections in place; v2.47.6 brings Motorcycle Aging to the same standard. Global Aging filters refresh only the affected Aging summary/cards/charts/tables, while Unit-Level Traceability refreshes only its own card and table. Requests are cancellable, stale responses cannot overwrite newer filter choices, URL state is updated with `history.replaceState`, and scroll/focus are preserved.

## v2.47.5 Light-Mode Visibility + Trend Legend + Unit Filter Position

- Fixed Aging KPI card values and helper text that could disappear or become too faint in Light mode.
- Replaced the Chart.js KPI legend with a high-contrast dashboard legend that stays readable in both themes.
- Trend Direction now uses clear directional icons: ↗ upward, ↘ downward, → flat; Actual remains a solid blue line and Trend remains dashed.
- Unit-Level Traceability remembers the filter control's viewport position before a server-side filter refresh and restores it after the page reloads, so the user stays in the same working section instead of jumping upward.
- No inventory, KPI, Aging, Management, Branch Request or Delivery business rules were changed.

## v2.47.4 Theme Readability + Current YTD Date

- Strengthens text, table, modal, control, badge, sidebar and chart contrast in both Light and Dark themes.
- YTD charts keep prior periods as month-only labels while the newest imported point shows the actual day (for example `Sep 21`).
- Each YTD chart now displays `Latest data · September 21, 2026` using the exact newest imported period.
- The latest-point tooltip also shows the complete date.

## v2.47.3 Aging Export Data Reliability Fix

- Fixed a stale Area/Branch filter bug that could make **Area Intelligence**, **Model Intelligence**, and **Unit Detail** export with no rows even while the Aging dashboard visibly contained data.
- Dashboard, CSV, and Excel export now use one canonical filter-normalization path.
- Export links are generated from the **validated active filter scope**, never from raw browser query parameters.
- If an Area changes and an old Branch no longer belongs to it, the Branch is safely reset to **All Branches** before export.
- Invalid stale Area/Brand values are also normalized against the current Aging dataset.
- The Excel report now records **Dashboard Rows** and any automatic **Scope Repair** in Executive Summary → Applied Filters.
- Empty export sections now show a clear diagnostic message instead of appearing silently blank.


## v2.47.2 Motorcycle Aging Per-Area Intelligence + Export

The Motorcycle Aging workspace now uses an explicit risk-first workflow. Model-Level Intelligence defaults to **91+ Units · Highest → Lowest**, provides a visible Highest/Lowest direction control, sort-by selector, model search, quick views for Risk First / Capital Risk / Oldest First, live row ranking, exposure badges, and a compact percentage meter. Area and Branch rankings show their rank order clearly, while the unit table includes an age-band legend without adding back redundant Age Group/Age Detail columns.


### What changed in v2.47.2
- Added a dedicated **Area Intelligence** worksheet to the Aging Excel report.
- Per Area reporting now includes Units, Inventory Value, Average Age, 91+ Units, 91+ %, Aged Value, 180+ Units, 366+ Units, Oldest Unit, Branch Count and Exposure level.
- Area report is sorted Highest → Lowest by aging exposure and remains responsive to the active Aging filters.
- Unit Detail still carries the Area on every motorcycle row for traceability.

## Runtime foundation: Universal Import + Dynamic KPI Periods

v2.46.9 restores deployment-independent Unified Data Refresh behavior. A missing Vercel Blob store is no longer a normal import/save failure: Local and Render use writable filesystem state, while Vercel can operate with `/tmp` runtime fallback. Private Vercel Blob remains optional for durability across cold starts and redeployments.

The KPI engine is now period-column dynamic. Add the next YTD or Weekly period to the right of the existing periods and the dashboard will capture it automatically when the date/value cells are valid. Excel serial dates and common text/formula dates are supported. The supplied `MC Dashbord IMPORT(6).xlsx` is bundled as the baseline for this release.


### What changed in v2.47.1
- Added Unit-Level Traceability filters: exact-unit search, aging-band filter, and operational sort options.
- Added a professional multi-sheet Aging Excel export (Executive Summary, Model Intelligence, Unit Detail, Data Dictionary).
- Added a global Light/Dark contrast guard so text, controls, semantic colors, tables, charts, and Brilliant4 logos remain readable in either theme.
- Preserved v2.46.9 universal import behavior and dynamic YTD/Weekly KPI columns.

See `RELEASE_NOTES_v2.47.1.md` for this release and `VERCEL_DEPLOYMENT.md` for deployment guidance.

A unified local Flask control tower for:

- Executive SCM KPI monitoring
- Management Order Planning
- Branch Request simulation
- Weekly Delivery Planning and truck capacity control
- Motorcycle Aging Decision Intelligence

## v2.46 unified source architecture

```text
One Consolidated Excel Workbook
  ├─ Raw
  ├─ KPI_YTD_Input
  ├─ KPI_WEEKLY_Input
  ├─ Reorder / Management
  └─ Aging
          ↓
Waitress / Flask Control Tower
  ├─ Executive Dashboard
  ├─ Management Order Plan
  ├─ Branch Request Simulator
  ├─ Delivery Plan
  └─ Motorcycle Aging
```

There is **no Supabase requirement** and **no separate Aging import**.

### Local state

- Unified saved import: `uploads/active_import.xlsx`
- Management edits: `uploads/management_allocations.json`
- Delivery state: `uploads/delivery/`
- Motorcycle Aging runtime database: `uploads/aging/aging.db`
- Global cleared/no-data marker: `uploads/.scm_no_data`
- Generated exports are built on demand and downloaded; they are not archived by the app.

## Historical v2.46.7 Vercel import + persistence

Vercel deployments always use the system temporary area for workbook/SQLite processing, regardless of any stale `SCM_DATA_DIR` value left in project settings. Durable state remains in **Private Vercel Blob**. v2.46.7 supports both the current per-request Vercel OIDC model (`x-vercel-oidc-token` + `BLOB_STORE_ID`) and older `BLOB_READ_WRITE_TOKEN` connections. OIDC-only stores hydrate lazily on the first request, then the Unified Import verifies Blob write/read access before touching the active dashboard state.

See `VERCEL_DEPLOYMENT.md` before redeploying to Vercel.

## v2.45 highlights

- One **Data Import** dialog refreshes SCM + Reorder/Management + Motorcycle Aging together.
- Aging Area is automatically mapped from the Raw Branch/Area master when the Aging sheet does not contain Area.
- `M1`, `M2`, and `MUTI` Aging branch aliases are standardized to the Raw master.
- The supplied consolidated workbook is the shipped baseline and the Aging seed was regenerated from it.
- The old Aging-only import screen/reference workbook were removed.
- Import commit is rollback-protected: a failed module does not intentionally leave SCM and Aging on different sources.
- Navigation remains visually continuous when moving into Motorcycle Aging.
- New professional motion system: smooth workspace entry, sidebar feedback, modal transitions, loading progress, and restrained chart animation.
- Reduced-motion accessibility remains supported.

## Windows quick start

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1
run_windows.bat
```

See `SCM_LOCAL_SETUP_GUIDE.md` for the full setup and unified-import guide.


## v2.45 update

Sidebar actions are consolidated under **Data Operations**. The PowerPoint export now includes a report-ready flow with KPI trends, Area/Branch Class A-B-C Stock-Out summaries, Branch model action pages, Management Order intelligence and Aging Unit slides.

## GitHub + Render deployment

This repository includes a production `render.yaml` configured for Gunicorn, `/health`, and a persistent local-data disk. See `RENDER_DEPLOYMENT.md` before deploying. Because this no-Supabase edition stores runtime state locally, a Render persistent disk is required for durable imports and Aging/Delivery/Management state.


## v2.46.0 navigation reliability
Data Operations is now an in-sidebar accordion. Hover on desktop or tap/click on touch/keyboard expands Data Import, Export Deck, and Clear Data inside the sidebar. It never floats over workspace content. The Windows launcher also auto-installs missing Python dependencies.

## v2.46.0 verification

Run the dependency-free core smoke suite after code changes:

```bash
python -m unittest discover -s tests -v
```

For the detailed findings and intentionally deferred refactors, see `CODE_AUDIT_v2.46.0.md`.
## v2.46.3 Unified Data Refresh recovery

The consolidated workbook import now uses a staged transaction: workbook signature check → SCM/KPI/Management preflight → Aging preflight → full in-memory dashboard parse → rollback snapshot → Aging refresh → atomic workbook commit → publish. Core data is not replaced until validation and parsing complete. Unexpected server errors are returned as JSON with an import reference and are written to `uploads/logs/unified_import_errors.log` for local diagnostics. Worksheet names tolerate spaces/underscores/hyphens and Raw/Aging header rows can appear within the first eight rows.

See `RELEASE_NOTES_v2.46.3.md` for details.

## v2.46.2 Admin access reliability

The local Admin session no longer uses Flask's generic `session` cookie. The dashboard now uses `scm_idp_admin`, which prevents other local Flask applications from overwriting SCM authentication on the same hostname. A per-user signing key also survives version-folder upgrades, protected browser requests explicitly send same-origin credentials, and stale Admin pages redirect to `/login` instead of showing misleading authorization failures.

See `RELEASE_NOTES_v2.46.2.md` for the full fix.