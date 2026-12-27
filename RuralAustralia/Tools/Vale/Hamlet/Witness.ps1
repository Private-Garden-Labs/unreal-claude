[CmdletBinding()]
param(
    [ValidateSet('check_api','fixture','capture','tailor','fitting','material_usage','work_study','room_study','fold_study','resident_study','rush_study')][string]$Script='fixture',
    [string[]]$Extra=@()
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$projectDir = (Get-Item -LiteralPath "$PSScriptRoot\..\..\..").FullName
$uproject = Join-Path $projectDir 'RuralAustralia.uproject'
$python = Join-Path $PSScriptRoot "$Script.py"
$editor = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$root = Join-Path $projectDir 'Saved\ValeHamlet'
$null = [IO.Directory]::CreateDirectory($root)
$log = Join-Path $root "$Script.log"
$argv = @($uproject,'-run=pythonscript',"-script=$python",'-unattended','-nop4','-nosound',
    '-nosplash','-NoAssetRegistryCache','-NoLogTimes','-stdout','-FullStdOutLogOutput',
    '-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities',"-abslog=$log")
if ($Script -in @('capture','fitting') -or ($Script -eq 'work_study' -and $Extra -contains '-HamletWorkRender') -or
    ($Script -eq 'fold_study' -and $Extra -contains '-HamletFoldRender') -or
    ($Script -eq 'room_study' -and $Extra -contains '-HamletRoomsRender')) { $argv += @('-AllowCommandletRendering','-RenderOffscreen') }
else { $argv += '-nullrhi' }
$argv += $Extra
& $editor @argv *> "$log.$PID.stdout"
$result = $LASTEXITCODE
if (Test-Path -LiteralPath $log) {
    Select-String -LiteralPath $log -Pattern 'VALE_HAMLET|^LogPython: (Error|Warning):|: Error: |Unhandled Exception|Fatal error|^LogInit: Display: Success' |
        Select-Object -Last 36 | ForEach-Object Line
}
if ($result -ne 0) { throw "Unreal returned $result. See $log" }
