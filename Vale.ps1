[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('status','plan','study','miller','proof')]
    [string]$Action='status',
    [Parameter(Position=1)][string]$Recipe,
    [string[]]$Group=@('Boot','Terrain','Tour','People','River','Journey','Profile'),
    [switch]$VerifyDefaults,
    [switch]$StopOnFailure
)
$ErrorActionPreference='Stop'
$tools=Join-Path $PSScriptRoot 'RuralAustralia/Tools/Vale'
$reports=Join-Path $PSScriptRoot 'RuralAustralia/Saved/Vale'
$python=Join-Path $env:USERPROFILE 'Epic Games/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe'
if ($Recipe -and $Action -notin 'plan','study') { throw 'Only plan and study accept a recipe.' }
if ($Action -in 'plan','study') {
    if (!$Recipe) { $Recipe=Join-Path $tools 'alderwick.json' }
    $Recipe=(Get-Item -LiteralPath $Recipe).FullName
}
switch ($Action) {
    'status' {
        foreach ($target in 'Play','Builds/Preview') {
            $stamp=Join-Path $PSScriptRoot "$target/BuildId.txt"
            $id=if (Test-Path -LiteralPath $stamp) { (Get-Content -LiteralPath $stamp -Raw).Trim() } else { 'absent' }
            Write-Output "$target  $id"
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
            & "$tools/Proof.ps1" -Group $Group -Tag $tag -VerifyDefaults:$VerifyDefaults -StopOnFailure:$StopOnFailure *> $log
        } finally {
            $report=Get-ChildItem -LiteralPath "$reports/Review" -Filter "$tag-*.json" | Select-Object -First 1
            if ($report) {
                $suite=Get-Content -LiteralPath $report.FullName -Raw | ConvertFrom-Json
                $failed=@($suite.results | Where-Object { !$_.ok })
                Write-Output "Build $($suite.build)  cases $($suite.results.Count)  failures $($failed.Count)"
                $failed | Select-Object label,error
            }
            Write-Output "Log $log"
        }
    }
}
