# Inspect the actual display values in the same regions at the ford.
# Meter daylight on the path separately from sky and water. A bright
# reflection can conceal severely underexposed land in a global histogram.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string[]]$Label,
    [switch]$Verify
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

function Measure-ValeDisplay {
    param([Drawing.Bitmap]$Bitmap,[double[]]$Box)
    $v=[Collections.Generic.List[double]]::new()
    $sumR=0.0
    $sumB=0.0
    # A grid of 144 by 72 samples within the given fractional rectangle.
    foreach($row in 0..71) {
        $y=[int]($Bitmap.Height*($Box[1]+($row+.5)*($Box[3]-$Box[1])/72))
        foreach($col in 0..143) {
            $x=[int]($Bitmap.Width*($Box[0]+($col+.5)*($Box[2]-$Box[0])/144))
            $c=$Bitmap.GetPixel($x,$y)
            $v.Add(.2126*$c.R+.7152*$c.G+.0722*$c.B)
            $sumR+=$c.R
            $sumB+=$c.B
        }
    }
    $v.Sort()
    $stats=[ordered]@{}
    foreach ($n in 10,50,90) { $stats["p$n"]=[math]::Round($v[[int]($n*.01*$v.Count)],1) }
    $stats.blueOverRed=[math]::Round($sumB/[math]::Max(1.,$sumR),2)
    return $stats
}

$homeReview=Join-Path $PSScriptRoot '../../Saved/Vale/Review'
$failures=@()
$results=foreach($name in $Label) {
    $dir=Join-Path $homeReview $name
    $run=Get-Content "$dir/Run.json" -Raw | ConvertFrom-Json
    $log=Get-Content "$dir/Game.log" -Raw
    if($run.tests -notcontains '-ValeWeather' -or $log -notmatch 'VALE_RUN PASS') {
        throw "$name is not a completed weather run"
    }
    $folder=if(Test-Path "$dir/Vale_Weather_01.png") { $dir } else { "$dir/Saved/Screenshots/WindowsEditor" }
    $series=foreach($step in 1..7) {
        $sample=[regex]::Match($log,"VALE_WEATHER $step hour ([\d.]+) sky ([\d.]+) daylight ([\d.]+) rain ([\d.]+)")
        if(!$sample.Success) { throw "Missing $name stage $step" }
        $image=[Drawing.Bitmap]::FromFile("$folder/Vale_Weather_0$step.png")
        try {
            if([math]::Abs($image.Width/$image.Height-16./9.) -gt .005) { throw "Unexpected aspect in $name" }
            $land=Measure-ValeDisplay $image @(.30,.738,.70,.963)
            $stream=Measure-ValeDisplay $image @(.07,.486,.36,.539)
            $ridge=Measure-ValeDisplay $image @(.17,.067,.75,.355)
            $row=[pscustomobject]@{
                name=$name; step=$step; hour=[double]$sample.Groups[1].Value
                rain=[double]$sample.Groups[4].Value; path=$land.p50
                spread=[math]::Round($land.p90-$land.p10,1)
                blueRed=$land.blueOverRed; water=$stream.p50; slopes=$ridge.p50
            }
            if($row.rain -gt .85 -and ($row.path -lt 36 -or $row.path -gt 142 -or $row.spread -lt 9 -or
                $row.blueRed -gt 2.45 -or $row.water -gt $row.path*2.7)) {
                $failures+="$name/$step"
            }
            $row
        } finally { $image.Dispose() }
    }
    $series | ConvertTo-Json | Set-Content -LiteralPath "$dir/FordLight.json" -Encoding UTF8
    $series
}
$results | Format-Table -AutoSize
if($Verify -and $failures) { throw "Inspect midday visibility in $($failures -join ', ')" }
