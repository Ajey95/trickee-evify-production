param(
  [Parameter(Mandatory=$true)][string]$Manifest,
  [Parameter(Mandatory=$true)][ValidateSet('log-exclusion','deploy','traffic','job','retire-revision')][string]$Phase,
  [Parameter(Mandatory=$true)][string]$Name,
  [switch]$Apply
)
$ErrorActionPreference = 'Stop'
if ($Name -notmatch '^[a-z0-9][a-z0-9-]+$') { throw 'Explicit lowercase resource name required' }
$release = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
if ($release.project -notmatch '^[a-z][a-z0-9-]+$') { throw 'Pinned project required' }
function Proof([string]$key) {
  $entry = $release.proofs.$key
  if (!$entry -or $entry.sha256 -notmatch '^[A-Fa-f0-9]{64}$' -or !(Test-Path -LiteralPath $entry.path -PathType Leaf)) { throw "Missing reviewed $key proof" }
  if ((Get-FileHash -LiteralPath $entry.path -Algorithm SHA256).Hash -ne $entry.sha256) { throw "$key proof changed" }
}
function Invoke-Gcloud([string[]]$arguments) {
  if ($Apply) { & gcloud @arguments; if ($LASTEXITCODE -ne 0) { throw 'Release command failed' } }
  else { [ordered]@{ executable='gcloud'; arguments=$arguments } | ConvertTo-Json -Depth 4 -Compress }
}
Proof 'inventory'; Proof 'effective_iam'
if ($Phase -eq 'log-exclusion') {
  Proof 'all_log_routes_reviewed'
  $filter = $release.private_request_log_filter
  if (!$filter -or $filter -notlike '*cloud_run_revision*' -or $filter -notlike '*requestUrl*' -or $filter -notlike '*service_name*') { throw 'Scoped reviewed request-log filter required' }
  Invoke-Gcloud @('logging','exclusions','create',$Name,"--project=$($release.project)","--log-filter=$filter",'--description=Exclude credential query and private sharing paths; retain redacted application metrics')
  return
}
if ($Phase -eq 'deploy' -or $Phase -eq 'traffic') {
  $service = @($release.services | Where-Object name -eq $Name)
  if ($service.Count -ne 1) { throw 'Exactly one named service required' }; $service=$service[0]
  if ($service.region -notin @('asia-south1','asia-southeast1')) { throw 'Unexpected serving region' }
  if ($service.service_account -notmatch '^[a-z0-9-]+@[a-z0-9-]+\.iam\.gserviceaccount\.com$' -or $service.service_account -eq $release.ddl_service_account) { throw 'Dedicated non-DDL workload identity required' }
  Proof 'platform_log_exclusions'
  if ($Phase -eq 'traffic') {
    Proof 'tagged_readback'; Proof 'drained_consumers'
    if ($service.revision -notmatch '^[a-z0-9-]+$') { throw 'Pinned named revision required' }
    Invoke-Gcloud @('run','services','update-traffic',$Name,"--project=$($release.project)","--region=$($service.region)","--to-revisions=$($service.revision)=100")
    return
  }
  if ($service.image -notmatch '@sha256:[a-f0-9]{64}$') { throw 'Immutable image digest required' }
  if ($service.mode -notin @('main','bridge','relay')) { throw 'Reviewed entrypoint required' }
  if ($service.mode -eq 'relay') {
    if (@($service.secrets.PSObject.Properties).Count -ne 0 -or $service.region -ne 'asia-south1' -or $service.authority -notmatch '^https://[a-z0-9-]+\.[a-z0-9-]+\.run\.app$') { throw 'Relay has no database/signer/worker secrets and requires pinned Singapore HTTPS authority' }
    $values=[ordered]@{VOICE_AUTHORITY_ORIGIN=$service.authority;RELAY_MAX_ACTIVE='128';WS_QUERY_TICKET_COMPAT_ENABLED='true';WS_QUERY_LOG_EXCLUSION_VERIFIED='true'}
    $entry='-m,scripts.serve,--app,app.regional_relay:create_app,--factory'
    $secrets=@('--clear-secrets','--clear-cloudsql-instances')
  } else {
    if (!$service.database -or !$service.schema -or !$service.login -or !$service.cloudsql_instance) { throw 'Pinned database/schema/login/attachment required' }
    if ($service.mode -eq 'main') { Proof 'post_migration_roles' }
    foreach ($secret in $service.secrets.PSObject.Properties) {
      if ($secret.Name -notin @($service.reviewed_secret_keys) -or $secret.Name -match 'DDL|OWNER|BOOTSTRAP|WORKER' -or $secret.Value -notmatch '^[A-Za-z0-9_-]+:[0-9]+$' -or $secret.Value.Split(':')[0] -eq $release.owner_secret.Split(':')[0]) { throw 'Only individually reviewed non-owner/non-worker serving secret references are allowed' }
    }
    if ($service.mode -eq 'bridge' -and @($service.secrets.PSObject.Properties | Where-Object Name -match 'PLANNING|PROGRAMME').Count -ne 0) { throw 'Bridge cannot receive private planner/programme credentials' }
    if (!$service.secrets.DATABASE_URL -or !$service.secrets.SECRET_KEY) { throw 'Ordinary DB and app signing references required' }
    if (!$service.environment.AUTH_REQUIRED_PROVIDER -or !$service.environment.LEGACY_AUTH_ENABLED -or !$service.environment.ENVIRONMENT) { throw 'Complete reviewed auth/environment configuration required' }
    $values=[ordered]@{}
    foreach($setting in $service.environment.PSObject.Properties) {
      if ($setting.Name -match 'DDL|OWNER|BOOTSTRAP|WORKER|PASSWORD|SECRET|TOKEN|API_KEY|DATABASE_URL' -or "$($setting.Value)" -match 'postgres(ql)?://|[\r\n]') { throw 'Raw secrets/DSNs are forbidden in reviewed public configuration' }
      $values[$setting.Name]="$($setting.Value)"
    }
    $values['FINANCE_ENABLED']='true'; $values['SERVING_EXPECTED_DATABASE']=$service.database; $values['SERVING_EXPECTED_SCHEMA']=$service.schema; $values['SERVING_EXPECTED_LOGIN']=$service.login
    $values['WS_QUERY_TICKET_COMPAT_ENABLED']='true'; $values['WS_QUERY_LOG_EXCLUSION_VERIFIED']='true'
    $entry=if($service.mode -eq 'bridge'){'-m,scripts.serve,--app,app.bridge:app'}else{'-m,scripts.serve'}
    $pairs=@($service.secrets.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ','
    $secrets=@("--set-secrets=$pairs","--add-cloudsql-instances=$($service.cloudsql_instance)")
  }
  $environmentPath=$Manifest+'.'+$Name+'.environment.json'
  $values | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $environmentPath -Encoding utf8NoBOM
  $deployArguments=@('run','deploy',$Name,"--project=$($release.project)","--region=$($service.region)","--image=$($service.image)","--service-account=$($service.service_account)",'--command=python',"--args=$entry","--env-vars-file=$environmentPath",'--no-traffic',"--tag=$($service.tag)",'--cpu=2','--memory=2Gi','--concurrency=64','--max-instances=4','--timeout=600s') + $secrets
  if ($service.vpc_connector) { $deployArguments+=@("--vpc-connector=$($service.vpc_connector)",'--vpc-egress=private-ranges-only') }
  Invoke-Gcloud $deployArguments
  return
}
if ($Phase -eq 'job') {
  $job = @($release.jobs | Where-Object name -eq $Name)
  if ($job.Count -ne 1) { throw 'Exactly one reviewed job required' }; $job=$job[0]
  if ($job.image -notmatch '@sha256:[a-f0-9]{64}$' -or $job.region -notin @('asia-south1','asia-southeast1')) { throw 'Pinned job image/region required' }
  if ($job.kind -eq 'ddl') {
    Proof 'restore'; Proof 'drained_consumers'
    if ($job.service_account -ne $release.ddl_service_account) { throw 'Private DDL identity required' }
  } elseif ($job.kind -eq 'worker') {
    if ($job.service_account -eq $release.ddl_service_account -or $job.service_account -in @($release.services.service_account)) { throw 'Separate worker workload identity required' }
    if ($job.secrets.SECRET_KEY -in @($release.services.secrets.SECRET_KEY)) { throw 'Worker settings key must be distinct from the API signing key' }
    if (@($job.secrets.PSObject.Properties | Where-Object Name -match '_WORKER_DATABASE_URL$').Count -ne 1) { throw 'Exactly one dedicated worker credential required' }
    foreach($secret in $job.secrets.PSObject.Properties) {
      if ($secret.Name -notin @('CHARGING_WORKER_DATABASE_URL','EARNINGS_WORKER_DATABASE_URL','PROGRAMME_WORKER_DATABASE_URL','SECRET_KEY') -or $secret.Value.Split(':')[0] -eq $release.owner_secret.Split(':')[0]) { throw 'Worker must receive only its bounded credential/settings references' }
    }
  } else { throw 'Named DDL/worker job kind required' }
  foreach ($secret in $job.secrets.PSObject.Properties) { if ($secret.Value -notmatch '^[A-Za-z0-9_-]+:[0-9]+$') { throw 'Versioned secret references required' } }
  $pairs=@($job.secrets.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ','
  if ($job.args -notmatch '^-m,(scripts\.(release_migrate|prepare_serving_credentials|provision_serving|provision_serving_worker|provision_planner|provision_programmes|reconcile_programmes)|app\.workers\.(charging_costs|finance_earnings))(,|$)') { throw 'Only reviewed finite release/worker entrypoints allowed' }
  $jobEnvironment='ENVIRONMENT=production,FINANCE_ENABLED=true,OMP_NUM_THREADS=1,MKL_NUM_THREADS=1'
  if ($job.kind -eq 'worker') {
    if (!$job.database -or !$job.schema -or !$job.login) { throw 'Pinned worker database/schema/login required' }
    $jobEnvironment+=",WORKER_EXPECTED_DATABASE=$($job.database),WORKER_EXPECTED_SCHEMA=$($job.schema),WORKER_EXPECTED_LOGIN=$($job.login)"
  }
  $jobArguments=@('run','jobs','deploy',$Name,"--project=$($release.project)","--region=$($job.region)","--image=$($job.image)","--service-account=$($job.service_account)",'--command=python',"--args=$($job.args)","--set-secrets=$pairs","--set-env-vars=$jobEnvironment",'--tasks=1','--parallelism=1','--max-retries=0','--task-timeout=600s',"--add-cloudsql-instances=$($job.cloudsql_instance)")
  if ($job.vpc_connector) { $jobArguments+=@("--vpc-connector=$($job.vpc_connector)",'--vpc-egress=private-ranges-only') }
  Invoke-Gcloud $jobArguments
  Invoke-Gcloud @('run','jobs','execute',$Name,"--project=$($release.project)","--region=$($job.region)",'--wait')
  return
}
if ($Phase -eq 'retire-revision') {
  Proof 'drained_consumers'
  $revision=@($release.retire_revisions | Where-Object name -eq $Name)
  if ($revision.Count -ne 1 -or $revision[0].traffic_percent -ne 0 -or !$revision[0].owner_credential_verified) { throw 'Only explicitly inventoried drained owner revisions may retire' }
  Invoke-Gcloud @('run','revisions','delete',$Name,"--project=$($release.project)","--region=$($revision[0].region)",'--quiet')
}
