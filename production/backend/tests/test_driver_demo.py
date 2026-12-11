from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from app.config import get_settings
from app.database import get_db
from app.models import User
from app.models.finance import FinancePartner, FinanceAsset
from app.routers.auth import router
from app.routers.finance_economics import driver_router
from app.services.auth import get_current_user


def test_driver_demo_is_isolated_scoped_and_cannot_operate_vehicles(db_session, monkeypatch):
    from app.services.driver_demo import seed
    settings=get_settings()
    for key,value in {'environment':'demo','database_url':'sqlite:///test','finance_demo_login_enabled':True,'finance_enabled':True}.items():monkeypatch.setattr(settings,key,value)
    db=db_session
    db.add(FinancePartner(id='dealer-finance-demo',name='Declared demo'));db.flush()
    db.add_all([FinanceAsset(partner_id='dealer-finance-demo',source='demo',external_asset_id=str(i)) for i in range(2)]);db.commit()
    seed(db,'test-password')
    before=db.query(User).count();seed(db,'test-password');assert db.query(User).count()==before
    app=FastAPI();app.include_router(router,prefix='/api/v1');app.include_router(driver_router,prefix='/api/v1')
    app.dependency_overrides[get_db]=lambda:db
    @app.post('/api/v1/mobile/trip/start')
    def start(user=Depends(get_current_user)):return {'unsafe':'must not reach'}
    client=TestClient(app)
    path='/api/v1/auth/demo-driver-login'
    assert client.post(path,json={'email':'driver.demo@showcase.example.com','password':'wrong'}).status_code==401
    login=client.post(path,json={'email':'driver.demo@showcase.example.com','password':'test-password'})
    assert login.status_code==200
    token=login.json()['data']['access_token'];headers={'Authorization':'Bearer '+token}
    assert client.get('/api/v1/auth/me',headers=headers).status_code==200
    context=client.get('/api/v1/mobile/finance/economics/context',headers=headers)
    assert context.status_code==200 and len(context.json()['data']['assets'])==1
    assert client.post('/api/v1/mobile/trip/start',headers=headers).status_code==403
    monkeypatch.setattr(settings,'environment','production')
    assert client.post(path,json={'email':'driver.demo@showcase.example.com','password':'test-password'}).status_code==404
    assert client.get('/api/v1/auth/me',headers=headers).status_code==401
