"""Send-only Gmail transport for the GCP report worker; no inbox permissions."""
import base64,hashlib
from email.message import EmailMessage
from email.utils import parseaddr
import httpx


def configured(settings):
    if settings.report_email_provider=='gmail':
        return all((settings.report_from_email,settings.report_gmail_client_id,settings.report_gmail_client_secret,settings.report_gmail_refresh_token))
    return settings.report_email_provider=='resend' and bool(settings.resend_api_key and settings.report_from_email)


def gmail_message(payload,key,settings):
    if len(payload['to'])!=1:raise ValueError('A digest has one approved recipient')
    sender=parseaddr(settings.report_from_email)[1]
    if not sender or '@' not in sender:raise ValueError('An approved mailbox sender is required')
    message=EmailMessage();message['From']=settings.report_from_email;message['To']=payload['to'][0];message['Subject']=payload['subject']
    message['Message-ID']=f"<trickee.{hashlib.sha256(key.encode()).hexdigest()}@{sender.rsplit('@',1)[1]}>"
    message.set_content(payload['text'])
    return base64.urlsafe_b64encode(message.as_bytes()).decode()


def send_gmail(payload,key,settings):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google.auth.exceptions import GoogleAuthError
    try:
        raw=gmail_message(payload,key,settings)
        credentials=Credentials(token=None,refresh_token=settings.report_gmail_refresh_token,token_uri='https://oauth2.googleapis.com/token',client_id=settings.report_gmail_client_id,client_secret=settings.report_gmail_client_secret,scopes=['https://www.googleapis.com/auth/gmail.send'])
        credentials.refresh(Request())
    except (GoogleAuthError,ValueError,TypeError):
        return dict(email_status='send_failed',error_code='gmail_sender_authorization_required')
    try:
        with httpx.Client(timeout=settings.external_api_timeout_seconds) as client:
            response=client.post('https://gmail.googleapis.com/gmail/v1/users/me/messages/send',json={'raw':raw},headers={'Authorization':'Bearer '+credentials.token})
        if response.status_code>=500:
            return dict(email_status='review_required',error_code='delivery_acknowledgement_unknown')
        if response.status_code>=400:
            return dict(email_status='send_failed',error_code='gmail_send_rejected')
        identifier=response.json().get('id')
        return dict(email_status='sent',message_id=identifier) if identifier else dict(email_status='review_required',error_code='delivery_acknowledgement_unknown')
    except (httpx.HTTPError,ValueError):
        # Gmail has no provider idempotency key. A lost acknowledgement cannot be retried safely.
        return dict(email_status='review_required',error_code='delivery_acknowledgement_unknown')
