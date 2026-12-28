"""Build the Aster Vale region through UE Python, save and inspect it after reload.

-Render is required. Pass -Extra '-ValePass=base' for terrain and settlement only,
'-ValePass=ecology' for a vegetation pass, or '-ValePass=verify' to inspect a save.
The default is a full pass. No vendor map is opened for editing.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys
import time

sys.dont_write_bytecode=True
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import ACTORS, LIB, MAPS, PROJECT, SAVED, V, backup, load, log, metres, place
from Water import vale_water as water
from Water.field import HydroField
from Hamlet import weirfold
from landform import Terrain
import basin
import climate
import crossings
import reach
import surfaces
import survey_maps

LEVEL = basin.LEVEL
GRID = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
CLOCK = time.monotonic()
ARGS = u.SystemLibrary.get_command_line().split()


def timing(phase):
    log(f"{time.monotonic()-CLOCK:.1f}s {phase}")


def actors(world,cls=u.Actor):
    return u.GameplayStatics.get_all_actors_of_class(world,cls)


def retire(world,*groups):
    selected = [a for a in actors(world) if any(a.actor_has_tag("Vale.Generated."+g) for g in groups)]
    for actor in selected:
        assert ACTORS.destroy_actor(actor)
    if selected:
        log(f"Replacing {len(selected)} previous managed actors in {groups}")


def anchors(t):
    place(u.TargetPoint,(t.half,t.half,0.),"Survey corner",folder="Anchors",tags=["Vale.SurveyCorner"])
    for label,x,y,a,b,count in basin.PASTURES:
        assert a>1 and b>1 and 2<=count<=24
        place(u.TargetPoint,(x,y,t.ground(x,y)),label+" grazing",folder="Anchors",
              tags=["Vale.Graze."+label,f"Vale.Range.{round(a*100)}.{round(b*100)}.{count}"])
    routes=defaultdict(set)
    for a,b in basin.links():
        routes[a].add(b)
        routes[b].add(a)
    for n,(name,x,y,yaw,pitch) in enumerate(basin.STOPS,1):
        z=t.ground(x,y)
        assert hypot_grade(t,x,y)<.4 and t.water(x,y)[0]>1.4, name
        place(u.TargetPoint,(x,y,z),"Walk "+str(n)+" "+name,yaw=yaw,pitch=pitch,folder="Anchors",
              tags=[f"Vale.Stop.{n}","Vale.Caption."+name])
        if n==1:
            place(u.PlayerStart,(x,y,z+1.05),"Millrace arrival",yaw=yaw,pitch=pitch,folder="Anchors")
    for n,(x,y,yaw) in enumerate(basin.BIKES,1):
        place(u.TargetPoint,(x,y,t.ground(x,y)),"Bicycle "+str(n),yaw=yaw,folder="Anchors",
              tags=[f"Vale.Bike.{n}"])
    for name,(x,y) in basin.NODES.items():
        tags=["Vale.Node."+name]+["Vale.Link."+node for node in sorted(routes[name])]
        assert routes[name],name
        if name=="Ford":
            tags.append("Vale.Ford")
        z=basin.DECK.get(name,t.ground(x,y))
        place(u.TargetPoint,(x,y,z),"Footpath "+name,folder="Anchors",tags=tags)


def hypot_grade(t,x,y):
    a,b=t.ground.gradient(x,y)
    return (a*a+b*b)**.5


def landscape(world,t,material):
    current=actors(world,u.Landscape)
    if current:
        land,=current
        if not land.actor_has_tag("Vale.Terrain"):
            raise RuntimeError("Unexpected landscape, refusing to replace it")
    else:
        land=GRID.create_landscape(V(0,0,0),u.Rotator(),V(100,100,200),u.IntPoint(8,8),2,63)
        assert land
        land.set_actor_label("Moraine and hanging valley")
        land.set_editor_property("tags",["Vale.Terrain"])
    land.modify()
    land.set_editor_property("landscape_material",material)
    data=[z*100. for z in t.ground.data]
    GRID.set_heightmap_data(land,"Layer",data)
    merged=GRID.get_heightmap_data(land,"")
    assert len(merged)==len(data), (len(merged),len(data))
    delta=max(abs(a-b) for a,b in zip(data,merged))
    timing(f"Merged {len(merged)} terrain samples with max error {delta:.3f} cm")
    assert delta<1.6, (min(merged),max(merged),min(data),max(data))
    return land


def verify(world,t,*,ecology=False):
    items=actors(world)
    water.verify(**basin.hydrology())
    refreshed=water.read_field(basin.REGION,spacing=1.)
    assert refreshed.changed_bounds(t.water) is None
    land,=actors(world,u.Landscape)
    merged=GRID.get_heightmap_data(land,"")
    error=max(abs(a*100.-b) for a,b in zip(t.ground.data,merged))
    assert len(merged)==len(t.ground.data) and error<1.6,error
    assert land.get_editor_property("landscape_material").get_name()=="MI_AsterGround"
    start,=actors(world,u.PlayerStart)
    _,x,y,yaw,pitch=basin.STOPS[0]
    assert (start.get_actor_location()-metres((x,y,t.ground(x,y)+1.05))).length()<1.
    # Each lantern and its light share the crossing's .Works ownership tag.
    # Mounts are unique. lightworks.verify checks the group and its count.
    identities=("Vale.Node.","Vale.Stop.","Vale.Bike.","Vale.Crossing.","ValeDreams.","ValeBiome.",
                "Vale.Bridge.Mount.","Vale.Rock.","Vale.Stock.","Vale.Signal.","Vale.Pack.",
                "ValeFlight.","ValePasture.","ValeYard.","Vale.TowerLight.","Vale.SurveyCorner","Vale.Work.","ValeSuspension.","Vale.Stand.",
                "ValeAquatic.","Vale.Perry.","Vale.Graze.","Vale.Flyway.","ValeRiffle.","Vale.Fold.",
                "ValeSpring.","Vale.Cleft.","Vale.Board.","ValeAeration.","Vale.SeepLight.")
    checks=Counter(str(tag) for actor in items for tag in actor.tags
                   if str(tag).startswith(identities) and not
                   (str(tag).endswith(".Works") and actor.actor_has_tag("Vale.Generated.Lightworks")))
    duplicates={k:v for k,v in checks.items() if v!=1}
    assert not duplicates,duplicates
    for name,count in (("Node",len(basin.NODES)),("Stop",8),("Bike",3),("Crossing",7)):
        assert sum(k.startswith("Vale."+name+".") for k in checks)==count,name
    if any(k.startswith("Vale.Pack.") for k in checks):
        import oldspan
        assert sum(k.startswith("Vale.Pack.") for k in checks)==len(oldspan.layout(t.ground))
        assert "Vale.Signal.Orchard" in checks and "Vale.Signal.Masons" in checks
    if any(a.actor_has_tag("Vale.Generated.Dress") for a in items):
        from Hamlet import dressing
        dressing.verify(world,basin.SITES,t)
    if any(a.actor_has_tag("Vale.Generated.Lightworks") for a in items):
        from Hamlet import lightworks
        lightworks.verify(world)
    if any(a.actor_has_tag("Vale.Generated.Outwork") for a in items):
        from Hamlet import outwork
        outwork.verify(world,t)
    if any(a.actor_has_tag("Vale.Generated.Fold") for a in items):
        from Hamlet import folds
        folds.verify(world,t)
    bad=[]
    for a in items:
        for component in a.get_components_by_class(u.StaticMeshComponent):
            if component.static_mesh is None and isinstance(a,u.StaticMeshActor):
                bad.append(a.get_actor_label())
    assert not bad,bad
    report=dict(level=LEVEL,seed=basin.SEED,seconds=round(time.monotonic()-CLOCK,1),
                actors=len(items),height_error_cm=error,anchors=sorted(checks),terrain=t.report(),
                classes=Counter(a.get_class().get_name() for a in items))
    # Validate that the editor-owned ISM components survived serialisation,
    # including the mesh links, materials and number of elements per group.
    report["detail"]={}
    import treeline
    report["timberline"]=treeline.inspect(items)
    if any(a.actor_has_tag("Vale.DayBounce") for a in items):
        from Hamlet import daylight
        report["window_lights"]=daylight.inspect(world,basin.SITES)
    if any(k.startswith("ValeSuspension.") for k in checks):
        from Water import suspension
        report["suspension"]=suspension.inspect(world,t)
    if any(k.startswith("Vale.Flyway.") for k in checks):
        from Fauna import flightplan
        report["flyways"]=flightplan.inspect(world,t)
    if any(k.startswith("ValePasture.") for k in checks):
        from Biomes.Botany import pasture
        report["regrowth"]=pasture.inspect(world,t.region({}))
    if any(k.startswith("ValeYard.") for k in checks):
        from Biomes.Botany import yard
        report["yard"]=yard.inspect(world,t.region({}))
    if ecology and any(k.startswith("ValeBiome.") for k in checks):
        from Biomes.Seasons import foliage
        report["canopy"]=foliage.inspect(world)
        import quartz
        if any(m.get_path_name().startswith(quartz.DERIVED) for _,_,m,_ in quartz.targets(world)):
            report["fell_stone"]=quartz.apply(world,read=True)
    from Water import talus,wrack
    if any(k.startswith(talus.TAG) for k in checks):
        report["talus"]=talus.inspect(world,t)
    if any(k.startswith(wrack.TAG) for k in checks):
        report["wrack"]=wrack.inspect(world,t)
    if any(k.startswith("Vale.Cleft.") for k in checks):
        from Headwaters import jumble
        report["cleft"]=jumble.inspect(world,t)
    if any(k.startswith("ValeAeration.") for k in checks):
        from Water import plume
        report["aeration"]=plume.inspect(world,t,basin.hydrology()["falls"])
    if "Vale.Board.Span" in checks:
        from Headwaters import boarding
        report["plankway"]=boarding.inspect(world,t)
    if any(a.actor_has_tag("Vale.Audio.Seep") for a in items):
        from Headwaters import echo
        report["echo"]=echo.check()
        assert sum(a.actor_has_tag("Vale.Audio.Seep") for a in items)==3
        assert sum(a.actor_has_tag("Vale.Audio.Jet") for a in items)==4
    if any(k.startswith("ValeRiffle.") for k in checks):
        from Water import riffles
        report["riffles"]=riffles.inspect(world,t,samples=SAVED/"Riffles.samples.json")
    if any(k.startswith("ValeSpring.") for k in checks):
        from Water import springs
        report["springs"]=springs.inspect(world,t,samples=SAVED/"Springs.samples.json")
    if any(k.startswith("Vale.Perry.") for k in checks):
        import presshouse
        report["shallows"]=presshouse.inspect(world,t)
        if any(k.startswith("Vale.Pack.") for k in checks):
            from Water import deposits
            report["deposits"]=deposits.inspect(world,t)
    if any(k.startswith("ValeFlight.") for k in checks):
        from Biomes.Flight import insects
        report["flight"]=insects.inspect(world,t.region({}))
    for a in items:
        for key in a.tags:
            if not str(key).startswith("Vale.Rock."):
                continue
            component,=a.get_components_by_class(u.InstancedStaticMeshComponent)
            assert component.static_mesh and component.get_instance_count()>0
            report["detail"][str(key)[10:]]=component.get_instance_count()
    if ecology:
        from Biomes import vale_biomes as vb
        from Biomes.Dreams import palette as ed
        report.update(biomes=vb.inspect(world,t.region({})),assemblies=ed.inspect(world))
        from Biomes.Botany import turf
        report["turf"]=turf.inspect(t.region({}),land.get_editor_property("landscape_material"))
    (SAVED/"Region.json").write_text(json.dumps(report,indent=1,sort_keys=True))
    timing(f"Verified after reopen {len(items)} actors, {len(checks)} unique markers and stamps")
    return report


def main():
    mode=next((k.partition("=")[2] for k in ARGS if k.startswith("-ValePass=")),"all")
    if mode not in ("all","base","ecology","verify","sound","sites","geology","sky","water","ridge","features",
                    "signals","strata","history","flight","capture","suspension","bed","uplands","riffles","cleft","boarding","plume"):
        raise ValueError(mode)
    if "-nullrhi" in ARGS:
        raise RuntimeError("This pass needs -Render for Landscape merge and PCG textures")
    path=PROJECT/"Content"/(LEVEL.removeprefix("/Game/")+".umap")
    build=mode in ("all","base","features","water")
    if mode not in ("verify","capture"):
        backup(LEVEL)
    world=MAPS.load_map(LEVEL) if path.exists() else MAPS.new_blank_map(False)
    assert world
    if mode=="capture":
        reach.export(basin.hydrology())
        timing("Verified after reopen in read-only mode")
        timing("Pass capture completed")
        return
    start=water.read_field(basin.REGION,spacing=1.) if actors(world,u.WaterZone) else None
    if mode=="water" and (not start or not actors(world,u.Landscape)):
        raise RuntimeError("The initial regional pass needs -ValePass=all")
    if build:
        water.build(**basin.hydrology())
    survey=water.read_field(basin.REGION,spacing=1.)
    timing(f"Read {len(survey.segments)} segments from Epic Water")
    t=Terrain(survey)
    report=t.report()
    (SAVED/"terrain.json").write_text(json.dumps(report,indent=1))
    timing(f"Reconstructed landforms in range {report['range']}, {len(report['dry'])} dry stations")
    if report["dry"]:
        raise RuntimeError(f"Dry river centre at {report['dry'][:4]}")
    if any(abs(h)>22 for p in report["bikes"] for h in p["tyre_cm"]):
        raise RuntimeError(f"Unsafe bike dock on the graded landscape {report['bikes']}")
    delta=None
    if mode=="water":
        land,=actors(world,u.Landscape)
        delta=reach.Change(world,t,start,GRID.get_heightmap_data(land,""))
        if not delta.bounds:
            world=MAPS.load_map(LEVEL)
            delta.prove(world,verify(world,t,ecology=True))
            timing("No hydrology changes, skipped the regional save and PCG generation")
            timing("Pass water completed")
            return
    if build:
        inputs=survey_maps.generate(t)
        material=surfaces.prepare(inputs,refresh="-RefreshSurface" in ARGS)
        landscape(world,t,material)
    if mode in ("all","base","features","sky"):
        retire(world,"Sky")
        climate.collection()
        climate.rainfall()
        climate.sky()
    bounces=None
    if mode in ("all","base","features","sites"):
        retire(world,"Anchors","Crossings")
        anchors(t)
        crossings.build(t,refresh="-RefreshCrossings" in ARGS)
        locals_=weirfold.build(world,basin.SITES,refresh="-RefreshHouses" in ARGS)
        timing(f"Settlement {len(locals_)} actors")
        from Hamlet import daylight
        bounces=daylight.place(world,basin.SITES)
        timing(f"Fitted diffuse light from {len(bounces)} windows")
        if hasattr(weirfold,"birds"):
            weirfold.birds(world,survey,[dict(name="Mill",x=60,y=5,count=3,exclude=[(55.6,5.9,3.35)]),
                                         dict(name="Fen",x=-94,y=95,count=4)],ground=t.ground)
    if mode in ("all","sites","base","features","history"):
        import oldspan
        retire(world,"OldRoad")
        oldspan.install(t,refresh="-RefreshOldRoad" in ARGS)
        from Hamlet import lightworks
        lightworks.place(world)
        details=weirfold.dress(world,basin.SITES,t,refresh="-RefreshDress" in ARGS)
        timing(f"Household details {len(details)}")
        from Hamlet import outwork
        fittings=outwork.place(world,t,refresh="-RefreshWork" in ARGS)
        timing(f"Outdoor work sites {len(fittings)}")
        from Hamlet import folds
        folds.place(world,t,refresh="-RefreshFolds" in ARGS)
    if mode in ("all","features","water","boarding"):
        from Headwaters import boarding
        retire(world,boarding.OWNER)
        boarding.install(world,t,"-RefreshBoards" in ARGS)
    cleft=None
    if mode in ("all","features","water","cleft"):
        from Headwaters import jumble
        retire(world,"Cleft")
        cleft=jumble.install(world,t,"-RefreshCleft" in ARGS,"-RefreshGneiss" in ARGS)
    if mode in ("all","features","water","riffles","cleft"):
        from Water import riffles,springs
        riffles.place(world,t,bounds=delta.bounds if delta else None,refresh="-RefreshRiffles" in ARGS)
        springs.install(world,t)
    if mode=="plume" or (mode in ("all","features","water") and
            ("-WithAeration" in ARGS or any(a.actor_has_tag("Vale.Generated.Aeration") for a in actors(world)))):
        from Water import plume
        plume.install(world,t,basin.hydrology()["falls"],refresh="-RefreshPlume" in ARGS)
    if mode in ("all","features","history","water","suspension"):
        from Water import suspension
        suspension.place(world,t,refresh="-RefreshSuspension" in ARGS)
    if mode in ("all","sites","base","features","signals"):
        import memorials,exchange
        retire(world,"Signals","Stores")
        memorials.build(t,refresh="-RefreshSignals" in ARGS)
        exchange.build(t,refresh="-RefreshStores" in ARGS)
    if mode in ("all","sound","features","water"):
        import acoustics
        retire(world,"Audio")
        acoustics.build(t)
    belt=None
    if mode in ("all","ridge","features","uplands"):
        import ridge,treeline
        retire(world,"Horizon")
        rows=ridge.create(t)
        belt=treeline.install(world,rows,t.seed,refresh="-RefreshTrees" in ARGS)
        del rows
    if mode in ("all","geology","features","water"):
        import outcrops
        if not delta:
            retire(world,"Standards")
            outcrops.standards(t)
        outcrops.compose(world,t,change=delta)
    groups={}
    if mode in ("all","geology","features","water","strata","uplands"):
        import strata,shingle
        retire(world,"Strata","Gravel")
        groups=strata.groups(world,strata.placements(t))
        timing(f"Fitted {sum(groups.values())} rocks along {len(strata.BANDS)} seams")
        from Water import talus,wrack
        groups.update(strata.groups(world,talus.placements(t),name="Scarp",visible=420.,water=True))
        drifts=strata.groups(world,shingle.placements(t),layer="Gravel",name="Drift",solid=False,
                             visible=78.,shadow=False)
        timing(f"Settled {sum(drifts.values())} pebbles in active banks, ruts and drip lines")
        groups.update(drifts)
        groups.update(wrack.install(world,t))
    flora=None
    if mode in ("all","history","features","water","bed","uplands"):
        import presshouse
        retire(world,"Perry")
        flora,beach=presshouse.install(world,t,refresh="-RefreshPress" in ARGS)
        groups.update(beach)
    if mode in ("all","sites","base","history","features","water","bed","uplands"):
        tags={str(tag) for actor in actors(world) for tag in actor.tags}
        if "Vale.Perry.00" in tags and "Vale.Pack.00" in tags:
            from Water import deposits
            deposits.install(world,t)
    recruits=edges=sward=None
    if mode in ("all","ecology","water"):
        import outcrops
        from Biomes import vale_biomes as vb
        from Biomes.Dreams import palette as ed
        from Biomes.woodland import greywood
        from Biomes import moor,rapids
        from Biomes.Botany import plumes,yard
        region=greywood(t.region(plumes.palette(outcrops.ecosystem())),paths=t.paths,fields=t.parcels.fields,
                        pasture="frayed",hills=True)
        region=rapids.apply(moor.apply(region))
        region["windthrow"]=ed.windthrow()
        if delta:
            region["dirty_bounds"]=delta.bounds
        if not delta or delta.selected:
            timing(f"Starting biome generation, edit area {region.get('dirty_bounds')}")
            stamps=vb.bake(world,region)
            timing(f"PCG baked {stamps['instances']} instances")
        from Biomes.Botany import pasture
        recruits=pasture.install(world,region)
        edges=yard.install(world,region)
        from Biomes.Botany import turf
        sward=turf.bind(world,region,load("/Game/Vale/Materials/MI_AsterGround"))
    insects_placed=None
    if mode in ("all","water","history","flight","ecology"):
        from Biomes.Flight import insects
        insects_placed=insects.place(world,dict(t.region({}),perch_layout=2))
        assert len(insects_placed["counts"])==2 and all(insects_placed["counts"].values())
    if mode in ("all","geology","features","water","strata","ecology","bed","uplands"):
        import strata
        strata.weathering(world,refresh="-RefreshStone" in ARGS)
    wings=canopy=None
    if mode in ("all","flight"):
        from Fauna import flightplan
        retire(world,"Flyways")
        wings=flightplan.install(world,t)
    if mode in ("all","water","ecology","geology","features","uplands") and any(
            str(k).startswith("ValeBiome.") for a in actors(world) for k in a.tags):
        from Biomes.Seasons import foliage
        canopy=foliage.install(world)
        timing(f"Seasonal crowns {canopy['families']}")
    if mode!="verify":
        timing("Saving region")
        assert MAPS.save_map(world,LEVEL)
        world=MAPS.load_map(LEVEL)
        assert world
    result=verify(world,t,ecology=mode!="base" or any(
        str(tag).startswith("ValeBiome.") for a in actors(world) for tag in a.tags))
    assert all(result["detail"].get(k)==v for k,v in groups.items()),groups
    if cleft is not None:
        assert result["cleft"]["batches"]==cleft
    if mode in ("all","features","water","boarding"):
        assert result["plankway"]["fungi"]==4
    if belt is not None:
        assert result["timberline"]==belt
    if bounces is not None:
        assert result["window_lights"]==len(bounces)
    if flora is not None:
        assert result["shallows"]==flora
    if wings:
        assert result["flyways"]==wings
    if recruits is not None:
        assert result["regrowth"]==recruits
    if edges is not None:
        assert result["yard"]==edges
    if sward is not None:
        assert result["turf"]==sward
    if canopy:
        assert result["canopy"]==canopy
    if insects_placed:
        assert result["flight"]==insects_placed
    if mode in ("all","ecology"):
        assert result["biomes"]["tiles"]==stamps["tiles"]
    if delta:
        delta.prove(world,result)
    if build or mode in ("ecology","verify"):
        survey.dump(SAVED/"Aster.json")
    import walks
    timing(walks.write(t))
    timing(f"Pass {mode} completed")


if __name__=="__main__":
    main()
