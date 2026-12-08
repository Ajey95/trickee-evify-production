"""Exercise the release CLI in dry-run mode; no gcloud process is invoked."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import pytest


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
    environment=json.loads(Path(str(target)+'.synthetic-api.environment.json').read_text(encoding='utf-8-sig'))
    assert environment['GOOGLE_OAUTH_CLIENT_IDS']=='one,two'
    assert 'DATABASE_URL' not in environment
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
