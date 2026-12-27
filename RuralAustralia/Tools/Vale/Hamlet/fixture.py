"""Editor-only study, separate from the playable map. Regenerate and reopen."""
import json
from pathlib import Path
import sys
import time
import unreal as u
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import weirfold, workshop, waterfowl
from Hamlet.joinery import Design, DRIFT, ASH, STONE, colour
from Hamlet.workshop import ACTORS, SAVED, log

MAP = "/Game/Vale/Hamlet/Tests/L_WeirfoldStudy"
KINDS = ("mill","farm","keeper","cottage","well","market","cabin","upland","shed","barn")
SITES = [dict(kind=kind,name="Study "+kind,x=(i//3)*56.,y=(i%3)*49.,z=0.,
              yaw=0. if kind=="mill" else (i-4)*6.,variant=kind) for i,kind in enumerate(KINDS)]
MAPS = u.EditorLoadingAndSavingUtils
COLONIES = [dict(name="Study mill race",x=-3.853,y=-7.412,count=3,radius=4.)]


def race(x,y):
    # The marker plane under the mill, 61 cm below the terrace.
    return y+5.624,-.61


def anchor(site, p):
    return u.Vector(*(v*100. for v in weirfold.position(site,p)))


def stage():
    fixture = Design("fixture",201)
    # Neutral trestles for inspection. The lower shelf is the wheel's water datum.
    m = fixture.mesh("StudyPad")
    m.box("paving",0,0,-.331,35.,35.,.662,DRIFT)
    m = fixture.mesh("StudyTailrace")
    m.box("paving",0,5.796,-.72,35.,22.84,1.44,DRIFT)
    m.box("plain",0,-11.782,-1.052,35.,12.25,.884,colour("405e62"))
    writer = workshop.Writer()
    writer.bake_all(fixture)
    for site in SITES:
        a = ACTORS.spawn_actor_from_class(u.StaticMeshActor,anchor(site,(0.,0.,0.)),u.Rotator(0.,0.,site["yaw"]))
        a.set_actor_label("Terrace | "+site["name"])
        mesh = "StudyTailrace" if site["kind"]=="mill" else "StudyPad"
        a.static_mesh_component.set_editor_property("static_mesh",writer.assets[mesh])


def verify(world,sites=None):
    actors = [a for a in ACTORS.get_all_level_actors() if a.actor_has_tag(weirfold.TAG)]
    normal_study=sites is None
    if not normal_study:
        scope={weirfold.site_tag(s) for s in sites}
        actors=[a for a in actors if any(a.actor_has_tag(t) for t in scope)]
    assets, result = {}, {}
    for site in weirfold.validate(SITES if normal_study else sites):
        group = [a for a in actors if a.actor_has_tag(weirfold.site_tag(site))]
        plan = weirfold.design(site["variant"])
        expected = len(list(weirfold.parts(site,plan)))+len(weirfold.lamps(site,plan))
        if len(group) != expected:
            raise RuntimeError(f"{site['name']} has {len(group)} actors, expected {expected}")
        record = {"actors":len(group),"triangles":0,"materials":0}
        for a in group:
            if a.actor_has_tag("Vale.Lamp"):
                c = a.get_component_by_class(u.PointLightComponent)
                assert c.get_editor_property("mobility")==u.ComponentMobility.MOVABLE
                assert not c.get_editor_property("visible")
                continue
            comp = a.static_mesh_component
            if a.actor_has_tag("Vale.Wheel"):
                assert comp.get_editor_property("mobility")==u.ComponentMobility.MOVABLE
                p = a.get_actor_location()
                expected = weirfold.millwright.axle(site.get("water",-.61))
                delta = p-anchor(site,expected)
                assert abs(delta.x)+abs(delta.y)+abs(delta.z)<.1, p
            if a.get_actor_scale3d().y != weirfold.millwright.hand(site):
                raise RuntimeError(f"Incorrect hand on {a.get_actor_label()}")
            asset = comp.get_editor_property("static_mesh")
            name = asset.get_name()
            if name not in assets:
                slots = asset.get_editor_property("static_materials")
                actual = asset.get_num_sections(0)
                if actual!=len(slots) or not all(s.material_interface for s in slots):
                    raise ValueError(f"{name} has {actual} sections and {len(slots)} slots")
                assets[name] = dict(triangles=asset.get_num_triangles(0),materials=actual,
                                    nanite=asset.has_valid_nanite_data())
            for key in ("triangles","materials"):
                record[key] += assets[name][key]

        def trace(a,b):
            return u.SystemLibrary.capsule_trace_single_by_profile(
                world,anchor(site,a),anchor(site,b),40.,94.,"Pawn",False,[],u.DrawDebugTrace.NONE,True)

        if site["kind"] in weirfold.dwellings.HOMES:
            x,y = weirfold.FOOTPRINT[site["kind"]]
            for side in (-.18,0.,.18):
                hit = trace((-x-2.27,side,1.35),(.21,side,1.35))
                if hit:
                    v=hit.to_tuple()
                    raise RuntimeError(f"{site['name']} entry blocked at {v[4]} by {v[9].get_actor_label()}")
            floor = trace((0.,0.,1.809),(0.,0.,.931))
            # HitResult.Location is the capsule centre. ImpactPoint is the floor.
            if not floor or abs(floor.to_tuple()[5].z-site["z"]*100.-32.)>4:
                raise RuntimeError(f"Missing floor at {site['name']}")
            # A solid section between the entry and window is a negative control.
            barrier = trace((-x-2.27,1.399,1.35),(-x+1.11,1.399,1.35))
            if not barrier:
                raise RuntimeError(f"Missing wall collision at {site['name']}")
            if site["kind"]=="mill":
                stairs=[]
                for i in range(18):
                    x=2.485-(17.5-i)*.285
                    expected=.32+(3.415-.32)*(i+1)/18
                    point=u.SystemLibrary.line_trace_single_by_profile(
                        world,anchor(site,(x,4.398,expected+.52)),anchor(site,(x,4.398,expected-.41)),
                        "Pawn",False,[],u.DrawDebugTrace.NONE,True)
                    if not point or abs(point.to_tuple()[5].z*.01-site["z"]-expected)>.043:
                        raise RuntimeError(f"Missing tread {i+1}, expected {expected}")
                    stairs.append(round(point.to_tuple()[5].z*.01-site["z"],3))
                for dy in (-.072,0.,.072):
                    blocked=trace((-2.641,4.398+dy,1.687),(2.461,4.398+dy,4.782))
                    if blocked:
                        raise RuntimeError("Mill loft headroom blocked at "+str(blocked.to_tuple()[5]))
                record["loft_treads_m"]=stairs
            record["clear_188cm"] = True
        result[site["kind"] if normal_study else site["name"]] = record
    assert len(actors)==sum(v["actors"] for v in result.values())
    if not normal_study:
        return dict(sites=result,meshes=assets,actor_count=len(actors))
    birds = [a for a in ACTORS.get_all_level_actors() if a.actor_has_tag(waterfowl.TAG)]
    if len(birds)!=3:
        raise RuntimeError(f"Expected three mallards after reload. Found {len(birds)}")
    for a in birds:
        p = a.get_actor_location()
        assert p.y<-690. and abs(p.z+61.)<.1
        assert not a.get_actor_enable_collision()
        asset = a.static_mesh_component.get_editor_property("static_mesh")
        assert asset.get_num_sections(0)==2
        assert not asset.has_valid_nanite_data()
    return dict(sites=result,meshes=assets,actor_count=len(actors),birds=len(birds))


def bridge(world):
    """Validate a repeated install entirely in memory with the actual arch."""
    from Hamlet import lightworks
    base = ACTORS.spawn_actor_from_class(u.StaticMeshActor,u.Vector(3800.,-60.,958.),u.Rotator())
    base.static_mesh_component.set_editor_property("static_mesh",workshop.load(workshop.mesh_path("Crossing_Bell")))
    base.set_editor_property("tags",[lightworks.BRIDGE])
    lightworks.place(world)
    lamps = lightworks.place(world)
    lightworks.verify(world)
    return base,lamps


def main():
    before = time.monotonic()
    command = u.SystemLibrary.get_command_line().lower().split()
    SAVED.mkdir(exist_ok=True,parents=True)
    if "-hamletreuse" in command:
        from Hamlet import lower_weir
        world,plan = lower_weir.demonstrate()
        if "-hamletlights" in command:
            bridge(world)
        return world,plan
    if "-hamletupgrade" in command:
        from Hamlet import upgrade
        upgrade.apply()
    if "-hamletread" not in command:
        workshop.backup(MAP)
        world = MAPS.new_blank_map(False)
        stage()
        weirfold.build(world,SITES,refresh="-hamletrefresh" in command,
                       refresh_materials="-hamletmaterials" in command)
        waterfowl.place(world,race,COLONIES,refresh="-hamletrefresh" in command or "-hamletbirds" in command,
                        refresh_materials="-hamletmaterials" in command or "-hamletbirds" in command)
        if "-hamletrepeat" in command:
            # Exercise a single-house edit with a changed occupancy and sash set.
            changed=dict(SITES[1],occupied=False,shutters="Bare")
            dry=weirfold.build(world,[changed])
            assert not any(a.actor_has_tag("Vale.Lamp") for a in dry)
            assert all("Laundry" not in a.get_actor_label() for a in dry)
            assert any("Casement_Bare" in a.get_actor_label() for a in dry)
            weirfold.build(world,SITES)
            waterfowl.place(world,race,COLONIES)
        if not MAPS.save_map(world,MAP):
            raise RuntimeError(f"Could not save {MAP}")
    if not MAPS.load_map(MAP):
        raise RuntimeError(f"Could not reopen {MAP}")
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    result = verify(world)
    if "-hamletdress" in command or "-hamletdressbake" in command:
        from Hamlet import dressing
        if "-hamletdressbake" in command:
            dressing.assets(dressing.MAKERS)
        weirfold.dress(world,SITES,existing_only=True)
        target=dict(SITES[1],dress=False)
        assert not weirfold.dress(world,[target],existing_only=True)
        dressing.verify(world,[target])
        weirfold.dress(world,[SITES[1]],existing_only=True)
        result["details"]=dressing.verify(world,SITES)
    if "-hamletlights" in command:
        bridge(world)
    if "-hamletreadback" in command:
        from Hamlet import check_api
        check_api.main()
    if "-hamletfitread" in command:
        from Hamlet import fitting, outfits
        for key in outfits.LOOKS:
            fitting.fitting(world,key,None)
    (SAVED/"Inspection.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    log(f"Fixture PASS {result['actor_count']} actors, {len(result['meshes'])} meshes. {time.monotonic()-before:.2f} seconds.")


if __name__=="__main__":
    main()
