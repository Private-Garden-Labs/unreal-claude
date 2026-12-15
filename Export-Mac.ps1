[CmdletBinding()]
param([switch]$ContentOnly)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression

# Package only the game sources and cook inputs. The Mac builds native modules locally.
$root = $PSScriptRoot
$content = Join-Path $root 'RuralAustralia/Content'
if (!(Test-Path -LiteralPath "$content/RuralAustralia/Maps/RuralAustralia_Example_01.umap")) {
    throw 'Missing game content. Initialize the private submodule as described in README.md.'
}
if (Test-Path -LiteralPath "$content/.git") {
    $missing = git -C $content ls-files --deleted
    if ($LASTEXITCODE -ne 0 -or $missing) { throw 'Check missing files with git -C RuralAustralia/Content status.' }
}
$plugin = 'RuralAustralia/Plugins/RuralExplorer'
$files = @(
    'Build-Mac.sh', 'MAC.md', 'RuralAustralia/RuralAustralia.uproject',
    'RuralAustralia/AgentBridge/runner.cjs', "$plugin/RuralExplorer.uplugin"
)
$inputs = [ordered]@{
    'RuralAustralia/Config' = @('.ini')
    "$plugin/Source" = @('.h', '.cpp', '.mm', '.cs')
    "$plugin/Shaders" = @('.usf', '.ush')
    'RuralAustralia/Content' = @('.uasset', '.umap', '.ubulk', '.uexp', '.uptnl')
}
if ($ContentOnly) {
    $files = @()
    $inputs = [ordered]@{ 'RuralAustralia/Content' = $inputs['RuralAustralia/Content'] }
}
foreach ($dir in $inputs.Keys) {
    $extensions = $inputs[$dir]
    $files += @(Get-ChildItem -LiteralPath (Join-Path $root $dir) -Recurse -File |
        Where-Object { $_.Extension -in $extensions } |
        ForEach-Object { $_.FullName.Substring($root.Length + 1).Replace('\','/') })
}

foreach ($name in $files) {
    $item = Get-Item -LiteralPath (Join-Path $root $name)
    if ($item.Length -le 1024 -and [IO.File]::ReadAllText($item.FullName).StartsWith('version https://git-lfs.github.com/spec/v1')) {
        throw "Unresolved LFS pointer at $name. Run git -C RuralAustralia/Content lfs pull."
    }
}
$destination = Join-Path $root 'Builds/MacSource'
$null = [IO.Directory]::CreateDirectory($destination)
$label = if ($ContentOnly) { 'Content' } else { 'Mac' }
$path = Join-Path $destination ("RuralAustralia-$label-{0}.zip" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
$stream = [IO.File]::Open($path, [IO.FileMode]::CreateNew)
try {
    $archive = [IO.Compression.ZipArchive]::new($stream, [IO.Compression.ZipArchiveMode]::Create, $true)
    try {
        foreach ($name in $files) {
            $source = Join-Path $root $name
            $item = Get-Item -LiteralPath $source
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -eq 0) {
                throw "Unexpected source file at $source"
            }
            $entryName = if ($ContentOnly) { $name } else { "RuralAustralia-Mac/$name" }
            $entry = $archive.CreateEntry($entryName, [IO.Compression.CompressionLevel]::Fastest)
            $inputStream = [IO.File]::OpenRead($source)
            try {
                $outputStream = $entry.Open()
                try { $inputStream.CopyTo($outputStream) } finally { $outputStream.Dispose() }
            } finally { $inputStream.Dispose() }
        }
    } finally { $archive.Dispose() }
} finally { $stream.Dispose() }
$hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $([IO.Path]::GetFileName($path))" | Set-Content -LiteralPath "$path.sha256" -Encoding ascii
Write-Output "Exported $($files.Count) files to $path"
Write-Output "SHA256 $hash"
