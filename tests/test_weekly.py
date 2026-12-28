import unittest, subprocess, tempfile, sys, os
from pathlib import Path

class TestWeekly(unittest.TestCase):
    def test_roles_and_close(self):
        with tempfile.TemporaryDirectory() as root:
            env={k:v for k,v in os.environ.items() if not k.startswith(('VERCEL','SCM_','BLOB_'))}
            env['SCM_DATA_DIR']=root
            subprocess.run([sys.executable,'-c',r"""
import app,os,secrets
from werkzeug.security import generate_password_hash
guest,admin,warehouse=[app.app.test_client() for i in range(3)]
for role,c in [('admin',admin),('warehouse',warehouse)]:
    pw=secrets.token_urlsafe(20)
    os.environ['SCM_'+role.upper()+'_HASH']=generate_password_hash(pw)
    assert c.post('/access/enter',json=dict(role=role,password='wrong')).status_code==401
    assert c.post('/access/enter',json=dict(role=role,password=pw)).status_code==200
base='/api/allocation'
for c in [guest,warehouse]:
    for path in [base+'/save',base+'/close',base+'/import',base+'/export','/api/import','/admin/import','/api/clear-data','/admin/management/allocations']:
        assert c.post(path,json={}).status_code==403,path
    for path in ['/api/export/pptx','/aging/export.xlsx','/aging/export.csv',base+'/template']:
        assert c.get(path).status_code==403
for c in [guest,admin]:
    assert c.post(base+'/delivery',json={}).status_code==403
for c in [guest,warehouse]:
    html=c.get('/?tab=management').data
    assert b'data-tab="allocation"' in html and b'id="weekBody"' in html
    for hidden in [b'data-tab="dashboard"',b'id="managementTab"',b'id="simulatorTab"',b'/aging/',b'id="dataOpsHost"',b'id="allocationPlanner"']:
        assert hidden not in html,hidden
    for path in ['/api/bootstrap','/aging/','/api/management','/api/model','/api/area','/api/branch','/access/users']:
        assert c.get(path).status_code==403,path
    assert c.get(base).json['catalog']==[]
assert b'data-tab="dashboard"' in admin.get('/').data
user=dict(create=True,name='tester',role='guest',enabled=True)
assert admin.post('/access/users',json=dict(user,password='abcde')).status_code==400
assert admin.post('/access/users',json=dict(user,password='abcdef')).status_code==200
assert app.app.test_client().post('/access/enter',json=dict(username='tester',password='abcdef')).status_code==200
settings='/access/workspaces'
for c in (guest,warehouse):
    assert c.get(settings).status_code==403 and c.post(settings,json={}).status_code==403
original=admin.get(settings).json['roles']
assert original==dict(guest=['allocation'],warehouse=['allocation'])
def configure(previous,roles):
    return admin.post(settings,json=dict(previous=previous,roles=roles))
assert configure(original,dict(guest=['invalid'],warehouse=[])).status_code==400
custom=dict(guest=['management','simulator'],warehouse=['dashboard','aging'])
assert configure(original,custom).status_code==200
assert configure(original,original).status_code==409
assert guest.get('/api/management').status_code==guest.get('/api/simulator/branches').status_code==200
assert guest.get('/api/bootstrap').status_code==guest.get('/aging/').status_code==403
assert warehouse.get('/api/bootstrap').status_code==warehouse.get('/aging/').status_code==200
assert warehouse.get('/api/management').status_code==warehouse.get('/aging/export.csv').status_code==403
assert warehouse.post(base+'/delivery',json={}).status_code==403
for c in (guest,warehouse):
    assert c.get(base).status_code==403 and b'id="allocationTab"' not in c.get('/').data
    assert c.post('/api/management/allocations',json={}).status_code==403
assert configure(custom,original).status_code==200
p=admin.get(base).json
rows=[dict(r,quantity=q) for r,q in zip(p['catalog'],[10,5,4])]
r=admin.post(base+'/save',json=dict(revision=p['revision'],rows=rows,week_start='2026-12-28'))
assert r.status_code==200,r.data
p=r.json
changes=[dict(key=row['key'],delivered=q,sts='STS-123',delivery_date='2026-12-30') for row,q in zip(p['rows'],[6,5,0])]
for missing in ('',None,'   ',42):
    bad_batch=[changes[0],dict(changes[1],sts=missing)]
    rejected=warehouse.post(base+'/delivery',json=dict(revision=p['revision'],changes=bad_batch))
    assert rejected.status_code==400 and 'STS' in rejected.json['error']
    assert admin.get(base).json['revision']==p['revision']
for missing in ('',None,'2026-02-30','  '):
    bad_batch=[changes[0],dict(changes[1],delivery_date=missing)]
    rejected=warehouse.post(base+'/delivery',json=dict(revision=p['revision'],changes=bad_batch))
    assert rejected.status_code==400 and 'Delivery Date' in rejected.json['error']
    assert admin.get(base).json['revision']==p['revision']
assert warehouse.post(base+'/delivery',json=dict(revision=p['revision'],changes=[dict(key=changes[0]['key'],delivered=2)])).status_code==400
for bad in [dict(changes[0],quantity=9),dict(changes[0],delivered=11)]:
    assert warehouse.post(base+'/delivery',json=dict(revision=p['revision'],changes=[bad])).status_code==400
r=warehouse.post(base+'/delivery',json=dict(revision=p['revision'],changes=changes))
assert r.status_code==200,r.data
assert [x['status'] for x in r.json['rows']]==['Partial','Delivered','Pending']
assert admin.post(base+'/close',json=dict(revision=p['revision'],confirm_week=p['week_start'])).status_code==409
before=r.json['rows']
def save_quantities(q1,q2):
    return admin.post(base+'/save',json=dict(revision=p['revision'],edit_revision=p['edit_revision'],
        week_start=p['week_start'],rows=[dict(rows[0],quantity=q1),dict(rows[1],quantity=q2),rows[2]]))
assert save_quantities(5,7).status_code==400
r=save_quantities(6,7)
assert r.status_code==200,r.data
assert [(x['status'],x['pending']) for x in r.json['rows']]==[('Delivered',0),('Partial',2),('Pending',4)]
for old,new in zip(before,r.json['rows']):
    for field in ['updates','delivery_date','delivered','sts','branch_comment','delivery_note','updated_at']:
        assert old[field]==new[field]
assert save_quantities(8,9).status_code==409
r=admin.post(base+'/save',json=dict(revision=r.json['revision'],rows=rows))
assert r.status_code==200
p=r.json
close=dict(revision=p['revision'],confirm_week=p['week_start'])
r=admin.post(base+'/close',json=close)
assert r.status_code==200,r.data
assert [x['carried'] for x in r.json['rows']]==[4,4]
assert r.json['week_start']=='2027-01-04'
assert admin.post(base+'/close',json=close).status_code==409
assert admin.post(base+'/save',json=dict(revision=r.json['revision'],rows=[])).status_code==400
assert guest.get(base+'?archive=2026-12-28').json['rows']==p['rows']
p=r.json
r=admin.post(base+'/save',json=dict(revision=p['revision'],week_start=p['week_start'],rows=[dict(p['rows'][0],quantity=7),p['rows'][1]]))
assert r.json['rows'][0]['carried']==4 and r.json['rows'][0]['quantity']==7
cut=admin.post(base+'/save',json=dict(revision=r.json['revision'],rows=[dict(p['rows'][0],quantity=2),p['rows'][1]]))
assert cut.json['rows'][0]['carried']==2 and cut.json['rows'][0]['original_carried']==4
assert admin.post('/api/clear-data',json={'confirmation':'CLEAR DATA'}).status_code==200
assert guest.get(base+'?archive=2026-12-28').json['rows'][0]['delivered']==6
assert admin.post('/access/leave',json={}).status_code==200
assert admin.post(base+'/save',json={}).status_code==403
"""],cwd=Path(__file__).resolve().parents[1],env=env,check=True)
