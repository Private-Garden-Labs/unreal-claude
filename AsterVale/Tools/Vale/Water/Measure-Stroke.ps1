[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frames,
    [ValidateRange(1,8)][int]$Stride=2
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

# Reference regions from the 79-degree, third-person LakeSwim camera.
# At 1600 x 900 the shoulder crests spread out from x=638 and x=748.
# The heel disturbances travel down the frame. Use a separate open-water
# patch to estimate residual motion and temporal reconstruction noise.
function Measure-Glint {
    param([string]$Site, [array]$Windows)
    $count=0
    $light=0.
    $absolute=0.
    $over=0
    $under=0
    $peak=0.
    $white=0
    foreach ($window in $Windows) {
        for ($y=[int]($window[1]*$scale); $y -lt $window[3]*$scale; $y+=$Stride) {
            for ($x=[int]($window[0]*$scale); $x -lt $window[2]*$scale; $x+=$Stride) {
                $a=$before.GetPixel($x,$y)
                $b=$after.GetPixel($x,$y)
                $change=.2126*($b.R-$a.R)+.7152*($b.G-$a.G)+.0722*($b.B-$a.B)
                $absolute+=[Math]::Abs($change)
                $light+=$change
                $peak=[Math]::Max($peak,[Math]::Abs($change))
                if ($change -gt 6.) { $over++ }
                if ($change -lt -6.) { $under++ }
                if ($change -gt 6. -and $b.R -gt 220 -and $b.G -gt 220 -and $b.B -gt 220) { $white++ }
                $count++
            }
        }
    }
    [ordered]@{
        site=$Site
        samples=$count
        meanLumaDelta=[Math]::Round($light/$count,4)
        meanAbsoluteDelta=[Math]::Round($absolute/$count,4)
        peakDelta=[Math]::Round($peak,3)
        brighterPercent=[Math]::Round(100.*$over/$count,3)
        darkerPercent=[Math]::Round(100.*$under/$count,3)
        newWhitePercent=[Math]::Round(100.*$white/$count,3)
    }
}

$before=$null
$after=$null
try {
    $before=[Drawing.Bitmap]::new((Join-Path $Frames 'Vale_River_Wake_01.png'))
    $after=[Drawing.Bitmap]::new((Join-Path $Frames 'Vale_River_Wake_02.png'))
    if ($before.Size -ne $after.Size) { throw 'Wake images differ in size' }
    $scale=$after.Width/1600.
    if ([Math]::Abs($scale-$after.Height/900.) -gt .005) { throw 'Expected a 16 by 9 camera' }
    @(
        Measure-Glint 'shoulders' @(@(356,475,646,632),@(756,475,941,632))
        Measure-Glint 'heels' @(@(238,633,578,862),@(688,633,862,862))
        Measure-Glint 'open water' @(@(1080,475,1380,632),@(1080,633,1380,862))
    ) | ConvertTo-Json -Depth 3
} finally {
    if ($before) { $before.Dispose() }
    if ($after) { $after.Dispose() }
}
