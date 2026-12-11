import pytest
from scripts.finance_report_job import job_plan


def test_gcp_mail_job_is_private_bounded_and_uses_only_its_scoped_secret_references():
    refs={key:f'projects/123456789/secrets/{key.lower()}/versions/1' for key in ('REPORT_WORKER_DATABASE_URL','REPORT_FROM_EMAIL','REPORT_GMAIL_CLIENT_ID','REPORT_GMAIL_CLIENT_SECRET','REPORT_GMAIL_REFRESH_TOKEN')}
    args=dict(project='example-project',region='asia-south1',job='finance-mail',image='asia-south1-docker.pkg.dev/example-project/app/backend@sha256:'+'a'*64,tenant='company-a',runtime_sa='mail-worker@example-project.iam.gserviceaccount.com',scheduler_sa='mail-scheduler@example-project.iam.gserviceaccount.com',secret_refs=refs,database='finance',schema='public',login='report_company_a')
    plan=job_plan(**args);deploy=plan['commands'][0]
    assert '--max-retries=0' in deploy and '--tasks=1' in deploy
    assert any('REPORT_EMAIL_PROVIDER=gmail' in arg for arg in deploy)
    assert not any('SECRET_KEY' in arg for command in plan['commands'] for arg in command)
    assert plan['commands'][-1][-1]=='--schedule=0 * * * *'
    assert not any('projects add-iam-policy-binding' in ' '.join(command) for command in plan['commands'])
    with pytest.raises(ValueError):job_plan(**dict(args,image='backend:latest'))
    with pytest.raises(ValueError):job_plan(**dict(args,secret_refs={**refs,'SECRET_KEY':'API-key'}))
    connected=job_plan(**args,cloud_sql_instance='example-project:asia-south1:finance-db')
    assert '--set-cloudsql-instances=example-project:asia-south1:finance-db' in connected['commands'][0]
    with pytest.raises(ValueError):job_plan(**args,cloud_sql_instance='other-project:asia-south1:finance-db')
