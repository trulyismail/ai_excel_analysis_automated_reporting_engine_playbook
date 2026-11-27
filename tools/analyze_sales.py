"""Strict input profile; currency and business semantics must be agreed before client use."""
import calendar, json, zipfile
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from openpyxl import load_workbook
from app.settings import ROOT, env
from app import settings
class ValidationError(ValueError): pass
def money(v): return str(v.quantize(Decimal('.01'), rounding=ROUND_HALF_UP))
def number(v, row, field):
 try:
  if isinstance(v,bool) or v is None: raise ValueError()
  n=Decimal(str(v))
  if not n.is_finite() or abs(n)>Decimal('1e15'): raise ValueError()
  return n
 except (InvalidOperation,ValueError): raise ValidationError(f'Row {row}: {field} must be a finite number.')
def analyze(path, profile=None, currency=None):
 currency=currency or env('REPORT_CURRENCY','USD')
 profile=profile or json.loads((ROOT/'config/sales.json').read_text())
 try:
  with zipfile.ZipFile(path) as z:
   if sum(x.file_size for x in z.infolist())>settings.MAX_EXPANDED_MB*1024*1024: raise ValidationError(f'Workbook expands beyond {settings.MAX_EXPANDED_MB} MB.')
   if any('vbaproject' in x.filename.lower() or x.filename.startswith('xl/externalLinks/') for x in z.infolist()): raise ValidationError('Macros and external workbook links are not supported.')
  book=load_workbook(path,read_only=True,data_only=True,keep_links=False)
 except ValidationError: raise
 except Exception: raise ValidationError('This is not a readable .xlsx workbook.')
 try:
  if profile['sheet'] not in book.sheetnames: raise ValidationError('Required sheet: '+profile['sheet'])
  sheet=book[profile['sheet']]
  if (sheet.max_column or 0)>200: raise ValidationError('Maximum 200 columns supported.')
  rows=sheet.iter_rows(min_row=profile['header_row'],values_only=True)
  headers=next(rows,())
  names=[str(x).strip() if x is not None else '' for x in headers]
  if len([x for x in names if x])!=len(set(x for x in names if x)): raise ValidationError('Duplicate column headings.')
  mapping={k:names.index(v) for k,v in profile['columns'].items() if v in names}
  for k in ('date','product','revenue','cost'):
   if k not in mapping: raise ValidationError('Missing column: '+profile['columns'][k])
  totals=defaultdict(Decimal); products=defaultdict(lambda:defaultdict(Decimal)); months=defaultdict(lambda:defaultdict(Decimal))
  dates=[]; seen=set(); duplicate=0; orders=set(); count=0
  for rownum,row in enumerate(rows,profile['header_row']+1):
   if rownum-profile['header_row']>settings.MAX_DATA_ROWS: raise ValidationError(f'Maximum {settings.MAX_DATA_ROWS:,} data rows supported.')
   if all(v is None for v in row): continue
   def val(k): return row[mapping[k]] if mapping[k]<len(row) else None
   d=val('date')
   try:
    if isinstance(d,datetime): d=d.date()
    elif not isinstance(d,date): d=date.fromisoformat(str(d))
   except ValueError: raise ValidationError(f'Row {rownum}: use Excel dates or YYYY-MM-DD.')
   product=str(val('product') or '').strip()
   if not product or len(product)>200: raise ValidationError(f'Row {rownum}: product is missing or too long.')
   revenue=number(val('revenue'),rownum,'revenue'); cost=number(val('cost'),rownum,'cost')
   signature=tuple(str(v) for v in row)
   duplicate+=signature in seen; seen.add(signature)
   for target in (totals,products[product],months[d.strftime('%Y-%m')]):
    target['revenue']+=revenue; target['cost']+=cost; target['profit']+=revenue-cost
   if 'quantity' in mapping: totals['units']+=number(val('quantity'),rownum,'quantity')
   if 'order_id' in mapping:
    if val('order_id') is None: raise ValidationError(f'Row {rownum}: order ID is missing.')
    orders.add(str(val('order_id')))
   count+=1; dates.append(d)
  if not count: raise ValidationError('No data rows found.')
  warnings=['Input profile assumes line-level revenue and cost in '+currency+'. Confirm business definitions before client use.']
  if duplicate: warnings.append(f'{duplicate} duplicate-looking rows retained; review the source.')
  def packed(t): return {k:money(v) for k,v in t.items()}
  metrics=packed(totals)
  metrics['margin_percent']=money(totals['profit']/totals['revenue']*100) if totals['revenue'] else None
  metrics['average_order_value']=money(totals['revenue']/len(orders)) if orders else None
  if not orders: warnings.append('Average order value unavailable: no order IDs.')
  if 'quantity' not in mapping: warnings.append('Units sold unavailable: no quantity column.')
  observations=[]
  for product,t in products.items():
   if t['profit']<0: observations.append(product+': negative gross profit; review pricing and costs.')
  complete=set(profile.get('complete_months',[]))
  for month,t in sorted(months.items()):
   y,m=map(int,month.split('-')); previous=f'{y-1}-12' if m==1 else f'{y}-{m-1:02d}'
   if month in complete and previous in complete and previous in months and months[previous]['revenue']:
    change=(t['revenue']-months[previous]['revenue'])/abs(months[previous]['revenue'])*100
    if abs(change)>=Decimal(profile['change_threshold_percent']): observations.append(f'{month}: revenue changed {money(change)}% versus {previous}.')
  if not complete: warnings.append('Period comparisons unavailable until complete months are declared in the input profile.')
  return dict(currency=currency,rows=count,start=str(min(dates)),end=str(max(dates)),metrics=metrics,products=[dict(name=k,**packed(v)) for k,v in sorted(products.items(),key=lambda kv:kv[1]['revenue'],reverse=True)],months=[dict(name=k,**packed(v)) for k,v in sorted(months.items())],warnings=warnings,observations=observations,narrative=[],ai_status='unavailable')
 finally: book.close()
