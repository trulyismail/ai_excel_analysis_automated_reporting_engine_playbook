"""Single realistic fictional annual sales export; offline generation and reconciliation."""
import calendar,csv,json,random
from collections import defaultdict
from datetime import datetime,timedelta
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
from openpyxl import Workbook,load_workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
from tools.analyze_sales import analyze
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output'/'business-demo'
R=random.Random(20251126)
CATALOG=[
 ('Wireless Mouse','Accessories',2490,1250),('Mechanical Keyboard','Accessories',8900,4800),('USB-C Dock Pro','Accessories',11900,13200),('Laptop Stand','Accessories',4500,2100),('Webcam HD','Accessories',5900,3100),('Noise Cancelling Headset','Accessories',12900,7600),('USB-C Cable','Accessories',1290,480),('Portable SSD 1TB','Electronics',9900,6800),
 ('Business Laptop 14','Electronics',89900,65000),('Business Laptop 16','Electronics',119900,88000),('Monitor 24','Electronics',15900,10500),('Monitor 27','Electronics',24900,16900),('Wi-Fi Router','Electronics',7900,4700),('Laser Printer','Electronics',21900,15800),('Tablet 10','Electronics',29900,20500),('Conference Speaker','Electronics',14900,9000),
 ('Ergonomic Chair','Furniture',22900,13200),('Standing Desk','Furniture',39900,24500),('Meeting Table','Furniture',54900,34000),('Storage Cabinet','Furniture',17900,10800),('Desk Lamp','Furniture',3900,1800),('Footrest','Furniture',2990,1350),('Whiteboard','Furniture',6900,3400),('Visitor Chair','Furniture',8900,4900),
 ('Notebook A5 Pack','Office supplies',1590,650),('Ballpoint Pen Box','Office supplies',1190,430),('Copy Paper Case','Office supplies',3290,2200),('Printer Toner','Office supplies',6900,3900),('Desk Organizer','Office supplies',2290,850),('Document Folder Pack','Office supplies',1490,590),('Shipping Label Roll','Office supplies',1890,790),('Packing Tape Set','Office supplies',1690,680)]
REGIONS=[('North America','Toronto'),('Europe','Paris'),('West Africa','Lagos'),('North Africa','Tunis'),('Middle East','Dubai'),('Asia Pacific','Singapore')]
HEAD=['Date','Product','Revenue','Cost','Quantity','Order ID','Line ID','Category','Region','City','Channel','Customer ID','Customer Segment','Sales Rep','Payment Method','Transaction Type','Campaign','Currency']

def fmt(cents): return f'{cents/100:.2f}'
def main():
 OUT.mkdir(parents=True,exist_ok=True);rows=[];amounts=[];order=0;line=0
 volumes=[560,590,650,620,690,720,430,610,760,820,1050,980]
 for month,volume in enumerate(volumes,1):
  for i in range(volume):
   order+=1; oid=f'ORD-2025-{order:06d}'
   day=R.randint(1,calendar.monthrange(2025,month)[1]);date=datetime(2025,month,day)
   region,city=R.choice(REGIONS);channel=R.choices(['Online','Retail store','B2B account'],[45,30,25])[0]
   customer=f'CUS-{R.randint(1,1850):05d}';segment=R.choice(['Small business','Enterprise','Individual']);rep=f'Rep {R.randint(1,18):02d}'
   campaign='Year-end promotion' if month in (11,12) else 'Summer clearance' if month==7 else 'Back-to-work' if month==9 else 'Standard'
   for prod in R.sample(CATALOG,R.choices([1,2,3,4],[20,40,30,10])[0]):
    name,category,price,cost=prod;qty=R.randint(1,8) if channel=='B2B account' else R.randint(1,3)
    discount=R.choice([0,0,5,10,15])+(10 if month==7 else 5 if month in (11,12) else 0)
    revenue_cents=(price*qty*(100-discount)+50)//100
    cost_cents=cost*qty
    if name=='Copy Paper Case' and month>=8: cost_cents=(cost_cents*145+50)//100
    if name=='Business Laptop 14' and month==7: revenue_cents=(revenue_cents*75+50)//100
    line+=1
    row=[date,name,revenue_cents/100,cost_cents/100,qty,oid,f'LN-{line:07d}',category,region,city,channel,customer,segment,rep,R.choice(['Card','Bank transfer','Invoice terms']),'Sale',campaign,'USD']
    rows.append(row);amounts.append((revenue_cents,cost_cents))
 # Returns reverse original line amounts and units while keeping original order IDs.
 original_count=len(rows)
 for index in R.sample(range(original_count),int(original_count*.025)):
  row=rows[index][:];rev,cost=amounts[index];line+=1
  row[0]=min(row[0]+timedelta(days=R.randint(1,14)),datetime(2025,12,31))
  row[2]=-rev/100;row[3]=-cost/100;row[4]=-row[4];row[6]=f'LN-{line:07d}';row[15]='Return'
  rows.append(row);amounts.append((-rev,-cost))
 # Eight exact import duplicates, intentionally retained as realistic quality defects.
 for index in R.sample(range(original_count),8): rows.append(rows[index][:]);amounts.append(amounts[index])
 combined=sorted(zip(rows,amounts),key=lambda item:(item[0][0],item[0][5],item[0][6]));rows=[x[0] for x in combined];amounts=[x[1] for x in combined]
 wb=Workbook(write_only=True);ws=wb.create_sheet('Sales');ws.freeze_panes='C2'
 fonts={'header':Font(name='Arial',size=11,bold=True,color='FFFFFF'),'input':Font(name='Arial',size=10,color='173A30'),'note':Font(name='Arial',size=11)}
 header_fill=PatternFill('solid',fgColor='173A30');alternate=PatternFill('solid',fgColor='F0F4EC')
 widths=[14,30,16,16,12,24,19,22,20,18,20,18,20,16,20,20,25,12]
 for i,width in enumerate(widths,1): ws.column_dimensions[get_column_letter(i)].width=width
 cells=[]
 for name in HEAD:
  c=WriteOnlyCell(ws,value=name);c.font=fonts['header'];c.fill=header_fill;cells.append(c)
 ws.append(cells)
 for i,row in enumerate(rows):
  cells=[]
  for j,value in enumerate(row):
   c=WriteOnlyCell(ws,value=value);c.font=fonts['input']
   if i%2==0: c.fill=alternate
   if j==0: c.number_format='yyyy-mm-dd'
   if j in (2,3): c.number_format='#,##0.00;[Red](#,##0.00)'
   if j==4: c.number_format='0;[Red](0)'
   cells.append(c)
  ws.append(cells)
 ws.auto_filter.ref=f'A1:R{len(rows)+1}'
 guide=wb.create_sheet('Demo Brief');guide.column_dimensions['A'].width=30;guide.column_dimensions['B'].width=110
 notes=[('Business','Northstar Workplace Supply - fictional annual sales export'),('Authenticity','Entirely synthetic. No real client history or personal contact details.'),('Period','January through December 2025; all 12 months represented.'),('Input convention','Every Sales row is an order line or signed return. Amounts are exported source values in USD.'),('Editable inputs','Sales contains input records. Changing them changes the expected results. Filter headers to explore records.'),('Core KPIs','Revenue = sum Revenue; cost = sum Cost; gross profit = revenue minus cost; margin = profit/revenue; AOV = revenue/distinct Order ID.'),('Currency','USD throughout; illustrative multinational sales, not currency conversions. Tax, freight and operating expenses excluded.'),('Returns','Return lines reverse revenue, cost and quantity and retain the original Order ID.'),('Scenario: seasonality','Higher order volumes during November/December; fewer orders and deeper discounts in July.'),('Scenario: product loss','USB-C Dock Pro has cost above selling price across the year.'),('Scenario: cost pressure','Copy Paper Case has higher source costs from August onward.'),('Scenario: promotions','Summer clearance, back-to-work and year-end campaigns mix with standard orders.'),('Scenario: data quality','Eight exact duplicate export rows intentionally remain. Expect a duplicate warning, not silent deletion.'),('Scope of current app','The app analyzes core KPIs and product/month breakdowns. Region/channel/rep/customer columns are realistic context, not implemented analysis dimensions.'),('Comparison limitation','The default app does not flag month changes until complete_months is explicitly configured. Weekly product anomaly detection is not implemented.'),('Not embedded','Missing required columns, corruption and invalid credentials would stop the entire report. Those are separate failure tests, not mixed into this valid demo export.'),('AI role','AI interprets computed figures. Python calculates the metrics. No email or AI call was made to generate this file.')]
 for a,b in notes:
  c1=WriteOnlyCell(guide,value=a);c1.font=Font(name='Arial',bold=True,size=11);c2=WriteOnlyCell(guide,value=b);c2.font=fonts['note'];c2.alignment=Alignment(wrap_text=True,vertical='top');guide.append([c1,c2])
 guide.freeze_panes='A2'
 path=OUT/'Northstar_2025_Business_Sales_Demo.xlsx';wb.save(path)
 with (OUT/'Northstar_2025_Business_Sales_Demo.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.writer(f);writer.writerow(HEAD)
  for row in rows: writer.writerow([row[0].strftime('%Y-%m-%d'),*row[1:]])
 rev=sum(v[0] for v in amounts);cost=sum(v[1] for v in amounts);orders=len({row[5] for row in rows})
 def decimal_fmt(value): return str(value.quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
 expected={'revenue':fmt(rev),'cost':fmt(cost),'profit':fmt(rev-cost),'units':f'{sum(row[4] for row in rows)}.00','margin_percent':decimal_fmt(Decimal(rev-cost)/Decimal(rev)*100),'average_order_value':decimal_fmt(Decimal(rev)/100/orders)}
 result=analyze(path,currency='USD');assert result['metrics']==expected,(result['metrics'],expected)
 assert result['rows']==len(rows) and len(result['products'])==32 and len(result['months'])==12
 assert any('8 duplicate-looking' in s for s in result['warnings'])
 assert any('USB-C Dock Pro: negative' in s for s in result['observations'])
 # Independently reconcile every product and monthly subtotal using integer cents.
 for key,index in [('products',1),('months',0)]:
  groups=defaultdict(lambda:[0,0])
  for row,(r,c) in zip(rows,amounts):
   name=row[index].strftime('%Y-%m') if index==0 else row[index];groups[name][0]+=r;groups[name][1]+=c
  for group in result[key]:
   r,c=groups[group['name']];assert (group['revenue'],group['cost'],group['profit'])==(fmt(r),fmt(c),fmt(r-c))
 summary={'fictional':True,'rows':len(rows),'orders':orders,'products':32,'regions':6,'months':12,'return_lines':sum(r[15]=='Return' for r in rows),'duplicate_rows':8,'currency':'USD','verified_metrics':expected,'monthly_totals':result['months'],'product_totals':result['products'],'warnings':result['warnings'],'observations':result['observations']}
 (OUT/'verified_demo_results.json').write_text(json.dumps(summary,indent=2))
 print(json.dumps({k:v for k,v in summary.items() if k not in ('monthly_totals','product_totals','warnings','observations')},indent=2));print('Workbook:',path)
if __name__=='__main__': main()
