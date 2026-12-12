"""Publish a qualified immutable local revision; default is a read-only comparison.

The local seeder remains SQLite-only. This release tool copies its exact records,
checks financial terms and the repayment head, and changes only activation metadata.
Database credentials are read from the environment, never command-line arguments.
"""
import argparse,copy,json,os,sys
from collections import Counter
from pathlib import Path
from sqlalchemy import create_engine,select,text,inspect,update
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.models.finance import FinanceAsset,FinanceIngestBatch,FinanceRideEarnings

PARTNER='dealer-finance-demo'
VERSION='dataset-activity-v2'


def protected_digest(c,name,*,exclude=(),ignore_activation=False):
    table=c.dialect.identifier_preparer.quote(name)
    value='to_jsonb(t)'
    if ignore_activation:
        value="CASE WHEN partner_id='dealer-finance-demo' AND source='dealer-demo-history' THEN jsonb_set(to_jsonb(t),'{mapping,dealer_profile}',(mapping::jsonb->'dealer_profile')-'work_alignment') ELSE to_jsonb(t) END"
    where=' WHERE id NOT IN :ids' if exclude else ''
    from sqlalchemy import bindparam
    query=text('SELECT encode(sha256(convert_to(('+value+")::text,'UTF8')),'hex') FROM "+table+' t'+where)
    if exclude:query=query.bindparams(bindparam('ids',expanding=True))
    return Counter(c.execute(query,{'ids':list(exclude)} if exclude else {}).scalars())


def activate(source_path,destination_url,manifest_id,*,apply=False,backup_id=None):
    source=create_engine('sqlite:///file:'+Path(source_path).resolve(strict=True).as_posix()+'?mode=ro&uri=true',hide_parameters=True)
    destination=create_engine(destination_url,hide_parameters=True,isolation_level='REPEATABLE READ',connect_args={'connect_timeout':20})
    if destination.dialect.name!='postgresql':raise ValueError('The release destination must be PostgreSQL')
    batches=FinanceIngestBatch.__table__;earnings=FinanceRideEarnings.__table__;assets=FinanceAsset.__table__
    with source.connect() as local:
        manifest=dict(local.execute(select(batches).where(batches.c.id==manifest_id)).mappings().one())
        if manifest['source']!=VERSION or manifest['partner_id']!=PARTNER:raise ValueError('Unexpected source revision')
        cohort=[dict(r) for r in local.execute(select(assets.c.id,assets.c.external_asset_id,assets.c.mapping).where(assets.c.partner_id==PARTNER)).mappings()]
        if len(cohort)!=20 or len({a['external_asset_id'] for a in cohort})!=20:raise ValueError('Exactly twenty canonical accounts are required')
        if any(a['mapping']['dealer_profile']['work_alignment']['manifest']!=manifest_id for a in cohort):raise ValueError('The local activation is incomplete')
        source_heads=[]
        for row in local.execute(select(earnings.c.id,earnings.c.asset_id,earnings.c.payload_hash,earnings.c.raw_payload).where(earnings.c.partner_id==PARTNER)):
            if (row.raw_payload or {}).get('breakdown',{}).get('activity_revision')==manifest_id:source_heads.append((row.id,row.asset_id,row.payload_hash))
        if len(source_heads)!=1220 or {r[1] for r in source_heads}!={a['id'] for a in cohort}:raise ValueError('The complete 1220-day ledger is required')
        new_ids=[r[0] for r in source_heads]
        with destination.begin() as c:
            c.execute(text("SET LOCAL lock_timeout='10s'"))
            if c.scalar(text('select version_num from alembic_version'))!='0019_finance_report_preferences':raise ValueError('Unexpected production schema; no migration is performed')
            actual={r['id']:dict(r) for r in c.execute(select(assets.c.id,assets.c.external_asset_id,assets.c.source,assets.c.mapping).where(assets.c.partner_id==PARTNER).with_for_update()).mappings()}
            if set(actual)!={a['id'] for a in cohort}:raise ValueError('Production account identities differ')
            for a in cohort:
                prior=actual[a['id']]
                if prior['external_asset_id']!=a['external_asset_id'] or prior['source']!='dealer-demo-history':raise ValueError('Unexpected account binding')
                old=copy.deepcopy(prior['mapping']);new=copy.deepcopy(a['mapping'])
                for mapping in (old,new):mapping['dealer_profile'].pop('work_alignment',None)
                if old!=new:raise ValueError('Protected terms or source mappings differ for '+a['external_asset_id'])
            repayment=c.execute(select(batches.c.id).where(batches.c.partner_id==PARTNER,batches.c.source=='finance-emi-statement').order_by(batches.c.created_at.desc()).limit(1)).scalar_one()
            if repayment!=manifest['summary']['repayment_revision']:raise ValueError('A newer repayment statement must be preserved and reconciled first')
            existing=c.execute(select(batches.c.payload_hash).where(batches.c.id==manifest_id)).scalar_one_or_none()
            active=[a['mapping'].get('dealer_profile',{}).get('work_alignment',{}).get('manifest') for a in actual.values()]
            found=dict(c.execute(select(earnings.c.id,earnings.c.payload_hash).where(earnings.c.id.in_(new_ids))).all())
            if existing:
                if existing!=manifest['payload_hash'] or any(r!=manifest_id for r in active) or found!={r[0]:r[2] for r in source_heads}:raise ValueError('Partial or conflicting activation requires review')
                return dict(status='already_present',manifest=manifest_id,accounts=20,appended_earnings=0,updated_accounts=0)
            if found:raise ValueError('Activity IDs already exist without their manifest')
            if any(a['mapping']['dealer_profile']['work_alignment'].get('version')!='dataset-demo-work-v1' for a in actual.values()):raise ValueError('A different active revision must not be overwritten')
            result=dict(status='ready',manifest=manifest_id,accounts=20,earnings=len(new_ids),repayment_revision=repayment,reporting_at=manifest['summary']['reporting_at'],backup_id=backup_id)
            if not apply:return result
            if not backup_id:raise ValueError('A completed, independently checked pre-import backup is required')
            tables=[n for n in inspect(c).get_table_names() if n!='alembic_version']
            before={name:protected_digest(c,name,ignore_activation=name=='finance_assets') for name in tables}
            actor=c.scalar(text("select id from users where role='trickee_admin' and is_active=true and deleted_at is null order by id limit 1"))
            if not actor:raise ValueError('An existing active administrator is required')
            if manifest.get('imported_by') and not c.scalar(text('select id from users where id=:id'),{'id':manifest['imported_by']}):manifest['imported_by']=actor
            c.execute(batches.insert().values(**manifest))
            query=select(earnings).where(earnings.c.id.in_(new_ids))
            pending=[]
            for row in local.execute(query).mappings():
                pending.append(dict(row))
                if len(pending)==16:c.execute(earnings.insert(),pending);pending=[]
            if pending:c.execute(earnings.insert(),pending)
            for a in cohort:
                c.execute(text("UPDATE finance_assets SET mapping=jsonb_set(mapping::jsonb,'{dealer_profile,work_alignment}',CAST(:alignment AS jsonb))::json WHERE id=:id AND partner_id=:partner"),{'alignment':json.dumps(a['mapping']['dealer_profile']['work_alignment']),'id':a['id'],'partner':PARTNER})
            for name,expected in before.items():
                excluded=new_ids if name=='finance_ride_earnings' else [manifest_id] if name=='finance_ingest_batches' else []
                if protected_digest(c,name,exclude=excluded,ignore_activation=name=='finance_assets')!=expected:raise ValueError('Protected records changed in '+name)
            return dict(**{**result,'status':'activated'},appended_earnings=len(new_ids),updated_accounts=20,protected_tables=len(before),all_prior_rows_preserved=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-database',required=True);p.add_argument('--manifest',required=True);p.add_argument('--url-env',default='DATABASE_URL');p.add_argument('--apply',action='store_true');p.add_argument('--backup-id');a=p.parse_args()
    print(json.dumps(activate(a.source_database,os.environ[a.url_env],a.manifest,apply=a.apply,backup_id=a.backup_id)))
