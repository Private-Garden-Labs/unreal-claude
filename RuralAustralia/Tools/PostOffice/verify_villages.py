"""Run with -AllowCommandletRendering for static mesh sweeps after rebuilding the villages."""
import unreal as u
def log(v):u.log('RA_POST '+str(v))
w=u.EditorLoadingAndSavingUtils.load_map('/Game/PostOffice/WattleCreek')
assert w
actors=u.GameplayStatics.get_all_actors_of_class(w,u.Actor)
labels=[a.get_actor_label() for a in actors if a.get_actor_label().startswith('WC ')]
assert len(labels)==len(set(labels))
p,=u.GameplayStatics.get_all_actors_of_class(w,u.PlayerStart)
assert p.get_actor_location()==u.Vector(15260,-4771,143)
log((len(labels),'unique actors'))
for a in actors:
    if not a.get_actor_label().startswith(('WC US ','WC EU ')) or not isinstance(a,u.StaticMeshActor):continue
    c=a.static_mesh_component
    if c.static_mesh.get_name().startswith(('SM_US_','SM_EU_')):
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
    log((code,loc,trace(at(0,-6700),at(0,-500))))
    for s,y in [(0,2170)]+[(s,y) for y in (-1240,0,1240) for s in (-1,1)]:
        def entry(off,z=107):return at(s*(1030+off),y+(0 if s else off),z)
        hit=trace(entry(-510),entry(520))
        floor=trace(entry(268,144),entry(268,-40))
        log((s,y,hit,floor))
        if hit or not floor or not floor[1].startswith('WC '+code+' wood_floor'):errors.append((code,s,y,hit,floor))
    assert not trace(at(0,-2050),at(0,-500))
    for sign in (-1,1):
        block=trace(at(sign*418,-1660),at(sign*418,1675))
        if block:errors.append((code,sign,'street',block))
assert not errors,errors
log('14 doorways and floors verified')
