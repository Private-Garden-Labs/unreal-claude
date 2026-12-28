[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frame,
    [Parameter(Mandatory)][int[]]$Box,
    [ValidateRange(0,255)][int]$MinLuma=154,
    [ValidateRange(0,255)][int]$MaxChroma=46,
    [ValidateRange(1,128)][int]$MinGap=2
)
# Measure an illuminated fall in an original game screenshot. Select a box
# around the falling streams, omitting the sky, basin foam and nearby trees.
# Box is left, top, right, bottom in native pixels with exclusive final edges.
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing
$path = (Get-Item -LiteralPath $Frame).FullName
$img = [Drawing.Bitmap]::new($path)
try {
    if ($Box.Count -ne 4 -or $Box[0] -lt 0 -or $Box[1] -lt 0 -or
        $Box[2] -gt $img.Width -or $Box[3] -gt $img.Height -or
        $Box[2] -le $Box[0] -or $Box[3] -le $Box[1]) { throw 'Invalid measurement rectangle' }
    $width = $Box[2] - $Box[0]
    $height = $Box[3] - $Box[1]
    $pixelCount = 0
    $spanCount = 0
    $unbroken = 0
    $separated = 0
    $rows = 0
    $shortest = $width
    $widest = 0
    for ($y=$Box[1];$y -lt $Box[3];$y++) {
        $runs = [Collections.Generic.List[object]]::new()
        $start = -1
        for ($x=$Box[0];$x -le $Box[2];$x++) {
            $bright = $false
            if ($x -lt $Box[2]) {
                $c = $img.GetPixel($x, $y)
                $luma = .2126*$c.R + .7152*$c.G + .0722*$c.B
                $chroma = [math]::Max($c.R,[math]::Max($c.G,$c.B)) - [math]::Min($c.R,[math]::Min($c.G,$c.B))
                $bright = $luma -ge $MinLuma -and $chroma -le $MaxChroma
            }
            if ($bright) {
                if ($start -lt 0) { $start = $x }
            } elseif ($start -ge 0) {
                # Isolated bright pixels may be reflection or foliage noise.
                if ($x-$start -ge 2) { $runs.Add(@{left=$start; right=$x}) }
                $start = -1
            }
        }
        if (!$runs.Count) { continue }
        $rows++
        $longest = 0
        $last = $runs[0].left
        $gap = 0
        foreach ($run in $runs) {
            $count = $run.right-$run.left
            $pixelCount += $count
            $longest = [math]::Max($longest,$count)
            $gap = [math]::Max($gap,$run.left-$last)
            $last = $run.right
        }
        if ($gap -ge $MinGap) { $separated++ }
        $span = $last-$runs[0].left
        $shortest = [math]::Min($shortest,$span)
        $widest = [math]::Max($widest,$span)
        $spanCount += $span
        $unbroken += $longest
    }
    if (!$rows) { throw 'No illuminated falling water measured. Check the box and thresholds.' }
    [ordered]@{
        image = [IO.Path]::GetFileName($path)
        sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
        pixels = @($img.Width,$img.Height)
        rectangle = $Box
        minimumLuma = $MinLuma
        maximumChroma = $MaxChroma
        gapPixels = $MinGap
        visibleRows = $rows
        separatedRows = $separated
        minSpan = $shortest
        maxSpan = $widest
        meanLongestBrightRun = [math]::Round($unbroken/$rows,2)
        boxCoverage = [math]::Round($pixelCount/($width*$height),4)
        fractionOfSpansFilled = [math]::Round($pixelCount/$spanCount,4)
    } | ConvertTo-Json -Depth 3
} finally {
    $img.Dispose()
}
