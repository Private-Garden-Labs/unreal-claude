"""A distant, glaciated catchment built around the exact playable Landscape edge.

Concentric squares use logarithmic spacing away from the finite one-metre
survey. Divide the collar into four Nanite assets so a camera under a ridge can
discard entire quadrants. Positions, shading and normals match on common edges.
"""
from math import hypot, sin, cos, sqrt, radians
from hashlib import sha256
from array import array
import json
import time

import basin
from landform import Noise, OUT, mix, ramp

ROOT="/Game/Vale/Uplands/"
N=336
ROWS=164

# X,Y, saddle height, long radius, short radius and strike direction. Each
# pyramidal horn is made from the intersection of several eroded ridges.
MASSIFS=(
    (1850,-580,832,1060,742,-28), (1920,-408,794,1030,652,40),
    (1560,-827,641,968,580,59), (2170,74,755,1238,680,-45),
    (1280,326,528,882,625,88), (3240,1124,1360,1721,943,67),
    (3180,-1567,1329,1980,1300,-6), (1613,1294,882,1810,940,47),
    (580,1982,787,1270,868,123), (-970,1611,763,1116,547,-4),
    (-1243,1050,611,954,710,-61), (-1840,-455,533,1192,1167,51),
    (-2823,-2031,1347,1854,1330,-16), (-3543,84,1089,1747,810,-65),
    (248,-1964,863,1234,922,-76), (431,-1832,782,963,792,45),
    (-854,-1220,563,1171,835,48), (-1042,-2541,793,1687,796,-35))


def radius(row):
    return 504. + 2.45*row + .035*row**2 + .00074*row**3


def corner(index,row):
    face,point=divmod(index%(4*N),N)
    r=radius(row)
    q=r*(2.*point/N-1.)
    return ((r,q),(-q,r),(-r,-q),(q,-r))[face]


def summit(terrain):
    noise=Noise(terrain.seed+359)
    hills=[(cx,cy,h,1./a,1./b,cos(radians(w)),sin(radians(w)))
           for cx,cy,h,a,b,w in MASSIFS]

    def height(x,y,r):
        dx=x/r
        dy=y/r
        lip=terrain.ground(dx*504.,dy*504.)
        if r==504.:
            return lip
        # The first sill keeps a low line at the outlet of the Mere.
        q=noise(x*.00121+4.3,y*.00133-3.1)
        p=noise(x*.00248-57.1,y*.00262+11.)
        nx=x+78.*p+65.*q
        ny=y+66.*q+53.*noise(x*.0031+.65,y*.0027)
        a,b=nx*.00165+ny*.00053,ny*.00197-nx*.00088
        ridges=0.
        weight=1.
        for wavelength in (92.,58.,30.,18.,10.,6.):
            blade=1.-abs(noise(a,b))
            ridges+=(blade-.54)*weight*wavelength
            weight=.36+.64*blade
            a,b=1.84*a-.96*b+84.,.96*a+1.84*b-43.
        hollow=145.+91.*q+32.*p
        mountain=hollow
        for cx,cy,h,inv_a,inv_b,c,s in hills:
            u,v=nx-cx,ny-cy
            da=(u*c+v*s)*inv_a
            db=(v*c-u*s)*inv_b
            d=da*da+db*db
            if d<1.:
                mountain=max(mountain,h-(h-hollow)*(d**.506))
        mass=mountain+(.89+1.55*ramp(207.,650.,mountain))*ridges+45.*p
        # Repeated bedding planes exposed on the walls of the cirque. A
        # broad, distorted strike and sharp reverse face give each ledge
        # a bench. Leave most of the sharp original skyline in place.
        bed=(mass+.21*nx-.087*ny+54.*p+22.*q)/54.
        fraction=bed%1.
        lip_relief=ramp(.05,.29,fraction)-fraction-.29
        mass+=lip_relief*ramp(135.,470.,mountain)*(14.8+10.2*p)
        valley=abs(ny+.06*nx) if x>0 else abs(ny-.15*nx-114.)
        floor=lip+(.16+.27*ramp(0,395.,valley))*(r-504.)+ridges*.57
        z=mix(floor,max(lip*.8,mass),ramp(528.,1050.,r))
        return mix(lip,z,ramp(504.,579.,r))
    return height


def geometry(t):
    height=summit(t)
    rows=[]
    for j in range(ROWS+1):
        r=radius(j)
        row=[]
        for i in range(4*N):
            x,y=corner(i,j)
            row.append((x,y,height(x,y,r)))
        rows.append(row)
    # Bed below the first metre of Landscape overlap closes sub-pixel cracks in
    # low grazing views without covering any of the survey's actual shoreline.
    edge=[(x*.996,y*.996,z-3.6) for x,y,z in rows[0]]
    return [edge]+rows


def surface_data(rows,face):
    positions,normals,triangles,uv=[],[],[],[]
    for row,line in enumerate(rows):
        for i in range(N+1):
            idx=(i+face*N)%(4*N)
            x,y,z=line[idx]
            positions.append((x,y,z))
            uv.append((x/192.,y/192.))
            # The neighbouring face also contributes to shading at the seam.
            before=line[idx-1]
            after=line[(idx+1)%(4*N)]
            enter=rows[max(1,row-1)][idx]
            leave=rows[min(max(2,row+1),len(rows)-1)][idx]
            ax,ay,az=[p-q for p,q in zip(leave,enter)]
            bx,by,bz=[p-q for p,q in zip(after,before)]
            a,b,c=ay*bz-az*by, az*bx-ax*bz, ax*by-ay*bx
            m=sqrt(a*a+b*b+c*c)
            normals.append((a/m,b/m,c/m))
            if i and row:
                d=len(positions)-1
                a,b,c=d-N-2,d-N-1,d-1
                if (i+row)%2:
                    triangles.extend(((a,b,d),(a,d,c)))
                else:
                    triangles.extend(((a,b,c),(b,d,c)))
    return positions,normals,triangles,uv


def profile(rows):
    results={}
    for i in range(4*N):
        key=round(i/(N*4.)*360.-45.)
        line=[row[i] for row in rows]
        x,y,z=max(line,key=lambda p:(p[2]-12.)/hypot(*p[:2]))
        results[key]=round((z-12.)/hypot(x,y),2)
    return dict(extent=radius(ROWS),peak=max(p[2] for line in rows for p in line),
                points=len(rows)*4*N,skyline=results)


def runoff(rows):
    """Bake converging meltwater, catchment shade and wind-scoured crests.

    The square rings spread apart with altitude. Work in metres, not texels.
    A high point feeds the two steepest lower neighbours. The first moment
    of neighbouring grades is signed so a plane gets no valley darkening.
    Seam neighbours use the other quadrant, even on the last indexed point.
    """
    from math import log1p
    width=4*N
    points=[p for row in rows for p in row]
    count=len(points)
    up=[0.]*count
    links=[]
    result=[None]*count
    for j in range(len(rows)):
        area=(radius(max(j,1))-radius(max(j-2,0)))*radius(max(j-1,0))/N
        for i in range(width):
            idx=j*width+i
            a,b,z=points[idx]
            catch=max(2.,area)
            up[idx]=catch
            best,second=(0.,idx),(0.,idx)
            dark=0.
            for v in range(max(-1,-j),min(2,len(rows)-j)):
                for u in (-1,0,1):
                    if u==v==0:
                        continue
                    to=(j+v)*width+(i+u)%width
                    x,y,h=points[to]
                    g=(z-h)/hypot(x-a,y-b)
                    dark-=g/(1.+abs(g))
                    if g>best[0]:
                        best,second=(g,to),best
                    elif g>second[0]:
                        second=(g,to)
            links.append((best,second,catch,dark))
    for idx in sorted(range(count),key=lambda p:-points[p][2]):
        (g,best),(f,second),catch,dark=links[idx]
        water=up[idx]
        if g>0.:
            # Favour a single downhill chute on rock and spread runoff in the apron.
            share=(f/g)**(3.2 if g>.65 else 1.8)
            up[best]+=water/(1.+share)
            if second!=idx:
                up[second]+=water*share/(1.+share)
        result[idx]=(ramp(-1.36,1.96,dark),
                     min(1.,.241*log1p(max(0.,water/catch-1.))),
                     ramp(.39,1.74,g))
    return result


def face_colours(weights,face):
    return [weights[j+(i+face*N)%(4*N)] for j in range(0,len(weights),4*N) for i in range(N+1)]


def rock(refresh):
    import unreal as u
    from surfaces import Graph,SOURCE
    g=Graph("M_AlpineCirque",refresh)
    if not g.edit:
        return g.mat
    u.MaterialEditingLibrary.set_base_material_usage(g.mat,u.MaterialUsage.MATUSAGE_NANITE,True)
    p=g.metres()
    bend=g.code("Folded bedding", """
float2 low = sin(float2(.014*P.x+.018*P.y,.01*P.x-.014*P.y)+P.z*.022);
float2 high = cos(float2(-.059*P.x+.014*P.y,.027*P.x+.043*P.y)-P.z*.006);
return P+float3(14.*low+3.1*high,high.x*5.2+low.y*6.86);
""",P=p)
    uv=g.code("Oblique strata","return float2(P.x+.37*P.y-.42*P.z, P.y-.27*P.x+P.z*.78)*.012;",2,P=bend)
    stone=g.sample(SOURCE+"IcelandicQuarryRock/T_IcelandicQuarryRock_01_BC",uv,"COLOR","Greywacke")
    shape=g.sample(SOURCE+"IcelandicQuarryRock/T_IcelandicQuarryRock_01_AoRDp",uv,"MASKS","Erosion")
    uv2=g.code("Scree","return float2(-P.x+.12*P.y, P.y-.73*P.z)*.063;",2,P=bend)
    scree=g.sample(SOURCE+"MossyRockyGround/T_MossyRockyGround_01_BC",uv2,"COLOR","Talus")
    chisel=g.sample(SOURCE+"RockCliff/T_RockCliff_01_N",uv,"NORMAL","Parting")
    # The long exposure uses the primary joint direction. The shorter
    # rotations above provide flaking at intermediate distance.
    uv3=g.code("Quarry faces","return float2(P.y+.37*P.x+.03*P.z, P.z-.14*P.x-.067*P.y)*.0053;",2,P=bend)
    bed=g.sample(SOURCE+"BeachCliff/T_BeachCliff_01_BC",uv3,"COLOR","Fold")
    noise=g.code("Exposed layers", """
return normalize(float3(Screen.xy*.79, max(Screen.z,.6)));
""",Screen=chisel)
    g.out(noise,"NORMAL")
    normal=g.node("PixelNormalWS")
    colour=g.code("Wind-scoured snow, exposed bedrock and heath", """
float a=dot(Rock.rgb,float3(.31,.6,.09));
float b=dot(Shale.rgb,float3(.31,.6,.09));
float face=dot(Mass.rgb,float3(.31,.6,.09));
float band=dot(P.xy,float2(.023,.017))+P.z*.036+1.75*sin(.018*P.x)+F.b*2.7;
float stepLine=(P.z+P.x*.21-P.y*.087+face*58.+sin(band)*8.+b*22.)*.141;
float stripe=smoothstep(.35,.91,sin(stepLine));
float vein=smoothstep(.69,.975,cos(.46*stepLine+3.1*F.b+.27*band));
float ledge=smoothstep(.12,.956,N.z);
float drift=P.z-EL + N.x*104.-N.y*69.+58.*sin(.007*P.y-.016*P.x)
              +82.*(F.b-.49)+147.*(Map.g-.32)+283.*(face-.16);
float cold=smoothstep(-138.,194.,drift+Winter.b*190.);
float lee=1.-.52*Map.r-.26*Map.g+.23*stripe;
float rock=clamp(.19+1.87*a+1.16*b+1.61*face,.08,1.76);
float snow=smoothstep(.68,.808,ledge*.42+.526*cold+.22*(F.b-.41)+.073*stripe
                                  +.13*Map.g-.08*Map.b+.09*(face-.19));
float grey=clamp(.132*rock*(.64+.47*lee-.22*vein+.076*sin(.021*P.y)),.022,.222);
float3 base=grey*lerp(float3(.65,.756,.89),float3(1.,.84,.666),saturate(face*2.55+.24*stripe));
float talus=smoothstep(.36,.93,ledge+F.b*.13)*(1.-smoothstep(.38,.93,Map.b));
float heath=talus*(1.-smoothstep(122.,326.,P.z+243.*face+42.*(stripe-Map.g)));
float3 soil=lerp(base,float3(.074,.073,.061)*(.51+1.68*b+face),talus*.64);
float3 earth=lerp(soil,float3(.032,.048,.024)*(.63+1.51*b+face),heath);
float3 firn=float3(.668,.729,.809)*(.73+.251*F.r+.071*stripe-.10*Map.r);
return lerp(earth*(1.-Air.g*.28-.16*Map.g),firn,snow);
""",P=bend,N=normal,EL=g.scalar("Summer snowline",501.),Rock=stone,F=shape,Shale=scree,Air=g.climate(),
             Winter=g.climate("Harvest"),Mass=bed,Map=g.node("VertexColor"))
    g.out(colour,"BASE_COLOR")
    g.out(g.scalar("Dry roughness",.83),"ROUGHNESS")
    g.out(g.scalar("Specular",.21),"SPECULAR")
    return g.finish()


def tile(src,material,name,*,colours=None,dense=True):
    import unreal as u
    from Hamlet import workshop
    from common import LIB,backup,load,save,log
    path=ROOT+"SM_Cirque_"+name
    positions,normals,triangles,uv=src
    fingerprint=sha256(array("f",(v for p in positions for v in p)).tobytes())
    if colours is None:
        fingerprint.update(b"cirque2")
    else:
        assert len(colours)==len(positions)
        fingerprint.update(b"Cirque_bedding_1" if dense else b"Fringe_1")
        fingerprint.update(array("f",(v for p in colours for v in p)).tobytes())
        fingerprint.update(array("I",(v for tri in triangles for v in tri)).tobytes())
    digest=fingerprint.hexdigest()
    exists=LIB.does_asset_exist(path)
    if exists:
        asset=load(path)
        if (str(LIB.get_metadata_tag(asset,"ValeSHA256"))==digest and
                asset.get_editor_property("nanite_settings").enabled==dense and
                asset.get_material(0)==material):
            return asset
        backup(path)
    data=u.DynamicMesh()
    buf=u.GeometryScriptSimpleMeshBuffers()
    buf.vertices=[u.Vector(x*100.,y*100.,z*100.) for x,y,z in positions]
    buf.normals=[u.Vector(*p) for p in normals]
    buf.triangles=[u.IntVector(*p) for p in triangles]
    buf.uv0=[u.Vector2D(*p) for p in uv]
    if colours is not None:
        buf.vertex_colors=[u.LinearColor(*c,1.) if len(c)==3 else u.LinearColor(*c) for c in colours]
    data.append_buffers_to_mesh(buf,0)
    if exists:
        opt=u.GeometryScriptCopyMeshToAssetOptions()
        workshop.nanite_options(opt,dense,existing=True)
        opt.enable_recompute_normals=False
        opt.enable_recompute_tangents=True
        opt.generate_lightmap_u_vs=u.GeometryScriptGenerateLightmapUVOptions.DO_NOT_GENERATE_LIGHTMAP_U_VS
        _,state=u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(data,asset,opt,u.GeometryScriptMeshWriteLOD())
    else:
        opt=u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.enable_collision=False
        opt.enable_recompute_normals=False
        opt.enable_recompute_tangents=True
        workshop.nanite_options(opt,dense)
        asset,state=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(data,path,opt)
    if not asset or "SUCCESS" not in str(state).upper():
        raise RuntimeError(f"Failed to bake {path} with {state}")
    asset.modify()
    assert asset.get_editor_property("nanite_settings").enabled==dense
    asset.set_material(0,material)
    LIB.set_metadata_tag(asset,"ValeSHA256",digest)
    save(asset)
    log(f"{name} with {len(triangles)} triangles")
    return asset


def create(t):
    import unreal as u
    from common import log,static_mesh
    refresh="-RefreshRidge" in u.SystemLibrary.get_command_line().split()
    stone=rock(refresh)
    rows=geometry(t)
    weights=runoff(rows)
    info=profile(rows)
    (OUT/"cirque.json").write_text(json.dumps(info,indent=1))
    log(f"Outer cirque {info['extent']:.0f} m, peak {info['peak']:.1f} m")
    for face,name in enumerate(("SevenSisters","Watch","SouthSound","Snowburn")):
        asset=tile(surface_data(rows,face),stone,name,colours=face_colours(weights,face))
        obj=static_mesh(asset,(0,0,0),name,folder="Horizon",solid=False)
        # Keep distant meshes out of Lumen's near-field mesh distance field.
        obj.static_mesh_component.set_editor_property("affect_distance_field_lighting",False)
    return rows


if __name__=="__main__":
    from landform import Terrain
    from Water.field import HydroField
    start=time.monotonic()
    t=Terrain(HydroField.load(OUT.parent/"ValeWater"/"Aster.json"))
    rows=geometry(t)
    info=profile(rows)
    for face in range(4):
        positions,normals,triangles,uv=surface_data(rows,face)
        assert all(n[2]>0 for n in normals)
        print(face, len(positions), len(triangles),min(p[2] for p in positions),max(p[2] for p in positions))
    print({k:v for k,v in info["skyline"].items() if k%10==0})
    print(info["peak"],time.monotonic()-start)
