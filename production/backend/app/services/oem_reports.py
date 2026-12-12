"""Role-scoped history has already been authorised before this pure renderer."""
import csv
import io


def csv_cell(value):
    return "'"+value if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")) else value


def history_csv(data):
    output=io.StringIO();writer=csv.writer(output)
    from app.services.activity_ledger_views import FINANCIAL_EXPORT_FIELDS
    extra=list(FINANCIAL_EXPORT_FIELDS) if any(a.get('financial_activity') for a in data['assets']) else []
    writer.writerow(["asset","oem","variant","class","dataset","start","end","timezone","distance_km","eligible_days","observed_days","coverage_basis","evidence_basis","calculation_version","scope_fingerprint","limitations","distance_status","distance_reason","distance_view_version"]+extra)
    for asset in data["assets"]:
        profile=asset["profile"]
        writer.writerow([csv_cell(v) for v in [asset["external_asset_id"],profile.get("oem"),profile.get("variant"),profile.get("vehicle_class"),asset["dataset"],data["window_start"],data["window_end"],data["timezone"],asset["distance_km"],asset["eligible_days"],asset["observed_days"],data["coverage_basis"],data["evidence_basis"],data["calculation_version"],data["scope_fingerprint"],"; ".join(data["limitations"]),asset.get("distance_status"),asset.get("distance_reason"),data.get("distance_view_version"),*[(asset.get('financial_activity') or {}).get(key) for key in extra]]])
    return output.getvalue()
