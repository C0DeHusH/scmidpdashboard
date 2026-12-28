# SCM IDP Control Tower v2.56.5 — Direct access edition

This edition completely removes the in-app sign-in requirement, credentials, role restrictions and user-access control panel. All workspaces and operational actions are immediately available. No SCM_SECRET_KEY, SCM_SESSION_SECRET or staff password variables are required; any old login settings are ignored.

**Security:** anyone who can reach the deployed application can read and modify its data, including allocations and delivery updates. Use a restricted company network or hosting-level access control. Do not publish sensitive operational data on an unrestricted public URL.

## Dashboard charts

Upload the complete static/vendor folder with the rest of this package. It includes Chart.js 4.4.7 and precompiled Tailwind CSS 3.4.17. Both workspaces use these local files. Google Fonts are optional. If the chart script is unavailable, the executive dashboard displays KPI values as text and retains the stock status table.

## GitHub / Vercel upgrade

1. Back up the existing private operational storage, including allocation history, before upgrading. Do not commit private data or credentials.
2. Extract the ZIP. Upload the contents at the repository root, retaining app.py, requirements.txt, the dashboard, templates, static and data folders, and other deployment files. Use a clean private repository or clean branch if possible. Uploading via GitHub replaces matching files but does not delete obsolete files.
3. If upgrading the existing repository, remove obsolete authentication code: dashboard/access.py, dashboard/accounts.py, dashboard/workspaces.py, templates/_access.html, static/js/roles.js, static/js/allocation-only.js, static/css/roles.css, configure_roles.py and verify_install.py. Remove old examples and bundled example files. Keep your runtime storage and backups separately.
4. Redeploy the Python application on Vercel. The app does not require or read the previous login environment variables; you may remove them from the project after confirming the new version works. Preserve data storage settings and Blob credentials if in use.
5. Check /health for version 2.56.5 and open the root dashboard URL. No sign-in is required. Keep the deployment restricted to authorized colleagues outside the app.
6. On a fresh installation, import your current private consolidated workbook through Data Operations > Data Import, or start with the blank allocation template. Ensure outputs and records are backed up.

The ZIP contains no sample operational data, databases, runtime uploads or saved passwords. Existing records in persistent storage are not intentionally erased by this release. Vercel runtime filesystem storage is temporary and not guaranteed across deployments or separate instances. A configured durable storage backend or a persistent Python host is recommended for shared use. GitHub Pages cannot run the Flask app.

## Local or persistent Python host

Run run_windows.bat on Windows, or install and start manually using Python 3.11/3.12:

```sh
python -m pip install -r requirements.txt
gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 180
```

For Render, the included render.yaml blueprint defines a single instance and persistent disk; review hosting charges before provisioning. Set SCM_DATA_DIR to the same writable persistent storage directory during upgrades. Local run_windows.bat opens the application without credential setup.

## Reading the aging report

Choose Branch age for time since creation at the branch or Company age for time since incoming receipt. The four age ranges are mutually exclusive. The 91+ total includes all three older bands. Select a band to open the filtered unit list or select a branch to review its inventory. Branch rankings use quantities aged 91 days or more. The percentage uses each branch’s total. Download analysis opens the management workbook on Executive Summary. The existing unit export preserves the source layout.

## Workspace access

All five workspaces open directly: Executive Dashboard, Management Order Plan, Branch Request Simulator, Motorcycle Aging and Allocation. Anyone who can reach the site can view, edit, import, export and reset data. There are no in-app staff accounts or role restrictions. New delivery log entries identify the access mode as Direct access rather than an individual user. Keep the app on a trusted network or behind external access restrictions.

Open Columns above either table. Check a field to show it or clear it to hide it. Select all controls the entire list. Each table remembers its own choices in this browser. Hidden fields keep their values and remain in exports. Missing required delivery fields reappear when you try to save.

## Revising active allocations

Use Edit next to a model in the active week or in the worksheet, including in maximized view. Partial and delivered lines retain all delivery activity. Enter a positive total at least equal to the units already delivered. Increasing a completed allocation reopens its balance. A reduced carryover counts only the retained units as carried in. The original carryover and prior archive are preserved. Delivery updates are merged on save. A competing plan edit or week change requires a reload.

## Delivery dates and line actions

You must enter a nonblank STS No. and a valid Delivery Date on each changed line, including note-only changes. Saving a batch with a missing STS No. or date focuses the first incomplete field and leaves all changes unsaved. Previously saved and archived records remain unchanged.

In Edit allocations, use Add or Edit in the Actions column to change a single line. Accept changes saves that allocation immediately. Cancel discards changes made inside the dialog. Save Plan still commits the entire draft. Delete asks for confirmation. A deleted allocation may still appear as an unallocated catalog suggestion. Carried lines and lines with delivery activity are protected from deletion. Archived weeks remain read-only.

The expanded and collapsed sidebars show workspace navigation and data operations without account controls.

## Source locations

Select a warehouse in Edit allocations or in column H of Download Template. Allocation Date stays in G. The built-in choices are GREATWALL and GENSAN. Blank sources appear as Unassigned. For additional warehouses, set SCM_EXTRA_SOURCES to comma-separated names in the server .env, restart the service and download a fresh template. Existing historical names remain visible. The standard planning template accepts a separate line for each source supplying a branch and model. The weekly dashboard shows delivered and allocated units for each source in the current filter selection. Weekly exports retain the recorded names.

## Maximized tables and allocation dates

Choose Maximize table on the weekly monitoring grid or allocation worksheet. Show filters reveals the filters in the expanded view. Restore table or Escape returns to the same table. Scroll horizontally for additional columns. The first column and headings stay visible.

Download Template includes Allocation Date in column G. Use an Excel date, YYYY-MM-DD or MM/DD/YYYY. Older files without this column still work. A draft export includes the original date. Pending quantities retain their original date in the next week. For incremental imports, a different date on an already dated branch/model allocation creates a separate line.

## Distribution monitoring and weekly sheets

The monitoring grid follows the supplied distribution layout from Model through Branch Comment. Use horizontal scrolling for all 18 fields plus the delivery log. The model stays visible. The weekly view shows Monday through Saturday. The following week starts seven calendar days later. Lead time uses the difference between delivery and allocation dates in calendar days. Missing dates leave lead time blank. Reversed dates display Check dates.

For an empty system only, choose Load existing distribution sheet. This imports the active worksheet directly into saved records, including existing actual transfers and STS details. A name such as DISTRIBUTION 01-05 TO 10 2026 sets the starting Monday. A sheet with an unrecognized date label defaults to the active week. Review the file before confirming. The example workbook is not preloaded.

For ongoing weeks use Edit allocations and Import Allocation. The original planning format and the sample distribution layout are accepted. For distribution files, Add appends separate new rows, including repeated models and destinations. Import only incremental lines. Record actual delivery fields separately after setup. Enter source and allocation date in the planning worksheet. You can enter actual transfer quantities, STS references, delivery dates, branch comments and notes. Delivery status follows units transferred.

Download weekly sheets exports all archived weeks and the saved active week in one Excel file. Close each week manually. Only pending quantities roll forward, with original source and allocation date. STS and delivery dates remain with the closed week. The new sheet has the same columns. Download draft provides the simpler planning report.

## Weekly workflow

1. Open Allocation to view, filter, and update the current week or view historical allocations.
2. Open Allocation, select a Monday when starting a new plan, enter total units and save. Dashboard imports, exports and management edits are also available. Existing dated plans retain their start day. Undated plans default to the current Monday. Legacy quantities start as pending because the earlier version had no delivery records.
3. Add new units to draft adds each imported quantity to the corresponding existing line. Use this option for incremental quantities only. Replace with full totals expects the complete plan including carried and delivered lines. Check the draft before saving. Reimporting an incremental file adds its units again.
4. Enter the cumulative number delivered this week for each line and select Save delivery updates. For eight allocated and three delivered, enter 3. After two additional deliveries, enter 5. The system calculates Pending, Partial or Delivered. Explain decreases in the delivery note. The dashboard shows saved figures until the updates are committed.
5. Confirm all delivery updates are saved, refresh the plan, then select Close week & carry forward pending units. This action closes the entire week including filtered-out rows. Closing is manual and irreversible in the dashboard. It creates the following seven-day period and carries only remaining units. A line with 8 allocated and 3 delivered carries 5 units and begins with 0 delivered. Adding 2 new units gives a total of 7. Completed lines remain in history.
6. Use Allocation period to select an archived snapshot. Filter by branch, area, status or search. Fulfillment equals delivered divided by total allocated in the filtered view. The worksheet Excel download represents planned quantities. Use the weekly screen for delivery history.
7. Refresh before editing when other staff have made updates. Conflicting saves are rejected. Record any unsaved changes before reloading. This tool does not post stock movements to Odoo.

## Data and hosting

Active allocations and immutable weekly snapshots share branch_allocation_plan.json in SCM_DATA_DIR. Include this file in routine backups. Clear Data removes the active plan, imports, planning edits and aging data. Weekly archives survive. Ordinary workbook refreshes preserve the weekly plan.

Use HTTPS with external access controls when deployed on a shared host. Application-level identity and role permissions are no longer available. Check /health for version 2.56.5.
