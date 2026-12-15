"""Run with -AllowCommandletRendering for static mesh sweeps after rebuilding the villages."""
import sys, unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from district_plan import *
def log(v):u.log('RA_POST '+str(v))
w=u.EditorLoadingAndSavingUtils.load_map(level)
assert w
actors=u.GameplayStatics.get_all_actors_of_class(w,u.Actor)
labels=[a.get_actor_label() for a in actors if a.get_actor_label().startswith('WC ')]
assert len(labels)==len(set(labels))
p,=u.GameplayStatics.get_all_actors_of_class(w,u.PlayerStart)
assert p.get_actor_location()==u.Vector(500,0,507)
log((len(labels),'unique actors'))
for a in actors:
    if not a.get_actor_label().startswith(('WC ',)) or not isinstance(a,u.StaticMeshActor):continue
    c=a.static_mesh_component
    if c.static_mesh.get_name().startswith(('SM_US_','SM_EU_','SM_PO_','SM_District_')):
        c.static_mesh.get_material(0)
        c.static_mesh.get_editor_property('body_setup')
        bounds=a.get_actor_bounds(False)
        if a.get_actor_label().endswith('wood_floor_worn'):
            log((a.get_actor_transform(),c.get_collision_profile_name(),bounds))
def trace(a,b):
    hit=u.SystemLibrary.capsule_trace_single_by_profile(w,a,b,40,94,'Pawn',False,[p],u.DrawDebugTrace.NONE,True)
    if hit:
        t=hit.to_tuple()
        return (round(t[4].z,1),t[9].get_actor_label() if t[9] else '?')
errors=[]
for region in (-1,1):
    code='EU' if region==1 else 'US'
    center,=[a for a in actors if a.actor_has_tag('Village'+code)]
    loc=center.get_actor_location()
    assert abs(center.get_actor_rotation().yaw+90*region)<.01
    def at(x,y,z=107):return loc+u.Vector(-region*x,region*y,z)
    assert loc==u.Vector(sites[code][0]*100,sites[code][1]*100,sites[code][2])
    doors=[(0,2170)]+[(s,y) for y in (-1240,0,1240) for s in (-1,1)]
    for i,(s,y) in enumerate(doors):
        def entry(off,z=107):return at(s*(1030+off),y+(0 if s else off),z)
        # Space beside the aisle where ToggleAgent places the technician.
        width=120 if i in (3,4,5) else 188
        right=u.Vector(-region,0,0) if not s else u.Vector(0,-region*s,0)
        anchor=entry(436)+right*width
        blocked=trace(anchor,anchor+u.Vector(0,0,3))
        if blocked:errors.append((code,i,'diagnostic space',blocked))
        hit=trace(entry(-510),entry(520))
        floor=trace(entry(268,144),entry(268,-40))
        log((s,y,hit,floor))
        if hit or not floor or not floor[1].startswith('WC '+code+' wood_floor'):errors.append((code,s,y,hit,floor))
    assert not trace(at(0,-2050),at(0,-500))
    for sign in (-1,1):
        block=trace(at(sign*418,-1660),at(sign*418,1675))
        if block:errors.append((code,sign,'street',block))
def ground(x,y):
    return trace(u.Vector(x*100,y*100,2000),u.Vector(x*100,y*100,-1200))
po,=[a for a in actors if a.actor_has_tag('WattleCreek')]
assert po.get_actor_location()==u.Vector(-1700,0,440)
assert trace(u.Vector(-1823,0,610),u.Vector(-1823,0,320))[1]=='WC wood_floor_worn'
assert not trace(u.Vector(-1420,0,548),u.Vector(-2290,0,548))
assert ground(5,0)[1]=='Landscape1'
for route in routes:
    for (x,y,z),(xx,yy,zz) in zip(route,route[1:]):
        a=u.Vector(x*100,y*100,z+124)
        b=u.Vector(xx*100,yy*100,zz+124)
        hit=trace(a,b)
        if hit:errors.append(('route',x,y,hit))
        g=trace(u.Vector(x*100,y*100,z+165),u.Vector(x*100,y*100,z-150))
        log((x,y,z,g))
        if not g or abs(z+94-g[0])>10:errors.append(('ground',x,y,z,g))
log(('errors',errors))
assert not errors,errors
log('14 doorways, floors and diagnostic positions verified')
