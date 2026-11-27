"""Generate fictional acceptance fixtures; never sends emails or calls AI."""
import csv, json, shutil, zipfile
from pathlib import Path
from datetime import datetime
from fractions import Fraction
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.cell import WriteOnlyCell
from tools.analyze_sales import analyze, ValidationError
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'/'client-test-pack'
HEAD=['Date','Product','Revenue','Cost','Quantity','Order ID']
manifest=[]

def fmt(value):
 value=Fraction(value); sign='-' if value<0 else ''; value=abs(value)*100
 cents=(2*value.numerator+value.denominator)//(2*value.denominator)
 return f'{sign}{cents//100}.{cents%100:02d}'

def oracle(rows,headers):
 indexes={name:i for i,name in enumerate(headers)}
 revenue=sum((Fraction(str(r[indexes['Revenue']])) for r in rows),Fraction())
 cost=sum((Fraction(str(r[indexes['Cost']])) for r in rows),Fraction())
 metrics={'revenue':fmt(revenue),'cost':fmt(cost),'profit':fmt(revenue-cost)}
 if 'Quantity' in indexes: metrics['units']=fmt(sum(Fraction(str(r[indexes['Quantity']])) for r in rows))
 metrics['margin_percent']=fmt((revenue-cost)/revenue*100) if revenue else None
 metrics['average_order_value']=fmt(revenue/len({r[indexes['Order ID']] for r in rows})) if 'Order ID' in indexes else None
 return metrics

def write_book(path,headers,rows,sheet='Sales',note=''):
 w=Workbook(write_only=True);s=w.create_sheet(sheet);s.freeze_panes='A2'
 for i,h in enumerate(headers,1):
  from openpyxl.utils import get_column_letter
  s.column_dimensions[get_column_letter(i)].width=23
 cells=[]
 for h in headers:
  c=WriteOnlyCell(s,value=h);c.font=Font(name='Arial',bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='18392F');cells.append(c)
 s.append(cells)
 for row in rows:
  cells=[]
  for j,value in enumerate(row):
   if headers[j]=='Date' and isinstance(value,str):
    try: value=datetime.strptime(value,'%Y-%m-%d')
    except ValueError: pass
   c=WriteOnlyCell(s,value=value);c.font=Font(name='Arial',size=11,color='0000FF')
   if headers[j]=='Date': c.number_format='yyyy-mm-dd'
   if headers[j] in ('Revenue','Cost'): c.number_format='#,##0.00;[Red](#,##0.00)'
   cells.append(c)
  s.append(cells)
 s.auto_filter.ref=f'A1:{__import__("openpyxl").utils.get_column_letter(len(headers))}{len(rows)+1}'
 n=w.create_sheet('Read me');n.column_dimensions['A'].width=110
 for text in ['FICTIONAL TEST DATA - not real client history.',note,'Blue cells are editable input values. Data headers remain on row 1.','Each row is an order line. Revenue and cost are line totals, not unit prices.','USD; taxes and discounts excluded; cost excludes operating expenses.','All data values were invented for testing. Expected results are in expected_results.csv.','Valid date format: Excel date or YYYY-MM-DD. Numbers are numeric values without currency symbols.']:
  c=WriteOnlyCell(n,value=text);c.font=Font(name='Arial',size=11);n.append([c])
 w.save(path)

def case(name,rows,headers=None,expected='pass',error='',note='',sheet='Sales',warning=''):
 headers=headers or HEAD
 x=OUT/'xlsx'/f'{name}.xlsx';write_book(x,headers,rows,sheet,note)
 with (OUT/'csv'/f'{name}.csv').open('w',newline='',encoding='utf-8-sig') as f:
  wr=csv.writer(f);wr.writerow(headers);wr.writerows(rows)
 entry={'case':name,'xlsx':'xlsx/'+x.name,'csv':'csv/'+name+'.csv','expected':expected,'expected_error_contains':error,'expected_warning_contains':warning,'notes':note}
 if expected=='pass': entry.update(rows=len(rows),metrics=oracle(rows,headers))
 manifest.append(entry)
 return entry

def main():
 from app import settings
 settings.MAX_DATA_ROWS=100000
 settings.MAX_EXPANDED_MB=100
 # This pack intentionally tests the original pilot boundaries, not current upload defaults.
 for d in ('xlsx','csv'): (OUT/d).mkdir(parents=True,exist_ok=True)
 months=[[(100,60),(50,20),(200,120),(80,90)],[(120,70),(80,30),(300,180),(100,70)],[(80,50),(40,20),(140,90),(60,40)],[(150,80),(120,60),(350,200),(180,100)],[(90,55),(60,30),(250,150),(100,65)]]
 histories=[]
 for month,amounts in enumerate(months,1):
  rows=[[f'2026-{month:02d}-{day:02d}',product,revenue,cost,qty,f'M{month}-O{i}'] for i,((revenue,cost),day,product,qty) in enumerate(zip(amounts,[1,10,20,28],['Notebook','Pen','Notebook','Pen'],[10,25,20,40]),1)]
  histories.append(rows);case(f'0{month}_historical_{month:02d}_valid',rows,note='Fictional complete monthly sales for accuracy testing. Do not mistake transaction date coverage for confirmed period completeness.')
 base=histories[0]
 case('06_empty_sheet',[],expected='reject',error='No data rows',note='Headers only: must reject, not produce zero-valued success.')
 case('07_missing_cost',[[r[i] for i in (0,1,2,4,5)] for r in base],[HEAD[i] for i in (0,1,2,4,5)],expected='reject',error='Missing column: Cost')
 case('08_extra_columns',[r+['North','Fictional channel'] for r in base],HEAD+['Region','Channel'],note='Extra columns are ignored; KPIs must equal January.')
 rows=[r[:] for r in base];rows[0][0]='31/31/2026';case('09_wrong_date',rows,expected='reject',error='use Excel dates')
 case('10_duplicate_rows',base+[base[0][:]],warning='duplicate-looking',note='Duplicate is retained: totals increase; AOV still uses four distinct orders.')
 case('11_negative_returns',[['2026-01-02','Notebook',100,60,10,'R1'],['2026-01-03','Notebook',-20,-12,-2,'R2'],['2026-01-04','Loss product',10,15,1,'R3']],note='Return reverses revenue and cost. Loss product must be flagged for negative gross profit.')
 rows=[r[:] for r in base];rows[1][3]=None;case('12_blank_required_cost',rows,expected='reject',error='cost must be a finite number')
 case('13_french_headers',base,['Date','Produit','Chiffre affaires','Cout','Quantite','Commande'],expected='reject',error='Missing column: Product',note='Rejected by the current English profile; valid French support requires explicit column mapping.')
 case('14_wrong_sheet',base,sheet='Ventes',expected='reject',error='Required sheet: Sales',note='CSV cannot represent sheet names; its CSV copy cannot reproduce this defect.')
 rows=[r[:] for r in base];rows[0][2]='one hundred';case('15_text_in_numeric_column',rows,expected='reject',error='revenue must be a finite number')
 case('16_zero_revenue',[['2026-01-01','Sample',0,20,1,'Z1']],note='Gross margin is unavailable, gross profit is -20.00; no divide-by-zero error.')
 case('17_optional_columns_absent',[r[:4] for r in base],HEAD[:4],warning='no order IDs',note='Units and AOV unavailable; core totals remain correct.')
 case('18_monthly_drop',histories[1]+histories[2],note='Default profile: no comparison because complete_months is empty. With supplied profile, March revenue falls 46.67% versus February. This is monthly total revenue, NOT weekly product revenue.')
 for i,rows in enumerate(histories[:4],1): case(f'19_load_batch_{i}',rows,note='Submit four separate uploads quickly or in separate tabs to test the single-worker queue. Each creates its own report.')
 large=[['2026-01-01','Bulk product',10,6,1,f'B{i}'] for i in range(100000)]
 case('20_large_100000_rows',large,note='At the accepted row limit. Revenue 1,000,000; cost 600,000; gross profit 400,000.')
 case('21_too_many_rows_100001',large+[large[0]],expected='reject',error='Maximum 100,000 data rows',note='Row-limit rejection; file size remains below 10 MB.')
 corrupt=OUT/'xlsx/22_corrupted_file.xlsx';corrupt.write_bytes(b'Intentionally corrupted fixture. This is not an Excel ZIP archive.')
 manifest.append({'case':'22_corrupted_file','xlsx':'xlsx/'+corrupt.name,'csv':'','expected':'reject','expected_error_contains':'not a readable .xlsx','notes':'Intentionally unopenable; no equivalent structured CSV.'})
 oversized=OUT/'xlsx/23_over_10mb.xlsx';shutil.copyfile(OUT/'xlsx/01_historical_01_valid.xlsx',oversized)
 with zipfile.ZipFile(oversized,'a',compression=zipfile.ZIP_STORED) as archive: archive.writestr('test_size_padding.bin',b'X'*(10*1024*1024))
 manifest.append({'case':'23_over_10mb','xlsx':'xlsx/'+oversized.name,'csv':'','expected':'upload_reject','expected_error_contains':'Maximum file size','notes':'Valid XLSX archive padded beyond 10 MB. Reject at upload, before processing.'})
 profile=json.loads((ROOT/'config/sales.json').read_text());profile['name']='Fictional complete February and March';profile['complete_months']=['2026-02','2026-03']
 (OUT/'monthly_comparison_profile.json').write_text(json.dumps(profile,indent=2))
 checks=[]
 for e in manifest:
  if e['expected']=='upload_reject':
   assert (OUT/e['xlsx']).stat().st_size>10*1024*1024;checks.append({'case':e['case'],'check':'size guard fixture verified'});continue
  try: result=analyze(OUT/e['xlsx'],currency='USD')
  except ValidationError as exc:
   assert e['expected']=='reject' and e['expected_error_contains'] in str(exc),(e['case'],str(exc))
   checks.append({'case':e['case'],'check':'expected rejection verified','observed':str(exc)});continue
  assert e['expected']=='pass',(e['case'],'unexpected success')
  assert result['rows']==e['rows'] and result['metrics']==e['metrics'],(e['case'],result['metrics'],e['metrics'])
  if e.get('expected_warning_contains'): assert any(e['expected_warning_contains'] in w for w in result['warnings'])
  if e['case']=='11_negative_returns': assert any('Loss product: negative' in x for x in result['observations'])
  checks.append({'case':e['case'],'check':'all KPI totals verified against independent Fraction oracle'})
 drop=analyze(OUT/'xlsx/18_monthly_drop.xlsx',profile,currency='USD');assert any('-46.67%' in s for s in drop['observations'])
 (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
 (OUT/'verification.json').write_text(json.dumps(checks,indent=2))
 cols=['case','expected','rows','revenue','cost','profit','units','margin_percent','average_order_value','expected_error_contains','expected_warning_contains','notes']
 with (OUT/'expected_results.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=cols);writer.writeheader()
  for e in manifest: writer.writerow({k:(e.get('metrics',{}).get(k) if k in ('revenue','cost','profit','units','margin_percent','average_order_value') else e.get(k,'')) for k in cols})
 print(f'Generated and checked {len(manifest)} Excel fixtures and {len(list((OUT/"csv").glob("*.csv")))} CSV copies in {OUT}')
if __name__=='__main__': main()
