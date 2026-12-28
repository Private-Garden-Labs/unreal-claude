"""Verify an isolated mid/far grass comparison before any production refresh.

-BuildCrowns creates four test meshes and, on a map already using crowns,
four independent reference meshes. -RefreshCrowns updates only those
owner-tagged tests. -RenderCrowns measures coverage at two distances, then
reconstructs the Bell flight camera using real stamped poses. -ProbeTurf
also checks the texture binding on an independent material and output scope.
"""
from collections import defaultdict
from hashlib import sha256
import json
from math import hypot
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Biomes import margins, support, vale_biomes as vb
from Biomes.Botany import author, author_sward, plants, sward, turf
from Biomes.Botany.check_aquatic import camera, capture


ROOT = plants.ROOT+"/Crowns/"
EYE = (-18.5673, -.4224, 14.6387)
FORWARD = (-.501927365, .860667184)


def original_hashes():
    return {path:sha256((support.PROJECT/"Content"/(path[6:]+".uasset")).read_bytes()).hexdigest()
            for path in [sward.path(k) for k in sward.FIELD]+[plants.MATERIAL,"/Game/Vale/Materials/MI_AsterGround"]}


def study(name):
    return ROOT+"SM_Vale_Crown_"+name


def control(name):
    """Keep the original silhouette reproducible after production installation."""
    path = sward.path(name)
    if author_sward.has_crowns(vb._load(path)):
        return ROOT+"SM_Vale_Reference_"+name
    return path


def build(world, flags):
    mat = vb._load(plants.MATERIAL)
    tag = "ValeBowBuffers"
    if {"-BuildCrowns","-RefreshCrowns"} & flags:
        with vb._disabled(world, "Editor.AsyncStaticMeshCompilation"):
            for name in sward.FIELD:
                write = "-RefreshCrowns" in flags or not author.LIB.does_asset_exist(study(name))
                mesh = author.write_specimen(study(name),lambda i:sward.model(name,i,crowns=True),
                                             mat,u.Vector(7.,6.,1.),author_sward.screens(name),
                                             "-RefreshCrowns" in flags)
                if write:
                    author.LIB.set_metadata_tag(mesh,tag,author_sward.crowns_digest(name))
                    author.save(mesh)
                path = control(name)
                if path!=sward.path(name):
                    author.write_specimen(path,lambda i:sward.model(name,i,crowns=False),mat,
                                          u.Vector(7.,6.,1.),author_sward.screens(name),
                                          "-RefreshCrowns" in flags)
    editor = author.editor()
    report = {}
    for name in sward.FIELD:
        original, revised = vb._load(control(name)),vb._load(study(name))
        assert revised.get_num_lods()==3 and editor.has_vertex_colors(revised)
        assert revised.get_material(0)==mat and len(revised.static_materials)==1
        assert not editor.get_simple_collision_count(revised)
        assert all(revised.get_num_sections(i)==1 for i in range(3))
        sizes = list(editor.get_lod_screen_sizes(revised))
        assert sizes==list(editor.get_lod_screen_sizes(original))
        tris = [revised.get_num_triangles(i) for i in range(3)]
        assert tris==[original.get_num_triangles(i) for i in range(3)]
        for mesh in (original,revised):
            assert mesh.get_bounding_box().max.z>31.
        buffers = author_sward.crowns_digest(name)
        if author.LIB.get_metadata_tag(revised,tag)!=buffers:
            raise ValueError(f"Rebuild {name} with -RefreshCrowns to test the current geometry")
        prior = author_sward.shape(original)
        geometry = author_sward.shape(revised)
        assert prior[0]==geometry[0], f"Near geometry changed on {name}"
        assert prior[1]!=geometry[1] and prior[2]!=geometry[2]
        live = vb._load(sward.path(name))
        if author_sward.has_crowns(live):
            assert author_sward.shape(live)==geometry, f"Installed shape differs from study for {name}"
        report[name]=dict(path=study(name),triangles=tris,screens=sizes,buffers=buffers,
                          geometry=geometry,original=prior,control=control(name))
    return report


def finish(world):
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")


def profiles():
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    sensor = camera(world,870.,25.,exposure=.16)
    clusters = []
    for n,key in enumerate(sward.FIELD):
        point = u.Transform(u.Vector(0.,(n-1.5)*216.,0.),u.Rotator(0.,0.,24.*n),u.Vector(1.,1.,1.))
        group = u.ValeEditorTasks.make_group(world,vb._load(control(key)),[point],6500,False)
        group.set_cast_shadow(False)
        clusters.append((key,group))
    result = {}
    for pose in ("Original","Bowed"):
        if pose=="Bowed":
            for name,group in clusters:
                group.set_editor_property("static_mesh",vb._load(study(name)))
        for lod in (1,2):
            for _,group in clusters:
                group.set_editor_property("forced_lod_model",lod+1)
            finish(world)
            frame = capture(world,sensor,f"Crown_{pose}_{lod}",1600,220)
            areas = [0]*4
            for i,p in enumerate(frame):
                # The LDR post-process dithers black. Require a coloured
                # leaf rather than counting grey speckles as filled pixels.
                if p.r+p.g+p.b>95 and max(p.r,p.g)-p.b>6:
                    areas[i%1600//400]+=1
            result[pose+str(lod)] = areas
            del frame
    for lod in ("1","2"):
        assert min(result["Original"+lod])>200
        assert sum(result["Bowed"+lod])>sum(result["Original"+lod])*1.06, result
    return result


def bind_probe(world, source):
    """Isolate all writes in a dedicated subfolder. No assignment to the regional MI."""
    import common
    import surfaces
    from common import M,new,save
    region = dict(id="BellStudy",asset_scope="Bell",palette={},bounds=(-504.,-504.,504.,504.))
    region.update(margins.verges(region,source["survey"]["paths"],source["survey"]["fields"]))
    graph = surfaces.Graph("M_TurfProbe",folder=ROOT)
    if graph.edit:
        uv = graph.code("Survey coordinates","return (P.xy+.5)/1024.+.5;",2,P=graph.metres())
        weights = graph.sample("/Game/Vale/Materials/T_AsterFloor",uv,"LINEAR_COLOR",turf.PARAM)
        graph.out(graph.code("Clipped and standing grass","return Cover.rgb*Amount;",
                             Cover=weights,Amount=graph.scalar(turf.STRENGTH,0.)),"BASE_COLOR")
        graph.finish()
    mi,edit = new(ROOT+"MI_TurfProbe",u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew)
    if edit:
        M.set_material_instance_parent(mi,graph.mat)
        M.update_material_instance(mi)
        save(mi)
    before = common.BACKUP
    try:
        common.BACKUP = author.BACKUP/"Probe"
        record = turf.bind(world,region,mi,folder=ROOT)
        assert turf.inspect(region,mi)==record
        assert turf.inspect(region,mi,check_cache=False)==record
        assert turf.bind(world,region,mi,folder=ROOT)==record
        return record
    finally:
        common.BACKUP = before


def read_probe():
    """Reopen the texture in another process, independent of all local reports."""
    region = dict(id="BellStudy",asset_scope="Bell")
    material = vb._load(ROOT+"MI_TurfProbe")
    report = turf.inspect(region,material,check_cache=False)
    if report["texture"]!=ROOT+"T_BellTurf":
        raise ValueError(f"Unexpected study texture {report['texture']}")
    u.log(f"VALE_BIOME Reopened {report['texture']} from metadata, sha256={report['sha256']}")
    return report


def bell(probe):
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    source,data,grids = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(source,data)
    sensor = camera(world,630.,25.,exposure=.38)
    sensor.set_editor_properties(dict(projection_type=u.CameraProjectionMode.PERSPECTIVE,fov_angle=38.))
    sensor.get_owner().set_actor_location_and_rotation(
        u.Vector(*(100.*p for p in EYE)),u.Rotator(0.,-4.91,120.26),False,True)
    terrain = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = terrain.create_landscape(u.Vector(-3800.,5100.,0.),u.Rotator(),u.Vector(100.,100.,200.),
                                    u.IntPoint(2,2),1,63)
    land.set_editor_property("landscape_material",vb._load("/Game/Vale/Materials/MI_AsterGround"))
    heights = [100.*grids["height"](-38.+x,51.+y) for y in range(-63,64) for x in range(-63,64)]
    terrain.set_heightmap_data(land,"Layer",heights)
    merged = terrain.get_heightmap_data(land,"")
    assert max(abs(p-q) for p,q in zip(heights,merged,strict=True))<1.6
    poses,clusters = defaultdict(list),[]
    for row in source["batches"]:
        if row["group"]!="biome" or row["layer"] not in ("grass","verge","flower"):
            continue
        for x,y,z,a,b,c,d,sx,sy,sz in support.instances(data,row):
            dx,dy = x-EYE[0],y-EYE[1]
            depth = dx*FORWARD[0]+dy*FORWARD[1]
            if not 3.<depth<70. or abs(dx*FORWARD[1]-dy*FORWARD[0])>depth*.39+1.6:
                continue
            length = hypot(a,b,c,d)
            pose = u.Transform()
            pose.translation = u.Vector(100.*x,100.*y,100.*z)
            pose.rotation = u.Quat(a/length,b/length,c/length,d/length)
            pose.scale3d = u.Vector(sx,sy,sz)
            poses[row["layer"],row["mesh"]].append(pose)
    groups = {}
    for index,((key,path),points) in enumerate(sorted(poses.items())):
        name = path.rsplit("_",1)[1]
        draw = 6500 if key=="grass" else (3100 if name in sward.FRINGE else 3600)
        asset = control(name) if key=="grass" else path
        component = u.ValeEditorTasks.make_group(world,vb._load(asset),points,draw,False)
        component.set_cast_shadow(False)
        component.set_editor_property("component_tags",["Vale_"+key])
        component.get_owner().set_editor_property("tags",["ValeBiome.BellStudy."+str(index)])
        if key=="grass":
            clusters.append((name,component))
        groups[path]=len(points)
    assert {key for key,_ in clusters}==set(sward.FIELD)
    record = bind_probe(world,source) if probe else None
    frames = {}
    for pose in ("Original","Bowed"):
        if pose=="Bowed":
            for name,component in clusters:
                component.set_editor_property("static_mesh",vb._load(study(name)))
        finish(world)
        image = capture(world,sensor,"Crown_Bell_"+pose,1280,720)
        frames[pose] = [(p.r,p.g,p.b) for i,p in enumerate(image) if not i%2]
        del image
    changed = sum(max(abs(a-b) for a,b in zip(u0,u1))>=12
                  for u0,u1 in zip(frames["Original"],frames["Bowed"],strict=True))
    assert changed>500, changed
    return dict(survey=source["sha256"],eye=EYE,instances=groups,turf=record,
                sampled=len(frames["Original"]),changed=changed)


def main():
    flags = set(u.SystemLibrary.get_command_line().split())
    if "-VerifyTurfProbe" in flags:
        read_probe()
        return
    if "-RenderCrowns" in flags and "-nullrhi" in {s.lower() for s in flags}:
        raise ValueError("This capture requires -Render")
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    record = dict(unchanged=original_hashes(),assets=build(world,flags))
    del world
    if "-RenderCrowns" in flags:
        record["profiles"]=profiles()
        record["bell"]=bell("-ProbeTurf" in flags)
    assert original_hashes()==record["unchanged"]
    installed = all(control(name)!=sward.path(name) for name in sward.FIELD)
    report = "CrownReplay.json" if installed else "CrownKit.json"
    (support.SAVED/report).write_text(json.dumps(record,indent=2),encoding="utf-8")
    u.log(f"VALE_BIOME Studied isolated grass crowns {record.get('profiles')}")


if __name__=="__main__":
    main()
