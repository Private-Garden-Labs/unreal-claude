"""Replay a crop of Aster's trail and verify actual PCG leaves after reopen."""
from collections import Counter
import json
import math
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, vale_biomes as vb, woodland
from Biomes.Botany import author_sward, plants, sward
from Biomes.Botany.survey_sward import samples
from Biomes.Dreams import reach
from Water.field import HydroField
from landform import Terrain
import basin
import outcrops


STATIONS = (basin.STOPS[2], basin.STOPS[4])
CX, CY = -2, -81
MAPS = u.EditorLoadingAndSavingUtils


def profile(t, enabled):
    rows = plants.palette()
    rows["crop"] = plants.crops()
    rows.update(canopy=[outcrops.HORNBEAM+"Forest_04", outcrops.HORNBEAM+"Forest_01"],
                sapling=[outcrops.HORNBEAM+"Sapling_01"],
                fern=["/Game/Megascans/3D_Plants/BeechFern/SM_BeechFern_09",
                      "/Game/Megascans/3D_Plants/BeechFern/SM_BeechFern_10"])
    region = t.region(rows, id="Sward", tile_size=126., bounds=(CX-58., CY-58., CX+58., CY+58.),
                      asset_scope="Frayed" if enabled == "frayed" else "Sward" if enabled else "SwardBefore")
    return woodland.greywood(region, paths=t.paths, fields=t.parcels.fields, pasture=enabled)


def stage(world, t):
    terrain = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = terrain.create_landscape(vb.V(CX*100., CY*100., 0.), u.Rotator(), vb.V(100., 100., 200.),
                                    u.IntPoint(2, 2), 1, 63)
    land.set_editor_property("landscape_material", vb._load("/Game/Vale/Materials/MI_AsterGround"))
    heights = [100.*t.ground(CX+x-63., CY+y-63.) for y in range(127) for x in range(127)]
    terrain.set_heightmap_data(land, "Layer", heights)
    merged = terrain.get_heightmap_data(land, "")
    assert len(merged) == len(heights) and max(abs(a-b) for a, b in zip(heights, merged)) < 1.6
    reach.light()
    cameras = []
    for name, x, y, yaw, _ in STATIONS:
        angle = math.radians(yaw)
        dx, dy = math.cos(angle), math.sin(angle)
        target = (x+7.*dx, y+7.*dy, t.ground(x+7.*dx, y+7.*dy)+.23)
        cameras.append((name, (x, y, t.ground(x, y)+1.64), target, 74.))
        cameras.append((name+"_low", (x-dy, y+dx, t.ground(x-dy, y+dx)+.58), target, 72.))
    _, a, b, fov = cameras[2]
    eye = vb.V(*(v*100. for v in a))
    aim = vb.V(*(v*100. for v in b))
    spawn = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class
    tripod = spawn(u.CameraActor, eye, u.MathLibrary.find_look_at_rotation(eye, aim))
    tripod.set_editor_property("auto_activate_for_player", u.AutoReceiveInput.PLAYER0)
    lens = tripod.get_component_by_class(u.CameraComponent)
    lens.set_editor_properties(dict(field_of_view=fov, constrain_aspect_ratio=False))
    spawn(u.PlayerStart, vb.V(0., 0., 220.)+eye)
    return cameras, dict(eye_cm=eye.to_tuple(), target_cm=aim.to_tuple(), fov=fov)


def leaves(world, t, region):
    # Ground plots are disjoint at these two stations. Use the same binning
    # as survey_sward.py, but now project the actual saved ISM transforms.
    stations = {key: (cx, cy) for key, cx, cy, *_ in STATIONS}
    occupied = {key: set() for key in stations}
    paths = Counter()
    closest = 1.e6
    tilted = bool(region.get("pasture_clearance"))
    distance = region["margins"]
    for stamp in vb._managed(world, region).values():
        for component in stamp.get_components_by_class(u.InstancedStaticMeshComponent):
            layer = vb._layer(component)
            if layer not in ("grass", "verge"):
                continue
            mesh = component.static_mesh.get_path_name().split(".")[0]
            paths[mesh] += component.get_instance_count()
            tips = samples(mesh)
            for i in range(component.get_instance_count()):
                tf = component.get_instance_transform(i, True)
                x, y, _ = tf.translation.to_tuple()
                x, y = x*.01, y*.01
                # Along a strip the local X direction follows the road. Its
                # cross slope is allowed to lean away from vertical.
                if layer == "verge" and tilted and not region.get("pasture_shape"):
                    u0 = tf.transform_direction(vb.V(1., 0., 0.))
                    v0 = tf.transform_direction(vb.V(0., 0., 1.))
                    scale = max(abs(s) for s in tf.scale3d.to_tuple())
                    tx, ty, shorten, gap = region["pasture_strip"](x, y, scale, (v0.x, v0.y))
                    assert shorten and gap > sward.HALF_WIDTH*max(1., scale)-.001
                    assert abs(u0.x*ty-u0.y*tx) < .001
                site = next((k for k, (cx, cy) in stations.items() if abs(cx-x)<11. and abs(cy-y)<11.), None)
                if not site:
                    continue
                cx, cy = stations[site]
                scale = tf.scale3d
                ax = tf.transform_direction(vb.V(1., 0., 0.))*scale.x
                ay = tf.transform_direction(vb.V(0., 1., 0.))*scale.y
                az = tf.transform_direction(vb.V(0., 0., 1.))*scale.z
                adjacent = distance(x, y)[0] < (.9 if layer == "verge" else 1.7)
                for a, b, z in tips:
                    if z*scale.z < 7.:
                        continue
                    px = x+a*ax.x+b*ay.x+z*.01*az.x
                    py = y+a*ax.y+b*ay.y+z*.01*az.y
                    if adjacent:
                        closest = min(closest, distance(px, py)[0])
                    occupied[site].add((math.floor((px-cx)*5.), math.floor((py-cy)*5.)))
    assert closest > 0. and closest < 1., closest
    counts = {}
    for key, (cx, cy) in stations.items():
        cells = {"path_0_to_80cm": set(), "shoulder_to_3m": set(), "beyond": set(), "stop_3m": set()}
        for j in range(-40, 40):
            for i in range(-40, 40):
                x, y = cx+(i+.5)/5., cy+(j+.5)/5.
                road, farm = distance(x, y)
                if min(road, farm) <= 0. or t.water(x, y)[0] < 0. or t.parcels.crop(x, y) > 0.:
                    continue
                group = "path_0_to_80cm" if road < .8 else "shoulder_to_3m" if road < 3. else "beyond"
                cells[group].add((i, j))
                if math.hypot(x-cx, y-cy) <= 3.:
                    cells["stop_3m"].add((i, j))
        counts[key] = {band: round(len(v & occupied[key])/max(1, len(v)), 4) for band, v in cells.items()}
    return dict(cover=counts, paths=paths, minimum_tip_distance_m=round(closest, 4))


def main():
    options = u.SystemLibrary.get_command_line().split()
    frayed = "-Frayed" in options
    name = "Frayed" if frayed else "Sward"
    level = "/Game/Vale/Biomes/Study/L_"+name
    author_sward.verify(frayed)
    t = Terrain(HydroField.load(PROJECT / "Saved" / "Vale" / "Aster.json"))
    world = check_biomes.blank_fixture(level)
    cameras, lens = stage(world, t)
    original, trial = profile(t, False), profile(t, "frayed" if frayed else True)
    initial = vb.bake(world, original)
    old = leaves(world, t, original)
    if "-CaptureLayers" in options:
        reach.photograph(world, name, "before", cameras)
    generated = vb.bake(world, trial)
    assert generated["pasture"] and generated["updated_verges"]["minimum_leaf_clearance_m"] > 0.
    assert MAPS.save_map(world, level)
    world = MAPS.load_map(level)
    after = vb.inspect(world, trial)
    check_biomes.check_descriptors(after)
    assert generated["tiles"] == after["tiles"]
    new = leaves(world, t, trial)
    assert set(new["paths"]) == {sward.path(k) for k in (sward.ALL if frayed else sward.FIELDS)}
    if "-CaptureLayers" in options:
        reach.photograph(world, name, "after", cameras)
    result = dict(level=level, camera=lens, baseline=initial, before=old, profile=generated, baked=after, after=new)
    (vb.SAVED / f"Study_{name}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    for stop, *_ in STATIONS:
        for band in ("path_0_to_80cm", "stop_3m"):
            assert new["cover"][stop][band] > old["cover"][stop][band]+.10, (stop, old, new)
    u.log(f"VALE_BIOME Pasture trail passed {new['cover']} tips {new['minimum_tip_distance_m']} m")


if __name__ == "__main__":
    main()
