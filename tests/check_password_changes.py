"""Run separately against a temporary account database."""
import os, sys, secrets, tempfile
from pathlib import Path
from flask import Flask

if __name__ != '__main__':
    raise RuntimeError("Run this test in a separate process.")
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from dashboard.accounts import install

with tempfile.TemporaryDirectory() as tmp:
    app=Flask(__name__,template_folder=str(root/'templates'))
    app.testing=True
    first,second,third=[secrets.token_urlsafe(18) for _ in range(3)]
    os.environ['SCM_ADMIN_PASSWORD']=first
    install(app,Path(tmp),False)
    app.add_url_rule('/api/allocation','api_allocation',lambda:'ok')
    def post(c,path,**fields):
        return c.post(path,data=fields,headers={'Origin':'http://localhost'})
    def login(name,pw):
        c=app.test_client()
        assert post(c,'/login',username=name,password=pw).status_code==303
        return c
    public=app.test_client()
    assert public.get('/change-password').location=='/login'
    admin=login('admin',first)
    for name in ('guest','staff','warehouse','admin'):
        if name!='admin':
            assert post(admin,'/accounts',action='create',username=name,password=first,
                        role=name,modules='allocation',enabled='on').status_code==303
        c=login(name,first)
        other=login(name,first)
        assert c.get('/change-password').status_code==200
        fields=dict(username='admin',current_password=third,new_password=second,confirm_password=second)
        assert post(c,'/change-password',**fields).status_code==400
        fields.update(current_password=first,confirm_password=third)
        assert post(c,'/change-password',**fields).status_code==400
        fields.update(confirm_password=second)
        assert post(c,'/change-password',**fields).status_code==303
        assert other.get('/change-password').location=='/login'
        assert post(c,'/login',username=name,password=first).status_code==401
        c=login(name,second)
        if name=='admin':
            assert c.get('/accounts').status_code==200
            continue
        reset=dict(action='reset',username=name,password=third,confirm_password=third,revision=2)
        assert post(c,'/accounts',**reset).status_code==403
        assert post(admin,'/accounts',**reset).status_code==303
        assert post(admin,'/accounts',**reset).status_code==409
        assert c.get('/change-password').location=='/login'
        assert post(c,'/login',username=name,password=second).status_code==401
        c=login(name,third)
        assert c.get('/api/allocation').status_code==200 and c.get('/accounts').status_code==403
    print('All roles, old password, confirmation, reset, session revocation and permissions passed.')
