"""An isolated Water + Landscape + Biome Core test with Electric Dreams inputs."""
from collections import Counter
import hashlib
from pathlib import Path
import shutil
import struct
import time

import unreal as u

from .. import habitat, vale_biomes as vb
from ..Botany import plants
from . import author, catalog, decay, palette


LEVEL = "/Game/Vale/Biomes/Dreams/L_RiverProof"
PROFILE = "RiverProof"
LANDSCAPE = "/Game/Vale/Materials/M_Watershed"


def profile(region):
    assets = "/Game/Megascans/3D_Assets/"
    shrubs = "/Game/Megascans/3D_Plants/"
    trees = shrubs+"EuropeanHornbeam/Geometry/SimpleWind/SM_EuropeanHornbeam_"
    entries = dict(
        canopy=[trees+"Forest_01", trees+"Forest_04"],
        conifer=[dict(mesh=trees+"Forest_01", scale=.81)],
        sapling=[trees+"Sapling_01"],
        shrub=[shrubs+"Elderberry/SM_Elderberry_06"],
        fern=[shrubs+"BeechFern/SM_BeechFern_09", shrubs+"BeechFern/SM_BeechFern_10"],
        fallen=[assets+"OakBranch/SM_OakBranch_01"],
        rock=[assets+"MossyForestBoulder/SM_MossyForestBoulder_03",
              assets+"TundraMossyBoulder/SM_TundraMossyBoulder_01"],
        scree=[dict(mesh=assets+"LichenedForestBoulder/SM_LichenedForestBoulder_01",
                    scale=.24, sink=.018)])
    entries.update(plants.palette())
    region.update(id=PROFILE, palette=palette.blend(entries, 2.), windthrow=palette.windthrow(),
                  density=dict(grass=2.25, flower=2.6, fern=1.6, fallen=1.5, conifer=.18))


def light():
    from climate import sky
    sky()


def _surface(region):
    # The Vale landscape shader samples a 1024 m world-addressed texture. Paint
    # only this small site, deriving shoreline, litter and stone from its survey.
    side = 1024
    x0, y0, x1, y1 = [int(x) for x in region["bounds"]]
    survey = habitat.sample(dict(region, bounds=(x0-32.5, y0-32.5, x1+32.5, y1+32.5)))
    buffer = bytearray(side*side*4)
    clearance = region.get("clearance", lambda x, y: 1e6)
    broadleaf, timber, rock = (survey.channel(k) for k in ("canopy", "conifer", "rock"))
    for j in range(survey.height):
        y = y0-32+j
        for i in range(survey.width):
            x = x0-32+i
            n = j*survey.width+i
            d, stage = region["water"](x, y)
            z = region["height"](x, y)
            litter = min(255, broadleaf[n]+timber[n])
            stone = max(round(242.*habitat.ramp(3.3, .2, d)), min(255, round(1.48*rock[n])))
            dirt = round(155*habitat.ramp(2., -2., clearance(x, y)))
            wet = round(255.*habitat.ramp(5.5, .15, d)*habitat.ramp(1.2, .08, z-stage))
            struct.pack_into("4B", buffer, 4*((y+side//2)*side+x+side//2), stone, litter, dirt, wet)
    return struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, side, side, 32, 40)+buffer


def paint(world, land, region, variant=None):
    key = vb._asset_scope(region)
    if variant:
        key += "/"+vb._profile_region(dict(id=variant))
    folder = vb.ROOT+"/"+key
    path = folder+"/MI_Streambed"
    texture = folder+"/T_Streambed"
    lib = vb.LIB
    source = vb.SAVED / "Inputs" / key / "T_Streambed.tga"
    source.parent.mkdir(parents=True, exist_ok=True)
    data = _surface(region)
    digest = hashlib.sha256(data).hexdigest()
    backup = vb.SAVED / "Backups" / str(time.time_ns())
    for name in (texture, path):
        file = vb.PROJECT / "Content" / (name.removeprefix("/Game/")+".uasset")
        if file.exists():
            backup.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, backup / file.name)
    with vb._disabled(world, "Editor.AsyncTextureCompilation"):
        tex = author.load(texture) if lib.does_asset_exist(texture) else None
        if not tex or lib.get_metadata_tag(tex, "ValeSurvey") != digest:
            source.write_bytes(data)
            task = u.AssetImportTask()
            task.set_editor_properties(dict(filename=str(source), destination_path=folder,
                                            automated=True, replace_existing=True, save=False))
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            tex = author.load(texture)
            tex.modify()
            tex.set_editor_properties(dict(srgb=False, never_stream=True, virtual_texture_streaming=False,
                                           compression_no_alpha=False,
                                           compression_settings=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP))
            lib.set_metadata_tag(tex, "ValeSurvey", digest)
            assert lib.save_loaded_asset(tex, False)
    if lib.does_asset_exist(path):
        instance = author.load(path)
    else:
        instance = u.AssetToolsHelpers.get_asset_tools().create_asset(
            "MI_Streambed", folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    instance.modify()
    materials = u.MaterialEditingLibrary
    materials.set_material_instance_parent(instance, author.load(LANDSCAPE))
    assert materials.set_material_instance_texture_parameter_value(instance, "Regional ground", tex)
    materials.update_material_instance(instance)
    assert lib.save_loaded_asset(instance, False)
    land.set_editor_property("landscape_material", instance)


def readback(world, region):
    """Count components which can only have arrived through a PCG assembly."""
    individual = {v["mesh"].split(".")[0] for entries in region["palette"].values()
                  for v in entries if v.get("mesh")}
    indexed = {}
    counts = Counter()
    culls = {}
    timber = Counter()
    for name in catalog.MIX:
        manifest = author.verify(name, catalog.RECIPES[name])
        for path in manifest["meshes"]:
            if path.split(".")[0] not in individual:
                indexed.setdefault(path, set()).add(name)
    actual = vb._managed(world, region)
    for actor in actual.values():
        for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            path = ism.static_mesh.get_path_name()
            if path.split(".")[0] == region["windthrow"]["mesh"]:
                timber["spruce"] += ism.get_instance_count()
            if "/SM_Vale_Bracket_" in path:
                timber["bracket"] += ism.get_instance_count()
            origins = indexed.get(path, set())
            if len(origins) == 1:
                [name] = origins
                assert vb._layer(ism) == catalog.RECIPES[name].layer, (name, vb._layer(ism))
                counts[name] += ism.get_instance_count()
                culls[path] = ism.instance_end_cull_distance
    assert len(counts) >= 3, counts
    assert "Sandstone" in counts and "OldHornbeam" in counts and "Shingle" in counts, counts
    assert timber["spruce"] and timber["bracket"], timber
    contacts = decay.check_shelves(actual, region["windthrow"])
    assert contacts["attached"] == timber["bracket"], (contacts, timber)
    assert all(culls.values()), culls
    u.log(f"VALE_BIOME Electric Dreams exclusive instance counts {dict(counts)}")
    return dict(counts=dict(counts), end_cull_cm=culls, timber=dict(timber), contacts=contacts)


def capture(world, region, tag):
    """Direct editor scene captures looking at the moved reach from fixed cameras."""
    if "-SkipRiverCapture" in u.SystemLibrary.get_command_line().split():
        return
    x0, y0, x1, y1 = region["bounds"]
    x, y = (x0+x1)*.5, (y0+y1)*.5

    def ground(dx, dy, rise):
        return (dx, dy, region["height"](x+dx, y+dy)+rise)

    cameras = [
        ("course", (8., 65., 42.), (7., 81., 9.6), 68.),
        ("bank", (7., 57., 15.), (6., 78., 10.), 74.)]
    if tag != "moved":
        cameras.extend((
            ("pasture", ground(35., -5., .56), ground(23., -5., .03), 75.),
            ("upslope", ground(31., -27., .53), ground(38., -18., .16), 67.)))
    photograph(world, PROFILE, tag, cameras, x, y)


def photograph(world, prefix, tag, cameras, x=0., y=0.):
    """Render a sequence of metre-space viewpoints in one private proof level."""
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    for label, src, dst, lens in cameras:
        def point(offset):
            return u.Vector(100*(x+offset[0]), 100*(y+offset[1]), 100*offset[2])

        origin = point(src)
        rot = u.MathLibrary.find_look_at_rotation(origin, point(dst))
        actor = editor.spawn_actor_from_class(u.SceneCapture2D, origin, rot)
        try:
            comp = actor.get_component_by_class(u.SceneCaptureComponent2D)
            target = u.RenderingLibrary.create_render_target2d(world, 1920, 1080,
                                                               u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
            comp.set_editor_properties(dict(texture_target=target, capture_every_frame=False,
                                            capture_on_movement=False, fov_angle=lens,
                                            capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR))
            pp = comp.get_editor_property("post_process_settings")
            for key, value in (("auto_exposure_min_brightness", 1.6), ("auto_exposure_max_brightness", 1.6),
                               ("auto_exposure_bias", 0.), ("lens_flare_intensity", 0.)):
                pp.set_editor_property("override_"+key, True)
                pp.set_editor_property(key, value)
            comp.set_editor_property("post_process_settings", pp)
            comp.capture_scene()
            comp.capture_scene()
            u.RenderingLibrary.export_render_target(world, target, str(vb.SAVED), f"{prefix}_{label}_{tag}.png")
        finally:
            assert editor.destroy_actor(actor)

