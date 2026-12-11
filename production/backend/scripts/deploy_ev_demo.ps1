#requires -Version 7.0
param(
    [Parameter(Mandatory)][ValidatePattern('^asia-south1-docker\.pkg\.dev/trickee-jaswanth-pilot/trickee/ev-supervisor-demo@sha256:[a-f0-9]{64}$')][string]$Image,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{40}$')][string]$CodeRevision
)
$ErrorActionPreference = 'Stop'
$gcloud = (Get-Command gcloud.cmd).Source
$project = 'trickee-jaswanth-pilot'
$region = 'asia-south1'
$account = 'ev-supervisor-demo@trickee-jaswanth-pilot.iam.gserviceaccount.com'
$bootstrapAccount = 'ev-supervisor-bootstrap@trickee-jaswanth-pilot.iam.gserviceaccount.com'
$service = 'trickee-ev-supervisor-demo'

function Invoke-Cloud([string[]]$Arguments) {
    & $gcloud @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Cloud deployment failed: $($Arguments[0..2] -join ' ')" }
}

$plain = [ordered]@{
    ENVIRONMENT = 'staging'; LEGACY_AUTH_ENABLED = 'true'; DEMO_SEED = 'false'
    MODEL_DIR = 'models_ml'; SUPERVISOR_MODEL_CADENCE_SECONDS = '5'
    EXTERNAL_CONTEXT_REDIS_CACHE_ENABLED = 'false'; LIVE_STATE_REDIS_ENABLED = 'false'
    FIREBASE_AUTH_ENABLED = 'false'; FIREBASE_FCM_ENABLED = 'false'; NOTIFICATION_PROVIDER = 'dashboard'
    LLM_PROVIDER = 'disabled'; OMP_NUM_THREADS = '1'; MKL_NUM_THREADS = '1'
    GLOBAL_RATE_LIMIT_PER_MINUTE = '20000'; TELEMETRY_RATE_LIMIT_PER_MINUTE = '6000'
    AI_RATE_LIMIT_PER_MINUTE = '6000'; INTELLIGENCE_RATE_LIMIT_PER_MINUTE = '12000'
    CHARGER_RECOMMENDATION_RATE_LIMIT_PER_HOUR = '10000'
    DECISION_TARGET_P90_MS = '100'; DECISION_TARGET_P95_MS = '200'; DECISION_DEADLINE_MS = '200'
    DECISION_WORKER_COUNT = '2'; DECISION_CONCURRENCY_LIMIT = '4'
    DEMO_REPORT_BUCKET = 'trickee-jaswanth-pilot-ev-supervisor-demo'; DEMO_CODE_REVISION = $CodeRevision
}
$envFile = New-TemporaryFile
try {
    [IO.File]::WriteAllText($envFile.FullName, ($plain | ConvertTo-Json -Compress))
    $common = @('--project',$project,'--region',$region,'--image',$Image,'--vpc-connector','trickee-pilot-vpc',
        '--vpc-egress','private-ranges-only','--env-vars-file',$envFile.FullName,'--quiet')
    $runtimeSecrets = 'DATABASE_URL=ev-supervisor-demo-database-url:latest,SECRET_KEY=ev-supervisor-demo-app-secret:latest,DEMO_LOAD_PASSWORD=ev-supervisor-demo-load-password:latest'
    $bootstrapSecrets = 'DATABASE_URL=ev-supervisor-demo-bootstrap-url:latest,DEMO_RUNTIME_DATABASE_URL=ev-supervisor-demo-database-url:latest,SECRET_KEY=ev-supervisor-demo-app-secret:latest,DEMO_LOAD_PASSWORD=ev-supervisor-demo-load-password:latest'

    Invoke-Cloud (@('run','jobs','deploy','ev-supervisor-demo-bootstrap','--service-account',$bootstrapAccount,
        '--cpu','1','--memory','1Gi','--tasks','1','--max-retries','0','--task-timeout','600s',
        '--command','python','--args','scripts/bootstrap_ev_demo.py','--set-secrets',$bootstrapSecrets)+$common)
    Invoke-Cloud @('run','jobs','execute','ev-supervisor-demo-bootstrap','--project',$project,'--region',$region,'--wait','--quiet')

    Invoke-Cloud (@('run','deploy',$service,'--service-account',$account,'--cpu','2','--memory','2Gi',
        '--min-instances','0','--max-instances','2','--concurrency','8','--timeout','30s',
        '--no-allow-unauthenticated','--port','8080','--command','uvicorn',
        '--args','app.main:app,--host,0.0.0.0,--port,8080','--set-secrets',$runtimeSecrets)+$common)
    Invoke-Cloud @('run','services','add-iam-policy-binding',$service,'--project',$project,'--region',$region,
        "--member=serviceAccount:$account",'--role=roles/run.invoker','--format=value(etag)','--quiet')
    $url = & $gcloud run services describe $service --project $project --region $region --format='value(status.url)'
    if ($LASTEXITCODE -ne 0 -or -not $url.StartsWith('https://trickee-ev-supervisor-demo-')) { throw 'Unexpected demo URL' }
    Invoke-Cloud (@('run','jobs','deploy','ev-supervisor-demo-load','--service-account',$account,
        '--cpu','2','--memory','2Gi','--tasks','1','--max-retries','0','--task-timeout','900s',
        '--command','python','--args',"scripts/load_ev_cloud.py,--url,$url",'--set-secrets',$runtimeSecrets)+$common)
    Write-Output "Private staging service ready: $url"
    Write-Output 'Finite load job configured. Execute ev-supervisor-demo-load to generate reports.'
} finally { Remove-Item -LiteralPath $envFile.FullName -Force }
