"""Guest unified import integration test, isolated from real runtime state."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class DirectImportTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('flask') and importlib.util.find_spec('dotenv'), 'Flask/python-dotenv not installed')
    def test_guest_import_and_admin_boundaries(self):
        with tempfile.TemporaryDirectory() as state_dir:
            env = {k: v for k, v in os.environ.items() if not k.startswith(('VERCEL', 'BLOB_', 'SCM_'))}
            env.update(SCM_DATA_DIR=state_dir, SCM_SECRET_KEY='test-only-isolated-secret-1234567890')
            code = '''
from io import BytesIO
import app
c = app.app.test_client()
for path in ('/', '/aging/'):
    r = c.get(path)
    assert r.status_code == 200, (path, r.status_code)
    assert b'data-open-unified-import' in r.data
    assert b'id="unifiedImportModal"' in r.data
    assert b'id="clearAllDataBtn"' not in r.data
assert c.get('/api/session').json['role'] == 'guest'
assert c.post('/admin/clear-data', json={'confirmation':'CLEAR DATA'}).status_code == 401
assert c.post('/api/management/allocations', json={}).status_code == 200
assert c.post('/api/export/request', json={}).status_code == 400
assert c.post('/api/import', headers={'Sec-Fetch-Site':'cross-site'}).status_code == 403
with app.DATA_FILE.open('rb') as f:
    r = c.post('/api/import', data={'file': (f, 'test.xlsx')}, content_type='multipart/form-data')
assert r.status_code == 200, r.get_data(as_text=True)
assert r.json['ok']
assert r.json['modules']['scm']['records'] == 1850
assert r.json['modules']['aging']['rows'] == 6270
assert r.json['modules']['kpi']['weekly_periods'] == 5
assert app.ACTIVE_IMPORT.read_bytes() == app.DATA_FILE.read_bytes()
assert c.get('/api/session').json['role'] == 'guest'
assert c.get('/api/bootstrap').status_code == 200
before = app.ACTIVE_IMPORT.read_bytes()
r = c.post('/api/import', data={'file': (BytesIO(b'not a workbook'), 'bad.xlsx')})
assert r.status_code == 400, r.get_data(as_text=True)
assert app.ACTIVE_IMPORT.read_bytes() == before
assert app.aging_record_count() == 6270
'''
            subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env, check=True, timeout=120)

if __name__ == '__main__':
    unittest.main()
