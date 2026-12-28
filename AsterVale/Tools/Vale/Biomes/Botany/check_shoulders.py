"""Verify trail plants in a fresh editor or compare them over surveyed road edges.

Use -BuildShoulders to create the three assets. A later -RefreshShoulders
backs up generated specimens before a deliberate revision. -RenderShoulders
creates two temporary scenes. The normal verification pass writes no assets.
"""
from array import array
from collections import defaultdict
from hashlib import sha256
import json
from math import hypot
from pathlib import Path
from struct import pack
import sys

import unreal as u

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Biomes import pose_replay, support, vale_biomes as vb
from Biomes.Botany import audit_yard, author, author_sward, plants, shoulders, trail_plants as flora
from Biomes.Botany.check_aquatic import camera, capture
import basin


def specimen(kind,lod):
    model = flora.model(kind,lod)
    points = sorted({pack("<3f",*p) for p in model.positions})
    return dict(points=len(points),sha256=sha256(b"".join(points)).hexdigest())


def assets(world,flags):
    master = vb._load(plants.MATERIAL)
    if {"-BuildShoulders","-RefreshShoulders"} & flags:
        with vb._disabled(world,"Editor.AsyncStaticMeshCompilation"):
            for kind,path in flora.MESHES.items():
                author.write_specimen(path,lambda lod: flora.model(kind,lod),master,
                                      u.Vector(8.,8.,1.5),flora.SCREENS[kind],refresh="-RefreshShoulders" in flags)
    editor = author.editor()
    result = {}
    for kind,path in flora.MESHES.items():
        mesh = vb._load(path)
        assert mesh.get_num_lods()==3 and editor.has_vertex_colors(mesh)
        assert mesh.get_material(0)==master and len(mesh.static_materials)==1
        assert not editor.get_simple_collision_count(mesh)
        assert all(mesh.get_num_sections(i)==1 for i in range(3))
        sizes = list(editor.get_lod_screen_sizes(mesh))
        assert all(abs(a-b)<.0001 for a,b in zip(sizes,flora.SCREENS[kind],strict=True))
        triangles = [mesh.get_num_triangles(i) for i in range(3)]
        assert triangles==[len(flora.model(kind,i).triangles) for i in range(3)], (path,triangles)
        hashes = author_sward.shape(mesh)
        assert hashes==[specimen(kind,i) for i in range(3)],(path,hashes)
        result[path] = dict(triangles=triangles,screens=sizes,geometry=hashes,material=plants.MATERIAL)
    return result


def terrain(source,grids):
    region = audit_yard.region(source,grids)
    wear = grids.get("wear")
    if not wear:
        # Older surveys kept the tread grid as a separate preview. Never
        # combine its values with a different set of landscape heights.
        path = support.SAVED/("TrailWear_"+source["sha256"][:12]+".bin")
        if path.exists():
            wear = support.Grid(array("f",path.read_bytes()),grids["height"].half)
        else:
            from landform import Terrain
            study = Terrain(region["water"],seed=region["seed"])
            if study.ground.data!=grids["height"].data:
                raise ValueError("Re-export the support and tread survey before rendering")
            wear = study.wear
    region.update(wear=wear,herb_space=grids["herb_space"],clearance=grids["clearance"],
                  pastures=basin.PASTURES)
    return region


def reconstruct(world,region,source,data,cx,cy):
    ground = region["height"]
    editor = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = editor.create_landscape(u.Vector(100.*cx,100.*cy,0.),u.Rotator(),u.Vector(100.,100.,200.),
                                   u.IntPoint(2,2),1,31)
    land.set_editor_property("landscape_material",vb._load("/Game/Vale/Materials/MI_AsterGround"))
    heights = [100.*ground(cx+x,cy+y) for y in range(-31,32) for x in range(-31,32)]
    editor.set_heightmap_data(land,"Layer",heights)
    merged = editor.get_heightmap_data(land,"")
    assert max(abs(a-b) for a,b in zip(heights,merged,strict=True))<1.6

    poses = defaultdict(list)
    for batch in source["batches"]:
        layer = batch["layer"]
        if batch["group"]!="biome" or layer not in ("grass","verge","flower"):
            continue
        for x,y,z,a,b,c,d,sx,sy,sz in support.instances(data,batch):
            if max(abs(x-cx),abs(y-cy))>26.:
                continue
            tf = u.Transform()
            mag = hypot(a,b,c,d)
            tf.translation = u.Vector(100.*x,100.*y,100.*z)
            tf.rotation = u.Quat(a/mag,b/mag,c/mag,d/mag)
            tf.scale3d = u.Vector(sx,sy,sz)
            poses[layer,batch["mesh"]].append(tf)
    for i,((layer,path),points) in enumerate(sorted(poses.items())):
        component = u.ValeEditorTasks.make_group(world,vb._load(path),points,9400,False)
        component.set_cast_shadow(False)
        component.set_editor_property("component_tags",["Vale_"+layer])
        component.get_owner().set_editor_property("tags",["ValeBiome."+region["id"]+"."+str(i)])
    return {path:len(tf) for (_,path),tf in sorted(poses.items())}


def render(source,data,base,scope,cx,cy,views):
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    region = dict(base,asset_scope=scope,bounds=(cx-24,cy-24,cx+24,cy+24))
    roots = reconstruct(world,region,source,data,cx,cy)
    sensor = camera(world,650.,25.,exposure=.35)
    sensor.set_editor_properties(dict(projection_type=u.CameraProjectionMode.PERSPECTIVE,fov_angle=76.))
    scans = {}
    assert not shoulders.inspect(world,region)["instances"]
    for phase in ("Before","After"):
        if phase=="After":
            groups = shoulders.install(world,region)
            assert len(groups["meshes"])==3 and groups["instances"]>120
            assert shoulders.install(world,region)==groups==shoulders.inspect(world,region)
            stamp = json.loads((support.SAVED/(scope+"Shoulders.json")).read_text(encoding="utf-8"))
            pose_replay.verify(stamp,shoulders.fingerprint)
        u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
        for name,x,y,eye,yaw,pitch in views:
            z = region["height"](x,y)+eye
            sensor.get_owner().set_actor_location_and_rotation(
                u.Vector(x*100.,y*100.,z*100.),u.Rotator(0.,pitch,yaw),False,True)
            image = capture(world,sensor,scope+"_"+name+"_"+phase,1280,720)
            assert len(image)==1280*720
            scans[name,phase] = bytes(v for i,p in enumerate(image)
                                      if i>=1280*360 and not i%2 for v in (p.r,p.g,p.b))
            del image
    report = {}
    for name,*position in views:
        left,right = scans[name,"Before"],scans[name,"After"]
        changed = sum(any(abs(left[j]-right[j])>=12 for j in range(i,i+3)) for i in range(0,len(left),3))
        assert changed>250,(scope,name,changed)
        report[name] = dict(camera=position,sampled=len(left)//3,changed=changed)
    return dict(groups=groups,prior=roots,views=report)


def main():
    flags = set(u.SystemLibrary.get_command_line().split())
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    evidence = dict(assets=assets(world,flags))
    if "-RenderShoulders" in flags:
        source,data,grids = support.load(support.SAVED/"AsterSupport.json")
        support.verify_tiles(source,data)
        base = terrain(source,grids)
        evidence.update(sha256=source["sha256"],
                        greenbank=render(source,data,base,"TrailFarm",-13,-34,(
                            ("Walk",-13.,-34.,1.62,0.,-16.),
                            ("Boot",-12.8,-35.13,.37,-17.,-11.))),
                        falls=render(source,data,base,"TrailVeils",114,2,(
                            ("Walk",114.,2.5,1.62,-30.,-13.),
                            ("Boot",115.,1.42,.34,-32.,-12.))))
        output = "ShoulderKit.json"
    else:
        output = "ShoulderReadback.json"
        baseline = support.SAVED/"ShoulderKit.json"
        if "-VerifyShoulders" in flags and baseline.exists():
            assert json.loads(baseline.read_text(encoding="utf-8"))["assets"]==evidence["assets"]
    (support.SAVED/output).write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    u.log(f"VALE_BIOME Verified three short verge meshes in {output}")


if __name__=="__main__":
    main()
