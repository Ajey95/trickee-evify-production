"""Generate reviewable Cloud Run/Scheduler commands; never emit secret values or enable mail implicitly."""
import argparse,json,re
from pathlib import Path

REQUIRED_SECRETS={'REPORT_WORKER_DATABASE_URL','REPORT_FROM_EMAIL','REPORT_GMAIL_CLIENT_ID','REPORT_GMAIL_CLIENT_SECRET','REPORT_GMAIL_REFRESH_TOKEN'}


def job_plan(*,project,region,job,image,tenant,runtime_sa,scheduler_sa,secret_refs,database,schema,login,cloud_sql_instance=None):
    if not re.fullmatch(r'[a-z][a-z0-9-]{4,61}[a-z0-9]',project):raise ValueError('Use a GCP project ID')
    if not re.fullmatch(r'[a-z]+-[a-z]+[0-9]+',region) or not re.fullmatch(r'[a-z][a-z0-9-]{0,48}',job):raise ValueError('Use bounded Cloud Run region/job names')
    if not re.fullmatch(r'[a-z0-9./_-]+@sha256:[a-f0-9]{64}',image):raise ValueError('Pin a qualified immutable container digest')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,36}',tenant):raise ValueError('Use one finance tenant')
    for value in (database,schema,login):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,62}',value):raise ValueError('Use exact database/schema/login identifiers')
    for identity in (runtime_sa,scheduler_sa):
        if not re.fullmatch(r'[a-z][a-z0-9-]{4,28}@'+re.escape(project)+r'\.iam\.gserviceaccount\.com',identity):raise ValueError('Use dedicated service accounts in this project')
    if runtime_sa==scheduler_sa or set(secret_refs)!=REQUIRED_SECRETS:raise ValueError('Separate worker/scheduler identities and the five scoped mail secrets are required')
    refs={}
    for key,value in secret_refs.items():
        if not re.fullmatch(r'projects/[0-9]+/secrets/[A-Za-z0-9_-]+/versions/(latest|[1-9][0-9]*)',value):raise ValueError('Use canonical Secret Manager references')
        refs[key]=value.replace('/versions/',':')
    env=dict(FINANCE_ENABLED='true',ENVIRONMENT='production',REPORT_EMAIL_PROVIDER='gmail',REPORT_WORKER_TENANT=tenant,REPORT_WORKER_EXPECTED_DATABASE=database,REPORT_WORKER_EXPECTED_SCHEMA=schema,REPORT_WORKER_EXPECTED_LOGIN=login)
    deploy=['gcloud','run','jobs','deploy',job,'--project='+project,'--region='+region,'--image='+image,'--service-account='+runtime_sa,'--command=python','--args=-m,app.workers.finance_reports','--tasks=1','--parallelism=1','--max-retries=0','--task-timeout=300s','--cpu=1','--memory=512Mi','--set-env-vars='+','.join(k+'='+v for k,v in env.items()),'--set-secrets='+','.join(k+'='+v for k,v in sorted(refs.items()))]
    if cloud_sql_instance:
        if not re.fullmatch(re.escape(project)+':'+re.escape(region)+r':[a-z][a-z0-9-]{0,96}',cloud_sql_instance):raise ValueError('Use the qualified same-project Cloud SQL instance')
        deploy.append('--set-cloudsql-instances='+cloud_sql_instance)
    invoke=['gcloud','run','jobs','add-iam-policy-binding',job,'--project='+project,'--region='+region,'--member=serviceAccount:'+scheduler_sa,'--role=roles/run.invoker']
    schedule=['gcloud','scheduler','jobs','create','http',job+'-hourly','--project='+project,'--location='+region,'--uri=https://run.googleapis.com/v2/projects/'+project+'/locations/'+region+'/jobs/'+job+':run','--http-method=POST','--message-body={}','--headers=Content-Type=application/json','--oauth-service-account-email='+scheduler_sa,'--time-zone=Etc/UTC','--schedule=0 * * * *']
    return dict(commands=[deploy,invoke,schedule],activation='Run only after the exact image, restricted report role, database connectivity, secret access and sending-mailbox OAuth are qualified. Cloud SQL socket connections require cloud_sql_instance plus instance-scoped Cloud SQL Client; private-IP connections additionally require the approved VPC path. Members opt in through Reports. Existing Scheduler jobs use update http instead of create http.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--manifest',required=True);args=parser.parse_args()
    print(json.dumps(job_plan(**json.loads(Path(args.manifest).read_text(encoding='utf-8'))),indent=2))
