"""Create fictional email examples locally. Never sends email or calls an AI API."""
from copy import deepcopy
from pathlib import Path
import json

from app.services import payload
from app.settings import ROOT


def examples():
    report = {
        'start':'2026-10-01','end':'2026-10-31','currency':'USD','rows':1248,
        'metrics':{'revenue':'128450.00','cost':'89320.00','profit':'39130.00','margin_percent':'30.46'},
        'products':[
            {'name':'Business Laptop 14','revenue':'62400.00','cost':'44900.00','profit':'17500.00'},
            {'name':'Ergonomic Office Chair','revenue':'38150.00','cost':'25820.00','profit':'12330.00'},
            {'name':'Desk & Accessories','revenue':'27900.00','cost':'18600.00','profit':'9300.00'},
        ],
        'months':[],'observations':[],
        'narrative':[{'metric':'profit','text':'Review product-level contribution before deciding where to focus the next sales campaign.'}],
        'ai_status':'generated',
        'warnings':['Fictional design example. Figures and commentary are illustrative, not client data or a live AI response.',
                    'Revenue and cost are line totals in USD. Confirm your business definitions before using a live report.'],
    }
    attention=deepcopy(report)
    attention['observations']=['Copy Paper Case: negative gross profit; review pricing and costs.',
                               '2026-10: revenue changed -22.40% versus 2026-09.']
    attention['ai_status']='unavailable';attention['narrative']=[]
    zero=deepcopy(report)
    zero['metrics']={'revenue':'0.00','cost':'0.00','profit':'0.00','margin_percent':None}
    zero['products']=[];zero['narrative']=[];zero['ai_status']='unavailable';zero['rows']=2
    zero['warnings']=['Fictional zero-revenue example. Gross margin is not available when revenue is zero.']
    return [('monthly-brief','Monthly performance brief',report),
            ('review-needed','Report with review items',attention),
            ('zero-revenue','Zero revenue and unavailable margin',zero)]


def main():
    output=ROOT/'.tmp/email-previews';output.mkdir(parents=True,exist_ok=True)
    index=[]
    for slug,title,report in examples():
        body=payload({'id':'fictional-'+slug,'filename':'Northstar_October_2026_FICTIONAL.xlsx'},report)
        (output/(slug+'.html')).write_text(body['html'],encoding='utf-8')
        (output/(slug+'.txt')).write_text(body['text'],encoding='utf-8')
        index.append({'example':title,'sender':'Ledger Reports','subject':body['subject'],'html':slug+'.html'})
    (output/'examples.json').write_text(json.dumps(index,indent=2,ensure_ascii=False),encoding='utf-8')
    links=''.join(f'<li><a href="{item["html"]}">{item["example"]}</a><p>{item["subject"]}</p></li>' for item in index)
    (output/'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ledger email examples</title><body style="font:16px/1.7 Arial,sans-serif;max-width:800px;margin:40px auto;padding:20px;color:#214e40"><h1>Ledger email examples</h1><p>Fictional previews only. No email was sent.</p><p><strong>Sender:</strong> Ledger Reports<br><strong>Subject:</strong> Sales performance | 1 Oct 2026 – 31 Oct 2026 | Ledger</p><ol>'+links+'</ol></body></html>',encoding='utf-8')
    print('Created three fictional HTML/plain-text examples in .tmp/email-previews.')


if __name__=='__main__': main()
