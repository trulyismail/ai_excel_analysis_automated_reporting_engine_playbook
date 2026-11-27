from copy import deepcopy
from email.utils import parseaddr

from app.services import payload
from tools.create_sample import create
from tools.analyze_sales import analyze


def test_professional_email_and_plaintext(tmp_path,monkeypatch):
    source=tmp_path/'example.xlsx';create(source);result=analyze(source)
    monkeypatch.setenv('APP_PUBLIC_URL','https://reports.example.com')
    body=payload({'id':'example-id','filename':'Example sales.xlsx'},result)
    assert body['subject']=='Sales performance | 1 Jan 2026 – 28 Feb 2026 | Ledger'
    for content in (body['html'],body['text']):
        assert '430.00' in content and '140.00' in content and '32.56%' in content
        assert 'https://reports.example.com/jobs/example-id' in content
        assert 'AI commentary is unavailable' in content
    assert 'Gross margin' in body['text'] and 'margin_percent' not in body['text']
    assert '<script' not in body['html']


def test_untrusted_content_and_unavailable_margin(tmp_path,monkeypatch):
    source=tmp_path/'example.xlsx';create(source);result=analyze(source)
    result['metrics']['margin_percent']=None
    result['products'][0]['name']='<img src=x onerror=alert(1)>'
    result['warnings']=['<script>alert(1)</script>']
    monkeypatch.setenv('APP_PUBLIC_URL','javascript:alert(1)')
    body=payload({'id':'example','filename':'<script>bad</script>.xlsx'},result)
    assert '<script>' not in body['html'] and '<img src=x' not in body['html']
    assert '&lt;script&gt;' in body['html'] and 'Not available' in body['html']
    assert 'javascript:' not in body['html']
    assert 'None' not in body['text']
