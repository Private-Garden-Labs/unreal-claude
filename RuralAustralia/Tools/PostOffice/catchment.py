"""Sculpt the catchment once into the backed-up district. -Redress rebuilds only our own scenery.
Run current.py before this script. Re-run atlas_survey.py, atlas.mjs and atlas_import.py afterwards.
"""
import sys, unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from river_mesh import *
from district_plan import level
from spray import spray
def report(*a):u.log('RA_WATER '+' '.join(str(x) for x in a))
def index(n,e):return round(n)+510+(round(e)+510)*1021
def earthworks():
    old=list(sub.get_heightmap_data(land,layer))
    h=old[:]
    paint={}
    for e in range(-510,511):
        for n in range(-510,511 if e>=242 else 5):
            i=index(n,e)
            z,rock,sand=grade(n,e,old[i]*.01)
            h[i]=z*100
            if max(rock,sand)>.005:paint[i]=(rock,sand)
    for k,(n,e,*_) in stops.items():
        if k==6:continue
        z=h[index(n,e)]
        for x in range(n-5,n+6):
            for y in range(e-5,e+6):
                i=index(x,y)
                h[i]=mix(h[i],z,smooth(4.5,1.8,hypot(x-n,y-e)))
    report('Bed and ridges',min(h),max(h),len(paint))
    land.modify()
    sub.set_heightmap_data(land,layer,h)
    layers=[(nm,list(sub.get_weightmap_data(land,layer,nm))) for nm in land.get_target_layer_names()]
    for nm,buf in layers:
        kind=str(nm).split('_')[-1]
        for i,(rock,sand) in paint.items():
            a=max(rock,sand)
            stone=(1-sand)*.69
            weight={'Stones':stone,'Gravel':.9-stone,'Dirt':.1}.get(kind,0.)
            buf[i]=mix(buf[i],weight,a)
        sub.set_weightmap_data(land,layer,nm,buf)
    disks=[V(-23800,-32200,24900),V(-30400,-400,2650)]
    disks.extend(V(n*100,(shore(n)+63)*100,10800) for n in range(-510,511,26))
    for e in range(source,365,6):
        n,w,_,rise=rows[e]
        disks.append(V(n*100,e*100,(w+16+42*rise)*100))
    report('Cleared',u.RuralSite.clear_ground(world,disks),'instances')
    # Remove the old distant tree curtain from the new sea, and terminate fence lines
    # at stable ground. Original splines are never rebuilt on a dressing-only pass.
    for a in actors:
        label=a.get_actor_label()
        if label=='SM_Horizon_01':
            a.modify()
            a.set_actor_location(a.get_actor_location()-V(0,0,1800),False,False)
        if label not in ('Spline_Fence','Spline_Fence5','Spline_Fence6'):continue
        a.modify()
        s,=a.get_components_by_class(u.SplineComponent)
        s.modify()
        for i in reversed(range(s.get_number_of_spline_points())):
            p=s.get_location_at_spline_point(i,u.SplineCoordinateSpace.WORLD)
            if ((label=='Spline_Fence' and p.x<-28200) or
                (label=='Spline_Fence5' and p.x<-22100) or
                (label=='Spline_Fence6' and p.y>30000)):
                s.remove_spline_point(i,False)
        s.update_spline()
        s.set_editor_property('spline_has_been_edited',True)
        u.RuralSite.refresh_fence(a)

def ground(n,e):
    x,y=m.floor(n),m.floor(e)
    def row(j):return mix(heights[index(x,j)],heights[index(x+1,j)],n-x)
    return mix(row(y),row(y+1),e-y)/100

prefix='Catchment '
def setpiece(asset,n,e,z,name,yaw=0,scale=(1,1,1),solid=True):
    a=editor.spawn_actor_from_class(u.StaticMeshActor,V(n*100,e*100,z*100))
    a.set_actor_label(prefix+name)
    c=a.static_mesh_component
    c.set_editor_property('static_mesh',asset)
    a.set_actor_rotation(u.Rotator(0,0,yaw),False)
    a.set_actor_scale3d(V(*scale))
    if not solid:
        c.set_collision_profile_name('NoCollision')
        a.set_actor_enable_collision(False)
    return c

def plant():
    rng.seed(17051)
    refs={f.split('.')[-1][3:]:f for f in lib.list_assets('/Game/RuralAustralia',True) if '/SM_' in f}
    loaded={}
    seq=0
    def add(key,n,e,scale,yaw,sink=.05,tall=1,solid=True,base=None):
        nonlocal seq
        if key not in loaded:loaded[key]=u.load_asset(refs[key])
        seq+=1
        z=ground(n,e) if base==None else base
        setpiece(loaded[key],n,e,z-sink,key+' '+str(seq),yaw,(scale,scale,scale*tall),solid)
    rand=rng.uniform
    pick=rng.choice
    def clear(n,e,space):
        if abs(n+304)<36 and abs(e+5)<8+space:return False
        return all(hypot(n-x,e-y)>space+4.4 for x,y,*_ in stops.values())
    # Buttresses of Mt Tallow, the two shoulders of Split Rock and three offshore stacks.
    for n,e,z,s,yaw in [
        (-267,-376,88,1.46,62),(-250,-389,76,1.26,101),(-294,-355,72,1.45,-26),
        (-215,-369,67,.79,105),(-238,-349,59,.86,23),(-180,-315,60,1.17,-19),
        (-169,-291,48,.94,-56),(-289,-279,47,1.1,150),(-310,-218,29,1.37,63),
        (-254,-262,29,.92,15),(-215,-262,27,1.11,158),(-260,-236,21,.75,-22),
        (-197,-212,16,1.02,172),(-256,-185,15,.62,30)]:
        add(pick(['Cliff_L_01_A','Cliff_L_01_B']),n,e,s,yaw,0,base=z)
    for n,e,yaw,s,z,t in [
        (-243,-255,14,.74,32,3.55),(-225,-255,-14,.77,32,3.23),
        (-244,-249,-7,.74,30,2.1),(-221,-251,13,.85,30,2.8),
        (-220,-353,86,.57,67,1.18),(-220,-351,95,.36,68,1.18)]:
        add('Cliff_M_02_C',n,e,s,yaw,0,t,base=z)
    # Solid wave-cut outcrops. The big cliff meshes are open at the back and
    # belong against a hillside, so the offshore stacks use closed boulders.
    for n,e,s in [(18,407,12),(34,423,7),(-12,410,5),(-267,373,11),(-253,368,6),(267,375,14)]:
        add('Rock_M_02',n,e,s,rand(0,360),s*.39,1.69,base=sea)
        for i in range(12):
            f=s*rand(.12,.79)
            add(pick(['Rock_M_02','Rock_M_03']),n+rand(-s,s),e+rand(-s,s),f,rand(0,360),f*.36,rand(.63,1.7),base=sea)
    for i in range(50):
        x,y=rand(-258,-208),rand(-367,-347)
        s=rand(1.3,6.1)
        add('Rock_M_02',x,y,s,rand(0,360),s*.65,rand(1.18,1.92))
    for n,e,s in [(-230,-342,.84),(-220,-359,.83),(-210,-344,.6),(-224,-327,.9),(-246,-222,.91),
                  (-249,-236,.72),(-209,-247,.8),(-225,-216,.79)]:
        add('Tree_S_01',n,e,s,rand(0,360),.52)
    # Eroded ledges at the flanks, leaving the central sheet clear.
    for n,e,z,s,t in [(-240,-258,56,2,2.7),(-227,-255,49,2.4,2.8),(-241,-252,40,2.3,2.5),(-241,-249,33,2.5,1.85),
                      (-239,-247,33,1.7,1.28),(-232,-246,32.8,1.57,1.32),(-229,-248,32,2.4,1.5)]:
        add('Rock_M_02',n,e,s,rand(0,360),0,t,base=z)
    # Alluvial boulder fans, intermittent river gums and clumps of grass trees.
    for i in range(590):
        e=rand(-347,320)
        mid,w,_,rise=station(e)
        along=rand(-2.4,6.6)
        n=mid+pick([-1,1])*(w+along)
        if e>140 and rand(0,1)<.64:continue
        s=rand(.15,1.08+rise*1.52)
        if not clear(n,e,s*1.6) or -257<e<-251:continue
        add(pick(['Rock_M_01','Rock_M_02','Rock_M_03','Rock_S_02']),n,e,s,rand(0,360),s*rand(.12,.43),rand(.75,1.38),s>.58)
    for i in range(530):
        e=rand(-340,293)
        mid,w,_,rise=station(e)
        n=mid+pick([-1,1])*(w+rand(2,14+rise*20))
        if not clear(n,e,1.2) or -265<e<-226:continue
        if i%3==0:
            add(pick(['Tree_M_01','Tree_M_02','Tree_M_03','Tree_S_01']),n,e,rand(.56,1.13),rand(0,360),.34)
        else:
            add(pick(['GrassTree_01','GrassTree_02','GrassTree_03']),n,e,rand(.22,.74),rand(0,360),.12,solid=False)
    for i in range(550):
        n,e=rand(-431,-48),rand(-429,-101)
        mid,w,_,_=station(e)
        if abs(mid-n)<w+21 or not clear(n,e,2) or hypot(n+238,e+322)>230:continue
        z=ground(n,e)
        if z>45 and i%3==0:
            s=rand(1.8,6.8)
            add('Rock_M_02',n,e,s,rand(0,360),s*.8,rand(1.16,1.85))
        elif z<66:add(pick(['Tree_M_04','Tree_M_02','Tree_S_01']),n,e,rand(.5,1.08),rand(0,360),.48)
    for i in range(335):
        n=rand(-417,420)
        near=min(abs(n-a) for a in (-283,-96,37,240,362))
        if -235<n<-126:continue
        e=shore(n)+rand(-15,25) if near<23 else shore(n)-rand(18,39)
        if not clear(n,e,2):continue
        if near<23:
            s=rand(.22,2.6)
            add(pick(['Rock_M_01','Rock_M_02','Rock_M_03']),n,e,s,rand(0,360),s*.28,rand(.75,1.58),s>.63)
        elif i%3==0:add('Tree_S_01',n,e,rand(.52,1.01),rand(0,360),.24)
        else:add('GrassTree_01',n,e,rand(.29,.97),rand(0,360),.08,solid=False)
    for sign in (-1,1):
        for i in range(34):
            y=rand(-258,-247)
            x=-234+sign*rand(10.2,21)
            s=rand(2,5.7)
            z=rand(33,54)
            add('Rock_M_02',x,y,s,rand(0,360),s*.8,rand(1.14,1.78),base=z)
    report('Scenery',seq)

def open_span():
    # The spline also renders a separate road mesh even when its height layer
    # has been cut. Retire only the piece intersecting the span.
    road=[c for c in land.get_components_by_class(u.SplineMeshComponent)
          if c.static_mesh and c.static_mesh.get_name()=='SM_Road_Spline_01']
    for c in road:
        p,r,_=u.SystemLibrary.get_component_bounds(c)
        if abs(p.x+30400)>r.x or abs(p.y+400)>r.y:continue
        c.modify()
        c.set_editor_property('hidden_in_game',True)
        c.set_editor_property('visible',False)
        c.set_cast_shadow(False)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        report('Cleared old road',c.get_name())
    fence,=[a for a in actors if a.get_actor_label()=='Western roadside fence']
    s,=fence.get_components_by_class(u.SplineComponent)
    fence.modify()
    s.modify()
    for i in reversed(range(s.get_number_of_spline_points())):
        if s.get_location_at_spline_point(i,u.SplineCoordinateSpace.WORLD).x<-28600:
            s.remove_spline_point(i,False)
    s.update_spline()
    s.set_editor_property('spline_has_been_edited',True)
    u.RuralSite.refresh_fence(fence)

def lookout():
    # Dry landing cut into the northern bank below the falls.
    name='Split Rock landing'
    if any(str(l.get_layer_name())==name for l in land.get_edit_layers()):return
    n,e=stops[5][:2]
    h=list(sub.get_heightmap_data(land,''))
    shift=[0.]*len(h)
    for x in range(n-4,n+5):
        for y in range(e-4,e+5):
            i=index(x,y)
            shift[i]=(h[index(n,e)]-h[i])*smooth(4,1.9,hypot(x-n,y-e))
    land.modify()
    assert land.create_edit_layer(name)
    sub.set_heightmap_data(land,name,shift)

world=maps.load_map(level)
actors=u.GameplayStatics.get_all_actors_of_class(world,u.Actor)
prior=[a for a in actors if a.get_actor_label().startswith(prefix)]
redress='-Redress' in u.SystemLibrary.get_command_line()
assert bool(prior)==redress,'Use -Redress for an existing catchment'
land,=u.GameplayStatics.get_all_actors_of_class(world,u.Landscape)
sub=u.get_editor_subsystem(u.LandscapeEditorSubsystem)
layer=land.get_edit_layers()[0].get_layer_name()
flow=water()
deck=bridge()
if redress:editor.destroy_actors(prior)
else:
    from bridge_grade import span
    earthworks()
    span(land,sub)
lookout()
heights=list(sub.get_heightmap_data(land,''))
open_span()
setpiece(ranges(ground),0,0,0,'Distant ranges',solid=False).set_cast_shadow(False)
c=setpiece(flow,0,0,0,'River and sea',solid=False)
c.set_cast_shadow(False)
for asset in deck:setpiece(asset,-304,-4,2.45,asset.get_name())
for key,(n,e,x,y,pitch) in stops.items():
    z=2.45 if key==6 else ground(n,e)
    label='Catchment'+str(key)
    a=editor.spawn_actor_from_class(u.TargetPoint,V(n*100,e*100,z*100+110))
    a.set_actor_label(prefix+'Arrival '+str(key))
    a.set_actor_rotation(u.Rotator(0,pitch,m.degrees(m.atan2(y-e,x-n))),False)
    a.set_editor_property('tags',[label])
    report(label,n,e,z)
plant()
spray(setpiece)
assert maps.save_packages([world.get_outer()],False)
report('Saved',level)
