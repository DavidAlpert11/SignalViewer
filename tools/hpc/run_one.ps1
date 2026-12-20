# W17 / C8, direct HPC Pack example (NOT VERIFIED - no cluster was available).
# One task of a parametric sweep job: HPC Pack replaces * in the command line with the sweep index (1..N). This
# script takes run N of the round - from the round's envelope.json (`runs`, in order: every table's runs) or from a
# table's list file params_files_<table>.txt (line N) - and runs the simulation with the parameters file Signal Viewer
# already wrote for it. A run that fails leaves a marker failed\<run_id>.failed in the round's folder (the study's
# status.failed_glob: "next/round_*/failed/{{run_id}}.failed").
#
#   job new /jobname:"sv_3_A"
#   job add <id> /parametric:1-<lines of params_files_A.txt> /workdir:\\share\study\next\round_3 ^
#       powershell -ExecutionPolicy Bypass -File \\share\tools\hpc\run_one.ps1 -Index * -Exe \\share\sim\sim.exe -List params_files_A.txt
#   job submit /id:<id>
# submit_round.ps1 (beside this script) does these three for one table: the study's submit command.
param(
    [Parameter(Mandatory = $true)][int]$Index,
    [Parameter(Mandatory = $true)][string]$Exe,
    [string]$Envelope = "envelope.json",
    [string]$List = "",
    [string]$Failed = "failed"
)
$ErrorActionPreference = "Stop"
if ($List) {
    $files = @(Get-Content $List | Where-Object { $_.Trim() })
    if ($Index -lt 1 -or $Index -gt $files.Count) { throw "No run $Index in $List ($($files.Count) runs): check /parametric:1-N." }
    $params = $files[$Index - 1].Trim()
    $runId = [System.IO.Path]::GetFileNameWithoutExtension($params)    # params_name {{table}}/{{run_id}}.json
} else {
    $runs = @((Get-Content $Envelope -Raw | ConvertFrom-Json).runs)
    if ($Index -lt 1 -or $Index -gt $runs.Count) { throw "No run $Index in $Envelope ($($runs.Count) runs): check /parametric:1-N." }
    $params = $runs[$Index - 1].params_file
    $runId = $runs[$Index - 1].run_id
}
& $Exe $params
$code = $LASTEXITCODE
if ($code -ne 0) {
    New-Item -ItemType Directory -Force -Path $Failed | Out-Null
    New-Item -ItemType File -Force -Path (Join-Path $Failed ($runId + ".failed")) | Out-Null
}
exit $code
