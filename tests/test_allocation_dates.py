from datetime import date, datetime
from pathlib import Path
import tempfile, unittest
from dashboard import allocation as a, weekly

class DateTests(unittest.TestCase):
    def test_template_import_save_forward(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv=Path(tmp)/'lines.csv'
            csv.write_text('Model,Branch,Quantity,Allocation Date\nModel A,Tupi,5,12/28/2026\n')
            rows=a.read_import(csv,{})
            self.assertEqual(rows[0]['allocation_date'],'2026-12-28')
            path=Path(tmp)/'stored.json'
            plan={'week_start':'2026-12-28','rows':rows}
            a.save_plan(path,plan)
            current=weekly.active(a.load_plan(path),{},date.today())
            new=weekly.close(plan,current,'2027-01-02')
            self.assertEqual(new['rows'][0]['allocation_date'],'2026-12-28')
            self.assertEqual(new['history'][0]['rows'][0]['allocation_date'],'2026-12-28')
            self.assertEqual(a.allocation_date(datetime(2026,12,28),1),'2026-12-28')
            self.assertEqual(a.allocation_date('',1),'')
            with self.assertRaises(ValueError):a.allocation_date('2026-02-30',1)
            book=Path(tmp)/'draft.xlsx'
            book.write_bytes(a.build_xlsx(current['rows'],plan['week_start']))
            self.assertEqual(a.read_import(book,{})[0]['allocation_date'],'2026-12-28')
