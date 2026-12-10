# GCP finance email activation

The website supports a GCP-hosted report worker sending through an authorised Gmail or Google Workspace mailbox. Gmail API is enabled in `trickee-jaswanth-pilot`. No mailbox has authorised this worker, no Gmail credentials have been provisioned, and no live finance email has been sent. Existing Resend sender verification failed; selecting GCP does not transfer that sender's authority.

## One-time mailbox setup

1. Configure an OAuth consent application in the existing GCP project. Use an internal Workspace app if eligible; otherwise follow Google's publishing/verification requirements for the intended users. A test-mode external app can have expiring refresh credentials and is unsuitable as an unattended production sender.
2. The sending mailbox owner authorises only `https://www.googleapis.com/auth/gmail.send` with offline access. Use the mailbox itself or an already authorised send-as alias as `REPORT_FROM_EMAIL`. Domain-wide delegation and inbox/read scopes are unnecessary. Do not paste tokens into chat, Git, logs or the website.
3. Store the OAuth client ID, client secret, refresh token, approved sender and **dedicated tenant report-worker database URL** as five Secret Manager secrets. Grant secret-version access only to the report worker service account and only for those secrets. Existing API OAuth client ID alone cannot authorise a mailbox.
4. Migrate the exact release database to `0028_finance_reports`, provision the tenant-bound restricted login using `scripts/provision_finance_reports.py` with its exact database/schema/login manifest, and verify its PostgreSQL tests. Never give the worker the API database owner or API signing key. Apply the updated serving ACL for the member-only delivery-history function. Preview the provisioning plan before applying it.

## Deployment and scheduling

From `production/backend`, run `python -m scripts.finance_report_job --manifest <private-manifest.json>`. It prints argv arrays for review; it does not execute them. A manifest contains:

```json
{
  "project": "trickee-jaswanth-pilot",
  "region": "asia-south1",
  "job": "finance-mail",
  "image": "asia-south1-docker.pkg.dev/trickee-jaswanth-pilot/QUALIFIED_REPOSITORY/backend@sha256:REPLACE_WITH_64_HEX_DIGEST",
  "tenant": "APPROVED_PARTNER_ID",
  "runtime_sa": "finance-mail-worker@trickee-jaswanth-pilot.iam.gserviceaccount.com",
  "scheduler_sa": "finance-mail-scheduler@trickee-jaswanth-pilot.iam.gserviceaccount.com",
  "database": "EXACT_DATABASE",
  "schema": "EXACT_SCHEMA",
  "login": "EXACT_RESTRICTED_LOGIN",
  "cloud_sql_instance": "trickee-jaswanth-pilot:asia-south1:QUALIFIED_INSTANCE",
  "secret_refs": {
    "REPORT_WORKER_DATABASE_URL": "projects/397358873357/secrets/APPROVED_DB_SECRET/versions/1",
    "REPORT_FROM_EMAIL": "projects/397358873357/secrets/APPROVED_SENDER_SECRET/versions/1",
    "REPORT_GMAIL_CLIENT_ID": "projects/397358873357/secrets/APPROVED_CLIENT_ID_SECRET/versions/1",
    "REPORT_GMAIL_CLIENT_SECRET": "projects/397358873357/secrets/APPROVED_CLIENT_SECRET/versions/1",
    "REPORT_GMAIL_REFRESH_TOKEN": "projects/397358873357/secrets/APPROVED_REFRESH_SECRET/versions/1"
  }
}
```

Replace placeholders with the qualified immutable image, actual identifiers and pinned secret versions. The Cloud SQL attachment needs the approved connection and Cloud SQL Client access for the runtime identity. The secret URL must select the socket `/cloudsql/PROJECT:REGION:INSTANCE`, restricted login and intended search path. A private-IP-only instance also needs the existing approved VPC connection; attaching a socket alone does not create that network route. Omit `cloud_sql_instance` only when a separately qualified reachable PostgreSQL connection is in use. Do not create a new database or broad network access as a shortcut.

The job runs one task, one connection pool, no platform retries, five-minute timeout and at most 100 due subscriptions. Scheduler uses a separate identity with `roles/run.invoker` on this job; it invokes the Run API using OAuth. The deployer needs permission to act as these identities; the scheduler identity does not need database or mail secrets. Update an existing Scheduler job rather than creating duplicates. Keep scheduling inactive until a manually executed job for one authorised test member succeeds and its database, provider acknowledgement and readable UI history agree. Then enable hourly scheduling. Each member still opts into daily or weekly reports themselves.

## What the website guarantees

Preview sends nothing. Reports use the previous closed day/week in the partner timezone and include due dates, amounts/currencies and suggested follow-up for urgent accounts. Delivery history belongs to the current member/company. `Accepted by email provider` means API acknowledgement, not verified inbox delivery.

Retries reuse a frozen payload and original recipient. Membership loss, opt-out or email change stops sending. Gmail has no provider idempotency key: ambiguous acknowledgements and interrupted pending attempts become `Needs sender review`, rather than risking an automatic duplicate. Check the sending mailbox before manually resolving these attempts; do not reset them blindly. No UI claims a verified sender merely because credentials exist.

Sources: [Gmail sending](https://developers.google.com/workspace/gmail/api/guides/sending), [send-only OAuth scope](https://developers.google.com/workspace/gmail/api/auth/scopes), [Cloud Run scheduled jobs](https://docs.cloud.google.com/run/docs/execute/jobs-on-schedule).
