"""Review-only driver identities confined to the isolated founder database."""
from app.services.finance_demo import enabled, DEALER_DEMO_PARTNER

DRIVER_EMAILS = {'driver.demo@showcase.example.com': 'showcase-driver-demo', 'driver.second@showcase.example.com': 'showcase-driver-second'}


def is_driver_demo(user):
    return (enabled() and user.email in DRIVER_EMAILS and user.id == DRIVER_EMAILS[user.email]
            and user.driver_id == user.id and user.role == 'driver' and user.auth_provider == 'demo'
            and not user.google_sub and user.is_active and not user.deleted_at)


def seed(db, password):
    from app.models import Fleet, Driver, User
    from app.models.finance import FinanceAsset
    from app.services.auth import hash_password
    if not enabled(): raise RuntimeError('Driver review accounts require the isolated demo environment')
    fleet_id = 'founder-driver-demo'
    if not db.get(Fleet, fleet_id):
        db.add(Fleet(id=fleet_id, name='Declared driver demonstration', city='Kochi')); db.flush()
    assets = db.query(FinanceAsset).filter_by(partner_id=DEALER_DEMO_PARTNER).order_by(FinanceAsset.external_asset_id).limit(2).all()
    if len(assets) < 2: raise RuntimeError('Seed the declared finance demonstration before driver accounts')
    for (email, identity), asset in zip(DRIVER_EMAILS.items(), assets):
        if not db.get(Driver, identity):
            db.add(Driver(id=identity, fleet_id=fleet_id, driver_code=identity, full_name='Demo driver · '+(asset.label or asset.external_asset_id))); db.flush()
        if not db.get(User, identity):
            db.add(User(id=identity, email=email, full_name='Demo driver', role='driver', auth_provider='demo', driver_id=identity, fleet_id=fleet_id, password_hash=hash_password(password)))
        asset.operational_driver_id = identity
        asset.enrollment_active = True
    db.commit()
