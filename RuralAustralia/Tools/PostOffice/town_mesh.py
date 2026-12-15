"""Shared centimetre-scale mesh and material helpers for the Wattle Creek map."""
import math as m
import random as rng
from collections import defaultdict
import unreal as u


root='/Game/PostOffice/'
target=root+'WattleCreek'
V=u.Vector
origin=V(15800,-4781,40)
def point(x,y,z): return V(-y,-x,z)
def pos(x,y,z): return origin+point(x,y,z)
def log(s): u.log('RA_POST '+str(s))
lib=u.EditorAssetLibrary
maps=u.EditorLoadingAndSavingUtils
editor=u.get_editor_subsystem(u.EditorActorSubsystem)
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def plus(a,b):return tuple(x+y for x,y in zip(a,b))
def mul(a,s):return tuple(x*s for x in a)
def length(a):return m.sqrt(sum(x*x for x in a))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):return mul(a,1/max(length(a),1e-8))
def rgb(hexval):
    return tuple((int(hexval[k:k+2],16)/255.)**2.2 for k in (0,2,4))
stone,brick,timber,wood,iron,slab,siding,flat,glass,lit=range(10)
names=['large_sandstone_blocks','red_brick','rough_wood','wood_floor_worn','corrugated_iron','concrete_floor','weathered_plank_siding','flat','glass','lit']
# UV repeat size in centimetres
tiles=[325,210,210,235,195,300,195,100,100,100]
white=(1,1,1)
honey=(1,.72,.44)
warm=(1,.85,.67)
teal=rgb('375348')
pine=rgb('233833')
trim=rgb('ede2bf')
rust=rgb('882f24')
black=rgb('241f1a')
zinc=rgb('82817a')
brass=rgb('bc9256')
walnut=(.46,.26,.115)
green=(.22,.42,.33)
ivory=(1,1,.9)
red=rgb('bb241a')
shade=rgb('473d30')
data=defaultdict(list)
def face(mat,ps,c=white,uv=None):
    normal=unit(cross(sub(ps[1],ps[0]),sub(ps[2],ps[0])))
    if not uv:
        t=tiles[mat]
        a=max(range(3),key=lambda j:abs(normal[j]))
        ax,bx=[(1,2),(0,2),(0,1)][a]
        shift=0.0 if mat in (stone,brick) else rng.random()
        uv=[(p[ax]/t+shift,-p[bx]/t) for p in ps]
    data[mat].append((ps,normal,c,uv))

# Oriented timber, common trim and dressed stone
def block(mat,p,axes,d,c=white):
    o=p
    v=[mul(a,b*.5) for a,b in zip(axes,d)]
    for i in range(3):
        j,k=(i+1)%3,(i+2)%3
        for sign in (-1,1):
            center=plus(o,mul(v[i],sign))
            corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
            ps=[plus(center,plus(mul(v[j],a),mul(v[k],sign*b))) for a,b in corners]
            uv=None
            if mat in (timber,wood,iron):
                t=tiles[mat]
                dx,dy=d[j],d[k]
                s,h=rng.random(),rng.random()
                # Roll of iron runs down the roof. Timber follows the longest dimension.
                flip=(dx<dy) if mat!=iron else (j!=0)
                uv=[(s+(b*dy if flip else a*dx)*.5/t,h+(a*dx if flip else b*dy)*.5/t) for a,b in corners]
            face(mat,ps,c,uv)
axes=((1,0,0),(0,1,0),(0,0,1))
def box(mat,x,y,z,w,d,h,c=white):block(mat,(x,y,z),axes,(w,d,h),c)
def rail(mat,a,b,w,d=None,c=white):
    v=unit(sub(b,a))
    side=unit(cross((0,0,1) if abs(v[2])<.98 else (0,1,0),v))
    block(mat,mul(plus(a,b),.5),(v,side,cross(v,side)),(length(sub(b,a)),w,d or w),c)
def rod(mat,a,b,r,c=white,n=12,r2=None):
    # Tapered cylinder with capped ends.
    axis=unit(sub(b,a))
    right=unit(cross(axis,(0,0,1) if abs(axis[2])<.98 else (0,1,0)))
    up=cross(axis,right)
    def ring(o,R):
        return [plus(o,plus(mul(right,R*m.cos(i*2*m.pi/n)),mul(up,R*m.sin(i*2*m.pi/n)))) for i in range(n)]
    aa,bb=ring(a,r),ring(b,r if r2 is None else r2)
    for i in range(n):
        j=(i+1)%n
        t=tiles[mat]
        u0=i*2*m.pi*r/t
        u1=(i+1)*2*m.pi*r/t
        y1=length(sub(b,a))/t
        face(mat,[aa[i],aa[j],bb[j],bb[i]],c,[(u0,0),(u1,0),(u1,y1),(u0,y1)])
        face(mat,[aa[j],aa[i],a],c);face(mat,[bb[i],bb[j],b],c)
def pole(x,y,z,h,r,c=white,mat=flat,n=14,r2=None):
    rod(mat,(x,y,z),(x,y,z+h),r,c,n,r2)
def slope(x,y0,z0,y1,z1,w,mat=iron,c=white):
    v=unit((0,y1-y0,z1-z0))
    block(mat,(x,(y0+y1)/2,(z0+z1)/2),((1,0,0),v,cross((1,0,0),v)),(w,m.hypot(y1-y0,z1-z0),5),c)
def crossroof(x0,z0,x1,z1,y,d,c=white,mat=iron):
    v=unit((x1-x0,0,z1-z0))
    block(mat,((x0+x1)/2,y,(z0+z1)/2),((0,-1,0),v,cross((0,-1,0),v)),(d,m.hypot(x1-x0,z1-z0),6),c)
def panel(mat,poly,y,d,c):
    a=[(x,y,z) for x,z in poly]
    b=[(x,y+d,z) for x,z in poly]
    for j in range(len(poly)):
        i=(j+1)%len(poly)
        face(mat,[a[j],b[j],b[i],a[i]],c)
    for i in range(2,len(a)):
        face(mat,[a[0],a[i-1],a[i]],c)
        face(mat,[b[0],b[i],b[i-1]],c)
def beam(x,y,b,t,w,d,c=white):box(timber,x,y,(b+t)/2,w,d,t-b,c)

def bake(key,faces,prefix='SM_PO_'):
    buf=u.GeometryScriptSimpleMeshBuffers()
    positions=[];indices=[];normals=[];colors=[];uvs=[]
    for ps,no,color,texcoords in faces:
        idx=len(positions)
        for i in range(2,len(ps)): indices.append(u.IntVector(idx,idx+i-1,idx+i))
        positions.extend(point(*p) for p in ps)
        normals.extend([point(*no)]*len(ps))
        colors.extend([u.LinearColor(*color,1)]*len(ps))
        uvs.extend(u.Vector2D(*p) for p in texcoords)
    buf.vertices=positions
    buf.triangles=indices
    buf.normals=normals
    buf.uv0=uvs
    buf.vertex_colors=colors
    mesh=u.DynamicMesh()
    mesh.append_buffers_to_mesh(buf)
    name=names[key]
    dest=root+prefix+name
    material=u.load_asset(root+'M_PO_'+name)
    assert material
    if lib.does_asset_exist(dest):
        asset=u.load_asset(dest)
        opt=u.GeometryScriptCopyMeshToAssetOptions()
        opt.enable_recompute_normals=False
        opt.enable_recompute_tangents=True
        _,outcome=u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh,asset,opt,u.GeometryScriptMeshWriteLOD())
    else:
        opt=u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.enable_collision=True
        opt.collision_mode=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        opt.enable_recompute_normals=False
        opt.enable_recompute_tangents=True
        asset,outcome=u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh,dest,opt)
    assert asset and 'SUCCESS' in str(outcome).upper(),outcome
    asset.modify()
    asset.set_material(0,material)
    asset.get_editor_property('body_setup').set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    assert lib.save_loaded_asset(asset,False)
    log((name,len(indices),outcome))
    return asset

def spawn(cls,where,label):
    a=editor.spawn_actor_from_class(cls,where)
    a.set_actor_label('WC '+label)
    return a
def place(asset,p,label):
    a=spawn(u.StaticMeshActor,p,label)
    a.static_mesh_component.set_editor_property('static_mesh',asset)
    return a
