"""Complete labelled source examples for the isolated dealer company only."""
import base64,io
from decimal import Decimal
from uuid import uuid5,NAMESPACE_URL
from PIL import Image,ImageDraw,ImageFont
from app.models.finance import FinanceIngestBatch
from app.services.charging_bills import store_bill
from app.services.finance_access import FinanceScope
from app.services.finance_demo import DEALER_DEMO_PARTNER
from app.services.finance_ingest import digest


def seed_cost_records(db,asset,breakdown,admin):
    if asset.partner_id!=DEALER_DEMO_PARTNER:raise ValueError('Demo receipt evidence belongs only to the isolated dealer company')
    index=int(breakdown['trips'][0]['reference'].split('-')[2])-1001
    for i,charge in enumerate(breakdown['charging']):
        photo=None
        if i==0 and index%2==0:
            im=Image.new('RGB',(1100,640),'white');draw=ImageDraw.Draw(im)
            try:font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',26)
            except OSError:font=ImageFont.load_default(size=24)
            lines=['DEMO DRIVER BILL - NOT A REAL RECEIPT',charge['reference'],charge['location']['station_name'],f"Date {breakdown['date']}   Time {charge['time']}",f"Energy: {charge['kwh']} kWh",f"Reported unit charge: INR {charge['tariff']} per kWh",f"Reported total: INR {charge['cost']}",'Driver-entered example; no operator payment verification','Original source assumptions and the published-rate comparison','are retained in the finance calculation.']
            for n,line in enumerate(lines):draw.text((40,35+n*52),line,fill='#172536',font=font)
            out=io.BytesIO();im.save(out,format='PNG')
            photo=store_bill(db,FinanceScope(admin.id,asset.partner_id,True),admin,asset.id,base64.b64encode(out.getvalue()).decode(),'demo-bill.png',demo=True)
            charge['bill']=photo
            charge['costing']['evidence_kind']='bill_photo';charge['costing']['inputs']['evidence_kind']='bill_photo'
        snapshot=charge['costing'];ref=snapshot['reference_estimate']
        report_id=str(uuid5(NAMESPACE_URL,'demo-cost:'+charge['reference']))
        if db.get(FinanceIngestBatch,report_id):continue
        start=snapshot['inputs']['started_at']
        item=dict(session_id=report_id,asset_id=asset.id,local_date=breakdown['date'],revision=3,status='manual' if snapshot['source_kind']=='driver_reported' else 'estimated',amount=float(snapshot['amount']),currency='INR',energy_kwh=float(snapshot['wall_kwh']),energy_source='driver_reported',unit_price_per_kwh=float(ref['unit_price']),session_fee=0,charging_efficiency=.9,source='manual' if snapshot['source_kind']=='driver_reported' else 'reviewed_tariff',source_url=ref['source_url'],source_checked_on=ref['source_checked_on'],location=snapshot['location'],costing=snapshot,bill=photo,can_edit=False,can_estimate=False,demo=True,driver_reference=asset.mapping['dealer_profile']['customer'],asset_label=asset.external_asset_id,started_at=start,ended_at=None,owner_key='declared-demo-driver')
        db.add(FinanceIngestBatch(id=report_id,partner_id=asset.partner_id,source='dealer-demo-cost-v3',mapping_version='v3',payload_hash=digest(item),imported_by=admin.id,summary={'item':item}))
