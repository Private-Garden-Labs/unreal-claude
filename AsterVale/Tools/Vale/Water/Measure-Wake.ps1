[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frames,
    [Parameter(Mandatory)][ValidateCount(4,4)][int[]]$Stone,
    [Parameter(Mandatory)][ValidateCount(4,4)][int[]]$Foam,
    [Parameter(Mandatory)][ValidateCount(4,4)][int[]]$Water,
    [ValidateRange(1,32)][int]$Stride=3
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

# Compare the two real Millrace views at identical coordinates. Choose
# a dry stone, the root wake and an open patch of moving water.
function Measure-EddyRegion {
    param([string]$Name,[int[]]$Box)
    $left,$top,$right,$bottom=$Box
    if ($left -lt 0 -or $top -lt 0 -or $right -gt $first.Width -or $bottom -gt $first.Height -or
        $right -le $left -or $bottom -le $top) { throw "Invalid rectangle for $Name" }
    $count=0
    $sum=0.
    $squared=0.
    $changed=0
    for ($y=$top; $y -lt $bottom; $y+=$Stride) {
        for ($x=$left; $x -lt $right; $x+=$Stride) {
            $a=$first.GetPixel($x,$y)
            $b=$second.GetPixel($x,$y)
            $delta=[Math]::Abs(.2126*($a.R-$b.R)+.7152*($a.G-$b.G)+.0722*($a.B-$b.B))
            $sum+=$delta
            $squared+=$delta*$delta
            if ($delta -gt 8.) { $changed++ }
            $count++
        }
    }
    [ordered]@{
        region=$Name
        rectangle=$Box
        samples=$count
        meanAbsoluteLuma=[Math]::Round($sum/$count,3)
        rmsLuma=[Math]::Round([Math]::Sqrt($squared/$count),3)
        percentOverEight=[Math]::Round(100.*$changed/$count,2)
    }
}

$first=$null
$second=$null
try {
    $first=[Drawing.Bitmap]::new((Join-Path $Frames 'Vale_River_Eddy_01.png'))
    $second=[Drawing.Bitmap]::new((Join-Path $Frames 'Vale_River_Eddy_02.png'))
    if ($first.Size -ne $second.Size) { throw 'Eddy frame sizes differ' }
    [ordered]@{
        width=$first.Width
        height=$first.Height
        stride=$Stride
        regions=@(
            Measure-EddyRegion 'stone' $Stone
            Measure-EddyRegion 'foam' $Foam
            Measure-EddyRegion 'water' $Water
        )
    } | ConvertTo-Json -Depth 4
} finally {
    if ($first) { $first.Dispose() }
    if ($second) { $second.Dispose() }
}
