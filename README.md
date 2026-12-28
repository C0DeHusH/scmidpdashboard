# SCM IDP Control Tower v2.55.1

## Workspace access

Sign in as Admin and choose User Access → Workspace visibility. Set Show or Hide for each Guest and Warehouse tab and select Save workspace access. These settings apply to everyone in each role. Guest includes anyone who can open the site without signing in. Initially both roles see only Allocation. Admin always sees every tab. A role with all tabs hidden can still sign in. Changes take effect on the next request. Refresh open pages to update the sidebar.

Showing a workspace grants viewing and filtering. Only Warehouse can record deliveries, and only while Allocation is enabled. Only Admin can edit plans, manage users or export reports. Current Allocations shows the open week. Allocation History contains closed weeks.

Open Columns above either table. Check a field to show it or clear it to hide it. Select all controls the entire list. Each table remembers its own choices in this browser. Hidden fields keep their values and remain in exports. Missing required delivery fields reappear when you try to save.

## Revising active allocations

Admin can use Edit next to a model in the active week or in the worksheet, including in maximized view. Partial and delivered lines retain all Warehouse activity. Enter a positive total at least equal to the units already delivered. Increasing a completed allocation reopens its balance. A reduced carryover counts only the retained units as carried in. The original carryover and prior archive are preserved. Warehouse updates are merged on save. A competing plan edit or week change requires a reload.

## Delivery dates and line actions

Warehouse must enter a nonblank STS No. and a valid Delivery Date on each changed line, including note-only changes. Saving a batch with a missing STS No. or date focuses the first incomplete field and leaves all changes unsaved. Previously saved and archived records remain unchanged.

In Edit allocations, use Add or Edit in the Actions column to change a single line. Accept changes saves that allocation immediately. Cancel discards changes made inside the dialog. Save Plan still commits the entire draft. Delete asks for confirmation. A deleted allocation may still appear as an unallocated catalog suggestion. Carried lines and lines with delivery activity are protected from deletion. Archived weeks remain read-only.

The expanded sidebar shows the account name, role and labeled actions. The collapsed sidebar shows an avatar and icon buttons with tooltips. Select Sign in, enter the username and password and use Show or Hide as needed. Admin can manage user access in either sidebar view.

## Source locations

Select a warehouse in Edit allocations or in column H of Download Template. Allocation Date stays in G. The built-in choices are GREATWALL and GENSAN. Blank sources appear as Unassigned. For additional warehouses, set SCM_EXTRA_SOURCES to comma-separated names in the server .env, restart the service and download a fresh template. Existing historical names remain visible. The standard planning template accepts a separate line for each source supplying a branch and model. The weekly dashboard shows delivered and allocated units for each source in the current filter selection. Weekly exports retain the recorded names.

## Maximized tables and allocation dates

Choose Maximize table on the weekly monitoring grid or Admin worksheet. Show filters reveals the filters in the expanded view. Restore table or Escape returns to the same table. Scroll horizontally for additional columns. The first column and headings stay visible.

Download Template includes Allocation Date in column G. Use an Excel date, YYYY-MM-DD or MM/DD/YYYY. Older files without this column still work. A draft export includes the original date. Pending quantities retain their original date in the next week. For incremental imports, a different date on an already dated branch/model allocation creates a separate line.

## Upgrade and sign in

Back up the operational uploads folder and .env. Extract this release into a new folder. When upgrading, copy the previous operational uploads directory and .env into the new installation, replacing the bundled example state. If SCM_DATA_DIR already points to an external persistent directory, keep that setting. Only run one version against that directory at a time.

On Windows, run run_windows.bat. Initial setup prompts the server operator for distinct Admin and Warehouse passwords (6–256 characters). Typing is hidden. The dashboard opens in Guest mode. Select Sign in in the sidebar to use staff controls. Sign out on shared computers. For a password reset, stop the app, run .venv\\Scripts\\python.exe configure_roles.py from the project folder and restart.

On other systems install requirements.txt, run python configure_roles.py and then python app.py. Keep .scm_roles.json private. No preset staff passwords are shipped. Staff sessions expire after eight hours or a process restart. The initial account names are admin and warehouse. Existing v2.55.1 passwords continue to work. Choose Sign in and enter the username and password.

## Admin user access

Choose User Access in the sidebar to create an account, assign Guest, Warehouse or Admin, disable or reactivate a user, or set a new password. Leave the password blank when updating access only. A different administrator must change your own role or disable your account. Updated accounts are signed out of other sessions. Disabling an account still allows public Guest viewing. New Warehouse entries include the username in the delivery log.

Back up .scm_workspaces.json, .scm_users.json and .scm_roles.json in the data directory. Only the server operator should have file access. Running configure_roles.py resets the two original accounts and preserves other named users. Environment-provided passwords are managed on the server.

## Distribution monitoring and weekly sheets

The monitoring grid follows the supplied distribution layout from Model through Branch Comment. Use horizontal scrolling for all 18 fields plus the delivery log. The model stays visible. The weekly view shows Monday through Saturday. The following week starts seven calendar days later. Lead time uses the difference between delivery and allocation dates in calendar days. Missing dates leave lead time blank. Reversed dates display Check dates.

For an empty system only, Admin can choose Load existing distribution sheet. This imports the active worksheet directly into saved records, including existing actual transfers and STS details. A name such as DISTRIBUTION 01-05 TO 10 2026 sets the starting Monday. A sheet with an unrecognized date label defaults to the active week. Review the file before confirming. The example workbook is not preloaded.

For ongoing weeks use Edit allocations and Import Allocation. The original planning format and the sample distribution layout are accepted. For distribution files, Add appends separate new rows, including repeated models and destinations. Import only incremental lines. Actual delivery fields are reserved for Warehouse after setup. Enter source and allocation date in the planning worksheet. Warehouse can enter actual transfer quantities, STS references, delivery dates, branch comments and notes. Delivery status follows units transferred.

Download weekly sheets exports all archived weeks and the saved active week in one Excel file. Admin closes each week manually. Only pending quantities roll forward, with original source and allocation date. STS and delivery dates remain with the closed week. The new sheet has the same columns. Download draft provides the simpler planning report.

## Weekly workflow

1. Guest can view and filter the current and historical allocations. Guests cannot save, upload, clear or download system exports.
2. Admin opens Allocation, selects a Monday when starting a new plan, enters total units and saves. Admin also handles dashboard imports, exports and management edits. Existing dated plans retain their start day. Undated plans default to the current Monday. Legacy quantities start as pending because the earlier version had no delivery records.
3. Add new units to draft adds each imported quantity to the corresponding existing line. Use this option for incremental quantities only. Replace with full totals expects the complete plan including carried and delivered lines. Check the draft before saving. Reimporting an incremental file adds its units again.
4. Warehouse enters the cumulative number delivered this week for each line and selects Save delivery updates. For eight allocated and three delivered, enter 3. After two additional deliveries, enter 5. The system calculates Pending, Partial or Delivered. Explain decreases in the delivery note. The dashboard shows saved figures until the updates are committed.
5. Admin confirms all delivery updates are saved, refreshes the plan, then selects Close week & carry forward pending units. This action closes the entire week including filtered-out rows. Closing is manual and irreversible in the dashboard. It creates the following seven-day period and carries only remaining units. A line with 8 allocated and 3 delivered carries 5 units and begins with 0 delivered. Adding 2 new units gives a total of 7. Completed lines remain in history.
6. Use Allocation period to select an archived snapshot. Filter by branch, area, status or search. Fulfillment equals delivered divided by total allocated in the filtered view. The worksheet Excel download represents planned quantities. Use the weekly screen for delivery history.
7. Refresh before editing when other staff have made updates. Conflicting saves are rejected. Record any unsaved changes before reloading. This tool does not post stock movements to Odoo.

## Data and hosting

Active allocations and immutable weekly snapshots share branch_allocation_plan.json in SCM_DATA_DIR. Include this file in routine backups. Admin Clear Data removes the active plan, imports, planning edits and aging data. Weekly archives and role credentials survive. Ordinary workbook refreshes preserve the weekly plan.

Use a trusted internal network. Anyone who can reach the app can view every workspace enabled for Guest. Use HTTPS and SCM_SECURE_COOKIE=1 for shared HTTPS deployments. Use one server instance with one worker and a persistent writable data folder. Render settings in render.yaml follow this model. Check /health for version 2.55.1.

The AUDIT files describe older releases. Run python -m unittest discover -s tests to verify the current version.
