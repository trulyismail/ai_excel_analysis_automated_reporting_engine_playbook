from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.comments import Comment

def create(path):
 w=Workbook(); s=w.active; s.title='Sales'
 s.append(['Date','Product','Revenue','Cost','Quantity','Order ID'])
 for row in [(datetime(2026,1,1),'Notebook',100,60,10,'A001'),(datetime(2026,1,31),'Pen',50,20,25,'A002'),(datetime(2026,2,1),'Notebook',200,120,20,'A003'),(datetime(2026,2,28),'Pen',80,90,40,'A004')]: s.append(row)
 s.freeze_panes='A2'; s.auto_filter.ref=s.dimensions
 for row in s:
  for cell in row: cell.font=Font(name='Calibri',size=11,color='0000FF' if cell.row>1 else 'FFFFFF'); cell.fill=PatternFill('solid',fgColor='18392F' if cell.row==1 else 'F7F5EF')
 for col in 'ABCDEF': s.column_dimensions[col].width=20
 for row in s.iter_rows(min_row=2):
  row[0].number_format='yyyy-mm-dd'
  for cell in row[2:4]: cell.number_format='#,##0.00'
 s['A1'].comment=Comment('Fictional sample. Editable inputs are rows 2 onward. Dates must be Excel dates or YYYY-MM-DD.','Ledger')
 s['C1'].comment=Comment('Fictional USD line revenue, not unit price. No taxes or discounts.','Ledger')
 s['D1'].comment=Comment('Fictional USD line cost. Expected totals: revenue 430; cost 290; gross profit 140; units 95; average order value 107.50.','Ledger')
 n=w.create_sheet('Read me'); n.append(['Fictional sales sample - not client data']); n.append(['Edit the blue input cells in Sales. Each row is an order line.']); n.append(['USD; revenue and cost are line totals. Cost excludes operating expenses.']); n.append(['All dates, products, amounts and order identifiers are fictional.']); n.column_dimensions['A'].width=100
 for row in n:
  for cell in row: cell.font=Font(name='Calibri',size=11)
 Path(path).parent.mkdir(parents=True,exist_ok=True); w.save(path)
if __name__=='__main__':
 create('.tmp/sample_sales.xlsx'); print('Created .tmp/sample_sales.xlsx (fictional USD sales).')
