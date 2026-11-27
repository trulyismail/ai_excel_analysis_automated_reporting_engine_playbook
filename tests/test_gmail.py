import smtplib
import pytest
from app.services import send
BODY={'to':['recipient@example.com'],'subject':'Sales report','text':'Plain report','html':'<p>Report</p>'}
@pytest.mark.parametrize('failure,expected',[(None,'accepted'),('auth','failed'),('connect','failed'),('data','uncertain'),('reject','failed'),('close','accepted')])
def test_smtp_states(monkeypatch,failure,expected):
 monkeypatch.setenv('GMAIL_ADDRESS','sender@gmail.com'); monkeypatch.setenv('GMAIL_APP_PASSWORD','abcd efgh ijkl mnop')
 seen={}
 class SMTP:
  def __init__(self,host,port,**kwargs):
   assert host=='smtp.gmail.com' and port==465 and kwargs['context'].check_hostname
   if failure=='connect': raise TimeoutError()
  def login(self,user,password):
   assert user=='sender@gmail.com' and password=='abcdefghijklmnop'
   if failure=='auth': raise smtplib.SMTPAuthenticationError(535,b'bad login')
  def send_message(self,message,**kwargs):
   seen['message']=message
   if failure=='data': raise TimeoutError()
   if failure=='reject': raise smtplib.SMTPDataError(550,b'rejected')
   return {}
  def close(self):
   if failure=='close': raise OSError()
 monkeypatch.setattr(smtplib,'SMTP_SSL',SMTP)
 state,id=send(BODY,'test-id')
 assert state==expected
 if state=='accepted':
  assert id=='<ledger-test-id@gmail.com>'
  assert seen['message']['From']=='Ledger Reports <sender@gmail.com>'
  assert seen['message'].is_multipart()
