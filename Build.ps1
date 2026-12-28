[CmdletBinding()]
param(
    [ValidatePattern('^[0-9]{8}-[0-9]{6}-[0-9]{3}$')][string]$Publish,
    [switch]$Check,
    [switch]$EditorOnly
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = $PSScriptRoot
$source = Join-Path $root 'AsterVale'
$project = (Get-Item -LiteralPath (Join-Path $source 'AsterVale.uproject')).FullName
$scratch = Join-Path $source 'Saved\DLSS'
$version = (Get-Content -Raw -LiteralPath $project | ConvertFrom-Json).EngineAssociation
$ue = Join-Path $env:USERPROFILE "Epic Games\UE_$version"
$tool = Join-Path $ue 'Engine\Build\BatchFiles\RunUAT.bat'
$null = Get-Item -LiteralPath $tool
$id = if ($Publish) { $Publish } else { Get-Date -Format 'yyyyMMdd-HHmmss-fff' }
$archive = if ($EditorOnly) { Join-Path $source "Saved\Vale\Editor\$id" } else { Join-Path $root "Builds\$id" }
if ($EditorOnly -and $Publish) { throw 'Editor builds cannot be published.' }
$stage = Join-Path $archive 'Windows'
$preview = Join-Path $root 'Builds\Preview'
$previewId = Join-Path $preview 'BuildId.txt'
$play = Join-Path $root 'Play'
$backup = Join-Path $archive 'PreviousPlay'
$log = Join-Path $archive 'Build.log'
$stamp = Join-Path $archive 'ProjectSettings.txt'

function Assert-BuildDirectory([string]$Path) {
    $entry = Get-Item -LiteralPath $Path
    if (!$entry.PSIsContainer -or $entry.FullName -ne $Path -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected directory $Path"
    }
}
function Get-PreviewId {
    if (!(Test-Path -LiteralPath $preview)) { return }
    Assert-BuildDirectory $preview
    $current = (Get-Content -LiteralPath $previewId -Raw).Trim()
    if ($current -notmatch '^[0-9]{8}-[0-9]{6}-[0-9]{3}$') { throw "Invalid build ID in $previewId" }
    return $current
}
function Set-PreviewBuild {
    # Windows Firewall identifies the Development trace listener by its full executable path.
    Assert-BuildDirectory "$root\Builds"
    Assert-BuildDirectory $archive
    Assert-BuildDirectory $stage
    $current = Get-PreviewId
    if ($current) {
        if (Get-Process -Name AsterVale -ErrorAction SilentlyContinue | Where-Object { !$_.Path -or $_.Path.StartsWith("$preview\", [StringComparison]::OrdinalIgnoreCase) }) {
            throw 'Close the preview game before replacing it.'
        }
        $previous = Join-Path $root "Builds\$current"
        Assert-BuildDirectory $previous
        # Directory.Move fails if the destination exists. Never merge two packages.
        [IO.Directory]::Move($preview, "$previous\Windows")
    }
    Set-Content -LiteralPath "$stage\BuildId.txt" -Value $id -Encoding ascii
    [IO.Directory]::Move($stage, $preview)
}

function Get-ProjectSettings {
    $items = @(Get-Item -LiteralPath $project) + @(Get-ChildItem -LiteralPath "$source\Config" -Recurse -File | Sort-Object FullName)
    foreach ($item in $items) {
        '{0} {1}' -f (Get-FileHash -LiteralPath $item.FullName).Hash, $item.FullName.Substring($source.Length+1)
    }
}
function Get-InstalledGame {
    # A previous release can have a different bootstrap and save directory.
    # Match the bootstrap to its packaged binary, ignoring unrelated tools.
    if (!(Test-Path -LiteralPath $play)) { return 'AsterVale' }
    $games = @(Get-ChildItem -LiteralPath $play -Filter '*.exe' -File | Where-Object {
        Test-Path -LiteralPath "$play\$($_.BaseName)\Binaries\Win64\$($_.Name)" -PathType Leaf
    })
    if ($games.Count -gt 1) { throw "Multiple game installations in $play" }
    if ($games.Count) { return $games[0].BaseName }
    return 'AsterVale'
}
function Copy-PlayerData {
    $installed = Get-InstalledGame
    foreach ($folder in 'Config','SaveGames') {
        $from = Join-Path $play "$installed\Saved\$folder"
        if (!(Test-Path -LiteralPath $from)) { continue }
        $to = Join-Path $stage "AsterVale\Saved\$folder"
        foreach ($file in Get-ChildItem -LiteralPath $from -File -Recurse -Force) {
            $dest = Join-Path $to $file.FullName.Substring($from.Length+1)
            $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $dest))
            Copy-Item -LiteralPath $file.FullName -Destination $dest -Force
            if ((Get-FileHash -LiteralPath $dest).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash) {
                throw "Failed to preserve $($file.Name)"
            }
        }
    }
}
function Test-Package {
    $null = Get-Item -LiteralPath "$stage\AsterVale.exe","$stage\AsterVale\Binaries\Win64\AsterVale.exe","$stage\AsterVale\Content\Paks"
    if (Compare-Object (Get-Content -LiteralPath $stamp) (Get-ProjectSettings)) { throw 'Project settings changed. Rebuild before publishing.' }
}
function Publish-Build {
    Test-Package
    $installed = Get-InstalledGame
    if (Get-Process -Name AsterVale,$installed -ErrorAction SilentlyContinue) { throw 'Close Aster Vale before publishing.' }
    foreach ($path in @("$root\Builds",$archive,$stage,$play)) { Assert-BuildDirectory $path }
    if (Test-Path -LiteralPath $backup) { throw "Backup already exists at $backup" }
    # Keep test screenshots, logs and any test-only overrides outside the published game.
    $testData = Join-Path $stage 'AsterVale\Saved'
    if (Test-Path -LiteralPath $testData) {
        $tested = Get-Item -LiteralPath $testData
        $testArchive = Join-Path $archive 'TestSaved'
        if ($tested.FullName -ne $testData -or ($tested.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            ((Get-Item -LiteralPath "$stage\AsterVale").Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            (Test-Path -LiteralPath $testArchive)) { throw "Check staged data at $testData" }
        Move-Item -LiteralPath $testData -Destination $testArchive
        # Prime first play with this build's graphics pipeline descriptors.
        # An interrupted UE cache write leaves a journal. Keep every other
        # preview file, including test worlds, in TestSaved.
        $cacheName = 'AsterVale_PCD3D_SM6.upipelinecache'
        $cache = Join-Path $testArchive $cacheName
        if ((Test-Path -LiteralPath $cache -PathType Leaf) -and !(Test-Path -LiteralPath "$cache.jnl")) {
            $entry = Get-Item -LiteralPath $cache
            if ($entry.Length -gt 0 -and !($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                $null = [IO.Directory]::CreateDirectory($testData)
                Copy-Item -LiteralPath $cache -Destination (Join-Path $testData $cacheName)
                Write-Host "Primed $cacheName from preview $id"
            }
        }
    }
    Copy-PlayerData
    Move-Item -LiteralPath $play -Destination $backup
    try {
        Move-Item -LiteralPath $stage -Destination $play
    } catch {
        if (!(Test-Path -LiteralPath $play)) { Move-Item -LiteralPath $backup -Destination $play }
        throw
    }
    Write-Host "Published $play\AsterVale.exe. Rollback folder $backup"
}
function Open-PreviewLock {
    # Keep the selected package in place from ID verification through publication.
    Assert-BuildDirectory "$root\Builds"
    return [IO.File]::Open("$root\Builds\.preview.lock", 'OpenOrCreate', 'ReadWrite', 'None')
}
Write-Host "Project $project"
Write-Host "Engine  $ue"
$null = Get-Item -LiteralPath "$source\Config\DefaultGameUserSettings.ini","$source\Config\DefaultGame.ini","$source\Config\DefaultEngine.ini","$source\Config\DefaultInput.ini"
if ($Publish) {
    $lock = Open-PreviewLock
    try {
        if ((Get-PreviewId) -eq $id) { $stage = $preview }
        Write-Host "Package $stage"
        if ($Check) { Test-Package; Get-ProjectSettings } else { Publish-Build }
    } finally { $lock.Dispose() }
    return
}
Write-Host "Package $preview"
if ($Check) { Get-ProjectSettings; return }
Write-Host "Build log $log"
$null = New-Item -ItemType Directory -Path $archive
Get-ProjectSettings | Set-Content -LiteralPath $stamp
$sdk = Join-Path $scratch 'NetFxSdk\Program Files\Windows Kits\NETFXSDK\4.8.1'
$null = Get-Item -LiteralPath (Join-Path $sdk 'Include\um\mscoree.h'),(Join-Path $sdk 'Lib\um\x64\mscoree.lib')
$hive = [Microsoft.Win32.Registry]::CurrentUser
$sdkKeys = @(
    'Software\Microsoft\Microsoft SDKs',
    'Software\Microsoft\Microsoft SDKs\NETFXSDK',
    'Software\Microsoft\Microsoft SDKs\NETFXSDK\4.8.1'
)
$created = [Collections.Generic.List[string]]::new()
$sdkKey = $hive.OpenSubKey($sdkKeys[-1], $true)
$addedValue = $false
try {
    if ($null -eq $sdkKey) {
        foreach ($path in $sdkKeys) {
            $existing = $hive.OpenSubKey($path)
            if ($null -ne $existing) { $existing.Dispose(); continue }
            $hive.CreateSubKey($path).Dispose()
            $created.Add($path)
        }
        $sdkKey = $hive.OpenSubKey($sdkKeys[-1], $true)
    }
    if ($null -eq $sdkKey.GetValue('KitsInstallationFolder')) {
        $sdkKey.SetValue('KitsInstallationFolder', $sdk, [Microsoft.Win32.RegistryValueKind]::String)
        $addedValue = $true
    }
    if ($EditorOnly) {
        & "$ue\Engine\Build\BatchFiles\Build.bat" UnrealEditor Win64 Development "-Project=$project" -NoUBA -NoHotReloadFromIDE -WaitMutex *> $log
    } else {
        & $tool BuildCookRun "-project=$project" -platform=Win64 -clientconfig=Development -build -cook -stage -pak -iostore -package -prereqs -archive "-archivedirectory=$archive" '-ubtargs=-NoUBA' -nodebuginfo -unattended -utf8output *> $log
    }
    $buildExit = $LASTEXITCODE
    Get-Content -LiteralPath $log -Tail 45
} finally {
    if ($null -ne $sdkKey) {
        if ($addedValue -and $sdkKey.GetValue('KitsInstallationFolder') -eq $sdk) {
            $sdkKey.DeleteValue('KitsInstallationFolder', $false)
        }
        $sdkKey.Dispose()
    }
    $created.Reverse()
    foreach ($path in $created) {
        $key = $hive.OpenSubKey($path)
        if ($null -ne $key) {
            $empty = $key.ValueCount -eq 0 -and $key.SubKeyCount -eq 0
            $key.Dispose()
            if ($empty) { $hive.DeleteSubKey($path, $false) }
        }
    }
}

if ($buildExit -ne 0) { throw "Build failed with code $buildExit. See $log" }
if ($EditorOnly) { return }
Test-Package
Copy-PlayerData
$lock = Open-PreviewLock
try { Set-PreviewBuild } finally { $lock.Dispose() }
Write-Host "Test $preview\AsterVale.exe, then run .\Build.ps1 -Publish $id"
