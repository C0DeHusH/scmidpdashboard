"""Run in a separate process. Only a temporary local store is used."""
import os, secrets, sys, tempfile
from pathlib import Path
from io import BytesIO
from openpyxl import Workbook

if __name__ != '__main__':
    raise RuntimeError('Run this test as a separate script.')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    password=secrets.token_hex(16)
    os.environ.update(SCM_DATA_DIR=tmp, SCM_ADMIN_PASSWORD=password)
    for key in ('VERCEL','VERCEL_ENV','BLOB_READ_WRITE_TOKEN','BLOB_STORE_ID','VERCEL_OIDC_TOKEN'):
        os.environ[key]=''
    import app
    client=app.app.test_client()
    headers={'Origin':'http://localhost'}
    assert client.post('/login',headers=headers,data=dict(username='admin',password=password)).status_code==303
    def upload(path,name,content):
        response=client.post(path,headers=headers,data={'file':(BytesIO(content),name)})
        assert response.status_code==200,response.get_data(as_text=True)
        return response.get_json()
    endpoint='/api/allocation/import'
    a=upload(endpoint,'plan.csv',b'Branch,Model,Qty,Priority\nTupi,A,2,Priority\nBanga,B,4,Normal')
    b=upload(endpoint,'other.csv',b'Branch,Model,Qty,Priority\nBanga,B,4,Normal\nTupi,A,2,Priority Allocation')
    assert a['signatures'][0]!=b['signatures'][0] and a['signatures'][1]==b['signatures'][1]
    c=upload(endpoint,'plan.csv',b'Branch,Model,Qty,Priority\nTupi,A,3,Priority\nBanga,B,4,Normal')
    assert set(c['signatures']).isdisjoint(a['signatures'])
    initial=client.get('/api/allocation').get_json()
    payload=dict(rows=a['rows'],revision=initial['revision'],week_start=initial['week_start'],import_signatures=a['signatures'])
    assert client.post('/api/allocation/save',headers=headers,json=payload).status_code==200
    saved=client.get('/api/allocation').get_json()
    assert set(saved['import_signatures'])==set(a['signatures'])
    assert client.post('/api/allocation/close',headers=headers,json=dict(revision=saved['revision'],confirm_week=saved['week_start'])).status_code==200
    assert not client.get('/api/allocation').get_json()['import_signatures']
    assert Path(tmp).resolve() in app.ACTIVE_IMPORT.resolve().parents
    wb=Workbook()
    wb.save(app.ACTIVE_IMPORT)
    content=app.ACTIVE_IMPORT.read_bytes()
    assert upload('/api/import','copy.xlsx',content)['duplicate']
    assert app.ACTIVE_IMPORT.read_bytes()==content
    print('File comparison, saved history, rollover and duplicate consolidated workbook passed.')
