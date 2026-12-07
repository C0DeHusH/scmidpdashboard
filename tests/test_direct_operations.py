"""Verify operational access without an Admin session; never modify live data."""
import ast
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class DirectOperationsTests(unittest.TestCase):
    def test_route_access_contract(self):
        tree = ast.parse((ROOT / 'app.py').read_text())
        public = {'admin_management_allocations','admin_export_management','admin_print_management','admin_export_request','admin_print_request','admin_export_pptx','unified_import'}
        functions = {n.name:n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in public:
            node = functions[name]
            self.assertFalse(any(isinstance(d, ast.Name) and d.id == 'admin_required' for d in node.decorator_list), name)
        self.assertTrue(any(isinstance(d, ast.Name) and d.id == 'admin_required' for d in functions['admin_clear_data'].decorator_list))

    def test_guest_controls_and_edit_bindings(self):
        from jinja2 import Environment, FileSystemLoader
        env = Environment(loader=FileSystemLoader(str(ROOT / 'templates')))
        env.globals.update(url_for=lambda *a, **kw: '/static/'+kw.get('filename',''), get_flashed_messages=lambda **kw: [])
        for name in ('index.html','aging/base.html'):
            page = env.get_template(name).render(role='guest')
            self.assertIn('id="pptBtn"', page)
            self.assertIn('data-open-unified-import', page)
            self.assertNotIn('id="clearAllDataBtn"', page)
            admin = env.get_template(name).render(role='admin')
            self.assertIn('id="clearAllDataBtn"', admin)
            if name == 'index.html':
                for button in ('addRequest','requestOutputBranch','downloadRequest','saveManagementBtn','downloadManagementBtn'):
                    self.assertIn(f'id="{button}"', page)
        js = (ROOT/'static/js/dashboard-app.js').read_text()
        self.assertNotIn('isAdmin?managementInput', js)
        self.assertNotIn('function bindManagementInputs(){if(!isAdmin)', js)
        for route in ('management/allocations','export/management','export/request','export/pptx'):
            self.assertIn('/api/'+route, js)

    @unittest.skipUnless(importlib.util.find_spec('flask') and importlib.util.find_spec('dotenv'), 'Flask/python-dotenv not installed')
    def test_guest_operations_http(self):
        with tempfile.TemporaryDirectory() as state_dir:
            env = {k:v for k,v in os.environ.items() if not k.startswith(('VERCEL','BLOB_','SCM_'))}
            env.update(SCM_DATA_DIR=state_dir, SCM_SECRET_KEY='test-only-isolated-secret-1234567890')
            code = '''
import app
from io import BytesIO
from openpyxl import load_workbook
c=app.app.test_client()
assert c.get('/api/session').json['role']=='guest'
page=c.get('/?tab=management')
assert page.status_code==200
for id in ('saveManagementBtn','downloadManagementBtn','addRequest','downloadRequest','pptBtn'):
    assert ('id="'+id+'"').encode() in page.data
assert b'id="clearAllDataBtn"' not in page.data
row=c.get('/api/management').json['rows'][0]
key=row['key']
edit={'quantity':7,'remarks':'Guest plan regression test'}
payload={'allocations':{key:edit}}
assert c.post('/api/management/allocations',json=payload,headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
r=c.post('/api/management/allocations',json=payload)
assert r.status_code==200,r.get_data(as_text=True)
updated=next(x for x in c.get('/api/management').json['rows'] if x['key']==key)
assert updated['allocation']==7 and updated['remarks']==edit['remarks']
for path in ('/api/export/management','/admin/export/management'):
    r=c.post(path,json={})
    assert r.status_code==200 and r.data[:2]==b'PK'
    load_workbook(BytesIO(r.data),read_only=True).close()
assert c.post('/api/print/management',json={}).status_code==200
raw=app.store.raw_records[0]
branch,model,brand=raw['branch'],raw['model'],raw['brand']
request_payload={'branch':branch,'items':[{'model':model,'brand':brand,'requested_qty':2,'remarks':'Guest request'}]}
for path in ('/api/export/request','/admin/export/request'):
    r=c.post(path,json=request_payload)
    assert r.status_code==200,r.get_data(as_text=True)[:500]
    load_workbook(BytesIO(r.data),read_only=True).close()
assert c.post('/api/print/request',json=request_payload).status_code==200
assert c.get('/aging/import').status_code==302
assert c.get('/aging/download-template').status_code==302
assert c.post('/admin/clear-data',json={'confirmation':'CLEAR DATA'}).status_code==401
assert c.get('/api/delivery').status_code==404
assert c.get('/api/export/pptx').status_code==200
assert c.get('/api/session').json['role']=='guest'
'''
            subprocess.run([sys.executable,'-c',code],cwd=ROOT,env=env,check=True,timeout=120)

if __name__=='__main__':
    unittest.main()
