"""Create a normalized schedule review workbook; not the official Beta SCH template."""
import sqlite3, sys
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

db_path, project_id, output = sys.argv[1:4]
con=sqlite3.connect(db_path); con.row_factory=sqlite3.Row
rows=con.execute('''SELECT source_row,description,item_code,unit,quantity,spares_quantity,reconciled_quantity,mapped_erp_code,mapping_status FROM schedule_lines WHERE project_id=? ORDER BY source_row,rowid''',(project_id,)).fetchall()
wb=Workbook(); ws=wb.active; ws.title='Schedule Review'
headers=['Source row','Description','Source item code','Unit','Base quantity','Spares quantity','Reconciled quantity','Mapped ERP code','Mapping status']
ws.append(headers)
for r in rows: ws.append([r['source_row'],r['description'],r['item_code'],r['unit'],r['quantity'],r['spares_quantity'],r['reconciled_quantity'],r['mapped_erp_code'],r['mapping_status']])
for cell in ws[1]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='2456B8'); cell.alignment=Alignment(wrap_text=True)
for col in ws.columns:
    width=min(max(max(len(str(c.value or '')) for c in col)+2,12),48); ws.column_dimensions[get_column_letter(col[0].column)].width=width
ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
ws.sheet_view.showGridLines=False
wb.save(output); con.close()
