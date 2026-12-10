"""Exercise the release CLI in dry-run mode; no gcloud process is invoked."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import pytest


def test_private_log_exclusion_preserves_the_reviewed_sink_and_filter(tmp_path):
    shell=shutil.which('pwsh')
    if not shell: pytest.skip('PowerShell 7 required')
    evidence=tmp_path/'routes.json';evidence.write_text('{}')
    proof={'path':str(evidence),'sha256':hashlib.sha256(evidence.read_bytes()).hexdigest()}
    filter='resource.type="cloud_run_revision" AND resource.labels.service_name="synthetic-api" AND httpRequest.requestUrl:("/private,a" OR "/private,b")'
    manifest=dict(project='synthetic-project',proofs={k:proof for k in ['inventory','effective_iam','all_log_routes_reviewed']},private_log_sink='_Default',private_request_log_filter=filter)
    target=tmp_path/'release.json'
    def run():
        target.write_text(json.dumps(manifest))
        return subprocess.run([shell,'-NoProfile','-File',str(Path('scripts/release_serving.ps1').resolve()),'-Manifest',str(target),'-Phase','log-exclusion','-Name','private-paths'],text=True,capture_output=True)
    result=run();assert result.returncode==0,result.stderr
    args=json.loads(result.stdout)['arguments']
    assert args[:4]==['logging','sinks','update','_Default']
    assert any(a.startswith('--add-exclusion=^@@^name=private-paths@@') and a.endswith('filter='+filter) for a in args)
    assert '--clear-exclusions' not in args
    assert not any(a.startswith('--log-filter=') for a in args)
    manifest['private_log_sink']='unreviewed sink'
    assert run().returncode!=0
    manifest['private_log_sink']='_Required'
    assert run().returncode!=0


def test_dry_run_preserves_configuration_and_refuses_owner_or_bridge_private_secrets(tmp_path):
    shell=shutil.which('pwsh')
    if not shell: pytest.skip('PowerShell 7 required for release command qualification')
    evidence=tmp_path/'reviewed.json';evidence.write_text('{}')
    proof={'path':str(evidence),'sha256':hashlib.sha256(evidence.read_bytes()).hexdigest()}
    service=dict(name='synthetic-api',region='asia-southeast1',service_account='api-workload@synthetic.iam.gserviceaccount.com',image='synthetic@sha256:'+'a'*64,mode='main',tag='candidate',database='synthetic',schema='public',login='api_login',cloudsql_instance='synthetic:asia-southeast1:db',environment={'AUTH_REQUIRED_PROVIDER':'google','LEGACY_AUTH_ENABLED':'false','ENVIRONMENT':'production','GOOGLE_OAUTH_CLIENT_IDS':'one,two'},secrets={'DATABASE_URL':'api-db:2','SECRET_KEY':'api-settings:3','PLANNING_DATABASE_URL':'private-db:4'},reviewed_secret_keys=['DATABASE_URL','SECRET_KEY','PLANNING_DATABASE_URL'])
    manifest=dict(project='synthetic-project',ddl_service_account='ddl-workload@synthetic.iam.gserviceaccount.com',owner_secret='owner-db:1',proofs={k:proof for k in ['inventory','effective_iam','platform_log_exclusions','post_migration_roles']},services=[service])
    target=tmp_path/'release.json'
    def run():
        target.write_text(json.dumps(manifest))
        return subprocess.run([shell,'-NoProfile','-File',str(Path('scripts/release_serving.ps1').resolve()),'-Manifest',str(target),'-Phase','deploy','-Name','synthetic-api'],text=True,capture_output=True)
    result=run();assert result.returncode==0,result.stderr
    command=json.loads(result.stdout)
    assert command['executable']=='gcloud'
    assert '--no-traffic' in command['arguments'] and '--command=python' in command['arguments']
    assert '--service-account=api-workload@synthetic.iam.gserviceaccount.com' in command['arguments']
    assert {'--cpu=4', '--memory=4Gi', '--concurrency=512', '--max-instances=1', '--min-instances=1'} <= set(command['arguments'])
    environment=json.loads(Path(str(target)+'.synthetic-api.environment.json').read_text(encoding='utf-8-sig'))
    assert environment['GOOGLE_OAUTH_CLIENT_IDS']=='one,two'
    assert 'DATABASE_URL' not in environment
    service['environment'].update(SERVING_WORKER_COUNT='4', DECISION_WORKER_COUNT='2', LIVE_STATE_REDIS_ENABLED='true')
    assert run().returncode!=0  # No shared-state qualification proof.
    manifest['proofs']['shared_state_qualification']=proof
    assert run().returncode!=0  # Proof alone cannot create shared transport.
    service['vpc_connector']='projects/synthetic/locations/asia-southeast1/connectors/reviewed'
    service['secrets']['REDIS_URL']='shared-redis:1'
    service['reviewed_secret_keys'].append('REDIS_URL')
    service['secrets']['/var/run/voice-redis/ca.pem']='shared-redis-ca:1'
    service['reviewed_secret_keys'].append('/var/run/voice-redis/ca.pem')
    result=run();assert result.returncode==0,result.stderr
    environment=json.loads(Path(str(target)+'.synthetic-api.environment.json').read_text(encoding='utf-8-sig'))
    assert environment['SERVING_WORKER_COUNT']=='4'
    service['environment']['SERVING_WORKER_COUNT']='8'
    result=run();assert result.returncode==0,result.stderr
    assert {'--cpu=8','--memory=8Gi'} <= set(json.loads(result.stdout)['arguments'])
    service['environment']['SERVING_WORKER_COUNT']='9'
    assert run().returncode!=0
    service['environment'].pop('SERVING_WORKER_COUNT')
    service['environment'].pop('DECISION_WORKER_COUNT')
    service['environment'].pop('LIVE_STATE_REDIS_ENABLED')
    service['secrets'].pop('REDIS_URL')
    service['secrets'].pop('/var/run/voice-redis/ca.pem')
    service['secrets']['DATABASE_URL']='owner-db:9'
    assert run().returncode!=0
    service['secrets']['DATABASE_URL']='api-db:2';service['mode']='bridge'
    assert run().returncode!=0
    del service['secrets']['PLANNING_DATABASE_URL']
    assert run().returncode==0
    service.update(mode='relay',region='asia-south1',authority='https://authority.synthetic.run.app')
    assert run().returncode!=0
    service['secrets']={}
    result=run();assert result.returncode==0,result.stderr
    command=json.loads(result.stdout)
    assert '--clear-secrets' in command['arguments'] and '--clear-cloudsql-instances' in command['arguments']
    assert {'--cpu=2', '--memory=2Gi', '--concurrency=512', '--max-instances=1', '--min-instances=1'} <= set(command['arguments'])


@pytest.mark.parametrize('kind',['worker','road','ddl','worker_acl_preview','worker_acl_apply'])
def test_job_render_uses_exact_role_database_alias_and_independent_settings_key(tmp_path,kind):
    shell=shutil.which('pwsh')
    if not shell:pytest.skip('PowerShell 7 required')
    evidence=tmp_path/'proof';evidence.write_text('{}')
    proof={'path':str(evidence),'sha256':hashlib.sha256(evidence.read_bytes()).hexdigest()}
    secrets={'CHARGING_WORKER_DATABASE_URL':'charge-db:4','SECRET_KEY':'job-settings:2'} if kind=='worker' else {'SERVING_DDL_DATABASE_URL':'owner-db:2','SECRET_KEY':'job-settings:2'}
    job=dict(name='fault-job',kind=kind,region='asia-southeast1',image='image@sha256:'+'a'*64,service_account=('worker' if kind=='worker' else 'ddl')+'@synthetic.iam.gserviceaccount.com',args='-m,app.workers.charging_costs' if kind=='worker' else '-m,scripts.reconcile_bridge_faults,--database,synthetic,--schema,public',secrets=secrets,database='synthetic',schema='public',login='charge_login',cloudsql_instance='synthetic:asia-southeast1:db')
    if kind=='road':
        secrets.clear();secrets.update(ROAD_WORKER_DATABASE_URL='road-db:4',SECRET_KEY='job-settings:2')
        job.update(kind='worker',service_account='road@synthetic.iam.gserviceaccount.com',args='-m,app.workers.road,--limit,100',login='road_login')
    if kind.startswith('worker_acl_'):
        job['kind']='ddl'
        job['args']='-m,scripts.provision_serving_worker,--login,charge_login,--kind,charging,--database,synthetic,--schema,public,--head,0018_finance_charging_costs'+(',--apply' if kind.endswith('_apply') else '')
    manifest=dict(project='synthetic-project',ddl_service_account='ddl@synthetic.iam.gserviceaccount.com',owner_secret='owner-db:2',proofs={k:proof for k in ['inventory','effective_iam','restore','drained_consumers']},services=[{'name':'api','secrets':{'DATABASE_URL':'api-db:1','SECRET_KEY':'api-signer:1','PLANNING_DATABASE_URL':'viewer-db:1'}}],jobs=[job])
    target=tmp_path/'manifest.json'
    def run():
        target.write_text(json.dumps(manifest))
        return subprocess.run([shell,'-NoProfile','-File',str(Path('scripts/release_serving.ps1').resolve()),'-Manifest',str(target),'-Phase','job','-Name','fault-job'],capture_output=True,text=True,check=False)
    result=run();assert result.returncode==0,result.stderr
    commands=[json.loads(line) for line in result.stdout.splitlines()]
    assert len(commands)==2
    if kind.startswith('worker_acl_'):
        assert '--args='+job['args'] in commands[0]['arguments']
        assert (',--apply' in job['args']) is kind.endswith('_apply')
    rendered=next(a for a in commands[0]['arguments'] if a.startswith('--set-secrets='))
    expected_database='road-db:4' if kind=='road' else ('charge-db:4' if kind=='worker' else 'owner-db:2')
    assert 'DATABASE_URL='+expected_database in rendered.removeprefix('--set-secrets=').split(',')
    if kind=='road':
        arguments=commands[0]['arguments']
        assert all(value in arguments for value in ['--command=python3','--tasks=2','--parallelism=2','--memory=2Gi','--cpu=1','--task-timeout=240s'])
        environment=next(a for a in arguments if a.startswith('--set-env-vars='))
        assert 'ROAD_WORKER_EXPECTED_LOGIN=road_login' in environment and 'ROAD_RELEASE_DIRECTORY=/app/road-release' in environment
        job['args']='-m,app.workers.road,--limit,101'
        assert run().returncode!=0
        job['args']='-m,app.workers.road,--limit,100'
    secrets['SECRET_KEY']='api-signer:99'
    assert run().returncode!=0
    secrets['SECRET_KEY']='job-settings:2'
    if kind=='worker':
        secrets['CHARGING_WORKER_DATABASE_URL']='api-db:99'
        assert run().returncode!=0
        secrets['CHARGING_WORKER_DATABASE_URL']='charge-db:4'
        secrets['EARNINGS_WORKER_DATABASE_URL']=secrets.pop('CHARGING_WORKER_DATABASE_URL')
        assert run().returncode!=0
        secrets['CHARGING_WORKER_DATABASE_URL']=secrets.pop('EARNINGS_WORKER_DATABASE_URL')
        manifest['jobs'].append(dict(job,name='other-job',login='different_login',args='-m,app.workers.finance_earnings',secrets={'EARNINGS_WORKER_DATABASE_URL':'charge-db:99','SECRET_KEY':'other-settings:1'}))
        assert run().returncode!=0
    elif kind=='road':
        secrets['ROAD_WORKER_DATABASE_URL']='api-db:99'
        assert run().returncode!=0
        secrets['ROAD_WORKER_DATABASE_URL']='road-db:4'
        secrets['SECRET_KEY']='owner-db:99'
        assert run().returncode!=0
    else:
        secrets['SERVING_DDL_DATABASE_URL']='charge-db:4'
        assert run().returncode!=0
