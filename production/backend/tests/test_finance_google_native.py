from test_google_oauth_auth import _client
from app.config import get_settings
from app.models import AccessRequest,User
from app.models.finance import FinancePartner
from app.services.auth import create_access_token

def test_native_google_finance_requires_admin_and_company(monkeypatch):
    monkeypatch.setenv('FINANCE_ENABLED','true')
    client,sessions=_client(monkeypatch)
    monkeypatch.setattr('app.routers.auth.verify_google_id_token',lambda token:{'sub':'finance-google','email':'new-finance@example.com','email_verified':True,'name':'Finance Staff'})
    try:
        response=client.post('/api/v1/auth/google-login',json={'id_token':'verified-in-test','company':'Finance Company','requested_role':'finance_partner'})
        assert response.status_code==403
        with sessions() as db:
            pending=db.query(AccessRequest).filter_by(email='new-finance@example.com').one()
            assert pending.requested_role=='finance_partner'
            assert db.query(User).filter_by(email=pending.email).count()==0
            p=FinancePartner(name='Finance Company');a=User(email='admin-finance@example.com',full_name='Admin',role='trickee_admin',auth_provider='google')
            db.add_all([p,a]);db.commit();pid=p.id;rid=pending.id
            token=create_access_token({'sub':a.id,'auth_provider':'google'})
        approved=client.post(f'/api/v1/admin/finance/access-requests/{rid}/approve',headers={'Authorization':'Bearer '+token},json={'partner_id':pid})
        assert approved.status_code==200
        login=client.post('/api/v1/auth/google-login',json={'id_token':'verified-in-test','requested_role':'finance_partner'})
        assert login.status_code==200
        data=login.json()['data'];headers={'Authorization':'Bearer '+data['access_token']}
        partners=client.get('/api/v1/finance/partners',headers=headers)
        assert [p['id'] for p in partners.json()['data']]==[pid]
        assert client.get('/api/v1/vehicles',headers=headers).status_code==403
        refreshed=client.post('/api/v1/auth/refresh',json={'refresh_token':data['refresh_token']})
        assert refreshed.status_code==200
    finally:
        from app.main import app
        app.dependency_overrides.clear();get_settings.cache_clear()
