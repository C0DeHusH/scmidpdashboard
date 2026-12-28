"""Role access for a single running dashboard instance."""
import os, secrets, time, json, threading
from flask import request, jsonify, g
from werkzeug.security import check_password_hash, generate_password_hash

def install(app, root):
    sessions, attempts, lock = {}, {}, threading.Lock()
    cookie = 'scm_access'
    names=('superadmin','admin','warehouse')
    # Hash explicit hosting secrets once, never copy them into the repository or user directory.
    secrets_by_name={}
    for name in names:
        variable='SCM_'+name.upper()+'_PASSWORD'
        value=os.environ.get(variable)
        if value is not None:
            if not 6<=len(value)<=256 or not value.strip():
                raise RuntimeError(variable+' must contain 6–256 characters.')
            secrets_by_name[name]=generate_password_hash(value)
    def credentials():
        path = root / '.scm_roles.json'
        data = json.loads(path.read_text()) if path.exists() else {}
        return {r: secrets_by_name.get(r) or os.getenv('SCM_'+r.upper()+'_HASH') or data.get(r) for r in names}

    from . import workspaces
    visible=workspaces.register(app,root,lock)
    from .accounts import register
    users=register(app,root,lock,sessions,credentials)
    @app.before_request
    def check_access():
        now = time.monotonic()
        token = request.cookies.get(cookie,'')
        with lock:
            role, expiry, name = sessions.get(token, ('guest',0,''))
            if expiry <= now:
                sessions.pop(token,None)
                role = 'guest'
                name = ''
        g.is_superadmin = role=='superadmin'
        if g.is_superadmin:
            role='admin'
        g.scm_role = role
        g.scm_user = name
        g.workspaces = visible(role)
        mutation = request.method not in ('HEAD','GET','OPTIONS')
        if mutation:
            if request.headers.get('Origin') and request.headers['Origin'].rstrip('/') != request.host_url.rstrip('/'):
                # Proxied HTTPS deployments can have an internal HTTP scheme.
                if request.headers['Origin'] != 'https://' + request.host:
                    return jsonify(error='Use the dashboard origin.'),403
            if request.endpoint in ('access_enter','access_leave'):
                if not request.is_json:
                    return jsonify(error='JSON required.'),415
                return
            if request.endpoint == 'weekly_delivery':
                if role == 'warehouse' and 'allocation' in g.workspaces:
                    return
                return jsonify(error='Warehouse access required.'),403
            if request.endpoint and role != 'admin':
                return jsonify(error='Admin access required.'),403
        elif (role != 'admin' and request.endpoint not in (None,'index','health','static')
              and not any(request.endpoint in workspaces.READ[tab] for tab in g.workspaces)):
            return jsonify(error='Admin access required.'),403

    @app.after_request
    def private_pages(response):
        if request.endpoint != 'static':
            response.headers['Cache-Control']='private, no-store'
        return response

    @app.context_processor
    def role_context():
        return {'is_superadmin':g.is_superadmin,'workspaces':g.workspaces,'scm_role':getattr(g,'scm_role','guest'),'scm_user':getattr(g,'scm_user','')}

    @app.post('/access/enter')
    def access_enter():
        data = request.get_json(silent=True)
        if not isinstance(data,dict):
            return jsonify(error='Invalid sign-in.'),400
        name=str(data.get('username',data.get('role',''))).strip().lower()
        password=data.get('password')
        if not isinstance(password,str) or len(password)>256:
            return jsonify(error='Invalid sign-in.'),400
        with lock:
            account=users().get(name)
        hashed=account.get('hash') if account else None
        ip, now = request.remote_addr, time.monotonic()
        with lock:
            attempts[ip] = [t for t in attempts.get(ip,[]) if t>now-300]
            if len(attempts[ip]) >= 8:
                return jsonify(error='Too many attempts. Try again in five minutes.'),429
            attempts[ip].append(now)
        if not hashed or not account["enabled"] or not check_password_hash(hashed,password):
            return jsonify(error='Invalid credentials or inactive account.'),401
        token = secrets.token_urlsafe(32)
        with lock:
            if users().get(name)!=account:
                return jsonify(error='Account changed. Sign in again.'),401
            role=account['role']
            attempts.pop(ip,None)
            sessions.pop(request.cookies.get(cookie,''),None)
            for old in list(sessions):
                if sessions[old][1]<=now: sessions.pop(old)
            sessions[token]=(role,now+28800,name)
        response=jsonify(ok=True)
        response.set_cookie(cookie,token,max_age=28800,httponly=True,samesite='Strict',
                            secure=request.is_secure or os.getenv('SCM_SECURE_COOKIE')=='1')
        return response

    @app.post('/access/leave')
    def access_leave():
        with lock:
            sessions.pop(request.cookies.get(cookie,''),None)
        response=jsonify(ok=True)
        response.delete_cookie(cookie)
        return response
