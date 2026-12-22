import json, subprocess, tempfile, unittest
from pathlib import Path
from openpyxl import Workbook

class SpreadsheetTests(unittest.TestCase):
    def test_reads_first_sheet_as_header_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'items.xlsx'; w=Workbook(); s=w.active; s.append(['Code','Description','Unit Rate']); s.append(['PD-01','Presence detector',500]); w.save(p)
            script=Path(__file__).resolve().parents[1]/'read_spreadsheet.py'
            result=subprocess.run(['python',str(script),str(p)],capture_output=True,text=True,check=True)
            rows=json.loads(result.stdout)
            self.assertEqual(rows[0]['code'],'PD-01'); self.assertEqual(rows[0]['unit_rate'],'500')

if __name__=='__main__': unittest.main()
