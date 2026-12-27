[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frames,
    [ValidateRange(1,8)][int]$Stride=1,
    [switch]$Headwaters,
    [switch]$Pressure
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

# Five patches of open water in the 78 degree survey camera, coordinates
# at 1600 x 900. This mask clears both positions of the ford gate and its
# crosspiece. Re-measure both runs with the same mask before comparing them.
$windows=@(
    @(56,446,161,469),
    @(258,452,370,472),
    @(602,447,659,470),
    @(994,469,1045,518),
    @(1358,489,1430,504)
)
$files = foreach ($index in 1..6) { 'Vale_Weather_{0:00}.png' -f $index }
$mask='ford_v2'
if ($Headwaters) {
    if ($Pressure) { throw 'Choose the Headwaters or the Plunge surface camera.' }
    # The lower part of the fixed Peak view is all surface or submerged rock.
    $files = @('Hydrology_Peak.png')
    $mask='peak'
    $windows = @(@(24,464,1576,653),@(24,653,1576,876))
} elseif ($Pressure) {
    # The same vertical contrast and lateral glint measures can be compared
    # in the moving-water strip downstream of the fall. Omit the swimmer,
    # the main impact plume and the banks from these two samples.
    $files = @('Vale_River_Plunge.png')
    $mask='plunge'
    $windows = @(@(548,652,650,679),@(758,652,902,679))
}
$records=foreach ($file in $files) {
    $image=[Drawing.Bitmap]::new((Join-Path $Frames $file))
    try {
        $sx=$image.Width/1600.
        $sy=$image.Height/900.
        if ([Math]::Abs($sx-$sy) -gt .005) { throw "Expected a 16 by 9 camera on $file" }
        $n=0
        $total=0.
        $red=$green=$blue=0.
        $squared=0.
        $bright=0
        $dark=0
        $lines=0
        $white=0
        $d=[Math]::Max(2,[int][Math]::Round(3*$sy))
        foreach ($window in $windows) {
            for ($y=[int]($window[1]*$sy); $y -lt $window[3]*$sy; $y+=$Stride) {
                for ($x=[int]($window[0]*$sx); $x -lt $window[2]*$sx; $x+=$Stride) {
                    $centre=$image.GetPixel($x,$y)
                    $red+=$centre.R
                    $green+=$centre.G
                    $blue+=$centre.B
                    $before=$image.GetPixel($x,$y-$d)
                    $after=$image.GetPixel($x,$y+$d)
                    $l=.2126*$centre.R+.7152*$centre.G+.0722*$centre.B
                    if ($centre.R -gt 220 -and $centre.G -gt 220 -and $centre.B -gt 220) { $white++ }
                    $m=.1063*($before.R+$after.R)+.3576*($before.G+$after.G)+.0361*($before.B+$after.B)
                    $q=$l-$m
                    $n++
                    $total+=$l
                    $squared+=$q*$q
                    if ($q -gt 6.) {
                        $bright++
                        # A specular arc extends laterally across neighbouring
                        # pixels. A vertical falling streak usually does not.
                        $left=$image.GetPixel($x-$d,$y)
                        $right=$image.GetPixel($x+$d,$y)
                        $v=.1063*($left.R+$right.R)+.3576*($left.G+$right.G)+.0361*($left.B+$right.B)
                        if ($v-$m -gt 3.) { $lines++ }
                    }
                    if ($q -lt -6.) { $dark++ }
                }
            }
        }
        [ordered]@{
            image=$file
            mask=$mask
            samples=$n
            verticalRadius=$d
            meanLuma=[Math]::Round($total/$n,3)
            meanRGB=@([Math]::Round($red/$n,2),[Math]::Round($green/$n,2),[Math]::Round($blue/$n,2))
            greenExcess=[Math]::Round(($green-.5*($red+$blue))/$n,2)
            rmsContrast=[Math]::Round([Math]::Sqrt($squared/$n),3)
            brighterPercent=[Math]::Round(100.*$bright/$n,3)
            darkerPercent=[Math]::Round(100.*$dark/$n,3)
            lateralGlintsPercent=[Math]::Round(100.*$lines/$n,3)
            nearWhitePercent=[Math]::Round(100.*$white/$n,3)
        }
    } finally {
        $image.Dispose()
    }
}
$records | ConvertTo-Json -Depth 3
