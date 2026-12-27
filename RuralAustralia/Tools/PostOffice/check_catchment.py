"""Reopen and verify the actual saved geometry. Also survey the merged landscape for the map."""
import unreal as u, sys
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
assert '-CatchmentOnly' in u.SystemLibrary.get_command_line()
from atlas_survey import w, land, sub
from catchment_plan import *
from collections import Counter
def log(*a):u.log('RA_WATER '+' '.join(str(x) for x in a))
actors=u.GameplayStatics.get_all_actors_of_class(w,u.Actor)
labels=Counter(a.get_actor_label() for a in actors if a.get_actor_label().startswith('Catchment '))
assert labels['Catchment River and sea']==1 and max(labels.values())==1
for c in land.get_components_by_class(u.SplineMeshComponent):
    p,r,_=u.SystemLibrary.get_component_bounds(c)
    if abs(p.x+30400)<r.x and abs(p.y+400)<r.y:
        log('Old crossing hidden',c.get_editor_property('hidden_in_game'),c.get_collision_enabled())
        assert c.get_editor_property('hidden_in_game')
for a in actors:
    if a.get_actor_label()=='Western roadside fence':
        s,=a.get_components_by_class(u.SplineComponent)
        assert min(s.get_location_at_spline_point(i,u.SplineCoordinateSpace.WORLD).x for i in range(s.get_number_of_spline_points()))>=-28600
for k in stops:
    a,=[a for a in actors if a.actor_has_tag('Catchment'+str(k))]
    p=a.get_actor_location()
    hit=u.SystemLibrary.capsule_trace_single_by_profile(w,p+u.Vector(0,0,100),p-u.Vector(0,0,170),40,94,'Pawn',False,[],u.DrawDebugTrace.NONE,True)
    log(k,p,hit.to_tuple()[9].get_actor_label() if hit and hit.to_tuple()[9] else '-',hit.to_tuple()[4].z if hit else '-')
    if k!=6:assert hit and abs(p.z-hit.to_tuple()[4].z)<29
h=list(sub.get_heightmap_data(land,''))
prev=1000
for e in range(source+1,380):
    n,width,z,_=rows[e]
    assert prev>=z
    prev=z
    bed=h[round(n)+510+(e+510)*1021]/100
    assert bed<z+.014,(e,n,bed,z)
log('Continuous channel',len(labels),'unique labels',max(h)/100,'m')
if any(str(l.get_layer_name())=='Swimming' for l in land.get_edit_layers()):
    for a in actors:
        if a.get_actor_label().startswith(('Catchment River and sea','Catchment Mist ','Littoral SaltGrass ')):
            assert not a.get_actor_enable_collision(),a.get_actor_label()
    placed=[a.get_actor_label() for a in actors if a.get_actor_label().startswith('Littoral ')]
    assert len(placed)>600 and len(placed)==len(set(placed))
    for n,e in [(83,397),(-58,385),(-118,371),(151,377)]:
        assert h[n+510+(e+510)*1021]>0
    for n,e in [(102,370),(-304,-4),(-238,-238),(-253,185)]:
        log('Depth at',n,e,rows[e][2]-h[n+510+(e+510)*1021]*.01)
    log('Islands and seabed checked',len(placed))
