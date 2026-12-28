"""Run as a standalone script with python tests/check_permissions.py."""
if __name__ != "__main__":
    raise RuntimeError("Run this test in a separate process.")
import os,sys,tempfile,secrets
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
# Exercise the access policy with a disposable account store only.
from flask import Flask
from dashboard.accounts import install
tmp=tempfile.TemporaryDirectory()
pw=secrets.token_hex(16)
os.environ["SCM_ADMIN_PASSWORD"]=pw
root=Path(__file__).resolve().parents[1]
app=Flask(__name__,template_folder=str(root/"templates"))
install(app,Path(tmp.name),False)
for path,endpoint in [("/", "index"),("/api/bootstrap","api_bootstrap"),("/api/management","api_management"),
    ("/api/simulator/branches","api_sim_branches"),("/api/allocation","api_allocation"),("/aging/","aging.dashboard"),
    ("/api/management/allocations","admin_management_allocations"),("/api/allocation/save","api_allocation_save"),
    ("/api/allocation/close","weekly_close"),("/api/allocation/delivery","weekly_delivery"),
    ("/api/allocation/initial","initial_distribution"),("/api/allocation/import","api_allocation_import"),
    ("/api/import","unified_import"),("/admin/clear-data","admin_clear_data")]:
 app.add_url_rule(path,endpoint,lambda:"OK",methods=["POST","GET"])
app.testing=True
def post(c,path,**kw):
 return c.post(path,data=kw,headers={'Origin':'http://localhost'})
def login(name):
 c=app.test_client()
 assert post(c,'/login',username=name,password=pw).status_code==303
 return c
a=login('admin')
assert a.get('/accounts').status_code==200
assert a.get('/').status_code==200
paths=dict(dashboard='/api/bootstrap',management='/api/management',simulator='/api/simulator/branches',allocation='/api/allocation',aging='/aging/')
for k in paths:
 assert post(a,'/accounts',username=k,password=pw,action='create',role='guest',modules=k,enabled='on').status_code==303
 c=login(k)
 for j,url in paths.items():
  res=c.get(url)
  assert res.status_code==(200 if j==k else 403),(k,url,res.status_code)
 for url in ['/accounts','/api/import','/admin/clear-data','/api/management/allocations','/api/allocation/save','/api/allocation/delivery','/api/allocation/close','/api/allocation/initial','/api/allocation/import']:
  assert c.post(url,json={}).status_code==403
 assert post(a,'/accounts',username=k,revision='1',role='staff',modules=k,enabled='on').status_code==303
 assert c.get('/api/bootstrap').status_code==401
 c=login(k)
 assert c.get(paths[k]).status_code==200
 assert c.post('/api/allocation/save',json={}).status_code==(200 if k=='allocation' else 403)
 assert c.post('/api/management/allocations',json={}).status_code==(200 if k=='management' else 403)
 assert post(a,'/accounts',username=k,revision='2',role='guest',modules=k).status_code==303
 assert post(c,'/login',username=k,password=pw).status_code==401
 print(k,'passed')
assert post(a,'/accounts',username='admin',revision='1',role='guest',modules='dashboard').status_code==400
assert post(a,'/logout').status_code==303
assert a.get('/api/bootstrap').status_code==401
print('passed')
