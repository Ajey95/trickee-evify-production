"""Explainable servicing attention from immutable lender statement snapshots.

Uses the existing finance import ledger, never household goals or telemetry.
This is operational triage, not a credit score or regulatory asset classification.
"""
import csv
import copy
import io
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal
from itertools import islice
from typing import Annotated,Literal
from uuid import uuid5,NAMESPACE_URL
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime,ValidationError,model_validator,field_validator
from sqlalchemy.exc import IntegrityError
from app.models import User
from app.models.finance import FinanceAsset,FinancePartner,FinanceIngestBatch
from app.services.finance_access import require_finance_scope
from app.services.finance_ingest import digest
from app.config import get_settings

SOURCE="finance-emi-statement"
VERSION="emi-attention-v1"
SCHEMA_VERSION="emi-statement-v1"
CSV_ENCODING="trickee-safe-cells-v1"
Money=Annotated[Decimal,Field(ge=0,max_digits=14,decimal_places=2)]


class Instalment(BaseModel):
    model_config=ConfigDict(extra="forbid")
    asset_id:str=Field(min_length=1,max_length=36)
    vehicle_ref:str=Field(default="",max_length=128)
    account_ref:str=Field(min_length=1,max_length=80)
    instalment_ref:str=Field(min_length=1,max_length=80)
    due_date:date
    currency:Literal["INR","USD","EUR","GBP"]="INR"
    scheduled_amount:Money
    confirmed_paid:Money|None=None
    verification:Literal["reconciled","pending","disputed"]="pending"
    receipt_ref:str=Field(default="",max_length=160)
    owner:str=Field(default="",max_length=120)
    follow_up_date:date|None=None

    @model_validator(mode="after")
    def reconciled_amount(self):
        if self.verification=="reconciled" and self.confirmed_paid is None:
            raise ValueError("Reconciled rows require an explicit recorded paid amount; zero is valid")
        return self


class StatementCsv(BaseModel):
    model_config=ConfigDict(extra="forbid")
    partner_id:str=Field(min_length=1,max_length=36)
    source_ref:str=Field(min_length=1,max_length=240)
    source_as_of:AwareDatetime
    revision_note:str=Field(min_length=1,max_length=500)
    expected_revision:str|None=Field(default=None,max_length=36)
    provenance:Literal["lender_statement","declared_scenario"]="lender_statement"
    csv_text:str=Field(min_length=1,max_length=1_000_000)

    @field_validator("source_ref","revision_note")
    @classmethod
    def meaningful_reference(cls,value):
        if not value.strip():raise ValueError("A source reference and revision explanation are required")
        return value.strip()


def latest(db,partner_id,cutoff=None):
    q=db.query(FinanceIngestBatch).filter_by(partner_id=partner_id,source=SOURCE,mapping_version=SCHEMA_VERSION)
    if cutoff is not None:q=q.filter(FinanceIngestBatch.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None))
    return q.order_by(FinanceIngestBatch.summary["sequence"].as_integer().desc(),FinanceIngestBatch.created_at.desc(),FinanceIngestBatch.id.desc()).first()


def parse_statement(db,user,request,now=None):
    now=now or datetime.now(timezone.utc)
    user=db.get(User,user.id,populate_existing=True)
    if user is None:raise HTTPException(403,"Administrator access required")
    scope=require_finance_scope(db,user,request.partner_id)
    if not scope.is_admin or user.access_mode=="read_only":raise HTTPException(403,"A full administrator imports lender records")
    if request.source_as_of>now:raise HTTPException(422,"Statement as-of cannot be in the future")
    if request.provenance=="declared_scenario" and (get_settings().environment.lower() not in {"demo","test","development"} or request.partner_id not in {"isolated-programme-demo","dealer-finance-demo"}):
        raise HTTPException(422,"Demonstration payment records belong only in the isolated programme company")
    try:
        reader=csv.DictReader(io.StringIO(request.csv_text.lstrip("\ufeff")),strict=True)
        columns=reader.fieldnames or []
        source_rows=list(islice(reader,2001))
        if len(source_rows)>2000:raise HTTPException(422,"Choose at most 2000 CSV records, including blank vehicle template rows")
    except csv.Error:raise HTTPException(422,"The CSV is malformed or a cell is too large") from None
    required={"account_ref","instalment_ref","due_date","currency","scheduled_amount","confirmed_paid","verification"}
    if not required.issubset(columns) or not ({"asset_id","vehicle_ref"}&set(columns)) or len(columns)!=len(set(columns)) or set(columns)-(set(Instalment.model_fields)|{"csv_encoding"}):
        raise HTTPException(422,"Use the repayment CSV template, including unique required headers")
    owned=db.query(FinanceAsset).filter_by(partner_id=request.partner_id,data_tag="finance").all()
    own={a.id:a for a in owned};external={}
    for asset in owned:external.setdefault(asset.external_asset_id,[]).append(asset.id)
    rows=[];keys=set()
    for number,row in enumerate(source_rows,2):
        if len(rows)>=2000:raise HTTPException(422,"The pilot supports at most 2000 instalments per complete statement")
        if None in row:raise HTTPException(422,f"CSV row {number} has extra cells")
        values={key:(value.strip() if isinstance(value,str) else value) for key,value in row.items()}
        encoding=values.pop("csv_encoding","")
        if encoding and encoding!=CSV_ENCODING:raise HTTPException(422,f"CSV row {number} has an unsupported cell encoding")
        if encoding:values={key:(value[1:] if isinstance(value,str) and value.startswith("'") else value) for key,value in values.items()}
        if not any(values.get(k) for k in ("account_ref","instalment_ref","due_date","scheduled_amount")):continue
        vehicle_ref=values.get("vehicle_ref","")
        if not values.get("asset_id"):
            candidates=external.get(vehicle_ref,[])
            if len(candidates)!=1:raise HTTPException(422,f"CSV row {number} needs a unique authorised vehicle reference or the asset ID from the template")
            values["asset_id"]=candidates[0]
        if values["asset_id"] not in own:raise HTTPException(403,"Every row must belong to the selected finance company")
        if vehicle_ref and own[values["asset_id"]].external_asset_id!=vehicle_ref:raise HTTPException(422,f"CSV row {number} has conflicting vehicle references")
        values["vehicle_ref"]=own[values["asset_id"]].external_asset_id
        for field in ("confirmed_paid","follow_up_date"):
            if values.get(field)=="":values[field]=None
        try:
            for field in ("due_date","follow_up_date"):
                if values.get(field) is not None and (len(values[field])!=10 or date.fromisoformat(values[field]).isoformat()!=values[field]):raise ValueError()
            record=Instalment.model_validate(values)
        except (ValidationError,ValueError,TypeError):raise HTTPException(422,f"CSV row {number} has an invalid date, amount or verification state") from None
        key=(record.account_ref,record.instalment_ref)
        if key in keys:raise HTTPException(422,f"CSV row {number} duplicates an account/instalment")
        keys.add(key);rows.append(record.model_dump(mode="json"))
    if not rows:raise HTTPException(422,"Import a complete, non-empty statement; omitted accounts become unknown, not paid")
    return dict(schema=SCHEMA_VERSION,source_ref=request.source_ref,source_as_of=request.source_as_of.astimezone(timezone.utc).isoformat(),revision_note=request.revision_note,provenance=request.provenance,records=rows)


def import_statement(db,user,request,*,apply=False,now=None,demo_examples=None):
    now=now or datetime.now(timezone.utc)
    data=parse_statement(db,user,request,now)
    db.query(FinancePartner).filter_by(id=request.partner_id).with_for_update().one()
    head=latest(db,request.partner_id)
    if demo_examples is not None:
        if request.provenance!='declared_scenario' or request.partner_id!='dealer-finance-demo':
            raise HTTPException(422,'Repayment examples belong only to the isolated dealer demonstration')
        base=head
        if head and request.expected_revision!=head.id:
            if request.expected_revision!=head.summary.get('parent_revision'):
                raise HTTPException(409,'The statement changed. Refresh the demo before importing')
            base=db.get(FinanceIngestBatch,request.expected_revision) if request.expected_revision else None
        previous=base.summary if base else {}
        old={(r['account_ref'],r['instalment_ref']):r for r in previous.get('records',[])}
        sources={(r['account_ref'],r['instalment_ref']):r for r in previous.get('record_sources',[])}
        # An unchanged example retains its actual knowledge date, not the repair's timestamp.
        data['record_sources']=[sources.get((r['account_ref'],r['instalment_ref']),dict(account_ref=r['account_ref'],instalment_ref=r['instalment_ref'],source_ref=previous['source_ref'],source_as_of=previous['source_as_of'])) for r in data['records'] if r==old.get((r['account_ref'],r['instalment_ref']))]
        data['demo_repayment_examples']=copy.deepcopy(demo_examples)
    identity=digest(data)
    if head and head.payload_hash==identity:return dict(applied=True,revision=head.id,input_hash=identity,rows=len(data["records"]),accounts=len({r["account_ref"] for r in data["records"]}),omitted_unresolved=len(head.summary.get("unresolved_omissions",[])),idempotent=True)
    if request.expected_revision!=(head.id if head else None):raise HTTPException(409,"The statement changed. Refresh and preview the latest revision before importing")
    if head and datetime.fromisoformat(data["source_as_of"])<datetime.fromisoformat(head.summary["source_as_of"]):raise HTTPException(409,"An older statement cannot replace a newer statement")
    present={(r["account_ref"],r["instalment_ref"]) for r in data["records"]}
    omitted={}
    if head:
        omitted={(entry["record"]["account_ref"],entry["record"]["instalment_ref"]):entry for entry in head.summary.get("unresolved_omissions",[])}
        for old in head.summary["records"]:
            settled=old.get("verification")=="reconciled" and old.get("confirmed_paid") is not None and Decimal(old["confirmed_paid"])==Decimal(old["scheduled_amount"])
            if not settled:omitted[(old["account_ref"],old["instalment_ref"])]=dict(record=old,source_ref=head.summary["source_ref"],source_as_of=head.summary["source_as_of"])
    omitted=[value for key,value in omitted.items() if key not in present]
    if len(data["records"])+len(omitted)>2000:raise HTTPException(422,"The pilot ledger limit includes unresolved omitted instalments; reconcile them before adding more")
    result=dict(applied=False,omitted_unresolved=len(omitted),rows=len(data["records"]),accounts=len({r["account_ref"] for r in data["records"]}),input_hash=identity,previous_revision=head.id if head else None,source_as_of=data["source_as_of"],provenance=data["provenance"])
    if not apply:return result
    # A deterministic parent slot also prevents concurrent forks on local SQLite.
    key=str(uuid5(NAMESPACE_URL,f"{SOURCE}:{request.partner_id}:{head.id if head else 'first'}"))
    row=FinanceIngestBatch(id=key,partner_id=request.partner_id,source=SOURCE,mapping_version=SCHEMA_VERSION,payload_hash=identity,imported_by=user.id,created_at=now.astimezone(timezone.utc).replace(tzinfo=None),summary={**data,"unresolved_omissions":omitted,"sequence":int(head.summary.get("sequence",0))+1 if head else 1,"parent_revision":head.id if head else None})
    db.add(row)
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,"Another statement was imported. Refresh and preview again") from None
    return {**result,"applied":True,"revision":key,"idempotent":False}


def attention(db,partner_id,*,cutoff=None):
    from app.services.activity_reporting import reporting_cutoff
    cutoff=reporting_cutoff(db,partner_id,cutoff)
    partner=db.get(FinancePartner,partner_id)
    tz=ZoneInfo(partner.timezone);today=cutoff.astimezone(tz).date()
    assets={a.id:a for a in db.query(FinanceAsset).filter_by(partner_id=partner_id,data_tag="finance").all()}
    head=latest(db,partner_id,cutoff)
    result=dict(partner_id=partner_id,as_of=cutoff.isoformat(),reporting_date=str(today),timezone=partner.timezone,rule_version=VERSION,revision=head.id if head else None,source_ref=None,source_as_of=None,provenance=None,covered_assets=0,total_assets=len(assets),items=[],records=[],counts={"overdue":0,"due_today":0,"due_soon":0,"verification":0},totals_by_currency={},explanation="Priorities use the supplied repayment schedule and recorded payments. Vehicle activity is not proof of repayment or ability to pay.")
    if head is None:return result
    data=head.summary
    try:
        rows=[Instalment.model_validate(r) for r in data["records"]]
        observed=datetime.fromisoformat(data["source_as_of"])
    except (KeyError,ValueError,ValidationError):raise HTTPException(409,"The recorded statement needs administrator review") from None
    record_sources={(r['account_ref'],r['instalment_ref']):r for r in data.get('record_sources',[])}
    result.update(source_ref=data["source_ref"],source_as_of=data["source_as_of"],provenance=data["provenance"],revision_note=data["revision_note"],recorded_at=head.created_at.isoformat()+"Z",input_hash=head.payload_hash)
    covered=set()
    for row in rows:
        if row.asset_id not in assets:continue
        covered.add(row.asset_id)
        evidence=record_sources.get((row.account_ref,row.instalment_ref),data)
        statement_day=datetime.fromisoformat(evidence['source_as_of']).astimezone(tz).date()
        payment_day=min(today,statement_day);stale=(today-statement_day).days>1
        paid=row.confirmed_paid
        outstanding=max(Decimal(0),row.scheduled_amount-paid) if paid is not None and row.verification=="reconciled" else None
        days_past=max(0,(payment_day-row.due_date).days) if outstanding is not None and outstanding>0 else None
        kind="no_balance"
        reason="No outstanding balance in the supplied instalment"
        action="Retain the receipt and check any later corrections"
        if row.verification!="reconciled" or paid is None:
            kind="verification";reason="Disputed payment" if row.verification=="disputed" else "Payment evidence is pending"
            action="Resolve the dispute or reconcile the lender ledger before escalation"
        elif paid>row.scheduled_amount:
            kind="verification";reason="Payment exceeds this instalment; allocation needs review";action="Confirm allocation; do not infer arrears on another instalment"
        elif outstanding>0:
            if stale:
                kind="verification";reason="Payment statement is more than one reporting day old";action="Refresh and reconcile the lender statement before contact"
            elif days_past:
                kind="overdue";reason=f"Unpaid balance recorded {days_past} calendar days after the scheduled date";action="Check the latest receipt, agreed terms and any assistance request"
            elif row.due_date<today:
                kind="verification";reason="Scheduled date passed after the latest payment snapshot";action="Verify settlement before treating this as overdue"
            elif row.due_date==today:
                kind="due_today";reason="Scheduled instalment is due today";action="Check recorded payment status and the agreed payment deadline"
            elif row.due_date<=today+timedelta(days=7):
                kind="due_soon";reason="Scheduled instalment falls within seven calendar days";action="Review the upcoming schedule and any permitted driver-shared summary"
            else:kind="future";reason="Scheduled outside the next seven days";action="Monitor the agreed schedule"
        follow_up_late=bool(row.follow_up_date and row.follow_up_date<today and kind!="no_balance")
        if follow_up_late and kind=="future":kind="verification";reason="Assigned follow-up deadline has passed";action="Ask the recorded owner to review the case"
        values=row.model_dump(mode="json")
        item={**values,"id":digest([partner_id,row.account_ref,row.instalment_ref]),"vehicle":assets[row.asset_id].label or assets[row.asset_id].external_asset_id,"kind":kind,"reason":reason,"suggestion":action,"outstanding":str(outstanding) if outstanding is not None else None,"days_past_due":days_past,"days_past_due_as_of":str(payment_day),"follow_up_overdue":follow_up_late,"source_stale":stale,"source_ref":evidence["source_ref"],"source_as_of":evidence["source_as_of"],"rule_version":VERSION,
            "steps":[f"Scheduled amount: {row.currency} {row.scheduled_amount}; due date: {row.due_date}",f"Source payment state: {row.verification}; recorded paid: {paid if paid is not None else 'not supplied'}",f"Outstanding = max(0, scheduled minus recorded paid): {outstanding if outstanding is not None else 'withheld until reconciled'}",f"Calendar comparison uses {partner.timezone}; payment status is known only through {payment_day}",reason],"href":f"/finance/assets/{row.asset_id}?partner_id={partner_id}&tab=finance"}
        item["calculation"]="; ".join(item["steps"])
        result["records"].append(item)
        if kind in result["counts"]:
            result["counts"][kind]+=1;result["items"].append(item)
        if kind=="overdue":result["totals_by_currency"][row.currency]=str(Decimal(result["totals_by_currency"].get(row.currency,"0"))+outstanding)
    for omission in data.get("unresolved_omissions",[]):
        row=Instalment.model_validate(omission["record"])
        if row.asset_id not in assets:continue
        old_day=datetime.fromisoformat(omission["source_as_of"]).astimezone(tz).date()
        item={**row.model_dump(mode="json"),"id":digest([partner_id,row.account_ref,row.instalment_ref]),"vehicle":assets[row.asset_id].label or assets[row.asset_id].external_asset_id,"kind":"verification","outstanding":None,"days_past_due":None,"days_past_due_as_of":str(old_day),"follow_up_overdue":False,"source_stale":True,"omitted_from_statement":True,"source_ref":omission["source_ref"],"source_as_of":omission["source_as_of"],"rule_version":VERSION,"reason":"Previously unresolved instalment omitted from the latest statement","suggestion":"Obtain current payment or closure evidence; omission is not proof of settlement","steps":["This instalment appeared in an earlier statement and was not settled in that record","It is absent from the latest snapshot; its current terms and payment status are unknown",f"Last source: {omission['source_ref']}, as of {omission['source_as_of']}","No current outstanding balance or days-past-due conclusion is made"],"href":f"/finance/assets/{row.asset_id}?partner_id={partner_id}&tab=finance"}
        item["calculation"]="; ".join(item["steps"])
        result["records"].append(item);result["items"].append(item);result["counts"]["verification"]+=1
    result["omitted_unresolved"]=len(data.get("unresolved_omissions",[]))
    result["covered_assets"]=len(covered)
    order={"overdue":0,"due_today":1,"verification":2,"due_soon":3}
    result["items"].sort(key=lambda r:(order[r["kind"]],r["due_date"],r["account_ref"],r["instalment_ref"]))
    result["attention_accounts"]=len({r["account_ref"] for r in result["items"]})
    return result


def report_csv(data):
    from app.services.oem_reports import csv_cell
    out=io.StringIO();writer=csv.writer(out)
    fields=["asset_id","vehicle_ref","account_ref","instalment_ref","vehicle","due_date","currency","scheduled_amount","confirmed_paid","outstanding","verification","kind","days_past_due","days_past_due_as_of","owner","follow_up_date","reason","suggestion","receipt_ref","source_ref","source_as_of","rule_version","calculation"]
    writer.writerow(fields+["revision","provenance","report_as_of","evidence_status"])
    for row in data["records"]:writer.writerow([csv_cell(row.get(k)) for k in fields]+[data["revision"],data["provenance"],data["as_of"],"assumed" if data["provenance"]=="declared_scenario" else "provider_recorded"])
    return out.getvalue()


def input_cell(value):
    from app.services.oem_reports import csv_cell
    return "'"+value if isinstance(value,str) and value.startswith("'") else csv_cell(value)


def statement_csv(data):
    from app.services.oem_reports import csv_cell
    out=io.StringIO();writer=csv.writer(out);fields=list(Instalment.model_fields)
    writer.writerow(fields+["csv_encoding"])
    for row in data["records"]:
        values={**row}
        if row.get("omitted_from_statement"):values.update(confirmed_paid=None,verification="pending")
        writer.writerow([input_cell(values.get(k)) for k in fields]+[CSV_ENCODING])
    return out.getvalue()


def template_csv(db,partner_id):
    from app.services.oem_reports import csv_cell
    out=io.StringIO();writer=csv.writer(out);fields=list(Instalment.model_fields)
    writer.writerow(fields+["csv_encoding"])
    for asset in db.query(FinanceAsset).filter_by(partner_id=partner_id,data_tag="finance").order_by(FinanceAsset.external_asset_id).all():
        row=dict(asset_id=asset.id,vehicle_ref=asset.external_asset_id,currency="INR",verification="pending")
        writer.writerow([input_cell(row.get(k)) for k in fields]+[CSV_ENCODING])
    return out.getvalue()
