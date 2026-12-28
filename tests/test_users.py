import unittest,tempfile,subprocess,sys,os
from pathlib import Path

class TestAccounts(unittest.TestCase):
    def test_access_changes(self):
        with tempfile.TemporaryDirectory() as root:
            env={k:v for k,v in os.environ.items() if not k.startswith(('VERCEL','SCM_','BLOB_'))}
            env['SCM_DATA_DIR']=root
            subprocess.run([sys.executable,'-c',"""
import os,secrets,app
from werkzeug.security import generate_password_hash
pw=secrets.token_urlsafe(20)
os.environ['SCM_ADMIN_HASH']=generate_password_hash(pw)
admin=app.app.test_client()
user=app.app.test_client()
assert user.get('/access/users').status_code==403
assert admin.post('/access/enter',json=dict(username='admin',password=pw)).status_code==200
def update(**kwargs):
    obj=dict(name='checker',enabled=True,role='warehouse',create=False)
    obj.update(kwargs)
    return admin.post('/access/users',json=obj)
assert update(create=True,password=pw).status_code==200
def login():
    return user.post('/access/enter',json=dict(username='checker',password=pw))
assert login().status_code==200
assert user.get('/access/users').status_code==403
assert user.post('/api/allocation/delivery',json={}).status_code==409
assert update(role='guest').status_code==200
assert user.post('/api/allocation/delivery',json={}).status_code==403
assert login().status_code==200
assert update(role='admin').status_code==200
assert login().status_code==200
assert user.get('/access/users').status_code==200
assert update(enabled=False).status_code==200
assert user.get('/access/users').status_code==403
assert login().status_code==401
assert update(name='admin',enabled=False).status_code==400
"""],env=env,cwd=Path(__file__).resolve().parents[1],check=True)
