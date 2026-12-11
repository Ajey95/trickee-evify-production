from datetime import datetime,timedelta,timezone
import csv,io
import pytest
from fastapi import HTTPException
from app.models import User
from app.models.finance import FinancePartner,FinanceAsset,FinanceMembership,FinanceIngestBatch
from test_finance_economics import env as env
from app.services.finance_emi import StatementCsv,import_statement,attention,report_csv

@pytest.fixture(autouse=True)
def finance_feature(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("FINANCE_ENABLED","true");get_settings.cache_clear()
    yield
    get_settings.cache_clear()


NOW=datetime(2026,12,9,12,tzinfo=timezone.utc)
HEADER="asset_id,account_ref,instalment_ref,due_date,currency,scheduled_amount,confirmed_paid,verification,receipt_ref,owner,follow_up_date\n"


def setup(db):
    admin=User(email="operator@emi.test",role="trickee_admin",full_name="Operator")
    member=User(email="member@emi.test",role="finance_partner",full_name="Member")
    own=FinancePartner(name="Own");other=FinancePartner(name="Other")
    db.add_all([admin,member,own,other]);db.flush()
    asset=FinanceAsset(partner_id=own.id,source="test",external_asset_id="masked")
    foreign=FinanceAsset(partner_id=other.id,source="test",external_asset_id="foreign")
    db.add_all([asset,foreign,FinanceMembership(partner_id=own.id,user_id=member.id)]);db.commit()
    return admin,member,own,asset,foreign


def request(partner,asset,*,paid="200",due="2026-12-05",state="reconciled",revision=None,note="Original lender statement"):
    text=HEADER+f"{asset.id},masked-loan,emi-1,{due},INR,1000,{paid},{state},receipt,review-team,2026-12-08\n"
    return StatementCsv(partner_id=partner.id,source_ref="statement-reference",source_as_of=NOW,revision_note=note,expected_revision=revision,csv_text=text)


def test_real_decimal_explanation_revisions_and_as_known_cutoff(db_session):
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    payload=request(partner,asset)
    preview=import_statement(db,admin,payload,now=NOW)
    assert not preview["applied"] and db.query(FinanceIngestBatch).count()==0
    first=import_statement(db,admin,payload,apply=True,now=NOW)
    assert import_statement(db,admin,payload,apply=True,now=NOW)["idempotent"]
    data=attention(db,partner.id,cutoff=NOW+timedelta(seconds=1));row=data["items"][0]
    assert row["kind"]=="overdue" and row["outstanding"]=="800" and row["days_past_due"]==4
    assert "scheduled minus recorded paid" in row["steps"][2]
    assert data["totals_by_currency"]=={"INR":"800"}
    corrected=request(partner,asset,paid="1000",revision=first["revision"],note="Receipt reconciled")
    second=import_statement(db,admin,corrected,apply=True,now=NOW+timedelta(minutes=1))
    assert second["revision"]!=first["revision"] and db.query(FinanceIngestBatch).count()==2
    assert attention(db,partner.id,cutoff=NOW+timedelta(minutes=2))["items"]==[]
    assert attention(db,partner.id,cutoff=NOW+timedelta(seconds=1))["items"][0]["outstanding"]=="800"
    with pytest.raises(HTTPException) as error:import_statement(db,admin,payload,apply=True,now=NOW+timedelta(minutes=3))
    assert error.value.status_code==409


def test_unknown_disputed_stale_and_cross_tenant_never_become_bad_borrowers(db_session):
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    for payload in [request(partner,foreign),request(partner,asset).model_copy(update={"csv_text":HEADER})]:
        with pytest.raises(HTTPException):import_statement(db,admin,payload,apply=True,now=NOW)
    with pytest.raises(HTTPException):import_statement(db,member,request(partner,asset),apply=True,now=NOW)
    pending=request(partner,asset,paid="",state="disputed")
    first=import_statement(db,admin,pending,apply=True,now=NOW)
    row=attention(db,partner.id,cutoff=NOW+timedelta(seconds=1))["items"][0]
    assert row["kind"]=="verification" and row["outstanding"] is None and "before escalation" in row["suggestion"]
    updated=request(partner,asset,revision=first["revision"])
    import_statement(db,admin,updated,apply=True,now=NOW+timedelta(minutes=1))
    row=attention(db,partner.id,cutoff=NOW+timedelta(days=3))["items"][0]
    assert row["kind"]=="verification" and row["source_stale"] and row["days_past_due"]==4
    assert attention(db,partner.id,cutoff=NOW-timedelta(seconds=1))["revision"] is None


def test_due_dates_csv_formula_safety_and_missing_input(db_session):
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    empty=attention(db,partner.id,cutoff=NOW)
    assert empty["covered_assets"]==0 and empty["total_assets"]==1 and empty["items"]==[]
    body=request(partner,asset,due="2026-12-09").model_copy(update={"csv_text":HEADER+f"{asset.id},=danger,emi-1,2026-12-09,INR,1000,0,reconciled,,team,\n"})
    import_statement(db,admin,body,apply=True,now=NOW)
    view=attention(db,partner.id,cutoff=NOW+timedelta(seconds=1))
    assert view["items"][0]["kind"]=="due_today"
    assert list(csv.DictReader(io.StringIO(report_csv(view))))[0]["account_ref"]=="'=danger"
    bad=body.model_copy(update={"csv_text":body.csv_text.replace('1000,0','NaN,0')})
    with pytest.raises(HTTPException):import_statement(db,admin,bad,now=NOW)


def test_statement_api_scope_csv_and_revocation(env):
    e=env
    body=request(e.partner,e.asset).model_dump(mode="json")
    # This API test exercises access, not the historical statement-age policy.
    body['source_as_of']=datetime.now(timezone.utc).isoformat()
    base="/api/v1/admin/finance/emi"
    assert e.client.post(base+"/preview",json=body).status_code==200
    saved=e.client.post(base+"/import",json=body)
    assert saved.status_code==200,saved.text
    e.current[0]=e.user
    assert e.client.get("/api/v1/finance/emi/attention",params={"partner_id":e.partner.id}).status_code==403
    member=User(email="member@api-emi.test",role="finance_partner",full_name="Member")
    e.db.add(member);e.db.flush();grant=FinanceMembership(partner_id=e.partner.id,user_id=member.id)
    e.db.add(grant);e.db.commit();e.current[0]=member
    view=e.client.get("/api/v1/finance/emi/attention",params={"partner_id":e.partner.id})
    assert view.status_code==200 and view.json()["data"]["counts"]["overdue"]==1
    assert e.client.get("/api/v1/finance/emi/attention",params={"partner_id":e.other.id}).status_code==403
    report=e.client.get("/api/v1/finance/emi/export.csv",params={"partner_id":e.partner.id})
    assert report.status_code==200 and "scheduled minus recorded paid" in report.text
    assert report.headers["cache-control"]=="no-store"
    grant.is_active=False;e.db.commit()
    assert e.client.get("/api/v1/finance/emi/export.csv",params={"partner_id":e.partner.id}).status_code==403


@pytest.mark.parametrize("days,paid,state,expected",[(7,"0","reconciled","due_soon"),(8,"0","reconciled","future"),(0,"1200","reconciled","verification"),(0,"","pending","verification")])
def test_priority_boundaries_and_overpayment_are_explicit(db_session,days,paid,state,expected):
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    due=(NOW.date()+timedelta(days=days)).isoformat()
    body=request(partner,asset,due=due,paid=paid,state=state)
    body=body.model_copy(update={"csv_text":body.csv_text.replace("review-team,2026-12-08","review-team,")})
    import_statement(db,admin,body,apply=True,now=NOW)
    data=attention(db,partner.id,cutoff=NOW+timedelta(seconds=1))
    assert data["records"][0]["kind"]==expected
    assert bool(data["items"])==(expected!="future")


def test_omitted_unresolved_accounts_stay_visible_without_false_balances(db_session):
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    first=import_statement(db,admin,request(partner,asset),apply=True,now=NOW)
    second=request(partner,asset,revision=first["revision"],due="2026-12-30",note="New snapshot omitted the old account")
    second=second.model_copy(update={"csv_text":second.csv_text.replace('masked-loan','another-loan').replace('review-team,2026-12-08','review-team,')})
    preview=import_statement(db,admin,second,now=NOW+timedelta(minutes=1))
    assert preview["omitted_unresolved"]==1
    saved=import_statement(db,admin,second,apply=True,now=NOW+timedelta(minutes=1))
    data=attention(db,partner.id,cutoff=NOW+timedelta(minutes=2))
    row=next(r for r in data["items"] if r["account_ref"]=="masked-loan")
    assert row["kind"]=="verification" and row["outstanding"] is None and row["omitted_from_statement"]
    corrected=request(partner,asset,revision=saved["revision"],paid="1000",note="Closure evidence supplied")
    import_statement(db,admin,corrected,apply=True,now=NOW+timedelta(minutes=3))
    data=attention(db,partner.id,cutoff=NOW+timedelta(minutes=4))
    assert not any(r["account_ref"]=="masked-loan" for r in data["items"])


def test_vehicle_reference_template_resolves_exact_scoped_assets(db_session):
    from app.services.finance_emi import template_csv
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    body=request(partner,asset)
    body=body.model_copy(update={"csv_text":body.csv_text.replace('asset_id,','vehicle_ref,',1).replace(asset.id,asset.external_asset_id)})
    assert import_statement(db,admin,body,now=NOW)["rows"]==1
    template=list(csv.DictReader(io.StringIO(template_csv(db,partner.id))))
    assert len(template)==1 and template[0]["vehicle_ref"]=="masked" and template[0]["scheduled_amount"]==""


def test_template_scaffolding_never_hides_record_overflow(db_session):
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    text=HEADER+f"{asset.id},,,,,,,,,,\n"+"".join(f"{asset.id},loan,emi-{i},2026-12-05,INR,1000,0,reconciled,,,\n" for i in range(2001))
    body=request(partner,asset).model_copy(update={"csv_text":text})
    with pytest.raises(HTTPException) as error:import_statement(db,admin,body,apply=True,now=NOW)
    assert error.value.status_code==422 and db.query(FinanceIngestBatch).count()==0


@pytest.mark.parametrize("account",["=danger","'=literal","-ID","@masked"])
def test_safe_statement_export_round_trips_exact_references(db_session,account):
    from app.services.finance_emi import statement_csv
    db=db_session;admin,member,partner,asset,foreign=setup(db)
    asset.external_asset_id="=vehicle";db.commit()
    payload=request(partner,asset).model_copy(update={"csv_text":request(partner,asset).csv_text.replace('masked-loan',account)})
    saved=import_statement(db,admin,payload,apply=True,now=NOW)
    data=attention(db,partner.id,cutoff=NOW+timedelta(seconds=1))
    exported=statement_csv(data)
    assert "trickee-safe-cells-v1" in exported and "'=vehicle" in exported
    again=payload.model_copy(update={"expected_revision":saved["revision"],"csv_text":exported})
    assert import_statement(db,admin,again,apply=True,now=NOW+timedelta(minutes=1))["idempotent"]
    current=attention(db,partner.id,cutoff=NOW+timedelta(minutes=2))
    assert len(current["records"])==1 and current["records"][0]["account_ref"]==account
