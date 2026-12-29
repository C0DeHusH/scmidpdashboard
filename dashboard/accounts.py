"""Server-side accounts, session revocation and workspace policy."""
import hashlib
import os
import re
import secrets
import time
import sqlite3
from .account_storage import account_db, PrivateAccounts, StorageError, Changed

from flask import g, request, redirect, render_template, jsonify
from werkzeug.security import generate_password_hash, check_password_hash


def hash_password(password):
    return generate_password_hash(password, method="pbkdf2:sha256:1000000")

MODULES = dict(dashboard="Executive Dashboard", management="Management Order Plan",
               simulator="Branch Request Simulator", allocation="Allocation",
               aging="Motorcycle Aging")
READ = {
    "dashboard": "api_bootstrap api_area api_branch api_status_summary admin_export_pptx",
    "management": "api_management admin_export_management admin_print_management",
    "simulator": "api_sim_branches api_branch_models api_model admin_export_request admin_print_request",
    "allocation": "api_allocation distribution_download api_allocation_template api_allocation_export",
    "aging": "aging.dashboard aging.dashboard_partial aging.unit_trace_partial aging.units aging.export_csv aging.export_xlsx aging.download_template"
}
LIMITED_MODULES = ("allocation", "aging")
VIEW_ENDPOINTS = {"index", "api_allocation", "aging.dashboard", "aging.dashboard_partial",
                  "aging.unit_trace_partial", "aging.units"}
COOKIE = "scm_session"
TTL = 8 * 3600


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def install(app, root, vercel, cloud=None):
    db = account_db(app, root, PrivateAccounts(cloud) if vercel else None)

    @app.errorhandler(StorageError)
    def account_error(exc):
        if isinstance(exc, Changed):
            return "Another sign-in or edit changed the account file. Please retry.", 409
        return render_template("accounts.html", login=True, setup_error=str(exc)), 503

    def initialize():
        with db() as sql:
            sql("""CREATE TABLE IF NOT EXISTS scm_accounts (
                username TEXT PRIMARY KEY, password_hash TEXT NOT NULL,
                role TEXT NOT NULL, modules TEXT NOT NULL, enabled INTEGER NOT NULL,
                failures INTEGER DEFAULT 0, retry_after BIGINT DEFAULT 0,
                revision INTEGER DEFAULT 1)""")
            sql("""CREATE TABLE IF NOT EXISTS scm_sessions (
                token TEXT PRIMARY KEY, username TEXT REFERENCES scm_accounts(username),
                expires BIGINT NOT NULL, revision INTEGER NOT NULL)""")
            if not sql("SELECT 1 FROM scm_accounts LIMIT 1").fetchone():
                password = os.getenv("SCM_ADMIN_PASSWORD", "")
                if not 4 <= len(password) <= 128:
                    raise StorageError("Initial admin password is missing or invalid. Add SCM_ADMIN_PASSWORD (4–128 characters) to the Vercel project environment, then redeploy.")
                sql("""INSERT INTO scm_accounts(username,password_hash,role,modules,enabled)
                     VALUES ('admin',?,'admin','',1) ON CONFLICT(username) DO NOTHING""",
                    hash_password(password))


    def lookup(ep):
        try:
            if vercel:
                cloud.bind_request_oidc(request.headers.get("x-vercel-oidc-token", ""))
            initialize()
            if ep == "login":
                return
            with db() as sql:
                return sql("""SELECT a.username,a.role,a.modules FROM scm_sessions s
                    JOIN scm_accounts a ON s.username=a.username
                    WHERE s.token=? AND s.expires>? AND a.enabled=1 AND s.revision=a.revision""",
                    g.token, int(time.time())).fetchone()
        except StorageError:
            raise
        except Exception as exc:
            app.logger.error("Account initialization failed (%s)", type(exc).__name__)
            if isinstance(exc, sqlite3.Error):
                detail = "Could not open the account file. Check available temporary storage and the saved account file."
            elif isinstance(exc, OSError):
                detail = "Could not create a temporary account file. Check the runtime storage."
            else:
                detail = "Account initialization failed (" + type(exc).__name__ + "). Check Vercel runtime logs for the error type."
            raise StorageError(detail) from exc

    @app.before_request
    def enforce():
        ep = request.endpoint
        if ep == "static":
            return
        if ep == "health" and not request.cookies.get(COOKIE):
            return jsonify(version=app.config["APP_RELEASE"], status="running")
        if request.method != "GET" and request.method != "HEAD":
            if request.headers.get("Sec-Fetch-Site") not in (None, "same-origin"):
                return jsonify(error="Same-origin request required."), 403
            if not request.headers.get("Origin") and not request.headers.get("Sec-Fetch-Site") and not request.is_json:
                return jsonify(error="Missing request origin."), 403
        g.token = digest(request.cookies.get(COOKIE, ""))
        user = lookup(ep) if request.cookies.get(COOKIE) or ep == "login" else None
        if ep == "login":
            return
        g.public = not user
        g.role = user["role"] if user else "guest"
        g.username = user["username"] if user else "Guest"
        g.admin = g.role == "admin"
        g.guest = g.role == "guest"
        g.warehouse = g.role == "warehouse"
        g.delivery_only = g.role in ("staff","warehouse")
        g.limited = g.public or g.warehouse
        if ep == "change_password" and not g.public:
            return
        if g.limited:
            g.modules = list(LIMITED_MODULES)
            if ep in VIEW_ENDPOINTS and request.method in ("GET", "HEAD"):
                if not g.public or os.getenv("SCM_PUBLIC_GUEST", "1") != "0":
                    return
            if g.public:
                if request.path.startswith(("/api/", "/admin/")):
                    return jsonify(error="Sign in for this action."), 401
                return redirect("/login", 303)
            if ep in ("weekly_delivery", "logout") and request.method == "POST":
                return
            return jsonify(error="Warehouse access is limited to viewing Allocation and Aging and saving delivery updates."), 403
        g.modules = list(MODULES) if g.admin else user["modules"].split()
        if ep == "index" and g.modules == ["aging"]:
            return redirect("/aging/")
        if g.admin or ep in ("index", "logout"):
            return
        for key in g.modules:
            if ep in READ[key].split() or (g.delivery_only and key == "allocation" and ep == "weekly_delivery"):
                return
        if ep == "accounts" or request.path.startswith("/aging/"):
            return 'Access denied. <a href="/">Return to workspace</a>', 403
        return jsonify(error="Access denied."), 403

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("accounts.html", login=True, public_enabled=os.getenv("SCM_PUBLIC_GUEST","1")!="0")
        name = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        now = int(time.time())
        with db() as sql:
            row = sql("SELECT * FROM scm_accounts WHERE username=?", name).fetchone()
            if row and row["enabled"] and row["retry_after"] <= now:
                if len(password) <= 128 and check_password_hash(row["password_hash"], password):
                    token = secrets.token_urlsafe(32)
                    sql("DELETE FROM scm_sessions WHERE expires<=? OR token=?", now, g.token)
                    sql("UPDATE scm_accounts SET failures=0,retry_after=0 WHERE username=?", name)
                    sql("INSERT INTO scm_sessions VALUES (?,?,?,?)", digest(token), name, now+TTL, row["revision"])
                    response = redirect("/", 303)
                    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True, samesite="Lax",
                                        secure=vercel or request.is_secure or os.getenv("SCM_COOKIE_SECURE")=="1")
                    return response
                sql("""UPDATE scm_accounts SET failures=CASE WHEN failures>=4 THEN 0 ELSE failures+1 END,
                    retry_after=CASE WHEN failures>=4 THEN ? ELSE 0 END WHERE username=?""", now+300, name)
        return render_template("accounts.html", login=True, public_enabled=os.getenv("SCM_PUBLIC_GUEST","1")!="0",
                               error="Sign-in failed. After five failed attempts, wait five minutes."), 401

    @app.route("/change-password", methods=["GET", "POST"])
    def change_password():
        def page(error="", status=200):
            return render_template("accounts.html", changing=True, error=error), status
        if request.method == "GET":
            return page()
        old = request.form.get("current_password","")
        new = request.form.get("new_password","")
        if not 4 <= len(new) <= 128 or not new.strip():
            return page("Enter a new password of 4–128 characters.", 400)
        if new != request.form.get("confirm_password"):
            return page("The new passwords do not match.", 400)
        now = int(time.time())
        with db() as sql:
            row = sql("""SELECT a.* FROM scm_accounts a JOIN scm_sessions s ON s.username=a.username
                         WHERE a.username=? AND s.token=? AND a.enabled=1 AND s.revision=a.revision
                         AND s.expires>?""",g.username,g.token,now).fetchone()
            if not row:
                return redirect("/login",303)
            if row["retry_after"] > now:
                return page("Too many attempts. Wait five minutes and try again.",429)
            if len(old)>128 or not check_password_hash(row["password_hash"],old):
                sql("""UPDATE scm_accounts SET failures=CASE WHEN failures>=4 THEN 0 ELSE failures+1 END,
                    retry_after=CASE WHEN failures>=4 THEN ? ELSE 0 END WHERE username=? AND revision=?""",
                    now+300,g.username,row["revision"])
                return page("Current password is incorrect.",400)
            if new == old:
                return page("Choose a different password.",400)
            if not save_password(sql,g.username,row["revision"],new):
                return page("Account changed. Sign in again.",409)
        response=redirect("/login?changed=1",303)
        response.delete_cookie(COOKIE)
        return response

    def save_password(sql,name,revision,password):
        result=sql("""UPDATE scm_accounts SET password_hash=?,revision=revision+1,failures=0,retry_after=0
                      WHERE username=? AND revision=?""",hash_password(password),name,revision)
        if result.rowcount:
            sql("DELETE FROM scm_sessions WHERE username=?",name)
            return True
        return False

    @app.post("/logout")
    def logout():
        with db() as sql:
            sql("DELETE FROM scm_sessions WHERE token=?", g.token)
        response = redirect("/", 303)
        response.delete_cookie(COOKIE)
        return response

    @app.route("/accounts", methods=["GET", "POST"])
    def accounts():
        with db() as sql:
            def page(error="", status=200):
                rows = sql("SELECT username,role,modules,enabled,revision FROM scm_accounts ORDER BY username").fetchall()
                return render_template("accounts.html", users=rows, modules=MODULES, error=error), status
            if request.method == "GET":
                return page()
            f = request.form
            name = f.get("username", "").strip().lower()
            role = f.get("role")
            password = f.get("password", "")
            enabled = int("enabled" in f)
            selected = " ".join(k for k in MODULES if k in f.getlist("modules"))
            if role == "warehouse":
                selected = " ".join(LIMITED_MODULES)
            create = f.get("action") == "create"
            if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,39}", name):
                return page("Use 3–40 letters, digits, dots, underscores or hyphens.", 400)
            if f.get("action")=="reset":
                if not g.admin or name==g.username:
                    return page("Use Change password for your own account.",403)
                if not 4 <= len(password) <= 128 or not password.strip():
                    return page("Enter a password of 4–128 characters.",400)
                if password != f.get("confirm_password"):
                    return page("The reset passwords do not match.",400)
                if not save_password(sql,name,f.get("revision",type=int),password):
                    return page("Account changed. Review the latest settings and retry.",409)
                return redirect("/accounts?reset="+name,303)
            if not create and password:
                return page("Use the separate password form.",400)
            if role not in ("admin","staff","guest","warehouse") or (role != "admin" and not selected):
                return page("Choose a role and at least one module.", 400)
            if (create or password) and not 4 <= len(password) <= 128:
                return page("Passwords must contain 4–128 characters.", 400)
            if not create and (name == g.username or name == "admin") and (role != "admin" or not enabled):
                return page("Your own account and the original administrator must stay active administrators.", 400)
            hashed = hash_password(password) if password else None
            if create:
                result = sql("""INSERT INTO scm_accounts(username,password_hash,role,modules,enabled)
                    VALUES (?,?,?,?,?) ON CONFLICT(username) DO NOTHING""", name, hashed, role, selected, enabled)
                if not result.rowcount:
                    return page("That username already exists.", 409)
            else:
                result = sql("""UPDATE scm_accounts SET role=?, modules=?, enabled=?,
                    revision=revision+1,failures=0,retry_after=0
                    WHERE username=? AND revision=?""", role, selected, enabled, name, f.get("revision", type=int))
                if not result.rowcount:
                    return page("Account changed. Review the latest settings and retry.", 409)
                sql("DELETE FROM scm_sessions WHERE username=?", name)
                if name == g.username:
                    return redirect("/login", 303)
        return redirect("/accounts?saved="+name, 303)
