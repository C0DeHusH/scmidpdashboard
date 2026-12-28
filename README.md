# SCM IDP Control Tower v2.56.3 — Clean start

## Create the Vercel session key if it is missing

SCM_SECRET_KEY is an application-specific environment variable. It does not exist automatically. In Vercel, open your project, then Environment Variables (also accessible through Settings). Choose Add New. Enter SCM_SECRET_KEY in Name and a new, random 64-character hexadecimal string in Value. Use the separately supplied offline key generator or a password manager. Select the environment that serves your site, usually Production, save and redeploy. This is a session-signing key only. Keep your existing SCM_ADMIN_PASSWORD, SCM_WAREHOUSE_PASSWORD and SCM_SUPERADMIN_PASSWORD. If a valid SCM_SESSION_SECRET already exists, the app continues to use it; you do not need to create another key. Never put the key or passwords in GitHub.

The login dialog explains when session signing is missing. A valid signing key is required for Vercel staff sessions across instances. Verify version 2.56.3 at /health after deploying.

## Blank data package and existing installations

The ZIP contains no historical inventory workbook, sample presentations, example allocation records, runtime uploads, SQLite database or saved credentials. Only empty delivery master lists, an empty Excel template, and code/configuration are included. Fresh storage starts with no inventory, allocations or aging records. Even if an old GitHub repository still contains data/MC_Dashboard_IMPORT.xlsx or data/aging/aging_seed.db, the application will no longer automatically preload those files.

Deploy from a clean repository or branch, with the source files at its root. Uploading replacements through GitHub does not delete older files. After backing up any needed data privately, remove obsolete examples/ and bundled data files from the deployment repository, including the former inventory workbook, seed database and dated sample exports. The retained files in data/ are delivery_master.json and Delivery_Allocation_Import_Template.xlsx. Never commit runtime uploads/. If sensitive data has ever been committed, removing files from the latest revision does not erase Git history; review access and history separately.

The update does not erase saved operational records in the configured data folder or Vercel Blob. If the deployed site still displays records, those may be saved imports or archives. Do not use Clear Data merely to remove examples without checking that the records are disposable and keeping a backup. For a genuinely fresh test environment, use separate empty storage. Import your current operational workbook and use the blank allocation template from the Allocation workspace when ready.

## Upgrading from the attached v2.49.7

Keep SCM_ADMIN_PASSWORD and SCM_SECRET_KEY on the same Vercel project and environment. No username entry is needed. Open /login or choose Sign in and leave Admin selected. Use your existing Admin password. Sessions from v2.49.7 must sign in again. Warehouse and Superadmin each require a separate password. Named users can select Named user. Local user files do not travel with a Vercel deployment.

For Vercel the sign-in panel displays the app release and active session key name. The app uses SCM_SESSION_SECRET first and falls back to SCM_SECRET_KEY. Use a separate random key of at least 32 characters. The key does not determine which password is accepted. If only some accounts are configured, the sign-in panel identifies missing host password settings. If the settings are present but the old password fails, verify the environment and reset only the affected password on Vercel. Redeploy and open the new URL.

## Vercel sign-in recovery

1. In your Vercel project open Settings → Environment Variables. Set these private keys for Production. Preview deployments use their own scope. Use a separate set of secrets for previews.
   - SCM_SUPERADMIN_PASSWORD for username superadmin
   - SCM_ADMIN_PASSWORD for username admin
   - SCM_WAREHOUSE_PASSWORD for username warehouse
   - SCM_SECRET_KEY (or existing SCM_SESSION_SECRET) for shared sign-in across instances. Use a separate random value of at least 32 characters. A password manager can generate it. It is never used as a login password.
2. Choose three distinct, long passwords. The accepted range is 6–256 characters. Enter each value alone, without surrounding quotes, the variable name or an equals sign. Avoid extra spaces. Keep secrets out of GitHub, screenshots and chat.
3. Deploy the updated files. If a deployment was built before the secrets were saved, redeploy it. Open the new production URL and check /health for version 2.56.3. Sign in with a username above and its matching password. Vercel runtime logs identify missing settings by account name without displaying their values.
4. If you rotate a password, redeploy. Sign out and close other sessions on shared machines. An eight-hour signed cookie works across instances with the same credentials and secret. Sign-out removes the cookie from the current browser. Rotate the active session key and redeploy to invalidate all issued cookies on the new deployment. Retire or protect old deployments separately.

Vercel password variables override legacy hashes. Serverless storage is temporary. Use the three environment-managed accounts on Vercel. Local named accounts, role changes, workspace permissions and operating data are not reliably shared across instances. Restrict site access before importing private records. For shared operational use, use the persistent server setup below. GitHub and Vercel logins are separate from dashboard credentials.

## Manual GitHub upload and first sign-in on a persistent server

1. Back up the existing server data folder, including hidden files, before upgrading. Use a fresh private GitHub repository or clean deployment branch. Existing files are not removed by an upload. Never upload the private workbook, logs, database, uploads folder, passwords or .env. If secrets were committed previously, rotate them.
2. Extract the deployment ZIP. From the extracted folder, drag its files and folders into GitHub’s **Add file → Upload files** page. Keep app.py, requirements.txt and render.yaml at the repository root. Keep dashboard, templates, static and data intact. Commit the upload. The ZIP itself is not a runnable repository.
3. Connect the repository to a Python web host with persistent storage. GitHub Pages cannot run this Flask application. For Render, use the included render.yaml as a Blueprint. Review hosting and persistent disk charges before creating the service. For an existing Python host, use the build and start commands below. Set SCM_DATA_DIR to a writable directory on the persistent volume, outside the repository. The blueprint mounts /var/data and uses /var/data/scm.
4. In the hosting service’s private environment settings set **SCM_SUPERADMIN_PASSWORD** to a unique password of 6–256 characters. Use a long random password. Set SCM_SECURE_COOKIE=1 for HTTPS. Restart the service. Keep one instance and one worker. Sessions are in memory and end at restart. Use the same disk when redeploying.
5. Open the hosted application over HTTPS. Sign in with username **superadmin** and the password entered on the host. Open **User Access → Accounts → Set up / reset Admin**, enter a different password and save. Repeat for Warehouse. Sign out and test **admin** and **warehouse**. No shared default password is installed.
6. Review **User Access → Workspace visibility** before importing any sensitive data. By default anyone who can reach the site can view Allocation as Guest. Hide Guest tabs or restrict the site to the organization before loading confidential records.
7. On a new installation use **Data Operations → Data Import** to upload the private consolidated workbook inside the running system. Use your current operational workbook. It refreshes inventory, KPI and aging data. It cannot restore weekly plans, user accounts, delivery logs or archives. Those require the existing private server folder.

### Manual host commands

Build with Python 3.11 or 3.12 and the following command.

```sh
python -m pip install -r requirements.txt
```

Start the web service with the following command.

```sh
gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 180
```

### Troubleshooting sign-in

- Run `python verify_install.py` in the hosting console to check the active credential sources. This does not print passwords. If the data directory is temporary, accounts and updates can disappear on redeploy.
- Hosting variables belong on the running web service. GitHub account passwords and repository secrets are not automatically used by the application.
- Optional SCM_ADMIN_PASSWORD and SCM_WAREHOUSE_PASSWORD set host-managed passwords. For any built-in account the matching _PASSWORD takes precedence over a legacy Werkzeug _HASH. A hash setting expects a complete hash, never a plain password. Host credentials override stored passwords. Enabled status and role assignments still apply. Use the setup buttons to re-enable an account or restore its intended role. To switch to in-app password management, remove both host settings for that account, restart and reset the password as Superadmin.
- Superadmin is reserved for the server operator. Change its password on the host and restart. When configured, Superadmin alone can create or change Admin accounts. Admin retains management of Warehouse and Guest accounts, workspaces and planning. Only Warehouse records delivery updates.
- Local Windows setup uses run_windows.bat. On other systems use configure_roles.py followed by app.py. Keep .scm_roles.json, .scm_users.json, .scm_workspaces.json and operational files private. Resetting local roles replaces all three built-in passwords. Hosted settings still take precedence.
- After eight failed attempts from one network address, wait five minutes. A successful login followed by an immediate return to Guest can indicate a blocked cookie, non-HTTPS access with secure cookies, or multiple workers.

## Reading the aging report

Choose Branch age for time since creation at the branch or Company age for time since incoming receipt. The four age ranges are mutually exclusive. The 91+ total includes all three older bands. Select a band to open the filtered unit list or select a branch to review its inventory. Branch rankings use quantities aged 91 days or more. The percentage uses each branch’s total. Download analysis opens the management workbook on Executive Summary. The existing unit export preserves the source layout.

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

Use a trusted internal network. Anyone who can reach the app can view every workspace enabled for Guest. Use HTTPS and SCM_SECURE_COOKIE=1 for shared HTTPS deployments. Use one server instance with one worker and a persistent writable data folder. Render settings in render.yaml follow this model. Check /health for version 2.56.3.

The AUDIT files describe older releases. Run python -m unittest discover -s tests to verify the current version.
