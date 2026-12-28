"""Recreate the ground cover mask from a reopened scene and export a portable inspection page."""
from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
import json
from math import floor, hypot
from pathlib import Path
from struct import pack
import sys
from zlib import compress, crc32

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import margins, support
from Biomes.Botany import sward, turf
from Biomes.scope import asset_scope


def image(width, height, rgb):
    """Encode lossless diagnostic data without third-party imaging packages."""
    def chunk(key, data):
        return pack(">I",len(data))+key+data+pack(">I",crc32(key+data))
    stride = 3*width
    data = b"".join(b"\0"+rgb[k:k+stride] for k in range(0,len(rgb),stride))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",pack(">IIBBBBB",width,height,8,2,0,0,0))+
            chunk(b"IDAT",compress(data))+chunk(b"IEND",b""))


def plot(tex, size, x, y):
    i, j = floor(x), floor(y)
    if not (-size//2 <= i < size//2-1 and -size//2 <= j < size//2-1):
        return (0.,0.,0.)
    a, b = x-i, y-j
    offset = 18+4*((j+size//2)*size+i+size//2)
    step = 4*size
    return tuple(((tex[n]*(1.-a)+tex[n+4]*a)*(1.-b)+
                  (tex[n+step]*(1.-a)+tex[n+step+4]*a)*b)/255.
                 for n in (offset+2,offset+1,offset))


def bell(source, data):
    """Compare projected mid and far vertices with the two live wear maps."""
    from Biomes.Botany.audit_cover import axes
    inputs = support.SAVED.parent/"Vale"/"Inputs"
    ground = (inputs/"T_AsterFloor.tga").read_bytes()
    wear = (inputs/"T_AsterWear.tga").read_bytes()
    routes = source["survey"]
    path = margins.verges(dict(palette={}), routes["paths"], routes["fields"])["margins"]
    if len(ground)!=18+1024**2*4 or len(wear)!=18+2048**2*4:
        raise ValueError("Check the resolutions of the regional floor and traffic layers")
    # Bell shot 2 at 168.005 m. Forward and right are reconstructed from
    # the surveyed spline tangent. Allow a 1 m margin around the frustum.
    eye = (-18.5673, -.4224, 14.6387)
    front = (-.501927365, .860667184, -.085562371)
    right = (-.863835025, -.503774800, 0.)
    up = (-.043104166, .073911773, .996332816)
    models = {k:[sward.model(k,l,crowns=True).positions for l in (1,2)] for k in sward.FIELD}
    minimum, tread, rim = 1.e8, 0., 0.
    vertices = patches = nearby = 0
    for row in source["batches"]:
        if row["layer"]!="grass":
            continue
        geometries = models[row["mesh"].rsplit("_",1)[1]]
        for tf in support.instances(data,row):
            x,y,z = tf[:3]
            if abs(x-eye[0])>71. or abs(y-eye[1])>71.:
                continue
            dx,dy,dz = x-eye[0],y-eye[1],z-eye[2]
            depth = dx*front[0]+dy*front[1]+dz*front[2]
            if not 1.<depth<66.:
                continue
            scale = depth*.344327613
            if (abs(dx*right[0]+dy*right[1])>scale+1. or
                    abs(dx*up[0]+dy*up[1]+dz*up[2])>scale*9./16.+1.):
                continue
            patches+=1
            if path(x,y)[0]>2.8:
                continue
            nearby+=1
            xa,xb,ya,yb,za,zb = axes(tf)
            for vertices_cm in geometries:
                for px,py,pz in vertices_cm:
                    u = x+(px*xa+py*ya)*.01+pz*za
                    v = y+(px*xb+py*yb)*.01+pz*zb
                    vertices+=1
                    minimum = min(minimum,path(u,v)[0])
                    tread = max(tread,plot(ground,1024,u,v)[0])
                    rim = max(rim,plot(wear,2048,u*8.,v*8.)[0])
    if not vertices or minimum<.08 or tread>.68 or rim>.22:
        raise ValueError(f"Check the Bell track at {minimum} m, tread {tread}, wheel {rim}")
    return dict(patches=patches, near_lane=nearby, vertices=vertices,
                nearest_m=minimum, full_motion_clearance_m=minimum-.08,
                tread=tread, wheel=rim, floor_sha256=sha256(ground).hexdigest(),
                wear_sha256=sha256(wear).hexdigest())


def page(file, record, tex):
    # The browser only needs the measured channels. Display north to the
    # right in the texture's native orientation, matching the floor raster.
    rgb = bytearray(len(tex[18:])//4*3)
    rgb[::3], rgb[1::3], rgb[2::3] = tex[20::4], tex[19::4], tex[18::4]
    raw = image(record["side"], record["side"], bytes(rgb))
    html = """<!doctype html><meta charset="utf-8"><title>Turf survey</title>
<style>
body{margin:2rem auto;max-width:1280px;background:#f3f1e7;color:#27372b;font:16px system-ui}
canvas{max-width:100%;height:auto;touch-action:none}h1{font:40px Georgia}
button,select{font:inherit;padding:.45em .9em;margin:0 .6em .4em 0;border:1px solid #728575;background:#fff}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(345px,1fr));gap:18px}
p{line-height:1.55}.read{font:14px monospace}small{overflow-wrap:anywhere}
</style>
<h1>Planted grass cover</h1>
<p>Move across the overview to inspect a 74 metre plot.
The map uses the floor texture orientation. X increases rightward and Y downward.</p>
<select id="display"><option>Habitat</option><option>Standing grass</option>
<option>Clipped grass and herbs</option><option>Roots</option></select>
<button id="wings">Bell flight</button><button id="herd">Greenbank</button>
<button id="trees">Greywood</button><button id="rest">Shepherds Rest</button>
<main><canvas id="overview"></canvas><canvas id="detail" width="592" height="592"></canvas></main>
<p id="measurement" class="read"></p>
<p>Green measures taller grass and flowering patches. Ochre marks short pasture, yard herbs
and verges. Darker marks show the density of roots before smoothing.
The two grass bands are independent and may overlap. The display is a survey of planted
cover and omits final material lighting, wetness, rock and fine wheel marks.</p>
<small id="foot"></small>
<script>
const data=RECORD,side=data.side,half=side/2,el=id=>document.getElementById(id),
cv=el("overview"),cx=cv.getContext("2d",{willReadFrequently:true}),
dt=el("detail").getContext("2d"),src=new Image;
cv.width=cv.height=side;
let tex,px=-39,py=39;
function zoom(x,y){
 px=Math.max(-half+37,Math.min(half-38,Math.round(x)));
 py=Math.max(-half+37,Math.min(half-38,Math.round(y)));
 dt.imageSmoothingEnabled=false;dt.drawImage(cv,px+half-37,py+half-37,74,74,0,0,592,592);
 const index=4*((py+half)*side+(px+half)),pct=j=>Math.round(tex[index+j]*100/255);
 dt.strokeStyle="white";dt.strokeRect(296,296,8,8);
 el("measurement").textContent="X "+px+" m    Y "+py+" m    Standing "+pct(0)+"%    Short "+pct(1)+"%    Roots "+pct(2)+"%";
}
function redraw(){
 let mode=el("display").selectedIndex,out=cx.createImageData(side,side),d=out.data;
 for(let i=0;i<tex.length;i+=4){
   let r=tex[i]/255,g=tex[i+1]/255,b=tex[i+2]/255;
   if(mode)d[i]=d[i+1]=d[i+2]=tex[i+mode-1];
   else{d[i]=33+55*r+165*g-20*b;d[i+1]=39+123*r+110*g-31*b;d[i+2]=37+56*r+43*g-16*b}
   d[i+3]=255;
 }
 cx.putImageData(out,0,0);zoom(px,py);
}
src.onload=()=>{
 cx.drawImage(src,0,0);tex=cx.getImageData(0,0,side,side).data;redraw();
 cv.onpointermove=e=>zoom(e.offsetX*side/cv.clientWidth-half,e.offsetY*side/cv.clientHeight-half);
 el("display").onchange=redraw;el("wings").onclick=()=>zoom(-39,39);
 el("herd").onclick=()=>zoom(-9,-26);el("trees").onclick=()=>zoom(14,-130);
 el("rest").onclick=()=>zoom(311,-24);
 el("foot").textContent=Object.entries(data.counts).map(p=>p.join(" ")).join(" · ")+"   SHA-256 "+data.sha256;
};
src.src="data:image/png;base64,IMAGE";
</script>"""
    file.write_text(html.replace("RECORD",json.dumps(record)).replace("IMAGE",b64encode(raw).decode()),
                    encoding="utf-8")


def verify(source, data, pasture, yard, *, shoulders=None, side=turf.SIDE, folder=turf.FOLDER):
    routes = source["survey"]
    body = dict(paths=routes["paths"], fields=routes["fields"])
    packed = json.dumps(body, separators=(",", ":"), allow_nan=False).encode()
    if sha256(packed).hexdigest() != routes["sha256"]:
        raise ValueError("Invalid route survey")
    survey = margins.verges(dict(palette={}), **body)["margins"]
    tex, counts = turf.raster(turf.stored(source, data, pasture, yard, shoulders), survey, side)
    region = dict(id=source["region"], asset_scope=source.get("asset_scope", source["region"]))
    check = turf.summary(region, folder, tex, counts, side)
    # Every plant vertex fits inside this sphere, including full 8 cm of WPO.
    reach = {name: .01*max(hypot(*p) for lod in (1, 2)
                           for p in sward.model(name, lod, crowns=True).positions)
             for name in sward.FIELD}
    minimum, nearest, tested = 1.e8, None, 0
    for row in source["batches"]:
        if row["layer"] != "grass":
            continue
        name = row["mesh"].rsplit("_",1)[1]
        if name not in reach:
            raise ValueError(f"Unmeasured grass clump {row['mesh']}")
        for tf in support.instances(data, row):
            x,y = tf[:2]
            free = survey(x,y)[0]-max(abs(s) for s in tf[7:])*reach[name]-.08
            tested += 1
            if free < minimum:
                minimum, nearest = free, (x,y)
    if minimum < 0. or tested != counts["grass"]:
        raise ValueError(f"Check crown reach {nearest}, {minimum} m, {tested} tested")
    return tex, dict(sha256=source["sha256"], turf=check, lane_clearance_m=round(minimum, 5),
                     nearest_xy=nearest, tested=tested)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scope", default="Aster")
    parser.add_argument("--project", action="store_true", help="Forecast current stamps without a Turf material")
    parser.add_argument("--bell", action="store_true", help="Compare the Bell flyover with live wheel marks")
    options = parser.parse_args()
    scope = asset_scope(dict(id=options.scope))
    root = support.SAVED
    def read(key):
        return json.loads((root/(scope+key+".json")).read_text(encoding="utf-8-sig"))
    source, data, _ = support.load(root/(scope+"Support.json"))
    support.verify_tiles(source, data)
    region = json.loads((root.parent/"Vale"/"Region.json").read_text(encoding="utf-8-sig"))
    if region["biomes"]["tiles"] != source["tiles"]:
        raise ValueError("The region and stamp inventory do not match")
    extra = {}
    for layer, key in (("regrowth", "Pasture"), ("yard", "Yard"), ("shoulders","Shoulders")):
        if layer in region:
            value = read(key)
            if value["groups"] != region[layer]:
                raise ValueError(f"The {layer} stamps changed")
            extra[layer] = value
    tex, report = verify(source,data,extra.get("regrowth"),extra.get("yard"),shoulders=extra.get("shoulders"))
    report["readback"] = not options.project
    if options.bell:
        report["bell"] = bell(source,data)
        print("Bell",report["bell"])
    if not options.project:
        table, image_file = root/(scope+"Turf.json"), root/(report["turf"]["name"]+".tga")
        if ((table.exists() and read("Turf") != report["turf"])
                or (image_file.exists() and image_file.read_bytes() != tex)):
            raise ValueError("Stored turf image differs from the reopened stamps")
        if region["turf"] != report["turf"]:
            raise ValueError("The material instance references a different survey")
    stem = scope+("TurfPreview" if options.project else "TurfCheck")
    page(root/(stem+".html"), report["turf"], tex)
    (root/(stem+".json")).write_text(json.dumps(report, indent=2),encoding="utf-8")
    print(stem,report["turf"]["sha256"],report["turf"]["counts"],report["lane_clearance_m"],"m")


if __name__ == "__main__":
    main()
