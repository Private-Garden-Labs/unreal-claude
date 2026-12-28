# Portable regression cases for the short proof report. No Unreal or Saved directory required.
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$check=Join-Path $PSScriptRoot 'Check-Review.ps1'
$root=Join-Path ([IO.Path]::GetTempPath()) ('ValeLogTest-'+[guid]::NewGuid().ToString('N'))
$session=Join-Path $root 'ReviewMill1'
$report=Join-Path $root 'Review-123.json'
$launch=Join-Path $session 'Run.json'
$game=Join-Path $session 'Game.log'
$prior=Join-Path $root 'First-456.json'
$entry=@{label='ReviewMill1';ok=$true}
$suite=@{build='20261228-000000-001';series=123;complete=$true;results=@($entry)}
$run=@{build=$suite.build;backend='Win64 Development';map='L_AsterVale';started='2020-01-01T00:00:00Z'}
$count=0

function Confirm-ReviewOutcome([string]$Expected,[string]$Log='VALE_RUN PASS') {
    $suite | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $report
    $run | ConvertTo-Json | Set-Content -LiteralPath $launch
    [IO.File]::WriteAllText($game,$Log)
    try { $message=& $check -Report $report; $ok=$true }
    catch { $message=$_.Exception.Message; $ok=$false }
    if ($ok -ne ($Expected -eq '^Matched 1') -or $message -notmatch $Expected -or $message.Length -gt 250) {
        throw "Expected $Expected, received $message"
    }
    $script:count++
}

$null=New-Item -Path $root -ItemType Directory
try {
    $null=New-Item -Path $session -ItemType Directory
    Confirm-ReviewOutcome '^Matched 1'
    Confirm-ReviewOutcome 'VALE_CHECK Lost FAIL' ("VALE_CHECK Lost FAIL "+('x'*1300)+"`nVALE_RUN PASS")
    Confirm-ReviewOutcome 'VALE_RUN FAIL' "VALE_RUN PASS`nVALE_RUN FAIL"
    Confirm-ReviewOutcome 'no completion' 'VALE_RUN PASSING'
    Confirm-ReviewOutcome 'no completion' 'VALE_CHECK MillLift PASS'
    Confirm-ReviewOutcome 'Failed to compile Material' "LogMaterial: Warning: Failed to compile Material`nVALE_RUN PASS"
    $suite.complete=$false; Confirm-ReviewOutcome 'incomplete'; $suite.complete=$true
    $suite.results=@($entry,$entry); Confirm-ReviewOutcome 'repeated'; $suite.results=@($entry)
    $suite.series=456; Confirm-ReviewOutcome 'filename'; $suite.series=123
    $run.build='20261228-000000-002'; Confirm-ReviewOutcome 'different build'; $run.build=$suite.build
    $entry.label='../other'; Confirm-ReviewOutcome 'invalid'; $entry.label='ReviewMill1'
    $run.map='L_LowWaterStudy'; Confirm-ReviewOutcome 'different build or map'; $run.map='L_AsterVale'
    $run.started=[DateTimeOffset]::UtcNow.AddDays(1).ToString('o')
    Confirm-ReviewOutcome 'older than'
    $run.started='2020-01-01T00:00:00Z'
    $entry.ok=$false; Confirm-ReviewOutcome 'failed'; $entry.ok=$true
    $suite.build='Editor'; $run.backend='Editor game'; $run.build=$null
    Confirm-ReviewOutcome '^Matched 1'
    if ((& $check -Session $session -PassThru) -cne 'VALE_RUN PASS') { throw 'Log text changed.' }
    $run.backend='Win64 Development'
    $run.build=$suite.build='20261228-000000-001'
    $suite.groups=@('Miller')
    Confirm-ReviewOutcome '^Matched 1'
    $failure=@{label='FirstMill1';ok=$false}
    $old=@{build=$suite.build;series=456;complete=$false;current='';error='stopped'
        groups=@('Miller');results=@($failure)}
    function Confirm-RetryOutcome([string]$Expected) {
        $old | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $prior
        try { $message=& $check -Report $report -ResumeFrom $prior; $ok=$true }
        catch { $message=$_.Exception.Message; $ok=$false }
        if ($ok -ne ($Expected -eq 'passed on retry') -or $message -notmatch $Expected) {
            throw "Expected $Expected, received $message"
        }
        $script:count++
    }
    Confirm-RetryOutcome 'passed on retry'
    $old.complete=$true; Confirm-RetryOutcome 'interrupted'; $old.complete=$false
    $old.build='20261228-000000-002'; Confirm-RetryOutcome 'same packaged build'; $old.build=$suite.build
    $old.groups=@('Terrain'); Confirm-RetryOutcome 'remaining groups'; $old.groups=@('Miller')
    $failure.label='FirstWalk'; Confirm-RetryOutcome 'sole failed case'; $failure.label='FirstMill1'
    $old.results=@($failure,$failure); Confirm-RetryOutcome 'sole failed case'
    Write-Output "$count report cases passed and log text preserved."
} finally {
    foreach ($path in $game,$launch,$report,$prior) {
        if ([IO.File]::Exists($path)) { [IO.File]::Delete($path) }
    }
    if ([IO.Directory]::Exists($session)) { [IO.Directory]::Delete($session) }
    [IO.Directory]::Delete($root)
}
