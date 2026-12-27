"""Build the graded water surface, tidal shelf and timber trestle in the private content tree."""
from town_mesh import *
from catchment_plan import *

def water():
    verts=[];normals=[];cols=[];tri=[];uv=[]
    def vertex(n,e,z,no,tint,x,y):
        verts.append(V(n*100,e*100,z*100))
        normals.append(V(*no))
        cols.append(u.LinearColor(*tint,1))
        uv.append(u.Vector2D(x,y))
    def strip(first,width):
        for i in range(first,first+width-1):
            tri.extend((u.IntVector(i,i+width,i+1),u.IntVector(i+1,i+width,i+width+1)))
    # Use travel time in place of planar projection on the falling water, so the
    # ripples accelerate in the chutes. A long backwater makes a level join at 285.
    phase={join:float(join)}
    for e in reversed(range(source,join)):
        dn=rows[e][0]-rows[e+1][0]
        fall=rows[e][2]-rows[e+1][2]
        phase[e]=phase[e+1]-hypot(1,dn,fall)/(1+1.6*fall)
    # Subdivide at the actual survey stations so that a short wave can lift
    # several neighbouring vertices without smoothing away the waterfall lip.
    for step in range((join-source)*3+1):
        e=source+step/3
        start=len(verts)
        i=m.floor(e)
        center,w,z,_=[mix(a,b,e-i) for a,b in zip(rows[i],rows[i+1])]
        slope=(rows[i-1][2]-rows[i+1][2])*.5
        tide=smooth(218,join,e)
        for j in range(81):
            s=j/40-1
            q=s*(w+1.8)
            n=center+q
            side=smooth(w-1.6,w,abs(q))
            fast=smooth(.08,1.05,slope)+.86*bell(e+249,5)*bell(q,7)
            streak=.87+.12*sin(q*3.2+e*.07)+.13*cos(q*6.4-e*.18)
            air=clamp(fast*streak+.12*abs(sin(e*.48+q*1.1))*side)
            vertex(n,e,z,unit((0,slope,1)),(air,tide,side*(1-tide)*.65),
                   q+rows[join][0],mix(phase[i],phase.get(i+1,phase[i]),e-i))
        if e!=source:strip(start-81,81)
    # A fine shelf for breakers and increasingly wide intervals beyond the playable area.
    xs=[-5000,-2400,-1200,-800,-600,*range(-510,-270,2),*range(-270,210),*range(210,511,2),600,800,1200,2400,5000]
    for e in [*(i*.5 for i in range(2*join,856)),*range(428,511,2),512,516,523,535,555,590,650,750,920,1300,2200,5000]:
        start=len(verts)
        for n in xs:
            off=e-shore(n)
            breakers=bell(off-6,11)*(1-bell(n+172,42))
            vertex(n,e,sea,(0,0,1),(0,1,breakers),n,e)
        if e!=join:strip(start-len(xs),len(xs))
    return surface('SM_WattleWater','M_WattleWater',verts,normals,tri,uv,cols)

def surface(name,material,verts,normals,tri,uv,cols):
    buf=u.GeometryScriptSimpleMeshBuffers()
    buf.vertices=verts;buf.normals=normals;buf.triangles=tri;buf.uv0=uv;buf.vertex_colors=cols
    mesh=u.DynamicMesh()
    mesh.append_buffers_to_mesh(buf)
    dest=root+name
    if lib.does_asset_exist(dest):
        asset=u.load_asset(dest)
        opt=u.GeometryScriptCopyMeshToAssetOptions()
        opt.enable_recompute_normals=False
        opt.enable_recompute_tangents=True
        _,ok=u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh,asset,opt,u.GeometryScriptMeshWriteLOD())
    else:
        opt=u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.enable_collision=False
        opt.enable_recompute_normals=False
        opt.enable_recompute_tangents=True
        asset,ok=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh,dest,opt)
    assert asset and 'SUCCESS' in str(ok).upper(),ok
    asset.modify()
    mat=u.load_asset(root+material)
    assert mat
    asset.set_material(0,mat)
    assert lib.save_loaded_asset(asset,False)
    u.log('RA_WATER '+name+' triangles '+str(len(tri)))
    return asset

def ranges(ground):
    # Beyond the original world's perimeter, continue the view from the high
    # country with successive folds of low ridges. No collision outside the fence.
    verts=[];normals=[];cols=[];tri=[];uv=[]
    outer=[*range(514,690,4),*range(690,1170,10),*range(1170,1980,30),2100,2350]
    coord=[*[-x for x in reversed(outer)],*range(-510,511,4),*outer]
    def height(n,e):
        off=max(abs(n),abs(e))-510
        edge=ground(min(509,max(-509,n)),min(509,max(-509,e)))
        coast=360+33*cos(n*.013)+14*sin(n*.04)
        p=e+.24*n+15*sin(.028*n)
        folds=abs(sin(.009*p)+.56*cos(.015*n)+.3*sin(.032*p+.018*n))
        large=16+folds*21+12*cos(.011*n-.003*e)+3*sin(.08*n+.049*e)+2*sin(.149*p)
        small=1.6*sin(.11*n+.068*e)+1.2*cos(.18*p)+5
        z=small+smooth(0,320,off)*large
        z=mix(z,-10,smooth(coast-105,coast+18,e))
        return mix(edge-.24,z,smooth(-5,62,off))
    for j,e in enumerate(coord):
        if e>510:break
        for i,n in enumerate(coord):
            z=height(n,e)
            shade=.69+.13*sin(.109*n+.071*e)+.12*sin(.35*n+.127*e)+.12*cos(e*.034+.017*n)
            bush=smooth(2,55,max(abs(n),abs(e))-510)
            base=tuple(mix(a,b,bush) for a,b in zip((.39,.17,.067),(.11,.126,.091)))
            verts.append(V(n*100,e*100,z*100))
            normals.append(V(*unit((height(n-3,e)-height(n+3,e),height(n,e-3)-height(n,e+3),6))))
            cols.append(u.LinearColor(*mul(base,shade),1))
            uv.append(u.Vector2D(n*.008,e*.008))
            if not i or not j or (-510<n<=510 and -510<e<=510):continue
            k=len(verts)-1
            b=k-len(coord)
            tri.extend((u.IntVector(b-1,k-1,b),u.IntVector(b,k-1,k)))
    from ridges import woodland
    woodland()
    return surface('SM_TallowRanges','M_TallowRanges',verts,normals,tri,uv,cols)

def bridge():
    data.clear()
    rng.seed(1992)
    # Centimetres relative to deck. Butt-jointed 220 mm boards over five stringers.
    for i in range(96):
        box(timber,0,(i-47.5)*22,-6,618,22,12,mul(warm,rng.uniform(.65,.97)))
    for x in range(-260,261,130):box(timber,x,0,-31,31,2112,38,walnut)
    for y in (-960,-480,0,480,960):
        box(timber,0,y,-62,628,35,27,honey)
        for x in (-248,0,248):
            pole(x,y,-850,780,24,walnut,timber,14,19)
            for z in (-98,-112):
                pole(x,y,z,6,22,black)
        for s in (-1,1):
            rail(timber,(0,y+23*s,-183),(s*248,y+23*s,-82),12,21,honey)
    for sign in (-1,1):
        x=sign*294
        box(timber,x,0,8,24,2112,16,walnut)
        for y in range(-1040,1041,208):
            box(timber,x,y,44,19,18,134,warm)
            box(flat,x,y,108,20,19,7,trim)
            for z in (18,44,94):rod(flat,(x-11,y,z),(x+11,y,z),2.8,black,8)
        for z in (44,94):box(timber,x-sign*12,0,z,9,2110,14,warm)
        for y in (-1040,1040):
            box(flat,x,y,79,20,19,23,trim)
            box(flat,x,y,80,21,20,9,rust)
    return [bake(key,faces,'SM_Drovers_') for key,faces in data.items()]
