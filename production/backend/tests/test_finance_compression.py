import asyncio,gzip,json
from app.services.finance_compression import FinanceCompression

def run(path):
 sent=[]
 async def application(scope,receive,send):
  await send({'type':'http.response.start','status':200,'headers':[(b'content-type',b'application/json'),(b'cache-control',b'no-store')]})
  await send({'type':'http.response.body','body':json.dumps({'text':'x'*5000}).encode()})
 async def send(message):sent.append(message)
 async def receive():return {'type':'http.request','body':b''}
 asyncio.run(FinanceCompression(application)({'type':'http','path':path,'headers':[(b'accept-encoding',b'gzip')]},receive,send));return sent

def test_finance_gzip_preserves_body_and_no_store():
 events=run('/api/v1/finance/dealer');headers=dict(events[0]['headers']);assert headers[b'content-encoding']==b'gzip' and headers[b'cache-control']==b'no-store';body=b''.join(e.get('body',b'') for e in events[1:]);assert json.loads(gzip.decompress(body))=={'text':'x'*5000}

def test_other_operational_responses_are_unchanged():
 events=run('/api/v1/predictions/status');assert b'content-encoding' not in dict(events[0]['headers']);assert json.loads(events[-1]['body'])=={'text':'x'*5000}
