[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OriginalFrames,
    [Parameter(Mandatory)][string]$TreatedFrames,
    [string]$Inventory=(Join-Path $PSScriptRoot '..\..\..\Saved\ValeBiome\AsterSupport.json'),
    [string]$Region=(Join-Path $PSScriptRoot '..\..\..\Saved\Vale\Region.json'),
    [string]$Python=(Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe')
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing

# These are the approved Land 08 / 13 survey lenses. The 16:9 player view
# preserves vertical FOV at the 4:3 reference aspect. Re-project the current
# placements so a lake contour edit also moves the measurement windows.
$project=@'
import json,math,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,sys.argv[1])
from Biomes import support
from Water import wrack
from Water.field import HydroField
from bedding import basis
source,_,grids=support.load(Path(sys.argv[2]))
t=SimpleNamespace(ground=grids["height"],water=HydroField(**source["water"]),
                  half=grids["height"].half,space=grids["clearance"],seed=source["seed"])
verified=json.loads(Path(sys.argv[3]).read_text(encoding="utf-8-sig"))["wrack"]
if verified.pop("worst_corner_mm")>3. or verified!=wrack.survey(t):
    raise ValueError("The terrain inventory does not match the reopened shoreline")
result={}
records=list(wrack.placements(t))
for key,eye,yaw,fov in (("08",(-149,-55,8.03),136.,80.),("13",(287,-29,66.4),-60.,84.)):
    axes=basis(yaw,2.,0.)
    focal=600./math.tan(math.radians(fov*.5))
    result[key]=[]
    for _,point,*_rest in records:
        offset=tuple(p-q for p,q in zip(point,eye))
        d,h,v=(sum(a*b for a,b in zip(offset,axis)) for axis in axes)
        if d<=.1 or math.hypot(*offset)>wrack.DRAW_M:
            continue
        x,y=800.+h*focal/d,450.-v*focal/d
        if 32.<x<1568. and 32.<y<868.:
            result[key].append((round(x),round(y)))
    if not result[key]:
        raise ValueError("No visible projections in Land "+key)
print(json.dumps(result))
'@
$text=& $Python -B -c $project (Split-Path -Parent $PSScriptRoot) $Inventory $Region
if ($LASTEXITCODE) {throw 'Shoreline projection failed.'}
$sites=$text|ConvertFrom-Json
$rows=foreach ($camera in '08','13') {
    $a=$b=$null
    try {
        $a=[Drawing.Bitmap]::new((Resolve-Path -LiteralPath (Join-Path $OriginalFrames "Vale_Land_$camera.png")).Path)
        $b=[Drawing.Bitmap]::new((Resolve-Path -LiteralPath (Join-Path $TreatedFrames "Vale_Land_$camera.png")).Path)
        if ($a.Size -ne $b.Size -or $a.Width -ne 1600 -or $a.Height -ne 900) {
            throw "Expected paired 1600 x 900 Land $camera captures."
        }
        foreach ($offset in -24,0,24) {
            $sum=0.
            $samples=$large=0
            foreach ($point in $sites.$camera) {
                for ($x=$point[0]-3; $x -le $point[0]+3; $x++) {
                    for ($y=$point[1]-3+$offset; $y -le $point[1]+3+$offset; $y++) {
                        $before=$a.GetPixel($x,$y)
                        $after=$b.GetPixel($x,$y)
                        $diff=[Math]::Abs(.2126*($after.R-$before.R)+.7152*($after.G-$before.G)+.0722*($after.B-$before.B))
                        if ($diff -gt 20.) { $large++ }
                        $sum+=$diff
                        $samples++
                    }
                }
            }
            [ordered]@{
                camera=$camera
                offset=$offset
                centres=$sites.$camera.Count
                samples=$samples
                absoluteLumaChange=[Math]::Round($sum/$samples,2)
                over20Percent=[Math]::Round(100.*$large/$samples,2)
            }
        }
    } finally {
        if ($a) { $a.Dispose() }
        if ($b) { $b.Dispose() }
    }
}
$rows|ConvertTo-Json
