"""Apply or replace the bathymetry layer after catchment.py. Leave dry grades and town intact."""
import sys, unreal as u
from pathlib import Path
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(project/'Tools/PostOffice'))
from river_mesh import *
from district_plan import level
import foreshore

def log(*a):u.log('RA_WATER '+' '.join(str(x) for x in a))
def idx(n,e):return round(n)+510+(round(e)+510)*1021
islands=[(83,397,24,17,5.6),(-58,385,29,18,8.6),(-118,371,17,12,4.2),(151,377,15,12,4.6)]
def shoal(n,e):
    shelf=-20
    for x,y,a,b,h in islands:
        if abs(n-x)>a+35 or abs(e-y)>b+35:continue
        r=hypot((n-x+.21*(e-y))/a,(e-y)/b)
        d=(1-r)*b+1.48*sin(n*.21+e*.076)+.73*sin(e*.46-n*.15)+.43*cos(n*.45+e*.43)
        shelf=max(shelf,sea+d*.19+min(0,d+3)*.33+
            (h-2+.57*cos(n*.52+e*.22)+.38*sin(e*.75))*smooth(2,b*.93,d))
    # Keep the existing offshore outcrops on submerged rock shelves.
    for x,y,r in [(18,407,15),(34,423,9),(-12,410,7),(-267,373,15),(-253,368,9),(267,375,18)]:
        shelf=max(shelf,sea-1.04-.67*max(0,hypot(n-x,e-y)-r))
    return shelf

def carve():
    name='Swimming'
    land.modify()
    if not any(str(l.get_layer_name())==name for l in land.get_edit_layers()):
        assert land.create_edit_layer(name)
    else:subsystem.set_heightmap_data(land,name,[0.]*(1021*1021))
    original=list(subsystem.get_heightmap_data(land,''))
    change=[0.]*len(original)
    for e in range(source,511):
        mid,w,stage,_=rows[e]
        for n in (range(-510,511) if e>=285 else range(round(mid-w)-2,round(mid+w)+3)):
            i=idx(n,e)
            z=original[i]/100
            if z>=stage and e<350:continue
            base=z
            if e<381 and w>.5:
                # A deeper outer bend with a gently shelving gravel beach on the inside.
                side=(n-mid)/w
                if abs(side)<1:
                    outer=side*.19*sin(.069*e)
                    center=3.45+.49*sin(.07*e)+.35*cos(e*.14)+2.5*bell(e+239,10)+2*bell(e-256,28)
                    depth=center*max(0,1-side**2)**1.37*(1+outer)
                    z=min(z,stage-depth)
            if e>=285:
                k=e-shore(n)
                if k>0:
                    ripple=.44*sin(.16*n+.15*e)+.27*sin(.32*n-.16*e)+.17*cos(.45*n+.46*e)
                    z=min(z,sea-k*.097-(7+ripple)*smooth(4,38,k)+2.5*smooth(38,95,k))
                    z=max(z,sea-10.7+ripple)
                if e>348:z=max(z,shoal(n,e))
            change[i]=100*(z-base)
    subsystem.set_heightmap_data(land,name,change)
    return list(subsystem.get_heightmap_data(land,'')),original

def grass():
    # Clusters of arching strap leaves. Different densities above and below water.
    verts=[];normals=[];cols=[];tri=[];uv=[]
    for j in range(78):
        yaw=rng.uniform(-m.pi,m.pi)
        a,b=cos(yaw),sin(yaw)
        h=rng.uniform(21,83)
        w=rng.uniform(1.6,4.6)
        c=rng.uniform(.042,.23)
        n,e=rng.uniform(-51,51),rng.uniform(-51,51)
        for k in range(6):
            t=k/5
            size=w*(1-.94*t*t)
            for s in (-1,1):
                reach=(t*.24+t*t*.57)*h
                verts.append(V(n+reach*a+b*size*s,e+reach*b-a*size*s,h*(t-.36*t*t*t)-4))
                normals.append(V(*unit((a*.45,b*.45,1))))
                cols.append(u.LinearColor(c*(.17+.54*t),c*(.43+.75*t),c*(.1+.08*t),1))
                uv.append(u.Vector2D(t,s))
            if k:
                i=len(verts)-4
                for x,y,z in [(i,i+2,i+1),(i+1,i+2,i+3)]:
                    tri.append(u.IntVector(x,y,z))
    return surface('SM_SaltGrass','M_SaltGrass',verts,normals,tri,uv,cols)

def dress():
    rand=rng.uniform
    pick=rng.choice
    refs={f.split('.')[-1][3:]:f for f in lib.list_assets('/Game/RuralAustralia',True) if '/SM_' in f}
    loaded={'SaltGrass':grass()}
    count=0
    def add(key,n,e,z,s,solid=False,squat=1.):
        nonlocal count
        count+=1
        if key not in loaded:loaded[key]=u.load_asset(refs[key])
        a=editor.spawn_actor_from_class(u.StaticMeshActor,V(n*100,e*100,z*100))
        a.set_actor_label('Littoral '+key+' '+str(count))
        c=a.static_mesh_component
        c.set_editor_property('static_mesh',loaded[key])
        if not solid:
            c.set_collision_profile_name('NoCollision')
            a.set_actor_enable_collision(False)
        a.set_actor_rotation(u.Rotator(0,0,rand(-180,180)),False)
        a.set_actor_scale3d(V(s,s,s*squat))
    for x,y,a,b,h in islands:
        trunks=[]
        for i in range(round(a*b*.16)):
            n,e=round(rand(x-a,x+a)),round(rand(y-b,y+b))
            z=bed[idx(n,e)]/100
            if z<.22 or any(hypot(n-j,e-k)<3.7 for j,k in trunks):continue
            trunks.append((n,e))
            add(pick(['Tree_M_01','Tree_M_03','Tree_S_01','Tree_M_04']),n,e,z-.41,rand(.48,1.02),True)
        for i in range(round(a*b*.89)):
            n,e=round(rand(x-a-2,x+a+2)),round(rand(y-b-3,y+b+3))
            z=bed[idx(n,e)]/100
            if z>-.82:
                if i%7==2:add(pick(['GrassTree_01','GrassTree_02','GrassTree_03']),n,e,z-.16,rand(.35,.8))
                else:add('SaltGrass',n,e,z-.14,rand(.87,2.1),squat=rand(.74,1.22))
            elif e>=y and i%3==0:
                s=rand(.65,3.8)
                add(pick(['Rock_M_01','Rock_M_03']),n,e,z-.31*s,s,s>1.3,1.1)
        log('Island',x,y,'trees',len(trunks))
    # Schools have cover along the drop-off, with clear sand between the beds.
    for i in range(133):
        if i<78:
            n=rand(-139,171)
            e=shore(n)+rand(10,57)
        else:
            e=rand(-230,262)
            n,w,z,_=station(e)
            n+=pick([-1,1])*w*rand(.27,.75)
        for j in range(7):
            x,y=round(n+rand(-3,3)),round(e+rand(-3,3))
            z=bed[idx(x,y)]*.01
            depth=rows[y][2]-z
            if depth<1.6:continue
            if j<2:
                s=rand(.4,min(2.35,depth*.7))
                add(pick(['Rock_M_02','Rock_M_03','Rock_M_01']),x,y,z-.32*s,s,s>1.3)
            else:add('SaltGrass',x,y,z-.19,rand(.8,1.9),squat=rand(1.5,2.75))
    log('Placed',count)

def export():
    # The runtime samples the same knots as the one-metre survey. No asset reads on tick.
    out=['// Generated from catchment_plan.py by swimming.py. Metres east and value.']
    for name,pairs in [('Centre',path),('Width',breadth),('Stage',profile)]:
        out.append('static constexpr FKnot '+name+'[] = {')
        for k in range(0,len(pairs),6):out.append('    '+''.join('{%s,%s},'%(x,y) for x,y in pairs[k:k+6]))
        out.append('};')
    f=project/'Plugins/RuralExplorer/Source/RuralExplorer/Private/WaterSurvey.inl'
    f.write_text('\n'.join(out)+'\n',encoding='utf-8')

world=maps.load_map(level)
land,=u.GameplayStatics.get_all_actors_of_class(world,u.Landscape)
subsystem=u.get_editor_subsystem(u.LandscapeEditorSubsystem)
allactors=u.GameplayStatics.get_all_actors_of_class(world,u.Actor)
replace=[a for a in allactors if a.get_actor_label().startswith('Littoral ')]
if replace:editor.destroy_actors(replace)
assert lib.does_asset_exist('/Game/PostOffice/M_SaltGrass')
bed,old=carve()
# Settle existing bank rocks onto the excavated bed on first application.
if not replace:
    for a in allactors:
        if not a.get_actor_label().startswith('Catchment Rock_'):continue
        p=a.get_actor_location()
        i=idx(p.x/100,p.y/100)
        offset=bed[i]-old[i]
        if offset<-7 and a.get_actor_scale3d().x<4:
            a.modify()
            a.set_actor_location(p+V(0,0,offset),False,False)
for a in u.GameplayStatics.get_all_actors_of_class(world,u.TargetPoint):
    if a.actor_has_tag('Catchment8'):
        a.modify()
        a.set_actor_rotation(u.Rotator(0,-3,110),False)
bridge()
foreshore.apply(land)
rng.seed(1866)
dress()
from water_collision import clear_surface
clear_surface(world)
export()
assert maps.save_packages([world.get_outer()],False)
log('Saved shelf',min(bed),max(bed))
