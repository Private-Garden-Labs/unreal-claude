[CmdletBinding(DefaultParameterSetName='Study')]
param(
    [Parameter(ParameterSetName='Study')]
    [string]$Study = (Join-Path $PSScriptRoot '..\..\..\Saved\ValeWater\Deposits'),
    [Parameter(Mandatory,ParameterSetName='Gameplay')][string]$OriginalFrames,
    [Parameter(Mandatory,ParameterSetName='Gameplay')][string]$TreatedFrames,
    [ValidateRange(1,8)][int]$Stride = 2,
    [Parameter(ParameterSetName='Study')]
    [switch]$Verify
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

# Reference regions in the six isolated Deep projections, 512 by 288.
# The 16:9 player survey uses a 4:3 reference. For this wider field convert
# the fixed studio rectangles about the image centre. Only the neutral
# study can exclude changes due to sun, clouds, caustics and water.
$inGame = $PSCmdlet.ParameterSetName -eq 'Gameplay'
$lenses = [ordered]@{
    '02' = @(@('gable',342,130,394,182),@('damp course',331,211,415,233))
    '04' = @(@('roller',182,97,225,129),@('stone trough',327,218,382,247))
    '06' = @(@('west pier',215,142,230,177),@('east pier',360,128,379,217))
    '08' = @(@('pier buttress',18,147,72,206),@('arch',39,35,83,78),@('control bed',231,193,298,245))
    '09' = @(@('lintel',27,106,163,165),@('control copper',281,129,310,193))
    '15' = @(@('low courses',81,110,179,161),@('dressed stone',112,38,172,102))
}

function Measure-DepositRegion {
    param([string]$Camera, [array]$Region)
    $count = $changed = $sum = $sumSquare = $absolute = $red = $green = $blue = 0.
    for ($y=[int]($Region[2]*$scale); $y -lt $Region[4]*$scale; $y+=$Stride) {
        for ($x=[int]($Region[1]*$scale); $x -lt $Region[3]*$scale; $x+=$Stride) {
            $a = $raw.GetPixel($x,$y)
            $b = $film.GetPixel($x,$y)
            $r,$g,$h = ($b.R-$a.R),($b.G-$a.G),($b.B-$a.B)
            $delta = .2126*$r+.7152*$g+.0722*$h
            $red += $r
            $green += $g
            $blue += $h
            $sum += $delta
            $sumSquare += $delta*$delta
            $absolute += [Math]::Abs($delta)
            if ([Math]::Abs($delta) -gt 3.) { $changed++ }
            $count++
        }
    }
    $avg = $sum/$count
    [pscustomobject][ordered]@{
        camera=$Camera
        surface=$Region[0]
        samples=[int]$count
        changedPercent=[Math]::Round(100.*$changed/$count,2)
        meanLumaDelta=[Math]::Round($avg,3)
        meanAbsoluteDelta=[Math]::Round($absolute/$count,3)
        deltaDeviation=[Math]::Round([Math]::Sqrt([Math]::Max(0.,$sumSquare/$count-$avg*$avg)),3)
        colourDelta=@([Math]::Round($red/$count,3),[Math]::Round($green/$count,3),[Math]::Round($blue/$count,3))
    }
}

$rows = foreach ($camera in $lenses.Keys) {
    $raw = $film = $null
    try {
        if ($inGame) {
            $first = Join-Path $OriginalFrames "Vale_Deep_$camera.png"
            $last = Join-Path $TreatedFrames "Vale_Deep_$camera.png"
        } else {
            $first = Join-Path $Study "Raw\Deep_$camera.png"
            $last = Join-Path $Study "Film\Deep_$camera.png"
        }
        $raw = [Drawing.Bitmap]::new((Resolve-Path -LiteralPath $first).Path)
        $film = [Drawing.Bitmap]::new((Resolve-Path -LiteralPath $last).Path)
        if ($raw.Size -ne $film.Size) { throw "Inconsistent dimensions at Deep $camera" }
        $scale = $film.Width/512.
        if ([Math]::Abs($scale-$film.Height/288.) -gt .005) { throw "Incorrect aspect at Deep $camera" }
        foreach ($region in $lenses[$camera]) {
            $sample = $region.Clone()
            if ($inGame) {
                foreach ($i in 1,3) { $sample[$i] = 64.+.75*$region[$i] }
                foreach ($i in 2,4) { $sample[$i] = 36.+.75*$region[$i] }
            }
            Measure-DepositRegion $camera $sample
        }
    } finally {
        if ($raw) { $raw.Dispose() }
        if ($film) { $film.Dispose() }
    }
}
$rows | ConvertTo-Json -Depth 3
if ($Verify) {
    $failures = foreach ($row in $rows) {
        if ($row.surface.StartsWith('control ')) {
            if ($row.meanAbsoluteDelta -gt 2.) { $row.surface }
        } elseif ($row.meanAbsoluteDelta -lt 2. -or $row.deltaDeviation -lt 1.) {
            $row.surface
        }
    }
    if ($failures) { throw "Inspect matched views of $($failures -join ', ')" }
}
