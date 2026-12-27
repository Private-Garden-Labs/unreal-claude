[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Script,
    [switch]$Render,
    [string]$Extra = '',
    [string]$ProjectPath,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Label
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$projectDir = (Get-Item -LiteralPath "$PSScriptRoot\..\..").FullName
if (!$ProjectPath) { $ProjectPath = Join-Path $projectDir 'RuralAustralia.uproject' }
$project = (Get-Item -LiteralPath $ProjectPath).FullName
$scriptFile = (Get-Item -LiteralPath (Join-Path $PSScriptRoot $Script)).FullName
$engine = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine'
$logDir = Join-Path $projectDir 'Saved\Vale'
$null = [IO.Directory]::CreateDirectory($logDir)
if (!$Label) { $Label = [IO.Path]::GetFileNameWithoutExtension($scriptFile) }
$log = Join-Path $logDir "$label.log"
$argv = @($project,'-run=pythonscript',"-script=$scriptFile",'-unattended','-nop4','-nosound',
    '-nosplash','-NoAssetRegistryCache','-NoLogTimes','-stdout','-FullStdOutLogOutput',
    '-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities',"-abslog=$log")
if ($Render) { $argv += @('-AllowCommandletRendering','-RenderOffscreen') }
else { $argv += '-nullrhi' }
if ($Extra) { $argv += ($Extra -split '\s+') }
Write-Host "Running $label with $project"
Write-Host "Log at $log"
& "$engine\Binaries\Win64\UnrealEditor-Cmd.exe" @argv *> "$log.stdout"
$result = $LASTEXITCODE
if (Test-Path -LiteralPath $log) {
    Select-String -LiteralPath $log -Pattern 'VALE_|^LogPython: (Error|Warning):|: Error: |Unhandled Exception|Fatal error|^LogInit: Display: Success' |
        Select-Object -Last 36 | ForEach-Object Line
}
if ($result -ne 0) {
    Get-Content -LiteralPath "$log.stdout" -Tail 16
    throw "Headless Unreal failed ($result). See $log"
}
if ([IO.Path]::GetFileName($scriptFile) -eq 'assemble.py') {
    $pass = if ($Extra -match '(?:^|\s)-ValePass=([a-z]+)(?:$|\s)') { $Matches[1] } else { 'all' }
    if (!(Select-String -LiteralPath $log -SimpleMatch "Pass $pass completed" -Quiet) -or
            !(Select-String -LiteralPath $log -SimpleMatch 'Verified after reopen' -Quiet) -or
            (Select-String -LiteralPath $log -Pattern 'LogSavePackage: Error:|LogPython: Error:' -Quiet)) {
        throw "The $pass pass has incomplete output or a failed save. Check $log before continuing."
    }
}
