"""Regression tests for source precision, demand fallback and admin session policy."""
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from io import BytesIO

from dashboard.branch_request import resolve_ads, projected_doi
from dashboard.metrics import DashboardStore
from dashboard.xlsx_export import build_branch_request_xlsx
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]

class BranchDoiTests(unittest.TestCase):
    def test_precision_and_ceiling(self):
        self.assertEqual(projected_doi(0, 1, 1/90), 90)
        self.assertEqual(projected_doi(0, 1, 2/90), 45)
        self.assertEqual(projected_doi(0, 1, 0.3), 4)
        self.assertEqual(projected_doi(2, 1, 3/90), 90)
        self.assertEqual(projected_doi(0, 0, 0.3), 0)
        for bad in (None, 0, -1, float('nan'), float('inf'), 'bad'):
            self.assertIsNone(projected_doi(1, 1, bad))
        for bad in (-1, float('nan'), float('inf'), None):
            self.assertIsNone(projected_doi(1, bad, 0.1))

    def test_ads_recovery(self):
        self.assertEqual(resolve_ads(None, 9), (0.1, 'sales_90d'))
        self.assertEqual(resolve_ads(0, 9), (0.1, 'sales_90d'))
        self.assertEqual(resolve_ads(0.12, 9), (0.12, 'imported'))
        self.assertEqual(resolve_ads(0, 0), (0.0, 'no_sales'))
        self.assertEqual(resolve_ads(None, None), (None, 'missing_ads'))
        self.assertEqual(resolve_ads(0, None), (0.0, 'no_ads'))

    def test_bundled_workbook_and_excel(self):
        store = DashboardStore(ROOT/'data/MC_Dashboard_IMPORT.xlsx')
        count = Counter()
        for r in store.raw_records:
            m = store.model_lookup(r['branch'], r['model'], r['brand'] or 'Unspecified')
            count[m['ads_source']] += 1
            result = projected_doi(m['inventory'], 1, m['avg_daily_sale'])
            self.assertEqual(result is None, m['ads_source'] == 'no_sales')
        self.assertEqual(count, {'imported': 1172, 'no_sales': 678})
        m = store.model_lookup('MUTI BATANGAS', 'RAIDER150 FI BLADE', 'SUZUKI')
        self.assertAlmostEqual(m['avg_daily_sale'], 1/90, places=15)
        m.update(requested_qty=1, new_doi=projected_doi(m['inventory'], 1, m['avg_daily_sale']))
        wb = load_workbook(BytesIO(build_branch_request_xlsx(m['branch'], m['area'], [m])), data_only=True)
        self.assertEqual(wb.active['J8'].value, 90)
        wb.close()

    @unittest.skipUnless(shutil.which('node'), 'Node unavailable')
    def test_browser_math_matches_python(self):
        source = (ROOT/'static/js/dashboard-app.js').read_text()
        fn = source[source.index('function projectedDoi('):source.index('function calcNewDoi(')]
        cases = [[0,1,1/90],[2,1,3/90],[0,1,0.3],[4,2,0],[1,1,None],[0,1,2/90]]
        script = fn + '\nconsole.log(JSON.stringify('+json.dumps(cases)+'.map(([inventory,q,avg_daily_sale])=>projectedDoi({inventory,avg_daily_sale},q))))'
        result = json.loads(subprocess.check_output(['node','-e',script], text=True))
        self.assertEqual(result, [projected_doi(*case) for case in cases])

@unittest.skipUnless(importlib.util.find_spec('flask') and importlib.util.find_spec('dotenv'), 'Flask/python-dotenv unavailable')
class AuthHttpTests(unittest.TestCase):
    def test_admin_flow_and_doi_export(self):
        # Isolated state; never clear or mutate the packaged workbook/database.
        with tempfile.TemporaryDirectory() as tmp:
            env = {k:v for k,v in os.environ.items() if not k.startswith(('SCM_','VERCEL','BLOB_'))}
            env.update(SCM_DATA_DIR=tmp, SCM_SECRET_KEY='test-only-session-secret-1234567890', SCM_ADMIN_PASSWORD='test-admin-unique-password', SCM_COOKIE_SECURE='0')
            code = '''
import app
from dashboard.auth import safe_next
from io import BytesIO
from openpyxl import load_workbook
c=app.app.test_client()
assert c.get('/api/session').json['role']=='guest'
assert c.post('/admin/clear-data',json={}).status_code==401
assert c.post('/login',data={'password':'test-admin-unique-password'}).status_code==403
assert c.get('/login').status_code==200
with c.session_transaction() as s: token=s['csrf_token']
assert c.post('/login',data={'password':'bad','csrf_token':token}).status_code==401
assert c.post('/login',data={'password':'test-admin-unique-password','csrf_token':token},headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
r=c.post('/login?next=//example.com',data={'password':'test-admin-unique-password','csrf_token':token})
assert r.status_code==303 and r.location=='/'
assert c.get('/api/session').json['role']=='admin'
assert b'id="clearAllDataBtn"' in c.get('/aging/').data or b'id="clearAllDataBtn"' in c.get('/aging').data
with c.session_transaction() as s: fresh=s['csrf_token']
assert fresh != token
assert c.post('/admin/clear-data',json={}).status_code==403
assert c.post('/logout').status_code==403
assert c.post('/logout',data={'csrf_token':fresh}).status_code==303
assert c.get('/api/session').json['role']=='guest'
for value in ['//evil.example','/\\\\evil.example','/%2Fevil.example','/\\n/evil.example','https://evil.example']:
    assert safe_next(value)=='/'
assert safe_next('/?tab=simulator')=='/?tab=simulator'
for i in range(8):
    c.get('/login')
    with c.session_transaction() as s: token=s['csrf_token']
    assert c.post('/login',data={'password':'bad','csrf_token':token}).status_code==401
assert c.post('/login',data={'password':'bad','csrf_token':token}).status_code==429
payload={'branch':'MUTI BATANGAS','items':[{'model':'RAIDER150 FI BLADE','brand':'SUZUKI','requested_qty':1}]}
r=c.post('/api/export/request',json=payload)
assert r.status_code==200
assert load_workbook(BytesIO(r.data),data_only=True).active['J8'].value==90
payload['items'][0]['requested_qty']=1.5
assert c.post('/api/export/request',json=payload).status_code==400
'''
            subprocess.run([sys.executable,'-c',code],cwd=ROOT,env=env,check=True)
