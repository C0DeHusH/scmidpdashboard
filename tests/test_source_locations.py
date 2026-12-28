import tempfile,unittest
from datetime import date
from pathlib import Path
from io import BytesIO
from openpyxl import load_workbook
from dashboard import allocation as a, weekly

class SourceTests(unittest.TestCase):
    def test_source_list(self):
        wb=load_workbook(BytesIO(a.build_xlsx()))
        sheet=wb.active
        self.assertEqual(sheet['G1'].value,'Allocation Date')
        self.assertEqual(sheet['H1'].value,'Source Location')
        rule=next(x for x in sheet.data_validations.dataValidation if x.type=='list')
        self.assertIn('H2',rule)
        self.assertIn('H1048576',rule)
        self.assertFalse(rule.showDropDown)
        self.assertEqual(rule.formula1,'"'+','.join(a.source_locations())+'"')
        wb.close()
    def test_separate_sources(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'alloc.csv'
            p.write_text('Model,Branch,Quantity,Allocation Date,Source Location\nM,Tupi,6,2026-12-28,Greatwall\nM,Tupi,2,2026-12-28,Gensan\n')
            rows=a.read_import(p,{})
            self.assertEqual([x['source'] for x in rows],['GREATWALL','GENSAN'])
            plan=dict(week_start='2026-12-28',rows=rows)
            plan['rows'][0]['delivered']=3
            current=weekly.active(plan,{},date.today())
            next_plan=weekly.close(plan,current,'test')
            self.assertEqual([(r['source'],r['quantity']) for r in next_plan['rows']],[('GREATWALL',3),('GENSAN',2)])
            x=Path(d)/'export.xlsx'
            x.write_bytes(a.build_xlsx(current['rows']))
            self.assertEqual([r['source'] for r in a.read_import(x,{})],['GREATWALL','GENSAN'])
            p.write_text('Model,Branch,Quantity,Source Location\nM,Tupi,6,Unknown\n')
            with self.assertRaises(ValueError):a.read_import(p,{})
