"""Read first worksheet from .xlsx to JSON rows using openpyxl."""
import json,sys
from pathlib import Path
from openpyxl import load_workbook
p=Path(sys.argv[1]); wb=load_workbook(p,read_only=True,data_only=True)
ws=wb[wb.sheetnames[0]]; vals=ws.iter_rows(values_only=True)
try: headers=[str(x or '').strip().lower().replace(' ','_') for x in next(vals)]
except StopIteration: headers=[]
rows=[]
for row in vals:
 d={h:(str(v).strip() if v is not None else '') for h,v in zip(headers,row)}
 if any(d.values()): rows.append(d)
print(json.dumps(rows,ensure_ascii=False))
