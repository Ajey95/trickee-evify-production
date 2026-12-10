import base64,email
from types import SimpleNamespace
import httpx
from app.services.finance_mail_transport import gmail_message,send_gmail


def settings():
    return SimpleNamespace(report_from_email='reports@example.test',report_gmail_client_id='client',report_gmail_client_secret='fixture-secret',report_gmail_refresh_token='fixture-refresh',external_api_timeout_seconds=5)


def test_gmail_message_is_plain_text_to_the_current_recipient_with_stable_identity():
    payload=dict(to=['member@example.test'],subject='EMI due soon',text='INR 250 · Review the account')
    raw=gmail_message(payload,'same-key',settings())
    message=email.message_from_bytes(base64.urlsafe_b64decode(raw))
    assert message['To']=='member@example.test' and message['From']=='reports@example.test'
    assert message['Message-ID']==email.message_from_bytes(base64.urlsafe_b64decode(gmail_message(payload,'same-key',settings())))['Message-ID']
    assert message.get_content_type()=='text/plain'


def test_gmail_ambiguous_send_never_automatically_retries(monkeypatch):
    class Credentials:
        def __init__(self,**kwargs):
            assert kwargs['scopes']==['https://www.googleapis.com/auth/gmail.send'];self.token=None
        def refresh(self,request):self.token='fixture-token'
    class Client:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,**kwargs):
            assert url=='https://gmail.googleapis.com/gmail/v1/users/me/messages/send'
            raise httpx.ReadTimeout('uncertain provider acknowledgement')
    monkeypatch.setattr('google.oauth2.credentials.Credentials',Credentials)
    monkeypatch.setattr(httpx,'Client',Client)
    result=send_gmail(dict(to=['member@example.test'],subject='Digest',text='Example'),'key',settings())
    assert result['email_status']=='review_required' and result['error_code']=='delivery_acknowledgement_unknown'
