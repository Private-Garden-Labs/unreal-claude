[CmdletBinding()]
param(
    [ValidateSet('Reach','Bend','Pasture','Walk','Sward','Frayed')][string[]]$View = @('Reach','Bend','Pasture','Walk'),
    [ValidateRange(640,3840)][int]$Width = 1536,
    [ValidateRange(360,2160)][int]$Height = 864
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$projectDir = (Get-Item -LiteralPath "$PSScriptRoot\..\..\..\..").FullName
$project = Join-Path $projectDir 'RuralAustralia.uproject'
$cmd = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$dir = Join-Path $projectDir 'Saved\ValeBiome'
foreach ($name in $View) {
    $proof = Get-Content -Raw -LiteralPath "$dir\Study_$name.json" | ConvertFrom-Json
    if ($proof.level -ne "/Game/Vale/Biomes/Study/L_$name") { throw "Rebuild the $name fixture first." }
    $log = "$dir\Play_$name.log"
    $options = @($project,$proof.level,'-game','-unattended','-NoSound','-nosplash','-nop4',
        '-NoAssetRegistryCache','-NoLiveCoding','-NoCrashDialog','-NoAnalytics','-NoLoadingScreen',
        '-stdout','-FullStdOutLogOutput','-NoPause',"-UserDir=$dir\GameSession","-abslog=$log",
        '-RenderOffscreen','-windowed',"-ResX=$Width","-ResY=$Height",'-ForceRes','-NoVSync',
        '-novr','-NoHMD','-NoScreenMessages','-ExecCmds=Editor.AsyncAssetCompilationFinishAll',
        "-AgentCapture=Vale$name",'-AgentCaptureFrames=65','-AgentCaptureExit')
    $started = [DateTime]::UtcNow
    & $cmd @options *> "$dir\Play_$name.stdout.log"
    if ($LASTEXITCODE -ne 0) { throw "Game failed ($LASTEXITCODE). See $log." }
    $file = Get-Item -LiteralPath "$dir\GameSession\Saved\Agent\Vale$name.json"
    if ($file.LastWriteTimeUtc -lt $started) { throw "Stale screenshot for $name" }
    $capture = Get-Content -Raw -LiteralPath $file | ConvertFrom-Json
    if (!$capture.png -or !(Test-Path -LiteralPath $capture.png)) { throw "Missing $name.png" }
    if ($capture.map -ne "L_$name") { throw "Expected L_$name, captured $($capture.map)" }
    if ($capture.back_buffer[0] -ne $Width -or $capture.back_buffer[1] -ne $Height) {
        throw "Unexpected size $($capture.back_buffer)"
    }
    foreach ($i in 0..2) {
        if ([Math]::Abs($capture.camera.location[$i] - $proof.camera.eye_cm[$i]) -gt .15) {
            throw "$name used a different camera. Check $log."
        }
    }
    $dx, $dy, $dz = foreach ($i in 0..2) { $proof.camera.target_cm[$i] - $proof.camera.eye_cm[$i] }
    $pitch = [Math]::Atan2($dz, [Math]::Sqrt($dx*$dx + $dy*$dy))*180.0/[Math]::PI
    $yaw = [Math]::Atan2($dy, $dx)*180.0/[Math]::PI
    if ([Math]::Abs($capture.camera.rotation[0]-$pitch) -gt .02 -or
        [Math]::Abs($capture.camera.rotation[1]-$yaw) -gt .02 -or
        [Math]::Abs($capture.camera.rotation[2]) -gt .02) {
        throw "$name is looking away from its survey target. Check $log."
    }
    Write-Output $capture.png
}

