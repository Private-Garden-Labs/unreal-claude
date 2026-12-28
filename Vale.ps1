[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('status','plan','study','miller','proof')]
    [string]$Action='status',
    [Parameter(Position=1)][string]$Recipe,
    [string[]]$Group=@('Boot','Terrain','Tour','People','River','Journey','Profile'),
    [switch]$VerifyDefaults,
    [switch]$VerifyLogs,
    [switch]$Editor,
    [switch]$StopOnFailure
)
$ErrorActionPreference='Stop'
$tools=Join-Path $PSScriptRoot 'RuralAustralia/Tools/Vale'
$reports=Join-Path $PSScriptRoot 'RuralAustralia/Saved/Vale'
$python=Join-Path $env:USERPROFILE 'Epic Games/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe'
if ($Recipe -and $Action -notin 'plan','study') { throw 'Only plan and study accept a recipe.' }
if ($Editor -and $Action -ne 'proof') { throw 'Only proof accepts -Editor.' }
if ($VerifyLogs -and $Action -ne 'status') { throw 'Only status accepts -VerifyLogs.' }
if ($Action -in 'plan','study') {
    if (!$Recipe) { $Recipe=Join-Path $tools 'alderwick.json' }
    $Recipe=(Get-Item -LiteralPath $Recipe).FullName
}
switch ($Action) {
    'status' {
        $receipt=$null
        foreach ($target in 'Play','Builds/Preview') {
            $stamp=Join-Path $PSScriptRoot "$target/BuildId.txt"
            $id=if (Test-Path -LiteralPath $stamp) { (Get-Content -LiteralPath $stamp -Raw).Trim() } else { 'absent' }
            Write-Output "$target  $id"
            if ($target -eq 'Play' -and $id -match '^\d{8}-\d{6}-\d{3}$') {
                $record=Join-Path $reports "Packages/$id/play/Gameplay.json"
                if (Test-Path -LiteralPath $record) {
                    $receipt=Get-Content -LiteralPath $record -Raw | ConvertFrom-Json
                    if ($receipt.build -ne $id -or $receipt.report -notmatch '^Proof\d{17}-\d+\.json$' -or
                        ($receipt.earlier -and $receipt.earlier -notmatch '^Proof\d{17}-\d+\.json$')) {
                        throw 'Unexpected installation report.'
                    }
                    $retry=if ($receipt.retried) { "  $($receipt.retried) passed on retry" } else { '' }
                    Write-Output "At publication  $($receipt.cases) cases verified$retry"
                }
            }
        }
        $folder=Join-Path $reports 'Review'
        $latest=$null
        if (Test-Path -LiteralPath $folder) {
            $latest=Get-ChildItem -LiteralPath $folder -Filter 'Proof*-*.json' -File |
                Where-Object BaseName -Match '^Proof\d{17}-\d+$' |
                Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
            if ($latest) {
                try {
                    $check=Get-Content -LiteralPath $latest.FullName -Raw | ConvertFrom-Json
                    $tag=$latest.BaseName.Split('-')[0]
                    $failures=@($check.results | Where-Object { !$_.ok })
                    $outcome=if (!$check.PSObject.Properties['complete']) { 'archived' }
                        elseif ($check.complete) { 'finished' }
                        elseif ($check.error) { 'stopped' }
                        elseif ($check.current) { "last started $($check.current)" }
                        else { 'incomplete' }
                    $passed=$check.results.Count-$failures.Count
                    Write-Output "Latest run  $tag  $($check.build)  $passed passed  $($failures.Count) failed  $outcome"
                    if ($failures.Count) { Write-Output $failures[0].error }
                    elseif ($check.error) { Write-Output $check.error }
                } catch {
                    Write-Output "Cannot read $($latest.Name). See the proof log."
                }
            }
        }
        if ($VerifyLogs) {
            if (!$latest) { throw 'No saved proof to check.' }
            $options=@{}
            if ($receipt -and $receipt.report -eq $latest.Name -and $receipt.earlier) {
                $options.ResumeFrom=Join-Path $folder $receipt.earlier
            }
            & "$tools/Check-Review.ps1" -Report $latest.FullName @options
        }
        Write-Output 'See VALE-INDEX.md for commands, scope and release checks.'
    }
    'plan' {
        & $python -B "$tools/settlement.py" $Recipe
        if ($LASTEXITCODE) { throw 'Invalid settlement' }
    }
    'study' {
        $previous=$env:VALE_STUDY_RECIPE
        try {
            $env:VALE_STUDY_RECIPE=$Recipe
            & "$tools/Run.ps1" -Script study_settlement.py -Label Settlement -Render -Extra '-HamletFallback'
        } finally { $env:VALE_STUDY_RECIPE=$previous }
    }
    'miller' {
        & $python -B "$tools/Life/build_kernel.py"
        if ($LASTEXITCODE) { throw 'Could not build the shared model' }
        & $python -B "$tools/Life/miller.py"
        if ($LASTEXITCODE) { throw 'Miller check failed' }
    }
    'proof' {
        $tag='Proof'+(Get-Date -Format 'yyyyMMddHHmmssfff')
        $null=[IO.Directory]::CreateDirectory($reports)
        $log=Join-Path $reports "$tag.log"
        try {
            & "$tools/Proof.ps1" -Group $Group -Tag $tag -Editor:$Editor -VerifyDefaults:$VerifyDefaults -StopOnFailure:$StopOnFailure *> $log
        } finally {
            $report=Get-ChildItem -LiteralPath "$reports/Review" -Filter "$tag-*.json" | Select-Object -First 1
            if ($report) {
                $suite=Get-Content -LiteralPath $report.FullName -Raw | ConvertFrom-Json
                $failed=@($suite.results | Where-Object { !$_.ok })
                if ($suite.complete) {
                    Write-Output "Build $($suite.build)  cases $($suite.results.Count)  failures $($failed.Count)"
                } else {
                    Write-Output "Build $($suite.build)  stopped after $($suite.results.Count) cases"
                    if (!$failed.Count -and $suite.error) { Write-Output $suite.error }
                }
                $failed | Select-Object label,error
            } else {
                Write-Output 'Proof stopped before the first case.'
            }
            Write-Output "Log $log"
        }
    }
}
