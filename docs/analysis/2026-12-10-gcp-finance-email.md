# GCP finance email activation

The website supports a GCP-hosted report worker sending through an authorised Gmail or Google Workspace mailbox. Gmail API is enabled in `trickee-jaswanth-pilot`. No mailbox has authorised this worker, no Gmail credentials have been provisioned, and no live finance email has been sent. Existing Resend sender verification failed; selecting GCP does not transfer that sender's authority.

## One-time mailbox setup

1. Configure an OAuth consent application in the existing GCP project. Preserve the existing website OAuth application's branding and audience. Use an internal Workspace app only in a separately approved sender project; otherwise follow Google's publishing/verification requirements for the intended users. A test-mode external app can have expiring refresh credentials and is unsuitable as an unattended production sender.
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

Replace placeholders with the qualified immutable image, actual identifiers and pinned secret versions. The Cloud SQL attachment needs the approved connection and Cloud SQL Client access for the runtime identity. The secret URL must select the socket `/cloudsql/PROJECT:REGION:INSTANCE`, restricted login and intended search path. A private-IP-only instance needs an explicitly configured private-IP connector/proxy plus the approved VPC route. The built-in Unix-socket proxy defaults to public IP; attaching a socket and VPC connector alone does not select private IP. Qualify the actual connection path before deployment. Omit `cloud_sql_instance` only when a separately qualified reachable PostgreSQL connection is in use. Do not create a new database or broad network access as a shortcut.

The job runs one task, one connection pool, no platform retries, five-minute timeout and at most 100 due subscriptions. Scheduler uses a separate identity with `roles/run.invoker` on this job; it invokes the Run API using OAuth. The deployer needs permission to act as these identities; the scheduler identity does not need database or mail secrets. Update an existing Scheduler job rather than creating duplicates. Keep scheduling inactive until a manually executed job for one authorised test member succeeds and its database, provider acknowledgement and readable UI history agree. Then enable hourly scheduling. Each member still opts into daily or weekly reports themselves.

## What the website guarantees

Preview sends nothing. Reports use the previous closed day/week in the partner timezone and include due dates, amounts/currencies and suggested follow-up for urgent accounts. Delivery history belongs to the current member/company. `Accepted by email provider` means API acknowledgement, not verified inbox delivery.

Retries reuse a frozen payload and original recipient. Membership loss, opt-out or email change stops sending. Gmail has no provider idempotency key: ambiguous acknowledgements and interrupted pending attempts become `Needs sender review`, rather than risking an automatic duplicate. Check the sending mailbox before manually resolving these attempts; do not reset them blindly. No UI claims a verified sender merely because credentials exist.

Sources: [Gmail sending](https://developers.google.com/workspace/gmail/api/guides/sending), [send-only OAuth scope](https://developers.google.com/workspace/gmail/api/auth/scopes), [Cloud Run scheduled jobs](https://docs.cloud.google.com/run/docs/execute/jobs-on-schedule).

## Exact actions for the sending mailbox owner

Use the Google account that will actually send the finance reports. Enabling Gmail API in the GCP project is already done. No domain-wide delegation, password sharing or inbox access is needed.

1. Open [Google Auth Platform](https://console.cloud.google.com/auth/overview?project=trickee-jaswanth-pilot). Complete Branding if requested, with your app name and support email. **Keep the existing Audience and branding unchanged:** this project also contains the website's Google sign-in client. Switching it to Internal could block personal Gmail finance users. Keep an existing External audience and follow Google's publishing/verification requirements. Use Internal only in a separate sender-only project approved for your Workspace organisation. An external app left in Testing issues Gmail refresh credentials that normally expire after seven days; do not treat that as a production sender. For a temporary Testing trial, add the sender as a test user. Your Workspace admin may need to permit this app.
2. Under **Data Access → Add or remove scopes**, preserve the existing website sign-in scopes and add `https://www.googleapis.com/auth/gmail.send`. Under **Clients → Create client**, choose **Desktop app**, name it `Trickee finance sender`, and download its JSON. Save it outside the repository at `C:\Users\AJEYA\.codex\private\trickee-finance-mail\oauth-client.json`. Do not send that file or its values through chat.
3. In your own local PowerShell window, run the following. This isolates mailbox authorisation from your existing GCP login and restores the original CLI configuration afterward. The Google browser window must be completed by the mailbox owner.

```powershell
$mailPreviousConfig = $env:CLOUDSDK_CONFIG
try {
  $env:CLOUDSDK_CONFIG = 'C:\Users\AJEYA\.codex\private\trickee-finance-mail\gcloud'
  gcloud auth application-default login `
    --client-id-file='C:\Users\AJEYA\.codex\private\trickee-finance-mail\oauth-client.json' `
    --scopes='https://www.googleapis.com/auth/gmail.send' `
    --disable-quota-project
} finally {
  $env:CLOUDSDK_CONFIG = $mailPreviousConfig
}
```

4. In the opened Google page select the **sending mailbox**, review the send-only request, and choose Allow if you agree. The callback returns locally; you do not need to copy an authorisation code or token. Existing sign-in credentials do not need to be changed. If Google blocks the app or requests admin approval, stop there and use the organisation's approval process.
5. Tell Codex **“Sender authorised: sender@example.com; send one test to recipient@example.com”**, replacing the examples with your approved addresses. You can choose your own inbox as the test recipient. This explicitly authorises the controlled test as well as identifying the sender. Do not paste the client secret, authorisation code, access token or refresh token. The private credential file can then be read locally to provision the approved Secret Manager versions, with no values printed. The worker must use that same mailbox or an already authorised send-as alias. If you have not authorised a test recipient, no test email should be sent.

After those actions, implementation work can provision the mailbox secrets, execute a real test for an explicitly authorised recipient, inspect provider acceptance/history and activate member opt-in delivery after the deployment gates pass. This does not grant production database access or resolve the separate organisation log-sink audit.

References: [desktop OAuth loopback flow](https://developers.google.com/identity/protocols/oauth2/native-app), [refresh-token expiry for Testing apps](https://developers.google.com/identity/protocols/oauth2), [gcloud custom OAuth client and scopes](https://cloud.google.com/sdk/gcloud/reference/auth/application-default/login). The CLI flags were checked against the installed gcloud help in this task.
