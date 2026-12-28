[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Frame,
    [ValidateSet('Opening','Day8','Day28','Day74')][string]$Proof='Opening'
)
# Read-only check of the actual first -ValeStory shot. A registered mesh
# can still be backwards, occluded or washed out in a particular renderer.
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$path = Join-Path $PSScriptRoot "../../../Saved/ValeHamlet/Ledger/$Proof.svg"
if (!(Test-Path -LiteralPath $path)) { throw 'Generate the proofs with ledger.py --draw first.' }
$marks = @(foreach ($line in Get-Content -LiteralPath $path) {
    if ($line -notmatch '^<polygon data-field="([a-z]+)" fill="#[a-f0-9]{6}" points="([0-9. -]+)"/>$') { continue }
    $field = $Matches[1]
    if ($field -in 'dust','ornament') { continue }
    [double[]]$xy = $Matches[2] -split ' '
    if ($xy.Count -ne 8) { throw 'Expected one quadrilateral per mark.' }
    $across = ($xy[0]+$xy[2]+$xy[4]+$xy[6])*.25
    $down = ($xy[1]+$xy[3]+$xy[5]+$xy[7])*.25
    # The four brass pins in Life_01 are 182 cm apart horizontally and
    # 93.4 cm apart vertically. Recalibrate if the story camera moves.
    $t=($down+46.4)/93.4
    [pscustomobject]@{ field=$field; x=[int](813.82+$across*(2.808-.040*$t)); y=[int](323+258*$t) }
})
$groups = @($marks | Group-Object -Property field)
$expected = if($Proof -eq 'Opening'){12}else{13}
if ($groups.Count -ne $expected) { throw 'Regenerate the lettering with ledger.py --draw.' }

$img=[Drawing.Bitmap]::new((Get-Item -LiteralPath $Frame).FullName)
try {
    if ($img.Width -lt 1280 -or $img.Width*9 -ne $img.Height*16) { throw 'Use an uncropped 16:9 capture at 1280 pixels or wider.' }
    $scale=$img.Width / 1600
    $luma=[double[,]]::new(542,323)
    for ($y=0; $y -lt 323; ++$y) {
        for ($x=0; $x -lt 542; ++$x) {
            $c=$img.GetPixel([int](($x+544)*$scale),[int](($y+292)*$scale))
            $luma[$x,$y]=.2126*$c.R+.7152*$c.G+.0722*$c.B
        }
    }
} finally { $img.Dispose() }

$failed=@()
$results=foreach ($group in $groups) {
    $values=@(foreach ($point in $group.Group) {
        $x=$point.x-544
        $y=$point.y-292
        # Compare with nearby slate in four directions. Adjacent strokes
        # can mask part of the background, so use the darkest neighbour.
        $horizontal=[math]::Min($luma[($x+6),$y],$luma[($x-6),$y])
        $vertical=[math]::Min($luma[$x,($y+6)],$luma[$x,($y-6)])
        $luma[$x,$y]-[math]::Min($horizontal,$vertical)
    })
    $sorted=@($values | Sort-Object)
    $median=$sorted[[int][math]::Floor($values.Count*.5)]
    $rate=@($values | Where-Object {$_ -gt 32}).Count / $values.Count
    if ($median -lt 45 -or $rate -lt .6) { $failed+=$group.Name }
    [pscustomobject]@{ field=$group.Name; samples=$values.Count; medianDelta=[int]$median; percentAbove32=[int](100*$rate) }
}
$results
if ($failed.Count) { throw "Low chalk contrast or mismatched proof in $($failed -join ', ')" }
