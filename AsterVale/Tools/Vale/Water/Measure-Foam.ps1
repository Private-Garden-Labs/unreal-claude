[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frames,
    # The default diagonal follows the prominent skirting wake above the
    # right foreground stones in the 1600 x 900 ValeRiverCheck camera.
    [int[]]$Line = @(958, 549, 1270, 644),
    [ValidateRange(1,100)][int]$Radius = 16,
    [ValidateRange(1,255)][int]$Luma = 151,
    [ValidateRange(1,255)][int]$Chroma = 32,
    [ValidateRange(1,16)][int]$MinHeight = 3
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

function Measure-PaleRidge {
    param([string]$Path)
    $image = [Drawing.Bitmap]::new((Get-Item -LiteralPath $Path).FullName)
    try {
        $x0,$y0,$x1,$y1 = $Line
        if ($Line.Count -ne 4 -or $x0 -lt 0 -or $x1 -le $x0 -or $x1 -ge $image.Width -or
            [Math]::Min($y0,$y1) -lt $Radius -or [Math]::Max($y0,$y1) + $Radius -ge $image.Height) {
            throw "Supply a left-to-right scan line inside the $($image.Width) x $($image.Height) frame."
        }
        $columns = $x1-$x0+1
        $longest = $run = $pale = $covered = $segments = 0
        for ($x=$x0; $x -le $x1; $x++) {
            $middle = [int]($y0 + ($y1-$y0)*($x-$x0)/($x1-$x0))
            $height = $peak = 0
            for ($y=$middle-$Radius; $y -le $middle+$Radius; $y++) {
                $c = $image.GetPixel($x,$y)
                $bright = .2126*$c.R + .7152*$c.G + .0722*$c.B
                $range = [Math]::Max([Math]::Max($c.R,$c.G),$c.B) - [Math]::Min([Math]::Min($c.R,$c.G),$c.B)
                if ($bright -ge $Luma -and $range -le $Chroma) {
                    $height++
                    $peak = [Math]::Max($peak,$height)
                    $pale++
                } else {
                    $height = 0
                }
            }
            if ($peak -ge $MinHeight) {
                if ($run -eq 0) { $segments++ }
                $covered++
                $run++
                $longest = [Math]::Max($longest,$run)
            } else {
                $run = 0
            }
        }
        [ordered]@{
            image = [IO.Path]::GetFileName($Path)
            size = @($image.Width,$image.Height)
            columns = $columns
            palePixelPercent = [Math]::Round(100.*$pale/($columns*(2*$Radius+1)),2)
            matchingColumnPercent = [Math]::Round(100.*$covered/$columns,2)
            segments = $segments
            longestRunPx = $longest
        }
    } finally {
        $image.Dispose()
    }
}

# This is a fixed-camera appearance comparison. Sun glints, reflections,
# spray and bright rocks may qualify alongside pale patches of foam.
[ordered]@{
    line = $Line
    radius = $Radius
    lumaAtLeast = $Luma
    chromaAtMost = $Chroma
    minHeight = $MinHeight
    observations = @(
        Measure-PaleRidge (Join-Path $Frames 'Vale_River_Eddy_01.png')
        Measure-PaleRidge (Join-Path $Frames 'Vale_River_Eddy_02.png')
    )
} | ConvertTo-Json -Depth 6
