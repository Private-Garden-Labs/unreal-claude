"""Move a single Low Water station on a saved, editor-only copy of Aster Vale.

Both landscapes have the same seed. The test fingerprints every geographic tile
and Electric Dreams composition, checks the authored places, reopens the copy,
then compares the saved local edit with a fresh regional bake in memory. The
cooked map and its PCG authoring assets remain separate from this study.
"""
from pathlib import Path
import hashlib
import json
import sys
import time
sys.dont_write_bytecode=True
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import MAPS, PROJECT, SAVED, M, load, new, save, backup, log
from assemble import actors, GRID, landscape, retire
from Biomes import vale_biomes as vb
from Biomes.Dreams import palette as ed
from Biomes.Flight import insects
from Biomes.woodland import greywood
from Water import vale_water as water
from landform import Terrain
import acoustics, basin, outcrops, reach, shingle, strata, survey_maps, surfaces

FOLDER="/Game/Vale/Studies/"
LEVEL=FOLDER+"L_LowWaterStudy"
SCOPE="LowWaterStudy"


def hash_assets():
    root=PROJECT/"Content"/"Vale"
    files=list((root/"Regions").glob("*.umap"))
    for folder in ("Biomes/Aster","Materials","Headwaters","Travel","Sound"):
        files.extend((root/folder).rglob("*.uasset"))
    def digest(path):
        with path.open("rb") as f:
            return hashlib.file_digest(f,"sha256").hexdigest()
    return {str(p.relative_to(root)):digest(p) for p in sorted(files)}


def material(t):
    info=survey_maps.materials(t,"T_LowWaterFloor")
    floor=surfaces.import_grid(info,FOLDER)
    mi,_=new(FOLDER+"MI_LowWater",u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew,refresh=True)
    M.set_material_instance_parent(mi,load("/Game/Vale/Materials/MI_AsterGround"))
    assert M.set_material_instance_texture_parameter_value(mi,"Regional ground",floor)
    M.update_material_instance(mi)
    return save(mi)


def input_change():
    plan=basin.hydrology()
    low,=[s for s in plan["rivers"] if s["name"]=="Low Water"]
    old=low["points"][4]
    assert old[:2]==(-354,46),old
    low["points"][4]=after=(old[0],old[1]+16.,*old[2:])
    return plan,old,after


def build():
    if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
        raise ValueError("This pass needs -Render for Landscape merge and PCG textures")
    started=time.monotonic()
    report=dict(level=LEVEL,seed=basin.SEED)
    before=hash_assets()
    assert "Regions/L_AsterVale.umap" in {p.replace(chr(92),"/") for p in before}
    backup(basin.LEVEL)
    backup(LEVEL)
    world=MAPS.load_map(basin.LEVEL)
    assert world and MAPS.save_map(world,LEVEL)
    world=MAPS.load_map(LEVEL)
    assert world and world.get_path_name().partition(".")[0]==LEVEL
    assert hash_assets()==before
    start=water.read_field(basin.REGION,spacing=1.)
    land,=actors(world,u.Landscape)
    old_height=GRID.get_heightmap_data(land,"")
    plan,old,new_knots=input_change()
    water.build(**plan)
    field=water.read_field(basin.REGION,spacing=1.)
    t=Terrain(field)
    assert not t.report()["dry"]
    change=reach.Change(world,t,start,old_height)
    assert 0<len(change.selected)<len(change.tiles)
    checks=[]
    for point in (old,new_knots):
        x,y=point[:2]
        was=start(x,y)[0]
        now=field(x,y)[0]
        assert was*now<0.,(was,now)
        checks.append(dict(xy_m=(x,y),prior_bank_m=was,revised_bank_m=now))
    report.update(before_station=old,after_station=new_knots,checks=checks,
                  affected=change.bounds,selected=sorted(change.selected),footprint=change.elevation)
    mi=material(t)
    landscape(world,t,mi)
    from Water import riffles,talus,wrack,springs
    riffles.place(world,t,bounds=change.bounds)
    springs.install(world,t,names=())
    outcrops.compose(world,t,change=change)
    retire(world,"Gravel","Strata","Audio")
    strata.groups(world,strata.placements(t))
    strata.groups(world,talus.placements(t),name="Scarp",visible=420.,water=True)
    strata.groups(world,shingle.placements(t),layer="Gravel",name="Drift",solid=False,visible=78.,shadow=False)
    wrack.install(world,t)
    acoustics.build(t)
    from Biomes.Botany import plumes,yard
    from Biomes import moor,rapids
    region=greywood(t.region(plumes.palette(outcrops.ecosystem())),paths=t.paths,fields=t.parcels.fields,
                    pasture="frayed",hills=True)
    region=rapids.apply(moor.apply(region))
    region.update(asset_scope=SCOPE,windthrow=ed.windthrow(),perch_layout=2)
    regional=vb.bake(world,dict(region,dirty_bounds=change.bounds))
    from Biomes.Botany import pasture
    recruits=pasture.install(world,region)
    edges=yard.install(world,region)
    from Biomes.Botany import turf
    sward=turf.bind(world,region,mi,folder=FOLDER)
    swarm=insects.place(world,region)
    from Biomes.Seasons import foliage
    canopy=foliage.install(world)
    report.update(local_s=regional["seconds"],revised_layers=regional["layers"],graphs=regional["assets"])
    strata.weathering(world)
    assert set(regional["updated"])==change.selected
    assert MAPS.save_map(world,LEVEL)
    world=MAPS.load_map(LEVEL)
    water.verify(**plan)
    report["riffles"]=riffles.inspect(world,t)
    report["springs"]=springs.inspect(world,t)
    if any(a.actor_has_tag("Vale.Generated.Aeration") for a in actors(world)):
        from Water import plume
        report["aeration"]=plume.inspect(world,t,plan["falls"])
    from Headwaters import boarding,jumble
    report["cleft"]=jumble.inspect(world,t)
    report["plankway"]=boarding.inspect(world,t)
    report["wrack"]=wrack.inspect(world,t)
    report["talus"]=talus.inspect(world,t)
    assert canopy==foliage.inspect(world)
    report["canopy"]=canopy
    assert recruits==pasture.inspect(world,region)
    report["regrowth"]=recruits
    assert edges==yard.inspect(world,region)
    report["yard"]=edges
    from Fauna import flightplan
    report["flyways"]=flightplan.inspect(world,t)
    # This reach is downstream of the drowned crossing and its coating.
    # Confirm the existing material assignments remain suitable after the edit.
    from Water import deposits
    report["deposits"]=deposits.inspect(world,t)
    assert field.changed_bounds(water.read_field(basin.REGION,spacing=1.)) is None
    land,=actors(world,u.Landscape)
    assert land.get_editor_property("landscape_material").get_name()=="MI_LowWater"
    report["turf"]=turf.inspect(region,land.get_editor_property("landscape_material"))
    assert report["turf"]==sward
    assert not reach.changes(t.ground,GRID.get_heightmap_data(land,""))["count"]
    inspected=dict(biomes=vb.inspect(world,region),assemblies=ed.inspect(world))
    assert swarm==insects.inspect(world,region)
    report["pollinators"]=swarm
    assert inspected["biomes"]["tiles"]==regional["tiles"]
    change.prove(world,inspected)
    revised=inspected["biomes"]["tiles"]
    differences=reach.before_after(change.tiles,revised)["moved"]
    banks=reach.before_after(change.assemblies,inspected["assemblies"])["moved"]
    assert differences and banks,(differences,banks)
    report.update(changed_tiles=differences,changed_assemblies=banks,protected=len(change.landmarks),
                  composition_count=len(change.assemblies),landmarks=reach.digest(change.landmarks),
                  original_tiles=change.tiles,edited_tiles=revised,old_assemblies=change.assemblies,
                  new_assemblies=inspected["assemblies"])
    # The second pass is in memory only. Hashing the results rather than
    # comparing counts catches different random transforms and stale PCG caches.
    full=vb.bake(world,region)
    assert pasture.install(world,region)==recruits
    assert yard.install(world,region)==edges
    assert turf.measure(world,region,folder=FOLDER)==sward
    assert foliage.install(world)==canopy
    assert full["tiles"]==revised,reach.before_after(revised,full["tiles"])
    assert reach.landmarks(world)==change.landmarks
    assert before==hash_assets(),"Original region changed"
    report.update(full_s=full["seconds"],all_source_hashes_preserved=len(before),
                  same_local_reload_full=True,elapsed_s=round(time.monotonic()-started,1))
    (SAVED/"LowWaterStudy.json").write_text(json.dumps(report,indent=2,sort_keys=True),encoding="utf-8")
    field.dump(SAVED/"LowWaterField.json")
    log(f"Study passed. Changed tiles {differences}, changed assemblies {banks}, "
        f"{len(change.landmarks)} fixed anchors. {report['elapsed_s']} s")


if __name__=="__main__":
    build()
