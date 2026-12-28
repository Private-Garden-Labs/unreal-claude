[CmdletBinding()]
param(
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Label='Study',
    [ValidateRange(640, 7680)][int]$Width=1600,
    [ValidateRange(360, 4320)][int]$Height=900,
    [ValidateRange(0, 24)][double]$Hour=8.33,
    [ValidateRange(0, 1)][double]$Rain=0,
    [string]$Test='-ValeTour',
    [switch]$Preview,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$SeriesHome,
    [switch]$Study,
    [switch]$HighBridge,
    [switch]$Native,
    [switch]$Audio,
    [switch]$Bounce
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$project=(Get-Item -LiteralPath "$PSScriptRoot\..\..").FullName
$root=Split-Path $project
$session=Join-Path $project "Saved\Vale\Review\$Label"
$null=[IO.Directory]::CreateDirectory($session)
$log=Join-Path $session 'Game.log'
$argv=@('-RenderOffscreen','-unattended','-nosplash','-nop4','-NoLoadingScreen','-NoLogTimes',
        '-stdout','-FullStdOutLogOutput',"-abslog=$log")
if ($Test -match 'Vale(Social|Bridge|Fen|Miller)=') {
    if ($Test -notmatch '(^| )-ValeSeries=[1-9][0-9]{0,8}( |$)') { throw 'Set a positive isolated test series with -ValeSeries=<n>.' }
} elseif ($Test -match 'ValeSeries=') {
    throw 'ValeSeries requires a social, miller, bridge or fen check.'
} else { $argv+=@("-ValeHour=$Hour","-ValeRain=$Rain") }
if (!$Native) { $argv+=@('-windowed',"-ResX=$Width","-ResY=$Height","-ForceRes") }
if ($Bounce) {
    if ($Test -notmatch '(^| )-Vale(Weather|Tour|Chamber|Flock|RiverCheck|View=\d+)( |$)' -or $Test -match 'ValeProfile') {
        throw 'Use -Bounce with a tour, a single stop, a weather test, the river, the cave or the herd.'
    }
    $argv+=@('-NonRealtimeAudio','-ValeListen')
} elseif (!$Audio) { $argv+='-nosound' }
if ($Preview) {
    if ($SeriesHome) { throw 'Editor series folders cannot be used with a packaged preview.' }
    if ($Study) { throw 'The river comparison map is deliberately excluded from the packaged game.' }
    $cmd=Join-Path $root 'Builds\Preview\RuralAustralia.exe'
    $saved=Join-Path $root 'Builds\Preview\RuralAustralia\Saved'
} else {
    $cmd=Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
    if ($Study -and $Test -notmatch '(^| )-ValeReaches( |$)') { throw 'Use -Study only with -Test -ValeReaches.' }
    $map=if ($Study) { '/Game/Vale/Studies/L_LowWaterStudy' } else { '/Game/Vale/Regions/L_AsterVale' }
    $userDir=if ($SeriesHome) { Join-Path $project "Saved\Vale\Series\$SeriesHome" } else { $session }
    $argv=@("$project\RuralAustralia.uproject",$map,'-game',"-UserDir=$userDir",
        '-NoAssetRegistryCache','-ExecCmds=Agent.WaitForAsyncWork 900')+$argv
    $saved=Join-Path $userDir 'Saved'
}
$greywash=$Test -match '(^| )-Greywash( |$)'
if ($HighBridge -and (!$greywash -or $Test -notmatch '(^| )-ValeHike( |$)')) {
    throw 'The high bridge detour requires -ValeHike -Greywash.'
}
$route=$null
if ($Test -match 'Vale(Paths|Hike)') {
    $target=if ($greywash) { 'Greywash.csv' } else { 'Walks.csv' }
    $route=if ($HighBridge) { 'GreywashHigh.csv' } else { $target }
    $walks=Join-Path $project "Saved\Vale\$route"
    if (!(Test-Path -LiteralPath $walks)) { throw "Run walks.py to build $walks from the current survey." }
    $checks = Join-Path $saved 'ValeChecks'
    $null=[IO.Directory]::CreateDirectory($checks)
    # The game reads a stable name. Every launch stages its own itinerary.
    Copy-Item -LiteralPath $walks -Destination (Join-Path $checks $target)
}
$argv+=($Test -split '\s+')
$begin=Get-Date
$run = [ordered]@{
    backend = if ($Preview) { 'Win64 Development' } else { 'Editor game' }
    build = if ($Preview) { (Get-Content -LiteralPath (Join-Path $root 'Builds\Preview\BuildId.txt') -Raw).Trim() } else { $null }
    started = $begin.ToUniversalTime().ToString('o')
    route = $route
    native = $Native.IsPresent
    map = if ($Study) { 'L_LowWaterStudy' } else { 'L_AsterVale' }
    audio = $Audio.IsPresent -or $Bounce.IsPresent
    bounce = $Bounce.IsPresent
    tests = ($Test -split '\s+' | Where-Object { $_ -match '^-(Vale[A-Za-z]+(=[0-9.]+)?|MeasureBoughs|Greywash|RoofAudit|SurveyGorge|DynamicLeafShadows)$' })
}
$run | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $session 'Run.json') -Encoding UTF8
Write-Output "Running $cmd $Test at $session"
if ($Preview) {
    # Windows marks the packaged bootstrap as a GUI application. Powershell can
    # return before its child even starts logging. Wait for the process tree.
    $argsForGame=@($argv | ForEach-Object {
        if ($_ -match '"') { throw 'Unexpected quote in game argument' }
        if ($_ -match '\s') { '"'+$_+'"' } else { $_ }
    })
    $process=Start-Process -FilePath $cmd -ArgumentList $argsForGame -PassThru -Wait `
        -WindowStyle Hidden -RedirectStandardOutput "$log.stdout" -RedirectStandardError "$log.stderr"
    $exit=$process.ExitCode
} else {
    & $cmd @argv *> "$log.stdout"
    $exit=$LASTEXITCODE
}
if ($Bounce -and (Test-Path -LiteralPath "$saved\BouncedWavFiles")) {
    Get-ChildItem -LiteralPath "$saved\BouncedWavFiles" -Filter 'Vale_*.wav' -File -Recurse |
        Where-Object LastWriteTime -ge $begin |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $session }
}
if (($Preview -or $SeriesHome) -and (Test-Path -LiteralPath "$saved\Screenshots")) {
    Get-ChildItem -LiteralPath "$saved\Screenshots" -Filter '*.png' -File -Recurse |
        Where-Object LastWriteTime -ge $begin |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $session }
}
if ((Test-Path -LiteralPath "$saved\ValeFrames.csv") -and (Get-Item -LiteralPath "$saved\ValeFrames.csv").LastWriteTime -ge $begin) {
    Copy-Item -LiteralPath "$saved\ValeFrames.csv" -Destination $session
}
if ($Test -match 'ValePaths' -and (Test-Path -LiteralPath "$saved\ValeChecks\Passage.csv") -and
        (Get-Item -LiteralPath "$saved\ValeChecks\Passage.csv").LastWriteTime -ge $begin) {
    Copy-Item -LiteralPath "$saved\ValeChecks\Passage.csv" -Destination $session
}
if ($Test -match 'ValeRiverCheck' -and (Test-Path -LiteralPath "$saved\ValeWater\RiverSamples.csv") -and
        (Get-Item -LiteralPath "$saved\ValeWater\RiverSamples.csv").LastWriteTime -ge $begin) {
    Copy-Item -LiteralPath "$saved\ValeWater\RiverSamples.csv" -Destination $session
}
if ($Preview -and $Test -match '(^| )-ValeWaterPixels( |$)') {
    # Keep each survey with its camera log. A later preview run reuses Saved.
    $waterProof = Join-Path $session 'Saved\ValeWater'
    $null = [IO.Directory]::CreateDirectory($waterProof)
    $planes = @(Get-ChildItem -LiteralPath "$saved\ValeWater" -Filter 'WaterZone*.rgba16f' -File |
        Where-Object LastWriteTime -ge $begin)
    if (!$planes.Count) { throw "No fresh WaterInfo pixels for $Label. See $log" }
    foreach ($plane in $planes) {
        $header = Get-Item -LiteralPath ([IO.Path]::ChangeExtension($plane.FullName, '.csv'))
        if ($header.LastWriteTime -lt $begin) { throw "Stale WaterInfo header for $Label" }
        Copy-Item -LiteralPath $plane.FullName,$header.FullName -Destination $waterProof
        $springs=[IO.Path]::ChangeExtension($plane.FullName,'.springs.csv')
        if ((Test-Path -LiteralPath $springs) -and (Get-Item -LiteralPath $springs).LastWriteTime -ge $begin) {
            Copy-Item -LiteralPath $springs -Destination $waterProof
        }
    }
}
if (Test-Path -LiteralPath $log) {
    Select-String -LiteralPath $log -Pattern 'VALE_(SHOT|RUN|GROUND|CHECK|GAIT)|: Error: |Fatal error|t.MaxFPS =|Vale environment|Startup character' |
        Select-Object -Last 60 | ForEach-Object Line
}
if ($exit -ne 0) { throw "Game exited with $exit. See $log" }
if ($Bounce) {
    $clips=@(Get-ChildItem -LiteralPath $session -Filter 'Vale_*.wav' -File | Where-Object LastWriteTime -ge $begin)
    $want=if ($Test -match 'ValeWeather') { 9 } elseif ($Test -match 'ValeTour') { 8 } elseif ($Test -match 'ValeChamber') { 5 } elseif ($Test -match 'ValeFlock') { 2 } else { 1 }
    if ($clips.Count -ne $want) { throw "Expected $want fresh game mixes, got $($clips.Count). See $log" }
}
if ($Test -match 'Vale(Tour|Check|View|Profile|Aerial|Reaches|Scenery|Chamber|Social|Paths|Hike|Bicycle|Weather|Story|Heritage|Bridge|Fen|RiverCheck|Market|Drowned|Flock|Swifts|Shelter|Belfry|Workers|AnswerCheck|Miller)') {
    & "$PSScriptRoot\Check-Review.ps1" -Session $session
}
