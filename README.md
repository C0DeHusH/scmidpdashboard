# SCM IDP Control Tower v2.63.0

## Passwords and account recovery

Every signed-in user can choose **Change password** in the sidebar, enter the current password and confirm a new one. For a forgotten password, another administrator can open **Accounts**, expand the username, enter and confirm the replacement under **Reset password**, and select **Reset password**. This preserves the role, enabled status and module access. Both operations sign the affected account out on all devices. The public guest view has no password.

## Allocation planning

The first column contains Add or Update. In the weekly table, Update appears below the model. Area and Branch have separate columns. The Area badge compares branch and area with Raw. When Raw lists one area for a branch, the worksheet uses it for blank areas, including models without branch history. The Model badge checks the model and brand at that branch independently. Check area or Check brand flags a discrepancy for review. A new branch or model can still receive allocations.

Open Allocation → Plan & import. The worksheet opens with all models and stock statuses. Choose a branch to include models found at other branches, even when the selected branch has no history. Use **+ Add New Model** to select a branch from the dropdown and enter a model. Select **+ Enter new branch** if the branch is missing. Brand and area can be inferred when unique. A missing branch/model match leaves sales, stock and DoI blank. Check spelling before saving.

**Merge matching rows** adds quantities within an upload and to an eligible draft line with the same branch, model, brand, warehouse, date and priority. Conflicting classes or areas stay separate. Distinct remarks are retained. Use **Keep separate** for different requests, including repeat orders. Historical initialization preserves each delivery record. Carried and delivery-tracked lines stay separate from additions. Replace is disabled for a week with tracked or carried lines.

**Add new units** is for incremental orders. Select one or more allocation files. The app checks for identical files and equivalent allocation rows, including renamed files or reordered rows. A repeat upload offers **Keep one copy**, **Merge quantities** or **Cancel**. Merge deliberately adds units again. Save Plan stores upload history for the current week. Older plans created before this release have no file history. The consolidated dashboard import separately warns and retains one copy when the active workbook is identical. Check the preview before accepting. Use **Replace with full totals** for a revised complete plan before deliveries start. Review the worksheet and select **Save Plan**.

Mark **★ Priority Allocation** in Add or Update, or use the Priority column in Excel or CSV. Blank means Normal. Priority lines appear first with a gold marker. Both grids offer a Priority only filter. Weekly rollover preserves the flag on pending units.

**Use Suggested Qty for Filtered Rows** takes positive Suggested Transfer values from the active Raw sheet and rounds up to whole units. For a direct workbook upload, the Allocation sheet is checked first, then Raw. If a quantity column is absent, positive Suggested Transfer values are used. Use the consolidated import to refresh the active inventory and sales metrics.

## Navigation and allocation import

Use **Go to** or Ctrl+K (Command+K on Mac) to search the modules and actions available to your account. Use the arrow keys and Enter to choose an item. Browser Back and Forward navigate between workspace tabs.

In Allocation, select Overview or Deliveries. Admins can also use Plan & import on the active week to download the template and load a draft. Select an Area to narrow the Branch options. The weekly table displays up to 50 rows per page. The six totals and warehouse progress cover every filtered row across pages. Save delivery updates before leaving.

Column I in the allocation import template is Area. Enter a destination area such as AREA III-A. A supplied value takes priority. A blank or missing column uses the matching SCM record when available. When editing existing lines, saved areas are retained if no replacement is provided. Excel and CSV imports recognize Area, Area Name and Branch Area. Allocation Date stays in G and Source Location stays in H.

## Test locally with sample data

On Windows, install Python 3.11 or newer with Python on PATH, extract the ZIP and double-click TEST_LOCAL.bat. The first run needs internet access to install dependencies. Keep the console open. The launcher opens a browser and prints the local URL and a fresh test password.

On macOS or Linux, use a Python virtual environment. Run `python -m pip install -r requirements.txt` and `python local_test.py` from the extracted folder.

The guest view opens first. Sign in as admin, staff or warehouse using the test password shown in the console. Try a delivery update as staff, then sign in as admin and delete the sample archive. The test contains four sample allocation lines and one archived week. For dashboard and Aging charts, import a compatible workbook as admin. The launcher uses a temporary directory and ignores cloud storage settings. Press Ctrl+C to stop. Restarting creates new sample data and a new password.

Use run_windows.bat instead for a persistent installation. Test passwords do not apply to that installation or to Vercel.

## Admin allocation controls

Download weekly sheets for a copy before deleting. Save or discard any pending edits first. Select an archived week in Allocation period to show Delete selected archive directly below the selector. Clear all allocations remains below the current weekly table.

- Select a past period and choose Delete selected archive. Enter the exact confirmation shown. Only the selected week and its delivery log are removed. Current carried quantities remain.
- Select Current and choose Clear all allocations. Enter CLEAR ALL. This permanently deletes every current line, archived week and delivery log regardless of filters. Inventory imports, Aging, Management plans and accounts remain.
- Data Operations > Clear Data is a separate, wider reset. Avoid it when clearing allocations only.

The minimum password length is four characters. Choose longer, unique passwords for live accounts.

## Display settings

Sign in and Accounts follow the light or dark mode selected in the workspace. Show or hide Model and Brand independently in Columns. The weekly view shows the branch under To (Destination Location). Weekly exports include Brand in column S so existing transfer columns remain unchanged. Older sheets without a brand still load.

## Guest landing page

Opening the site shows Allocation by default. Anyone who can open the site can view Allocation and Motorcycle Aging, including history, comments and available unit details. Guest visitors can filter and refresh the screens. Downloads and changes are disabled for public visitors. Restrict the site to your company if these records are confidential. To require sign-in for everyone, set SCM_PUBLIC_GUEST=0 and redeploy.

Select Sign in and use the admin account. Under Accounts, create a username with role Warehouse or change an existing account to Warehouse. No Warehouse password is bundled. Its two modules are fixed. A username alone does not assign the role.

Warehouse can update delivered quantity, STS No., delivery date and delivery note on active allocations. The app computes Pending, Partial and Delivered. Branch comments and plan details are read-only. Warehouse cannot download, import, close a week or change Aging records. Sign out returns to the guest landing page.

## First sign-in

1. Back up operational data. Deploy this entire package including dashboard/accounts.py. Retain your existing Blob and operational storage settings.
2. On Vercel, keep your existing private Blob store connected or connect a private store to the project. The app uses its existing Blob credentials. Use separate stores or different SCM_BLOB_PREFIX values for preview and production.
3. Set SCM_ADMIN_PASSWORD in Vercel environment variables to a unique password of 4–128 characters. Redeploy. Keep all credentials private.
4. Open /login and sign in as admin. Choose Change password and set a new password. Sign in again, then remove the initial password variable from the host. It is used only to initialize a new account file. Changing the environment value cannot reset an existing password.
5. In Accounts choose Create account, enter a username and password, select Warehouse for delivery updates or choose Guest or Staff and check at least one module. Save and share credentials privately. Create an additional trusted administrator for recovery. Edit an account to change permissions, reset a password or clear Active account. Saving revokes that account’s sessions. The original admin and your own administrator account cannot be disabled or demoted by you.

For Windows, put SCM_ADMIN_PASSWORD in a local .env file next to app.py before running run_windows.bat. The app creates accounts.sqlite3 in SCM_DATA_DIR (default uploads). Use HTTPS and SCM_COOKIE_SECURE=1 on shared hosts.

Sessions last eight hours. Five failed sign-ins temporarily lock the account for five minutes. Sign out on shared devices. Disabling an account revokes its personal permissions. Public pages remain visible while guest access is enabled. Already viewed or downloaded information cannot be recalled.

## Dashboard charts

Upload the complete static/vendor folder with the rest of this package. It includes Chart.js 4.4.7 and precompiled Tailwind CSS 3.4.17. Both workspaces use these local files. Google Fonts are optional. If the chart script is unavailable, the executive dashboard displays KPI values as text and retains the stock status table.

## GitHub / Vercel upgrade

1. Back up the existing private operational storage, including allocation history, before upgrading. Do not commit private data or credentials.
2. Extract the ZIP. Upload the contents at the repository root, retaining app.py, requirements.txt, the dashboard, templates, static and data folders, and other deployment files. Use a clean private repository or clean branch if possible. Uploading via GitHub replaces matching files but does not delete obsolete files.
3. Complete the first sign-in steps above and verify access using a restricted account.
4. On a fresh installation, import your current private consolidated workbook through Data Operations > Data Import, or start with the blank allocation template. Ensure outputs and records are backed up.
 
On Vercel the app keeps a small SQLite file in the private Blob store under SCM_BLOB_PREFIX/access/accounts.sqlite3. Use Python 3.11 or later. The account snapshot is opened as a temporary SQLite file and saved back to private Blob only after a successful change. Keep the store and prefix unchanged on upgrades. Back up the account file privately with your operational data. Existing local SQLite accounts are reused. Accounts from an external database are not automatically imported.

The app reads the account file for each protected request. If two writes conflict, retry the last action. This setup is designed for small teams. If the private store is unreachable, sign-in is blocked to prevent temporary or inconsistent access. For an account setup error, follow the instruction on the sign-in page. If the password is missing, add SCM_ADMIN_PASSWORD to the Production environment with 4–128 characters and redeploy. If Blob credentials are missing, connect your private Blob store to the project and deployment environment. If Blob read or save fails with HTTP 401/403, verify store access and the connection's permissions. If the saved file is invalid, keep a backup and restore a known-good account file. Do not delete your existing account file to troubleshoot. Existing accounts and passwords from v2.57.1 are retained. The /health endpoint only checks that the app process is running.

## Local or persistent Python host

Run run_windows.bat on Windows, or install and start manually using Python 3.11/3.12:

```sh
python -m pip install -r requirements.txt
gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 180
```

For Render, the included render.yaml blueprint defines a single instance and persistent disk; review hosting charges before provisioning. Set SCM_DATA_DIR to the same writable persistent storage directory during upgrades. Configure the initial password before running run_windows.bat.

## Reading the aging report

Choose Branch age for time since creation at the branch or Company age for time since incoming receipt. The four age ranges are mutually exclusive. The 91+ total includes all three older bands. Select a band to open the filtered unit list or select a branch to review its inventory. Branch rankings use quantities aged 91 days or more. The percentage uses each branch’s total. Download analysis opens the management workbook on Executive Summary. The existing unit export preserves the source layout.

## Workspace access

Administrators have all five modules, account management, consolidated import and Clear Data. Staff can view assigned modules and download their reports. Only users assigned Allocation can submit delivery updates. Staff cannot save plans, edit branch comments, import, close weeks, delete archives or clear allocations. Named guests sign in with individual credentials and can view, filter, simulate and download reports from assigned modules. Guest changes cannot be saved to shared data.

Permissions apply to entire modules, including their data and reports. They do not restrict individual branches, areas, or warehouses. New delivery updates record the account and role. Clear Data does not remove accounts.

Open Columns above either table. Check a field to show it or clear it to hide it. Select all controls the entire list. Each table remembers its own choices in this browser. Hidden fields keep their values and remain in exports. Missing required delivery fields reappear when you try to save.

## Revising active allocations

Use Update below a model in the active week or in the worksheet, including in maximized view. Partial and delivered lines retain all delivery activity. Enter a positive total at least equal to the units already delivered. Increasing a completed allocation reopens its balance. A reduced carryover counts only the retained units as carried in. The original carryover and prior archive are preserved. Delivery updates are merged on save. A competing plan edit or week change requires a reload.

## Delivery dates and line actions

You must enter a nonblank STS No. and a valid Delivery Date on each changed line, including note-only changes. Saving a batch with a missing STS No. or date focuses the first incomplete field and leaves all changes unsaved. Previously saved and archived records remain unchanged.

In Update allocations, use Add or Update in the Actions column to change a single line. Confirming Add or Update saves that allocation immediately. Cancel discards changes made inside the dialog. Save Plan still commits the entire draft. Delete asks for confirmation. A deleted allocation may still appear as an unallocated catalog suggestion. Carried lines and lines with delivery activity are protected from deletion. Archived weeks remain read-only.

The sidebar includes Sign out. Administrators also see Accounts and Data Operations.

## Source locations

Select a warehouse in Update allocations or in column H of Download Template. Allocation Date stays in G. The built-in choices are GREATWALL and GENSAN. Blank sources appear as Unassigned. For additional warehouses, set SCM_EXTRA_SOURCES to comma-separated names in the server .env, restart the service and download a fresh template. Existing historical names remain visible. The standard planning template accepts a separate line for each source supplying a branch and model. The weekly dashboard shows delivered and allocated units for each source in the current filter selection. Weekly exports retain the recorded names.

## Maximized tables and allocation dates

Choose Maximize table on the weekly monitoring grid or allocation worksheet. Show filters reveals the filters in the expanded view. Restore table or Escape returns to the same table. Scroll horizontally for additional columns. The first column and headings stay visible.

Download Template includes Allocation Date in column G. Use an Excel date, YYYY-MM-DD or MM/DD/YYYY. Older files without this column still work. A draft export includes the original date. Pending quantities retain their original date in the next week. For incremental imports, a different date on an already dated branch/model allocation creates a separate line.

## Distribution monitoring and weekly sheets

The monitoring grid follows the supplied distribution layout from Model through Branch Comment. Use horizontal scrolling for all 18 fields plus the delivery log. The model stays visible. The weekly view shows Monday through Saturday. The following week starts seven calendar days later. Lead time uses the difference between delivery and allocation dates in calendar days. Missing dates leave lead time blank. Reversed dates display Check dates.

For an empty system only, choose Load existing distribution sheet. This imports the active worksheet directly into saved records, including existing actual transfers and STS details. A name such as DISTRIBUTION 01-05 TO 10 2026 sets the starting Monday. A sheet with an unrecognized date label defaults to the active week. Review the file before confirming. The example workbook is not preloaded.

For ongoing weeks use Update allocations and Import Allocation. The original planning format and the sample distribution layout are accepted. For distribution files, select Keep separate to append distinct requests. Import only incremental lines. Record actual delivery fields separately after setup. Enter source and allocation date in the planning worksheet. You can enter actual transfer quantities, STS references, delivery dates, branch comments and notes. Delivery status follows units transferred.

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

Active allocations and read-only weekly snapshots share branch_allocation_plan.json in SCM_DATA_DIR. Include this file in routine backups. Clear Data removes the active plan, imports, planning edits and aging data. Weekly archives survive. Ordinary workbook refreshes preserve the weekly plan.

Use HTTPS with external access controls when deployed on a shared host. Check /health for version 2.60.0.
