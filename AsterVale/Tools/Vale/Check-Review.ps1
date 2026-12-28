[CmdletBinding(DefaultParameterSetName='Session')]
param(
    [Parameter(Mandatory,ParameterSetName='Session')][string]$Session,
    [Parameter(ParameterSetName='Session')][switch]$PassThru,
    [Parameter(Mandatory,ParameterSetName='Report')][string]$Report,
    [Parameter(ParameterSetName='Report')][string]$ResumeFrom,
    [Parameter(ParameterSetName='Report')][switch]$RecordRelease
)
# Check captured evidence without launching the game or replaying a world.
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest

function Confirm-ValeGameLog([string]$Folder) {
    $label=Split-Path $Folder -Leaf
    $path=Join-Path $Folder 'Game.log'
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "$label is missing Game.log" }
    $log=[IO.File]::ReadAllText((Get-Item -LiteralPath $path).FullName)
    $fault='VALE_RUN FAIL|VALE_CHECK (?:\S+ )?FAIL|: Error: |Fatal error|missing usage flag|Failed to compile Material|Failed to load package'
    if ($log -match $fault) {
        $line=[regex]::Split($log,'\r?\n') | Where-Object { $_ -match $fault } | Select-Object -First 1
        $line=$line -replace '^LogTemp: Display: ',''
        throw "$label $($line.Substring(0,[Math]::Min($line.Length,220)))"
    }
    if ($log -notmatch '\bVALE_RUN PASS\b') { throw "$label has no completion marker" }
    if ($PassThru) { $log }
}

if ($PSCmdlet.ParameterSetName -eq 'Session') {
    Confirm-ValeGameLog $Session
    return
}

$file=Get-Item -LiteralPath $Report
$suite=Get-Content -LiteralPath $file.FullName -Raw | ConvertFrom-Json
if ($file.BaseName -notmatch '^([a-zA-Z0-9_-]+)-(\d+)$' -or $Matches[2] -ne [string]$suite.series) {
    throw 'The proof filename and series must agree.'
}
$tag=$Matches[1]
# Older reports have no completion flag. Check their records without
# claiming that a whole suite finished or that its player files match.
if ($suite.PSObject.Properties['complete'] -and !$suite.complete) { throw "$tag is incomplete." }
if (!$suite.results) { throw "$tag has no game records." }
$editor=$suite.build -eq 'Editor'
if (!$editor -and $suite.build -notmatch '^\d{8}-\d{6}-\d{3}$') { throw "$tag has an invalid build ID." }
$seen=@{}
$current=$suite.results
if ($ResumeFrom) {
    # Keep both original reports intact. Only accept a single failed final
    # case and a successful rerun beginning at that case on the same build.
    $prior=Get-Item -LiteralPath $ResumeFrom
    $first=Get-Content -LiteralPath $prior.FullName -Raw | ConvertFrom-Json
    if ($editor -or $prior.DirectoryName -ne $file.DirectoryName -or $first.build -ne $suite.build -or
        $first.complete -or !$suite.complete -or $first.current -or !$first.error -or
        $prior.BaseName -notmatch '^([a-zA-Z0-9_-]+)-(\d+)$' -or $Matches[2] -ne [string]$first.series) {
        throw 'Expected an interrupted proof and a finished retry on the same packaged build.'
    }
    $prefix=$Matches[1]
    $failed=@($first.results | Where-Object { !$_.ok })
    $case=$suite.results[0].label.Substring($tag.Length)
    if (!$case -or $prefix -eq $tag -or $failed.Count -ne 1 -or $first.results[-1].ok -or
        $failed[0].label -ne "$prefix$case" -or !$suite.groups -or $suite.groups.Count -gt $first.groups.Count -or
        (($first.groups | Select-Object -Last $suite.groups.Count) -join ',') -ne ($suite.groups -join ',')) {
        throw 'The retry must start at the sole failed case and finish the remaining groups.'
    }
    $initial=@($first.results | Where-Object ok)
    $current=$initial+@($suite.results)
}
foreach ($row in $current) {
    $source=if ($ResumeFrom -and $seen.Count -lt $initial.Count) { $prefix } else { $tag }
    $label=$row.label
    if ($label -notmatch ('^'+[regex]::Escape($source)+'([A-Za-z0-9_]+)$') -or $seen.ContainsKey($Matches[1])) {
        throw "$source has an invalid or repeated session label."
    }
    $seen[$Matches[1]]=$true
    if (!$row.ok) { throw "$label failed in the saved proof." }
    $folder=Join-Path $file.DirectoryName $label
    $run=Get-Content -LiteralPath (Join-Path $folder 'Run.json') -Raw | ConvertFrom-Json
    $matchesBuild=if ($editor) { !$run.build -and $run.backend -eq 'Editor game' }
        else { $run.build -eq $suite.build -and $run.backend -eq 'Win64 Development' }
    if (!$matchesBuild -or $run.map -ne 'L_AsterVale') { throw "$label has a different build or map." }
    Confirm-ValeGameLog $folder
    $start=[DateTimeOffset]$run.started
    if ((Get-Item -LiteralPath (Join-Path $folder 'Game.log')).LastWriteTimeUtc -lt $start.UtcDateTime.AddSeconds(-1)) {
        throw "$label has a game log older than its launch."
    }
}
$note=if ($ResumeFrom) { " $case passed on retry. Both reports retained." } else { '' }
if ($RecordRelease) {
    if ($editor -or !$suite.complete -or $file.Name -notmatch '^Proof\d{17}-\d+\.json$' -or
        ($ResumeFrom -and $prior.Name -notmatch '^Proof\d{17}-\d+\.json$')) {
        throw 'Only finished packaged proof reports can accompany the installation audit.'
    }
    $folder=Join-Path $file.Directory.Parent.FullName "Packages/$($suite.build)/play"
    $audit=Get-Content -LiteralPath (Join-Path $folder 'Audit.json') -Raw | ConvertFrom-Json
    if (!$audit.passed -or $audit.build -ne $suite.build -or !$audit.same_tested_archives -or !$audit.same_player_files) {
        throw 'The installed game must match the tested package and previous player files.'
    }
    $receipt=[ordered]@{build=$suite.build;report=$file.Name;cases=$seen.Count
        earlier=if ($ResumeFrom) { $prior.Name } else { '' }
        retried=if ($ResumeFrom) { $case } else { '' }}
    $receipt | ConvertTo-Json | Out-File -LiteralPath (Join-Path $folder 'Gameplay.json') -Encoding utf8 -NoClobber
}
Write-Output "Matched $($seen.Count) saved launches and game logs for $($suite.build).$note"
