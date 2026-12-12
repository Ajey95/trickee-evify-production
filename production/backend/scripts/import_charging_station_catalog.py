import json,math,subprocess
from collections import Counter
from pathlib import Path
import argparse
parser=argparse.ArgumentParser(description='Import approved, openly licensed India station facts from an Open Charge Map export checkout.')
parser.add_argument('export_checkout',type=Path)
parser.add_argument('--checked-on',required=True)
args=parser.parse_args()
source=args.export_checkout;backend=Path(__file__).resolve().parents[1]
reference=json.loads((source/'data/referencedata.json').read_text())
lookups={k:{x['ID']:x for x in reference[k]} for k in ['ConnectionTypes','Operators','StatusTypes','UsageTypes','DataProviders']}
stations=[];excluded=Counter()
for file in sorted((source/'data/IN').glob('*.json')):
 r=json.loads(file.read_text(encoding='utf-8-sig'));a=r.get('AddressInfo') or {};lat=a.get('Latitude');lng=a.get('Longitude');provider=lookups['DataProviders'].get(r.get('DataProviderID'),{})
 if provider.get('ID')!=1 or not provider.get('IsOpenDataLicensed'):excluded['licence']+=1;continue
 if not isinstance(lat,(int,float)) or not isinstance(lng,(int,float)) or not math.isfinite(lat) or not math.isfinite(lng) or not -90<=lat<=90 or not -180<=lng<=180 or (lat==0 and lng==0):excluded['coordinates']+=1;continue
 usage=lookups['UsageTypes'].get(r.get('UsageTypeID'),{});status=lookups['StatusTypes'].get(r.get('StatusTypeID'),{})
 if not usage.get('IsAccessPayAsYouGo') and not usage.get('IsAccessKeyRequired') and usage.get('Title','').lower().startswith('private'):excluded['private']+=1;continue
 if status.get('IsOperational') is False or r.get('SubmissionStatusTypeID')!=200:excluded['not_operational_or_approved']+=1;continue
 connections=[{'type':lookups['ConnectionTypes'].get(c.get('ConnectionTypeID'),{}).get('Title','Not specified'),'power_kw':c.get('PowerKW'),'quantity':c.get('Quantity')} for c in r.get('Connections',[]) if lookups['StatusTypes'].get(c.get('StatusTypeID'),{}).get('IsOperational') is not False]
 stations.append({'id':f'ocm-{r["ID"]}','name':a.get('Title') or 'Charging station','lat':lat,'lng':lng,'address':', '.join(str(a[k]) for k in ['AddressLine1','AddressLine2','Town','StateOrProvince','Postcode'] if a.get(k)),'operator':lookups['Operators'].get(r.get('OperatorID'),{}).get('Title'),'access':usage.get('Title') or 'Needs verification','published_status':status.get('Title') or 'Needs verification','connections':connections,'source':'Open Charge Map','source_url':f'https://openchargemap.org/site/poi/details/{r["ID"]}','source_updated_at':r.get('DateLastStatusUpdate'),'source_last_verified_at':r.get('DateLastVerified'),'evidence_status':'provider_recorded'})
sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip();published=subprocess.check_output(['git','log','-1','--format=%cI'],cwd=source,text=True).strip()
catalog={'source':'Open Charge Map Contributors','source_url':'https://github.com/openchargemap/ocm-export','source_revision':sha,'published_at':published,'checked_on':args.checked_on,'licence':'CC BY 4.0','licence_url':'https://creativecommons.org/licenses/by/4.0/','attribution_url':'https://openchargemap.org/about/terms','scope':'India, approved contributor listings; excludes known private and non-operational sites','stations':stations}
out=backend/'app/data/charging_stations_india.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(catalog,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');print(json.dumps({'included':len(stations),'excluded':dict(excluded),'source_revision':sha,'published_at':published,'bytes':out.stat().st_size}))
