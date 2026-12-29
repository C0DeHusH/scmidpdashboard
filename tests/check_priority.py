"""Run with python tests/check_priority.py."""
from pathlib import Path
from datetime import date
from tempfile import TemporaryDirectory
from io import BytesIO
import sys
import openpyxl
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard import allocation as a, weekly, monitor

with TemporaryDirectory() as tmp:
    path = Path(tmp) / 'raw.xlsx'
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Raw'
    ws.append(['Standard Description','Branch','Suggested Transfer','Priority'])
    ws.append(['One','Tupi',1.5,'Urgent'])
    ws.append(['One','Tupi',0,None])
    ws.append(['One','Tupi',2,'Normal'])
    ws.append(['Two','Tupi',1,'Priority'])
    wb.save(path)
    refs = a.catalog([dict(branch='Tupi',area='South',model='One',brand='Demo',inventory=2,sales_3m=90),
                      dict(branch='Banga',area='North',model='Two',brand='Demo',inventory=8)])
    rows = a.read_import(path,refs)
    assert [r['quantity'] for r in rows]==[2,2,1]
    assert len({r['key'] for r in rows})==3
    plan = dict(week_start='2026-12-28',rows=rows)
    current = weekly.active(plan,refs,date.today())
    new = current['rows'][-1]
    assert new['area']=='South' and new['brand']=='Demo' and new['inventory'] is None and new['doi'] is None
    closed = weekly.close(plan,current,'2027-01-02')
    for lines in (closed['rows'],closed['history'][0]['rows']):
        assert [r['priority'] for r in lines]==[True,False,True]
    path.write_bytes(monitor.export([current]))
    assert monitor.distribution(path,plan['week_start'])[1][0]['priority']
    draft = openpyxl.load_workbook(BytesIO(a.build_xlsx(current['rows'])))
    assert draft.active['P2'].value=='Priority Allocation' and draft.active['P3'].value=='Normal'
    print('Raw, priority, new model, Excel, archive and carryover passed.')
