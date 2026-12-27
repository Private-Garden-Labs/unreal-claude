[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_]+$')][string]$Label='Shoals',
    [ValidateRange(640,3840)][int]$Width=1536,
    [ValidateRange(360,2160)][int]$Height=864,
    [switch]$OnlyRiffles
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$projectDir = (Get-Item -LiteralPath "$PSScriptRoot\..\..\..").FullName
$uproject = Join-Path $projectDir 'RuralAustralia.uproject'
$engine = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine'
$editor = Join-Path $engine 'Binaries\Win64\UnrealEditor-Cmd.exe'
$python = Join-Path $engine 'Binaries\ThirdParty\Python3\3.13\Win64\python.exe'
$saved = Join-Path $projectDir 'Saved\ValeWater'
$plan = Get-Content -Raw -LiteralPath "$saved\Riffles.json" | ConvertFrom-Json
$names = if ($OnlyRiffles) { 'Riffles' } else { 'QuietRun','Riffles' }
foreach ($name in $names) {
    $id = $Label + $name
    $log = Join-Path $saved "$id.log"
    $session = Join-Path $saved "Session$id"
    $options = @($uproject,"/Game/Vale/Water/Tests/L_$name",'-game','-unattended','-NoSound',
        '-nosplash','-nop4','-NoAssetRegistryCache','-NoLiveCoding','-NoCrashDialog','-NoAnalytics',
        '-NoLoadingScreen','-stdout','-FullStdOutLogOutput','-NoPause',"-UserDir=$session","-abslog=$log",
        '-RenderOffscreen','-windowed',"-ResX=$Width","-ResY=$Height",'-ForceRes','-NoVSync',
        '-novr','-NoHMD','-NoScreenMessages','-ExecCmds=Editor.AsyncAssetCompilationFinishAll',
        '-ValeWaterAudit','-ValeWaterPixels',"-AgentCapture=$id",'-AgentCaptureFrames=75',
        '-AgentPerf=6','-AgentCaptureExit')
    $started = [DateTime]::UtcNow
    & $editor @options *> "$saved\$id.stdout.txt"
    if ($LASTEXITCODE) { throw "Game failed ($LASTEXITCODE) in $log" }
    $path = "$session\Saved\Agent\$id"
    $meta = Get-Content -Raw -LiteralPath "$path.json" | ConvertFrom-Json
    $timings = Get-Content -Raw -LiteralPath "$path.perf.json" | ConvertFrom-Json
    $png = Get-Item -LiteralPath "$path.png"
    $zone = Get-ChildItem -LiteralPath "$session\Saved\ValeWater" -Filter 'WaterZone*.csv' |
        Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    if (!$zone -or $zone.LastWriteTimeUtc -lt $started -or $png.LastWriteTimeUtc -lt $started) {
        throw "Missing or stale render on $id"
    }
    if ($meta.map -ne "L_$name" -or $meta.back_buffer[0] -ne $Width -or $meta.back_buffer[1] -ne $Height) {
        throw "Incorrect level or capture resolution on $id"
    }
    foreach ($i in 0..2) {
        if ([Math]::Abs($meta.camera.location[$i] - $plan.camera.eye_cm[$i]) -gt .15) {
            throw "Incorrect camera on $id"
        }
    }
    $x,$y,$z = foreach ($i in 0..2) { $plan.camera.target_cm[$i] - $plan.camera.eye_cm[$i] }
    $pitch = [Math]::Atan2($z,[Math]::Sqrt($x*$x+$y*$y))*180./[Math]::PI
    $yaw = [Math]::Atan2($y,$x)*180./[Math]::PI
    if ([Math]::Abs($meta.camera.rotation[0]-$pitch) -gt .02 -or
        [Math]::Abs($meta.camera.rotation[1]-$yaw) -gt .02 -or
        [Math]::Abs($meta.camera.rotation[2]) -gt .02) {
        throw "Incorrect aim on $id"
    }
    if (Select-String -Quiet -LiteralPath $log -Pattern 'Failed to compile Material|Error: |Ensure condition failed|Fatal error') {
        throw "Gameplay or shader error in $log"
    }
    & $python -B "$PSScriptRoot\check_riffles.py" --samples "$saved\Riffles.samples.json" --region "$saved\Riffles.json" --capture $zone.FullName --report "$saved\$id.audit.json"
    if ($LASTEXITCODE) { throw "WaterInfo disagrees with the headwater survey on $id" }
    Write-Output $png.FullName
    Write-Output ($timings.gpu_ms | ConvertTo-Json -Compress)
}
