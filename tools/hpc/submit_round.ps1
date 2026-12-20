# C8, direct HPC Pack example (NOT VERIFIED - no cluster was available): the study's submit command for one table of a
# round (submit_mode "round", submit_returns "queued") - a parametric sweep job of run_one.ps1, one task per line of
# the table's list file, named so that the queue check and the cancel command find it. The job's id is kept in
# hpc_job_<Name>.txt in the round's folder (the command runs there); -Cancel cancels that job (the study's cancel).
#
#   "submit": ["powershell", "-ExecutionPolicy", "Bypass", "-File", "\\\\share\\tools\\hpc\\submit_round.ps1",
#              "-List", "{{params_files}}", "-Exe", "{{sim_exe}}", "-Name", "sv_{{round}}_{{table}}"],
#   "cancel": ["powershell", "-ExecutionPolicy", "Bypass", "-File", "\\\\share\\tools\\hpc\\submit_round.ps1",
#              "-Cancel", "-Name", "sv_{{round}}_{{table}}"],
#   "poll": {"command": ["job", "list"], "match": "sv_{{round}}_{{table}}"}
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [string]$List = "",
    [string]$Exe = "",
    [switch]$Cancel
)
$ErrorActionPreference = "Stop"
$idFile = "hpc_job_$Name.txt"
if ($Cancel) {
    if (Test-Path $idFile) { job cancel (Get-Content $idFile -Raw).Trim(); exit $LASTEXITCODE }
    exit 0
}
$n = @(Get-Content $List | Where-Object { $_.Trim() }).Count
$out = job new /jobname:$Name
if ($LASTEXITCODE -ne 0 -or -not ("$out" -match "(\d+)\s*$")) { throw "job new failed: $out" }
$id = $Matches[1]
Set-Content -Path $idFile -Value $id
$runOne = Join-Path $PSScriptRoot "run_one.ps1"
job add $id /parametric:1-$n /workdir:(Get-Location).Path powershell -ExecutionPolicy Bypass -File $runOne -Index * -Exe $Exe -List (Resolve-Path $List).Path
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
job submit /id:$id
exit $LASTEXITCODE
