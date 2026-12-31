<#
.SYNOPSIS
Play Aster Vale with residents who think through your own Claude and Codex command line tools.
.DESCRIPTION
Starts the local village server, then the game, and stops the server when the game closes.
Double-click Play\AsterVale.exe for the ordinary offline game.
.EXAMPLE
.\Play-Minds.ps1 -Check
#>
[CmdletBinding()]
param(
    [string]$Game,
    [switch]$Check,
    [switch]$Forget,
    [ValidateRange(0,300)][int]$Budget = 160,
    [string]$ClaudeModel,
    [string]$CodexModel
)
$ErrorActionPreference = 'Stop'
$life = Join-Path $PSScriptRoot 'AsterVale\Tools\Vale\Life'
if (!$Game) { $Game = Join-Path $PSScriptRoot 'Play\AsterVale.exe' }
# The engine's Python is the one the other project tools use.
$python = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    $python = Get-Command python -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Source
}
if (!$python) { throw 'Install Unreal Engine 5.9 or Python 3.' }
$serve = Join-Path $life 'serve.py'

if ($Check) {
    & $python -B $serve --provider minds --check
    exit $LASTEXITCODE
}
if (!(Test-Path -LiteralPath $Game -PathType Leaf)) { throw "Cannot find the game at $Game." }
$saved = Join-Path (Split-Path -Parent (Resolve-Path -LiteralPath $Game)) 'AsterVale\Saved'
& $python -B (Join-Path $life 'build_kernel.py') | Out-Null
if ($LASTEXITCODE) { throw 'Could not build the shared village model.' }

$arguments = @('-B', "`"$serve`"", '--provider', 'minds', '--saved', "`"$saved`"", '--budget', "$Budget")
if ($ClaudeModel) { $arguments += @('--claude-model', $ClaudeModel) }
if ($CodexModel) { $arguments += @('--codex-model', $CodexModel) }
if ($Forget) { $arguments += '--forget' }
$link = Join-Path $saved 'Vale.link'
# Every start writes a new session token.
$before = if (Test-Path -LiteralPath $link) { Get-Content -LiteralPath $link -Raw } else { '' }
$server = Start-Process -FilePath $python -ArgumentList $arguments -PassThru -NoNewWindow
$mine = $false
try {
    for ($i = 0; $i -lt 150 -and !$mine; ++$i) {
        if ($server.HasExited) { throw 'The village server stopped before the game could join it.' }
        $mine = (Test-Path -LiteralPath $link) -and (Get-Content -LiteralPath $link -Raw -ErrorAction SilentlyContinue) -cne $before
        if (!$mine) { Start-Sleep -Milliseconds 200 }
    }
    if (!$mine) { throw 'The village server did not start in time.' }
    Start-Process -FilePath $Game -ArgumentList '-ValeServer', '-ValeAI' -Wait
}
finally {
    # Stop only the server started here, then remove the session link it wrote.
    if (!$server.HasExited) { Stop-Process -Id $server.Id; $server.WaitForExit(5000) | Out-Null }
    if ($mine -and (Test-Path -LiteralPath $link)) { Remove-Item -LiteralPath $link }
}
