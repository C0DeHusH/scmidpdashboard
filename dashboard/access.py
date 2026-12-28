"""Role access for persistent hosts and Vercel deployments."""
from itsdangerous import URLSafeTimedSerializer, BadData
import hashlib, hmac
import os, secrets, time, json, threading
from flask import request, jsonify, g, redirect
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
    vercel=bool(os.getenv('VERCEL') or os.getenv('VERCEL_ENV'))
    # v2.49.7 used SCM_SECRET_KEY, v2.56.1 used SCM_SESSION_SECRET.
    # Only the current cookie format is accepted. Never reuse a staff password as a signing key.
    signing_key=''
    key_source=''
    if vercel:
        for key_name in ('SCM_SESSION_SECRET','SCM_SECRET_KEY'):
            candidate=os.getenv(key_name,'')
            if key_name=='SCM_SECRET_KEY':
                candidate=candidate.strip()
            if len(candidate.strip())>=32 and all(candidate!=os.getenv('SCM_'+n.upper()+'_PASSWORD') for n in names):
                signing_key=candidate
                key_source=key_name
                break
    signer=None
    versions={}
    if signing_key:
        signer=URLSafeTimedSerializer(signing_key,salt='scm-staff-session-v1',
            signer_kwargs={'digest_method':hashlib.sha256,'key_derivation':'hmac'})
        # A fresh Werkzeug hash has a different salt on each worker. Bind cookies to
        # the configured credential instead, without sending it to the browser.
        for name in names:
            prefix='SCM_'+name.upper()
            source=os.getenv(prefix+'_PASSWORD') or os.getenv(prefix+'_HASH')
            if source:
                versions[name]=hmac.digest(signing_key.encode(),('account/'+name+'/'+source).encode(),'sha256').hex()
    if vercel:
        app.logger.warning('SCM login setup: missing host credentials for %s. Shared session signing: %s',
           ', '.join(n for n in names if not secrets_by_name.get(n) and not os.getenv('SCM_'+n.upper()+'_HASH')) or 'none',
           'enabled' if signer else 'off')
    def credentials():
        path = root / '.scm_roles.json'
        data = json.loads(path.read_text()) if path.exists() else {}
        return {r: secrets_by_name.get(r) or os.getenv('SCM_'+r.upper()+'_HASH') or data.get(r) for r in names}

    from . import workspaces
    visible=workspaces.register(app,root,lock)
    from .accounts import register
    users=register(app,root,lock,sessions,credentials)
    @app.get('/login')
    def staff_login():
        return redirect('/' if g.scm_user else '/?signin=admin')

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
        if signer and token and request.endpoint!='static':
            try:
                ticket=signer.loads(token,max_age=28800)
            except BadData:
                ticket=None
            if isinstance(ticket,dict):
                identity=ticket.get('username')
                if identity in versions and ticket.get('version')==versions[identity]:
                    with lock:
                        record=users().get(identity)
                    if record and record['enabled'] and record['role']==ticket.get('role')==identity:
                        role,name=identity,identity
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
        elif (role != 'admin' and request.endpoint not in (None,'index','health','static','staff_login')
              and not any(request.endpoint in workspaces.READ[tab] for tab in g.workspaces)):
            return jsonify(error='Admin access required.'),403

    @app.after_request
    def private_pages(response):
        if request.endpoint != 'static':
            response.headers['Cache-Control']='private, no-store'
        return response

    @app.context_processor
    def role_context():
        return {'signing_source':key_source,'builtins_configured':{
            name:bool(name in secrets_by_name or os.getenv('SCM_'+name.upper()+'_HASH')) for name in names},
            'app_release':app.config.get('APP_RELEASE',''),'on_vercel':vercel,'is_superadmin':g.is_superadmin,'workspaces':g.workspaces,'scm_role':getattr(g,'scm_role','guest'),'scm_user':getattr(g,'scm_user','')}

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
            directory=users()
            if vercel and not directory:
                return jsonify(error='Staff sign-in is not configured. The project owner must set the Vercel password variables and redeploy.'),503
            account=directory.get(name)
            if vercel and name in names and not account:
                return jsonify(error='This deployment needs SCM_'+name.upper()+'_PASSWORD. Save it in the Vercel project and redeploy.'),503
        if vercel and not signer:
            return jsonify(error='Vercel session key missing or invalid. In the project Environment Variables, add SCM_SECRET_KEY with a separate random value of at least 32 characters, then redeploy. SCM_SESSION_SECRET is also supported.'),503
        hashed=account.get('hash') if account else None
        ip, now = request.remote_addr, time.monotonic()
        with lock:
            attempts[ip] = [t for t in attempts.get(ip,[]) if t>now-300]
            if len(attempts[ip]) >= 8:
                return jsonify(error='Too many attempts. Try again in five minutes.'),429
            attempts[ip].append(now)
        try:
            valid=bool(hashed and account['enabled'] and check_password_hash(hashed,password))
        except ValueError:
            valid=False
        if not valid:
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
            if signer and name in versions and name==role:
                token=signer.dumps(dict(username=name,role=role,version=versions[name],nonce=secrets.token_urlsafe(16)))
            else:
                sessions[token]=(role,now+28800,name)
        response=jsonify(ok=True)
        response.set_cookie(cookie,token,max_age=28800,httponly=True,samesite='Strict',
                            secure=vercel or request.is_secure or os.getenv('SCM_SECURE_COOKIE')=='1')
        return response

    @app.post('/access/leave')
    def access_leave():
        with lock:
            sessions.pop(request.cookies.get(cookie,''),None)
        response=jsonify(ok=True)
        response.delete_cookie(cookie)
        return response
