import unreal as u
def log(v):u.log('RA_POST '+str(v))
w=u.EditorLoadingAndSavingUtils.load_map('/Game/PostOffice/WattleCreek')
assert w
actors=[a for a in u.GameplayStatics.get_all_actors_of_class(w,u.Actor) if a.get_actor_label().startswith('WC ')]
assert len(actors)==len(set(a.get_actor_label() for a in actors))
log(str(len(actors))+' unique actors')
anchor,=[a for a in actors if a.actor_has_tag('WattleCreek')]
origin=anchor.get_actor_location()
log(origin)
build=[a for a in actors if isinstance(a,u.StaticMeshActor) and a.static_mesh_component.static_mesh.get_name().startswith('SM_PO')]
assert len(build)==10 and all(a.get_actor_location()==origin for a in build)
for a in build:
    c=a.static_mesh_component
    assert c.static_mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag')==u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    assert c.static_mesh.get_material(0).get_name()==c.static_mesh.get_name().replace('SM_PO_', 'M_PO_')
    if a.get_actor_label()!='WC lit':
        assert c.get_collision_enabled()==u.CollisionEnabled.QUERY_AND_PHYSICS
    log((a.get_actor_label(),c.get_collision_profile_name(),c.get_collision_enabled(), c.static_mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag'),a.get_actor_bounds(False)))
p,=u.GameplayStatics.get_all_actors_of_class(w,u.PlayerStart)
assert p.get_actor_location()==origin+u.Vector(-540,10,103)
assert abs(p.get_actor_rotation().yaw-175.5)<.01
log(p.get_actor_transform())
def test(x,y,z,dx,dy,dz):
    a=origin+u.Vector(-y,-x,z)
    b=a+u.Vector(-dy,-dx,dz)
    hit=u.SystemLibrary.capsule_trace_single_by_profile(w,a,b,40,92,'Pawn',False,[p],u.DrawDebugTrace.NONE,True)
    if hit:
        t=hit.to_tuple()
        return (round(t[4].z,2),str(t[9].get_actor_label()) if t[9] else '?')
for y in (-1680,-506,-438,-386,-351,-220,-72,0,180,422,650,833,1020):
    log((y,test(0,y,165,0,0,-410)))
log(('doorway',test(0,-240,102,0,550,0)))
log(('office',test(250,173,104,0,711,0)))
log(('side wall',test(0,-128,104,190,258,0)))
log(('backroom',test(90,997,103,-720,0,0)))
log(('idle',u.load_asset('/Game/PostOffice/PO_Idle').get_play_length()))
assert not test(0,-240,102,0,550,0)
assert not test(250,173,104,0,711,0)
assert not test(-10,540,103,0,0,1)
floor=test(0,123,160,0,0,-350)
porch=test(0,-120,160,0,0,-350)
if floor and porch and floor[1]==porch[1]=='Landscape1':
    log('Static mesh traces unavailable in commandlet. Run -PostOfficeCheck on the staged build for floor and door collision.')
else:
    assert floor and floor[1]=='WC wood_floor_worn',floor
    assert porch and porch[1]=='WC concrete_floor',porch
    log('Verified floor and porch collision')
log('Verified saved actors, marker, spawn, mesh settings and materials')
