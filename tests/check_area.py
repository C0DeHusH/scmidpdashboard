"""Check import, draft export and rollover without touching operational data."""
from datetime import date
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard import allocation as a, weekly

def run():
    refs = a.catalog([dict(branch='Tupi', model='Test', brand='Demo', area='SCM area')])
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'allocation.xlsx'
        wb = load_workbook(BytesIO(a.build_xlsx()))
        sheet = wb.active
        assert [c.value for c in sheet[1]][6:] == ['Allocation Date','Source Location','Area','Priority']
        sheet.append(['Test','Tupi','A',6,'','Demo','2026-12-28','GREATWALL','Area V'])
        sheet.append(['Other','Sample','A',7,'','Demo','2026-12-28','GENSAN','Area VI'])
        wb.save(path)
        rows = a.read_import(path, refs)
        plan = dict(week_start='2026-12-28',rows=rows,history=[])
        current = weekly.active(plan,refs,date.today())
        expected=['Area V','Area VI']
        assert [r['area'] for r in current['rows']]==expected
        carried=weekly.close(plan,current,'2027-01-02')
        assert [r['area'] for r in carried['rows']]==expected
        assert [r['area'] for r in carried['history'][0]['rows']]==expected
        exported=load_workbook(BytesIO(a.build_xlsx(current['rows'],plan['week_start'])))
        assert exported.active['I2'].value=='Area V'
        assert exported['Area Summary']['A3'].value=='Area VI'
        for first in [False,True]:
            if first:sheet.delete_cols(9)
            else:sheet['I2'].value=None
            wb.save(path)
            assert a.enrich(a.read_import(path,refs),refs)[0]['area']=='SCM area'
        csv=path.with_suffix('.csv')
        csv.write_text('Branch,Area,Quantity,Model\nTupi,Area III-A,3,Test\n')
        assert a.read_import(csv,refs)[0]['area']=='Area III-A'
    print('Area template, Excel/CSV, legacy import, export, history and carryover passed.')

if __name__=='__main__':
    run()
