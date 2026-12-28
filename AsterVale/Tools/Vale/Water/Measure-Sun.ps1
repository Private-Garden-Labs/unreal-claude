[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frames,
    [ValidateRange(1,32)][int]$Stride=5
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

function Measure-WaterLight {
    param([string]$Site,[switch]$Bed)
    $set=[Collections.Generic.List[Drawing.Bitmap]]::new()
    try {
        foreach ($index in 1..4) {
            $name='Vale_River_Sun_{0}_{1:00}.png' -f $Site,$index
            $set.Add([Drawing.Bitmap]::new((Join-Path $Frames $name)))
            if ($set[-1].Size -ne $set[0].Size) { throw "Size mismatch on $name" }
        }
        $width=$set[0].Width
        $height=$set[0].Height
        # Exclude horizon and corners in the two downward light studies.
        # The third camera looks back into the jets. Compare an area around
        # the plunge to a second region below it, where only the bed moves.
        $left=.11
        $right=.89
        $top=.25
        $bottom=.90
        if ($Site -eq 'Air') {
            $left=.17
            $right=.82
            $top=.24
            $bottom=.78
            if ($Bed) {
                $top=.88
                $bottom=.97
            }
        }
        $n=0
        $off=0.
        $on=0.
        $offAbs=0.
        $onAbs=0.
        $offRms=0.
        $onRms=0.
        $visible=0
        $control=0
        $between=0.
        $increased=0
        $peaks=0
        $q=[double[]]::new(4)
        for ($y=[int]($height*$top); $y -lt $height*$bottom; $y+=$Stride) {
            for ($x=[int]($width*$left); $x -lt $width*$right; $x+=$Stride) {
                for ($i=0; $i -lt 4; $i++) {
                    $p=$set[$i].GetPixel($x,$y)
                    $q[$i]=.2126*$p.R+.7152*$p.G+.0722*$p.B
                }
                $a=[Math]::Abs($q[3]-$q[0])
                $b=[Math]::Abs($q[2]-$q[1])
                $off+=.5*($q[0]+$q[3])
                $on+=.5*($q[1]+$q[2])
                $difference=.5*($q[1]+$q[2]-$q[0]-$q[3])
                $between+=[Math]::Abs($difference)
                if ($difference -gt 6.) { $increased++ }
                if ($q[1] -gt 220.) { $peaks++ }
                if ($q[2] -gt 220.) { $peaks++ }
                $offAbs+=$a
                $onAbs+=$b
                $offRms+=$a*$a
                $onRms+=$b*$b
                if ($a -gt 3.) { $control++ }
                if ($b -gt 3.) { $visible++ }
                $n++
            }
        }
        [ordered]@{
            site=$(if ($Bed) {'AirBed'} else {$Site})
            width=$width
            height=$height
            stride=$Stride
            samples=$n
            offMeanLuma=[Math]::Round($off/$n,3)
            onMeanLuma=[Math]::Round($on/$n,3)
            meanLumaLift=[Math]::Round(($on-$off)/$n,3)
            pairedMeanAbsoluteDelta=[Math]::Round($between/$n,3)
            brighterBySixPercentOfArea=[Math]::Round(100.*$increased/$n,3)
            onPercentAbove220=[Math]::Round(50.*$peaks/$n,3)
            offPairMeanAbsoluteDelta=[Math]::Round($offAbs/$n,3)
            onPairMeanAbsoluteDelta=[Math]::Round($onAbs/$n,3)
            offPairRmsDelta=[Math]::Round([Math]::Sqrt($offRms/$n),3)
            onPairRmsDelta=[Math]::Round([Math]::Sqrt($onRms/$n),3)
            offPairPercentOverThree=[Math]::Round(100.*$control/$n,3)
            onPairPercentOverThree=[Math]::Round(100.*$visible/$n,3)
        }
    } finally {
        foreach ($image in $set) { $image.Dispose() }
    }
}

@(
    Measure-WaterLight 'Lake'
    Measure-WaterLight 'Pool'
    if (Get-ChildItem -LiteralPath $Frames -Filter 'Vale_River_Sun_Air_*.png') {
        Measure-WaterLight 'Air'
        Measure-WaterLight 'Air' -Bed
    }
) | ConvertTo-Json -Depth 3
