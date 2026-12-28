"""Manage named accounts on the dashboard server."""
import json, re, os
from flask import request, jsonify, g
from werkzeug.security import generate_password_hash

def register(app, root, lock, sessions, credentials):
    path=root/'.scm_users.json'
    def managed(name):
        return name in ('superadmin','admin','warehouse') and any(
            os.getenv('SCM_'+name.upper()+suffix) for suffix in ('_PASSWORD','_HASH'))
    def users():
        records={name:dict(role=name,enabled=True,hash=h) for name,h in credentials().items() if h}
        if path.exists(): records.update(json.loads(path.read_text(encoding='utf8')))
        # Only the dedicated host credential may grant Superadmin access.
        records.pop('superadmin',None)
        for name,h in credentials().items():
            if not h:continue
            if name=='superadmin':
                records[name]=dict(role=name,enabled=True,hash=h)
            elif managed(name):
                records[name]['hash']=h
        return records
    def public(records):
        return [{'name':k,'role':v['role'],'enabled':v['enabled'],'managed':managed(k)}
                for k,v in sorted(records.items()) if k!='superadmin']
    @app.route('/access/users',methods=['GET','POST'])
    def account_directory():
        if g.scm_role!='admin':return jsonify(error='Admin access required.'),403
        with lock:
            records=users()
            if request.method=='GET':return jsonify(users=public(records),current=g.scm_user)
            body=request.get_json(silent=True)
            if not isinstance(body,dict):return jsonify(error='Invalid user.'),400
            name=str(body.get('name','')).lower().strip()
            role=body.get('role')
            enabled=body.get('enabled')
            password=body.get('password','')
            if name=='superadmin' or role=='superadmin':
                return jsonify(error='Superadmin is managed only by the server operator.'),403
            if 'superadmin' in records and not g.is_superadmin and (
                    name=='admin' or role=='admin' or records.get(name,{}).get('role')=='admin'):
                return jsonify(error='Sign in as Superadmin to manage administrator accounts.'),403
            if name in ('admin','warehouse') and managed(name) and (os.getenv('VERCEL') or os.getenv('VERCEL_ENV')):
                return jsonify(error='This account is managed in Vercel. Change its project environment variable and redeploy.'),400
            if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{2,49}',name) or name=='guest':
                return jsonify(error='Use 3–50 letters, numbers, dots, hyphens or underscores. Guest is reserved.'),400
            if role not in ('guest','warehouse','admin') or type(enabled)!=bool:
                return jsonify(error='Choose a valid role and account status.'),400
            if (body.get('create') is True)==(name in records):
                return jsonify(error='Account already exists or has changed. Refresh the list.'),409
            if name==g.scm_user and (not enabled or role!='admin'):
                return jsonify(error='Another administrator must change your own access.'),400
            if not isinstance(password,str) or ((password or name not in records) and (not 6<=len(password)<=256 or not password.strip())):
                return jsonify(error='Use a password of 6–256 characters.'),400
            if password and managed(name):
                return jsonify(error='This password is configured by the server environment.'),400
            overrides=json.loads(path.read_text()) if path.exists() else {}
            value=dict(role=role,enabled=enabled)
            if password:value['hash']=generate_password_hash(password)
            elif name in records:value['hash']=records[name]['hash']
            overrides[name]=value
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(overrides),encoding='utf8')
            tmp.chmod(0o600)
            tmp.replace(path)
            for token,entry in list(sessions.items()):
                if entry[2]==name and token!=request.cookies.get('scm_access'):sessions.pop(token)
            return jsonify(users=public(users()),current=g.scm_user)
    return users
