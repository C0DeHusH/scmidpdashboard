"""Allocation planning regression checks; all mutations use isolated runtime state."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from io import BytesIO

from openpyxl import load_workbook

from dashboard.allocation import catalog, normalize_rows, enrich, build_xlsx, read_import
from dashboard.metrics import DashboardStore

ROOT = Path(__file__).resolve().parents[1]


class AllocationPlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs = catalog(DashboardStore(ROOT / "data/MC_Dashboard_IMPORT.xlsx").raw_records)

    def test_original_sample_import_and_export(self):
        rows = read_import(ROOT / "examples/Unit_Allocation_User_Sample.xlsx", self.refs)
        enriched = enrich(rows, self.refs)
        self.assertEqual(len(rows), 206)
        self.assertEqual(sum(not r["matched"] for r in enriched), 3)
        data = build_xlsx(enriched, "2026-12-28")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "export.xlsx"
            path.write_bytes(data)
            self.assertEqual(read_import(path, self.refs), rows)
        wb = load_workbook(BytesIO(data), read_only=True)
        self.assertEqual(wb.sheetnames, ["Allocation", "Area Summary", "Plan Info"])
        self.assertEqual(sum(r["quantity"] for r in rows), sum(row[3] for row in list(wb["Allocation"].values)[1:]))
        wb.close()

    def test_validation_and_projection(self):
        ref = next(r for r in self.refs.values() if r["ads"] and r["ads"] > 0)
        row = {**ref, "quantity": 3, "remarks": "=1+1"}
        normalized = normalize_rows([row], self.refs)
        rendered = enrich(normalized, self.refs)[0]
        self.assertGreater(rendered["projected_doi"], 0)
        wb = load_workbook(BytesIO(build_xlsx([rendered])))
        self.assertEqual(wb.active["E2"].data_type, "s")
        wb.close()
        for qty in [-1, 0, 1.5, True, float("inf"), "abc"]:
            with self.assertRaises(ValueError):
                normalize_rows([{**row, "quantity": qty}], self.refs)
        with self.assertRaises(ValueError):
            normalize_rows([row, row], self.refs)

    def test_http_and_persistence(self):
        with tempfile.TemporaryDirectory() as state_dir:
            env = {k:v for k,v in os.environ.items() if not k.startswith(("VERCEL","BLOB_","SCM_"))}
            env["SCM_DATA_DIR"] = state_dir
            code = """
import app
from pathlib import Path
from io import BytesIO
from openpyxl import load_workbook
c=app.app.test_client()
import os,secrets
from werkzeug.security import generate_password_hash
pw=secrets.token_urlsafe(24)
os.environ['SCM_ADMIN_HASH']=generate_password_hash(pw)
assert c.post('/access/enter',json={'role':'admin','password':pw}).status_code==200
assert c.get('/?tab=allocation').status_code==200
assert b'id="allocationTab"' in c.get('/').data
assert b'tab=allocation' in c.get('/aging/').data
assert c.get('/api/delivery').status_code==404
p=c.get('/api/allocation').json
assert len(p['catalog'])==1850 and not p['rows']
row={**p['catalog'][0], 'quantity':3, 'remarks':'allocation test'}
payload={'rows':[row],'week_start':'2026-12-28','revision':p['revision']}
assert c.post('/api/allocation/save', json=payload, headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
saved=c.post('/api/allocation/save',json=payload)
assert saved.status_code==200, saved.data
assert Path(app.ALLOCATION_PLAN).exists()
assert c.get('/api/allocation').json['rows'][0]['quantity']==3
assert c.post('/api/allocation/save',json=payload).status_code==409
invalid={**payload,'revision':saved.json['revision'],'rows':[{**row,'quantity':1.5}]}
assert c.post('/api/allocation/save',json=invalid).status_code==400
assert c.get('/api/allocation').json['rows'][0]['quantity']==3
export=c.post('/api/allocation/export',json=payload)
assert export.status_code==200
w=load_workbook(BytesIO(export.data),read_only=True);assert w.active['D2'].value==3;w.close()
template=c.get('/api/allocation/template')
assert template.status_code==200
w=load_workbook(BytesIO(template.data),read_only=True);assert w.active.max_row==1;w.close()
with open('examples/Unit_Allocation_User_Sample.xlsx','rb') as sample:
    imported=c.post('/api/allocation/import',data={'file':(sample,'allocation.xlsx')})
assert imported.status_code==200,imported.data
assert len(imported.json['rows'])==206
assert c.get('/api/allocation').json['rows'][0]['quantity']==3
assert c.post('/api/clear-data',json={'confirmation':'CLEAR DATA'}).status_code==200
assert not Path(app.ALLOCATION_PLAN).exists()
assert c.get('/api/allocation').json['rows']==[]
"""
            subprocess.run([sys.executable,"-c",code],cwd=ROOT,env=env,check=True,timeout=120)


if __name__ == "__main__":
    unittest.main()
