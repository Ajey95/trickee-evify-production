"""Private, bounded bill images in the existing company evidence ledger."""
import base64, hashlib, io, warnings
from datetime import datetime
from uuid import uuid5,NAMESPACE_URL
from PIL import Image, UnidentifiedImageError
from fastapi import HTTPException
from app.models.finance import FinanceIngestBatch
from app.services.finance_access import assert_finance_asset

SOURCE='charging-bill-photo'
MAX_INPUT=2*1024*1024


def metadata(row):
    return dict(id=row.id,filename=row.summary['filename'],content_type='image/jpeg',width=row.summary['width'],height=row.summary['height'],sha256=row.payload_hash,uploaded_at=row.created_at.isoformat()+'Z',provenance=row.summary.get('provenance','driver_supplied_photo'))


def store_bill(db,scope,user,asset_id,content_base64,filename,*,demo=False):
    assert_finance_asset(db,scope,asset_id)
    if user.role not in {'driver','trickee_admin'} or user.access_mode=='read_only':raise HTTPException(403,'A driver or authorised administrator supplies bill evidence')
    if len(content_base64)>MAX_INPUT*4//3+8:raise HTTPException(413,'Choose a bill photo smaller than 2 MB')
    try:
        data=base64.b64decode(content_base64,validate=True)
        if len(data)>MAX_INPUT:raise HTTPException(413,'Choose a bill photo smaller than 2 MB')
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as im:
                if im.format not in {'PNG','JPEG','WEBP'} or not 0<im.width<=4096 or not 0<im.height<=4096 or im.width*im.height>12000000:raise ValueError()
                im.load();im.thumbnail((1600,1600))
                clean=Image.new('RGB',im.size,'white')
                if im.mode=='RGBA':clean.paste(im,mask=im.getchannel('A'))
                else:clean.paste(im.convert('RGB'))
                out=io.BytesIO();clean.save(out,format='JPEG',quality=82,optimize=True)
                normalized=out.getvalue();width,height=clean.size
        if len(normalized)>512*1024:raise HTTPException(413,'Resize the bill photo before uploading')
    except HTTPException:raise
    except (ValueError,UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning):raise HTTPException(422,'Upload a valid JPG, PNG or WebP bill photo')
    hashed=hashlib.sha256(normalized).hexdigest();identity=str(uuid5(NAMESPACE_URL,f'bill:{scope.partner_id}:{asset_id}:{user.id}:{hashed}'))
    existing=db.get(FinanceIngestBatch,identity)
    if existing:return metadata(existing)
    today=datetime.utcnow().replace(hour=0,minute=0,second=0,microsecond=0)
    count=db.query(FinanceIngestBatch.id).filter(FinanceIngestBatch.source==SOURCE,FinanceIngestBatch.imported_by==user.id,FinanceIngestBatch.created_at>=today).count()
    if not demo and count>=20:raise HTTPException(429,'Daily bill-photo upload limit reached')
    # shortcut: capped private JPEGs use the existing ledger; move bytes to private object storage before large-volume production.
    row=FinanceIngestBatch(id=identity,partner_id=scope.partner_id,source=SOURCE,mapping_version='bill-v1',payload_hash=hashed,imported_by=user.id,summary=dict(asset_id=asset_id,owner_user_id=user.id,driver_id=user.driver_id,filename='bill.jpg',width=width,height=height,content_base64=base64.b64encode(normalized).decode(),provenance='declared_demo_bill' if demo else 'driver_supplied_photo'))
    db.add(row);db.flush();return metadata(row)


def bill_row(db,scope,user,bill_id,asset_id=None):
    row=db.query(FinanceIngestBatch).filter_by(id=bill_id,partner_id=scope.partner_id,source=SOURCE).first()
    if not row or (asset_id and row.summary['asset_id']!=asset_id):raise HTTPException(404,'Bill photo not found')
    assert_finance_asset(db,scope,row.summary['asset_id'])
    if user.role=='driver' and row.imported_by!=user.id:raise HTTPException(404,'Bill photo not found')
    return row


def read_bill(db,scope,user,bill_id):
    row=bill_row(db,scope,user,bill_id)
    return metadata(row)|dict(content_base64=row.summary['content_base64'])
