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
  $sink=$release.private_log_sink
  if (!$sink -or $sink -notmatch '^[A-Za-z0-9_][A-Za-z0-9_-]{0,99}$' -or $sink -eq '_Required' -or $filter.Contains('@@')) { throw 'Explicit reviewed mutable log sink and unambiguous filter required' }
  $exclusion="--add-exclusion=^@@^name=$Name@@description=Exclude credential query and private sharing paths; retain redacted application metrics@@filter=$filter"
  Invoke-Gcloud @('logging','sinks','update',$sink,"--project=$($release.project)",$exclusion,'--quiet')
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
    $workers=1
    if ($service.environment.SERVING_WORKER_COUNT) {
      if ("$($service.environment.SERVING_WORKER_COUNT)" -notmatch '^[1-8]$') { throw 'Serving worker count must be1 to8' }
      $workers=[int]$service.environment.SERVING_WORKER_COUNT
    }
    if ($workers -gt 1) {
      Proof 'shared_state_qualification'
      if ($service.mode -ne 'main' -or !$service.vpc_connector -or !$service.secrets.REDIS_URL -or !$service.secrets.'/var/run/voice-redis/ca.pem' -or "$($service.environment.LIVE_STATE_REDIS_ENABLED)" -ne 'true') { throw 'Qualified main workers require shared TLS Redis references and reviewed VPC attachment' }
    }
    $values=[ordered]@{}
    foreach($setting in $service.environment.PSObject.Properties) {
      $workerCount=$setting.Name -in @('SERVING_WORKER_COUNT','DECISION_WORKER_COUNT')
      if ((!$workerCount -and $setting.Name -match 'DDL|OWNER|BOOTSTRAP|WORKER|PASSWORD|SECRET|TOKEN|API_KEY|DATABASE_URL|REDIS_URL') -or "$($setting.Value)" -match '(postgres(ql)?|rediss?)://|[\r\n]') { throw 'Raw secrets/DSNs are forbidden in reviewed public configuration' }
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
  # Keep one replica; multiple processes require the separate shared-state proof.
  $capacity=if($service.mode -eq 'main' -and $workers -gt 4){@('--cpu=8','--memory=8Gi')}elseif($service.mode -eq 'main'){@('--cpu=4','--memory=4Gi')}else{@('--cpu=2','--memory=2Gi')}
  # Cloud Run counts open WebSockets too:105 subscriptions plus160 HTTP need headroom.
  $deployArguments=@('run','deploy',$Name,"--project=$($release.project)","--region=$($service.region)","--image=$($service.image)","--service-account=$($service.service_account)",'--command=python',"--args=$entry","--env-vars-file=$environmentPath",'--no-traffic',"--tag=$($service.tag)",'--concurrency=512','--max-instances=1','--min-instances=1','--timeout=600s') + $capacity + $secrets
  if ($service.vpc_connector) { $deployArguments+=@("--vpc-connector=$($service.vpc_connector)",'--vpc-egress=private-ranges-only') }
  Invoke-Gcloud $deployArguments
  return
}
if ($Phase -eq 'job') {
  $job = @($release.jobs | Where-Object name -eq $Name)
  if ($job.Count -ne 1) { throw 'Exactly one reviewed job required' }; $job=$job[0]
  if ($job.image -notmatch '@sha256:[a-f0-9]{64}$' -or $job.region -notin @('asia-south1','asia-southeast1')) { throw 'Pinned job image/region required' }
  if ($job.service_account -notmatch '^[a-z0-9-]+@[a-z0-9-]+\.iam\.gserviceaccount\.com$') { throw 'Dedicated named job service account required' }
  if ($job.secrets.DATABASE_URL) { throw 'DATABASE_URL is generated only from the exact reviewed job credential' }
  if (!$job.secrets.SECRET_KEY) { throw 'Independent job settings key reference required' }
  $signerNames=@($release.services | ForEach-Object { if ($_.secrets.SECRET_KEY) { $_.secrets.SECRET_KEY.Split(':')[0] } })
  $databaseNames=@($release.owner_secret.Split(':')[0]) + @($release.services | ForEach-Object { $_.secrets.PSObject.Properties | Where-Object Name -match 'DATABASE_URL$' | ForEach-Object { $_.Value.Split(':')[0] } }) + @($release.jobs | ForEach-Object { $_.secrets.PSObject.Properties | Where-Object Name -match 'DATABASE_URL$' | ForEach-Object { $_.Value.Split(':')[0] } })
  if ($job.secrets.SECRET_KEY.Split(':')[0] -in ($signerNames+$databaseNames)) { throw 'Job settings key cannot reuse any API signer or database credential, including older versions' }
  $jobDatabaseReference=$null
  if ($job.kind -eq 'ddl') {
    Proof 'restore'; Proof 'drained_consumers'
    if ($job.service_account -ne $release.ddl_service_account) { throw 'Private DDL identity required' }
    $ddlCredentials=@($job.secrets.PSObject.Properties | Where-Object Name -match '^(SERVING|PLANNER|PROGRAMME)_DDL_DATABASE_URL$')
    if ($ddlCredentials.Count -ne 1 -or $ddlCredentials[0].Value -ne $release.owner_secret) { throw 'One exact reviewed private DDL secret/version required' }
    if (@($job.secrets.PSObject.Properties | Where-Object { $_.Name -ne 'SECRET_KEY' -and $_.Name -ne $ddlCredentials[0].Name }).Count) { throw 'Unexpected private job credential binding' }
    $jobDatabaseReference=$ddlCredentials[0].Value
  } elseif ($job.kind -eq 'worker') {
    if ($job.service_account -eq $release.ddl_service_account -or $job.service_account -in @($release.services.service_account)) { throw 'Separate worker workload identity required' }
    if (@($job.secrets.PSObject.Properties | Where-Object Name -match '_WORKER_DATABASE_URL$').Count -ne 1) { throw 'Exactly one dedicated worker credential required' }
    $workerCredential=@($job.secrets.PSObject.Properties | Where-Object Name -match '_WORKER_DATABASE_URL$')[0]
    $requiredKey=switch($job.args.Split(',')[1]) { 'app.workers.charging_costs' {'CHARGING_WORKER_DATABASE_URL'} 'app.workers.finance_earnings' {'EARNINGS_WORKER_DATABASE_URL'} 'scripts.reconcile_programmes' {'PROGRAMME_WORKER_DATABASE_URL'} 'app.workers.road' {'ROAD_WORKER_DATABASE_URL'} default { throw 'Finite matching worker entrypoint required' } }
    if ($requiredKey -eq 'ROAD_WORKER_DATABASE_URL' -and $job.args -notmatch '^-m,app\.workers\.road,--limit,([1-9]|[1-9][0-9]|100)$') { throw 'Native worker requires an explicit finite batch of1 to100' }
    if ($workerCredential.Name -ne $requiredKey) { throw 'Worker entrypoint and role credential differ' }
    $apiDatabaseNames=@($release.services | ForEach-Object { $_.secrets.PSObject.Properties | Where-Object Name -match 'DATABASE_URL$' | ForEach-Object { $_.Value.Split(':')[0] } })
    if ($workerCredential.Value.Split(':')[0] -in $apiDatabaseNames) { throw 'Worker cannot reuse an API/private-request database credential' }
    foreach($otherJob in @($release.jobs | Where-Object name -ne $Name)) {
      foreach($otherCredential in @($otherJob.secrets.PSObject.Properties | Where-Object Name -match '_WORKER_DATABASE_URL$')) {
        if ($otherCredential.Value.Split(':')[0] -eq $workerCredential.Value.Split(':')[0] -and ($otherCredential.Name -ne $workerCredential.Name -or $otherJob.login -ne $job.login)) { throw 'Worker credential is bound to a different reviewed role' }
      }
    }
    $jobDatabaseReference=$workerCredential.Value
    foreach($secret in $job.secrets.PSObject.Properties) {
      if ($secret.Name -notin @('CHARGING_WORKER_DATABASE_URL','EARNINGS_WORKER_DATABASE_URL','PROGRAMME_WORKER_DATABASE_URL','ROAD_WORKER_DATABASE_URL','SECRET_KEY') -or $secret.Value.Split(':')[0] -eq $release.owner_secret.Split(':')[0]) { throw 'Worker must receive only its bounded credential/settings references' }
    }
  } else { throw 'Named DDL/worker job kind required' }
  foreach ($secret in $job.secrets.PSObject.Properties) { if ($secret.Value -notmatch '^[A-Za-z0-9_-]+:[0-9]+$') { throw 'Versioned secret references required' } }
  $pairs=(@($job.secrets.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) + @("DATABASE_URL=$jobDatabaseReference")) -join ','
  if ($job.args -notmatch '^-m,(scripts\.(release_migrate|reconcile_bridge_faults|prepare_serving_credentials|provision_serving|provision_serving_worker|provision_planner|provision_programmes|reconcile_programmes)|app\.workers\.(charging_costs|finance_earnings|road))(,|$)') { throw 'Only reviewed finite release/worker entrypoints allowed' }
  $jobEnvironment='ENVIRONMENT=production,FINANCE_ENABLED=true,OMP_NUM_THREADS=1,MKL_NUM_THREADS=1'
  $nativeRoadWorker=$job.kind -eq 'worker' -and $requiredKey -eq 'ROAD_WORKER_DATABASE_URL'
  if ($job.kind -eq 'worker') {
    if (!$job.database -or !$job.schema -or !$job.login) { throw 'Pinned worker database/schema/login required' }
    $identityPrefix=if($nativeRoadWorker){'ROAD_WORKER_EXPECTED_'}else{'WORKER_EXPECTED_'}
    $jobEnvironment+=",$($identityPrefix)DATABASE=$($job.database),$($identityPrefix)SCHEMA=$($job.schema),$($identityPrefix)LOGIN=$($job.login)"
    if ($nativeRoadWorker) { $jobEnvironment+=',ROAD_RELEASE_DIRECTORY=/app/road-release' }
  }
  $jobCommand=if($nativeRoadWorker){'python3'}else{'python'}
  $jobCapacity=if($nativeRoadWorker){@('--tasks=2','--parallelism=2','--cpu=1','--memory=2Gi','--task-timeout=240s')}else{@('--tasks=1','--parallelism=1','--task-timeout=600s')}
  $jobArguments=@('run','jobs','deploy',$Name,"--project=$($release.project)","--region=$($job.region)","--image=$($job.image)","--service-account=$($job.service_account)","--command=$jobCommand","--args=$($job.args)","--set-secrets=$pairs","--set-env-vars=$jobEnvironment",'--max-retries=0',"--set-cloudsql-instances=$($job.cloudsql_instance)") + $jobCapacity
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
