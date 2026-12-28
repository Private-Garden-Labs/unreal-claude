[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Session,
    [ValidateRange(1,16)][int]$Stride=4
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing
$log=Get-Content -Raw -LiteralPath (Join-Path $Session 'Game.log')

function Measure-DeckPatch {
    param([string]$Site,[double]$X0,[double]$Y0,[double]$X1,[double]$Y1)
    $n=0
    $consistent=0
    $total=[double[]]::new(4)
    $delta=[double[]]::new(4)
    $colours=[Drawing.Color[]]::new(4)
    $from=0,2,2,2
    $to=1,1,0,3
    # Compare both visible frames with the hidden proxy, then compare the
    # visible frames to each other. Motion and changing light affect both
    # comparisons. The deck itself supplies a dry control in the same shot.
    for ($y=[int]($height*$Y0); $y -lt $height*$Y1; $y+=$Stride) {
        for ($x=[int]($width*$X0); $x -lt $width*$X1; $x+=$Stride) {
            for ($i=0; $i -lt 4; $i++) { $colours[$i]=$shots[$i].GetPixel($x,$y) }
            for ($i=0; $i -lt 4; $i++) {
                $a=$colours[$from[$i]]
                $b=$colours[$to[$i]]
                $delta[$i]=([Math]::Abs($a.R-$b.R)+[Math]::Abs($a.G-$b.G)+[Math]::Abs($a.B-$b.B))/3.
                $total[$i]+=$delta[$i]
            }
            if ([Math]::Min($delta[0],$delta[1]) -gt (8.+$delta[2])) { $consistent++ }
            $n++
        }
    }
    [ordered]@{
        site=$Site
        samples=$n
        normalVsHidden=[Math]::Round($total[0]/$n,3)
        rebuiltVsHidden=[Math]::Round($total[1]/$n,3)
        rebuiltVsNormal=[Math]::Round($total[2]/$n,3)
        rebuiltVsFinal=[Math]::Round($total[3]/$n,3)
        consistentPercent=[Math]::Round(100.*$consistent/$n,3)
    }
}

$result=foreach ($view in 19,20) {
    $shots=[Collections.Generic.List[Drawing.Bitmap]]::new()
    try {
        $prefix="Vale_River_Deck_${view}_"
        foreach ($mode in 'On','Off','Rebuilt','Final') {
            $name=$prefix+$mode
            if ($mode -eq 'Final') { $name="Vale_Gorge_$view" }
            else {
                $hide=[int]($mode -eq 'Off')
                if ($log -notmatch "ValeWater plankway_view $name [^\r\n]* hidden=$hide ") {
                    throw "Missing or unexpected visibility state on $name"
                }
            }
            $path=@(Get-ChildItem -LiteralPath $Session -Recurse -File -Filter "$name.png")
            if ($path.Count -ne 1) { throw "Expected one $name.png in $Session" }
            $shots.Add([Drawing.Bitmap]::new($path[0].FullName))
            if ($shots[-1].Size -ne $shots[0].Size) { throw "Size mismatch on $name" }
        }
        $width=$shots[0].Width
        $height=$shots[0].Height
        if ([Math]::Abs($width/$height-16./9.) -gt .005) { throw 'The surveyed patches use a 16 by 9 view' }
        $pixels=[regex]::Matches($log,"ValeWater plankway_pixels $prefix(?:On|Rebuilt) wet=(\d+)/(\d+) crc=([a-f0-9]+)")
        if ($pixels.Count -ne 2) { throw "Missing paired WaterInfo captures at view $view" }
        [ordered]@{
            view=$view
            width=$width
            height=$height
            stride=$Stride
            sameWaterInfo=$pixels[0].Groups[3].Value -eq $pixels[1].Groups[3].Value
            initialWet=[int]$pixels[0].Groups[1].Value
            refreshedWet=[int]$pixels[1].Groups[1].Value
            patches=@(
                if ($view -eq 19) {
                    Measure-DeckPatch Upstream .103 .691 .214 .783
                    Measure-DeckPatch Downstream .661 .512 .815 .596
                    Measure-DeckPatch Timber .406 .630 .445 .766
                } else {
                    Measure-DeckPatch Near .249 .782 .663 .902
                    Measure-DeckPatch Far .353 .472 .417 .550
                    Measure-DeckPatch Timber .492 .578 .718 .613
                }
            )
        }
    } finally {
        foreach ($image in $shots) { $image.Dispose() }
    }
}
$result | ConvertTo-Json -Depth 5
