#requires -Version 7.0
$ErrorActionPreference = 'Stop'
$gcloud = (Get-Command gcloud.cmd).Source
$project = 'trickee-jaswanth-pilot'
$region = 'asia-south1'
$instance = 'trickee-pilot-postgres'
$serviceAccount = 'ev-supervisor-demo@trickee-jaswanth-pilot.iam.gserviceaccount.com'
$bootstrapAccount = 'ev-supervisor-bootstrap@trickee-jaswanth-pilot.iam.gserviceaccount.com'
$bucket = 'trickee-jaswanth-pilot-ev-supervisor-demo'

function Invoke-Cloud([string[]]$Arguments) {
    & $gcloud @Arguments
    if ($LASTEXITCODE -ne 0) { throw "gcloud failed: $($Arguments[0..1] -join ' ')" }
}

function Ensure-DemoSecret([string]$Name, [string]$Value, [switch]$MatchValue) {
    & $gcloud secrets describe $Name --project $project --format='value(name)' 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        $secretFile = New-TemporaryFile
        try {
            [IO.File]::WriteAllText($secretFile.FullName, $Value)
            Invoke-Cloud @('secrets','create',$Name,'--project',$project,'--replication-policy=automatic',"--data-file=$($secretFile.FullName)",'--quiet') | Out-Null
        } finally { Remove-Item -LiteralPath $secretFile.FullName -Force }
    }
    $secret = & $gcloud secrets versions access latest --secret $Name --project $project
    if ($LASTEXITCODE -ne 0) { throw 'Could not read isolated demo secret' }
    $stored = ($secret -join "`n").Trim()
    if ($MatchValue -and $stored -ne $Value) {
        $secretFile = New-TemporaryFile
        try {
            [IO.File]::WriteAllText($secretFile.FullName, $Value)
            Invoke-Cloud @('secrets','versions','add',$Name,'--project',$project,"--data-file=$($secretFile.FullName)",'--quiet') | Out-Null
        } finally { Remove-Item -LiteralPath $secretFile.FullName -Force }
        return $Value
    }
    return $stored
}

function New-DemoPassword {
    return [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48)).TrimEnd('=').Replace('+','-').Replace('/','_')
}

& $gcloud iam service-accounts describe $serviceAccount --project $project --format='value(email)' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Invoke-Cloud @('iam','service-accounts','create','ev-supervisor-demo','--project',$project,'--display-name=EV supervisor isolated staging') | Out-Null
}
Invoke-Cloud @('projects','add-iam-policy-binding',$project,"--member=serviceAccount:$serviceAccount",'--role=roles/cloudsql.client','--condition=None','--format=value(etag)','--quiet') | Out-Null

& $gcloud iam service-accounts describe $bootstrapAccount --project $project --format='value(email)' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Invoke-Cloud @('iam','service-accounts','create','ev-supervisor-bootstrap','--project',$project,'--display-name=EV supervisor isolated bootstrap') | Out-Null
}
Invoke-Cloud @('projects','add-iam-policy-binding',$project,"--member=serviceAccount:$bootstrapAccount",'--role=roles/cloudsql.client','--condition=None','--format=value(etag)','--quiet') | Out-Null

$bootstrapPassword = Ensure-DemoSecret 'ev-supervisor-demo-bootstrap-password' (New-DemoPassword)
$runtimePassword = Ensure-DemoSecret 'ev-supervisor-demo-runtime-password' (New-DemoPassword)
$null = Ensure-DemoSecret 'ev-supervisor-demo-app-secret' (New-DemoPassword)
$null = Ensure-DemoSecret 'ev-supervisor-demo-load-password' (New-DemoPassword)
$privateIp = & $gcloud sql instances describe $instance --project $project --format='value(ipAddresses[0].ipAddress)'
if ($LASTEXITCODE -ne 0 -or $privateIp -notmatch '^10\.') { throw 'Expected an existing private Cloud SQL address' }
$bootstrapUrl = "postgresql://ev_supervisor_bootstrap:$bootstrapPassword@${privateIp}:5432/ev_supervisor_demo?sslmode=require&connect_timeout=5"
$runtimeUrl = "postgresql://ev_supervisor_demo:$runtimePassword@${privateIp}:5432/ev_supervisor_demo?sslmode=require&connect_timeout=5"
$null = Ensure-DemoSecret 'ev-supervisor-demo-bootstrap-url' $bootstrapUrl -MatchValue
$null = Ensure-DemoSecret 'ev-supervisor-demo-database-url' $runtimeUrl -MatchValue

$databases = & $gcloud sql databases list --project $project --instance $instance --format='value(name)'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect databases' }
if ($databases -notcontains 'ev_supervisor_demo') {
    Invoke-Cloud @('sql','databases','create','ev_supervisor_demo','--instance',$instance,'--project',$project,'--quiet') | Out-Null
}
$users = & $gcloud sql users list --project $project --instance $instance --format='value(name)'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect isolated bootstrap user' }
if ($users -notcontains 'ev_supervisor_bootstrap') {
    Invoke-Cloud @('sql','users','create','ev_supervisor_bootstrap','--instance',$instance,'--project',$project,"--password=$bootstrapPassword",'--quiet') | Out-Null
}

# Runtime receives only its own credential, signing secret and test password.
foreach ($name in @('ev-supervisor-demo-database-url','ev-supervisor-demo-app-secret','ev-supervisor-demo-load-password')) {
    Invoke-Cloud @('secrets','add-iam-policy-binding',$name,'--project',$project,"--member=serviceAccount:$serviceAccount",'--role=roles/secretmanager.secretAccessor','--format=value(etag)','--quiet') | Out-Null
}
foreach ($name in @('ev-supervisor-demo-database-url','ev-supervisor-demo-app-secret','ev-supervisor-demo-load-password','ev-supervisor-demo-bootstrap-url')) {
    Invoke-Cloud @('secrets','add-iam-policy-binding',$name,'--project',$project,"--member=serviceAccount:$bootstrapAccount",'--role=roles/secretmanager.secretAccessor','--format=value(etag)','--quiet') | Out-Null
}
& $gcloud storage buckets describe "gs://$bucket" --project $project --format='value(name)' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Invoke-Cloud @('storage','buckets','create',"gs://$bucket",'--project',$project,'--location',$region,'--uniform-bucket-level-access','--public-access-prevention') | Out-Null
}
Invoke-Cloud @('storage','buckets','add-iam-policy-binding',"gs://$bucket","--member=serviceAccount:$serviceAccount",'--role=roles/storage.objectUser','--format=value(etag)','--quiet') | Out-Null
Write-Output 'Isolated demo database, credentials, service account and private report bucket are provisioned. No live service was updated.'
