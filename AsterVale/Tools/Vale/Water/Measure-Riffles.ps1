[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_]+$')][string]$Label='Shoals')
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing
$project = (Get-Item -LiteralPath "$PSScriptRoot\..\..\..").FullName
$saved = Join-Path $project 'Saved\ValeWater'
$spec = Get-Content -Raw -LiteralPath "$saved\Riffles.json" | ConvertFrom-Json
$survey = Get-Content -Raw -LiteralPath "$saved\Riffles.samples.json" | ConvertFrom-Json
$key = $spec.camera.site
$points = $survey.samples.$key
$screens = [Collections.Generic.List[Drawing.Bitmap]]::new()
try {
    foreach ($name in 'QuietRun','Riffles') {
        $id = $Label + $name
        $file = "$saved\Session$id\Saved\Agent\$id"
        $meta = Get-Content -Raw -LiteralPath "$file.json" | ConvertFrom-Json
        foreach ($i in 0..2) {
            if ([Math]::Abs($meta.camera.location[$i] - $spec.camera.eye_cm[$i]) -gt .15) {
                throw "Incorrect camera on $name"
            }
        }
        $screens.Add([Drawing.Bitmap]::new("$file.png"))
    }
    if ($screens[0].Size -ne $screens[1].Size) { throw 'View sizes differ' }
    $width = $screens[0].Width
    $height = $screens[0].Height
    $scale = .5*$width/[Math]::Tan($spec.camera.fov*[Math]::PI/360.)
    $ex,$ey,$ez = foreach ($v in $spec.camera.eye_cm) { $v*.01 }
    $a,$b,$c = foreach ($i in 0..2) { $spec.camera.target_cm[$i] - $spec.camera.eye_cm[$i] }
    $h = [Math]::Sqrt($a*$a+$b*$b)
    $d = [Math]::Sqrt($h*$h+$c*$c)
    $n = 0
    $bright = 0
    $dim = 0
    $white = 0
    $mean = 0.
    $absolute = 0.
    # Sample only projected, visible crest vertices. Surrounding bank and
    # reflections elsewhere in the test frame do not enter these averages.
    foreach ($point in $points) {
        $x = $point[0]-$ex
        $y = $point[1]-$ey
        $z = $point[2]-$ez+.015
        $depth = ($a*$x+$b*$y+$c*$z)/$d
        if ($depth -le .1) { continue }
        $lateral = ($a*$y-$b*$x)/$h
        $rise = ($h*$z-$c*($a*$x+$b*$y)/$h)/$d
        $px = [int][Math]::Round(.5*$width+$lateral*$scale/$depth)
        $py = [int][Math]::Round(.5*$height-$rise*$scale/$depth)
        if ($px -lt 1 -or $py -lt 1 -or $px -ge $width-1 -or $py -ge $height-1) { continue }
        $before = $screens[0].GetPixel($px,$py)
        $after = $screens[1].GetPixel($px,$py)
        $luma = .2126*$after.R+.7152*$after.G+.0722*$after.B
        $delta = $luma-(.2126*$before.R+.7152*$before.G+.0722*$before.B)
        $mean += $delta
        $absolute += [Math]::Abs($delta)
        if ($delta -gt 6.) { $bright++ }
        if ($delta -lt -6.) { $dim++ }
        if ($after.R -gt 224 -and $after.G -gt 224 -and $after.B -gt 224) { $white++ }
        $n++
    }
    if (!$n) { throw "No samples project onto the camera at $key" }
    [ordered]@{
        site=$key
        mesh=$spec.riffles.sites.$key.mesh
        width=$width
        height=$height
        projected=$n
        exported=$points.Count
        meanDelta=[Math]::Round($mean/$n,3)
        meanAbsoluteDelta=[Math]::Round($absolute/$n,3)
        lighterPercent=[Math]::Round(100.*$bright/$n,3)
        darkerPercent=[Math]::Round(100.*$dim/$n,3)
        brightWhitePercent=[Math]::Round(100.*$white/$n,3)
    } | ConvertTo-Json
} finally {
    foreach ($image in $screens) { $image.Dispose() }
}
