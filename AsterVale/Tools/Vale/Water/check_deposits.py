"""Isolated study of the old crossing and perry mill. Never loads the game map.

Run as a PythonScript commandlet. -ValeDepositsBuild saves and reloads the
study after a backup. A new process without flags verifies that save. Add
-AllowCommandletRendering -ValeDepositsStudy to compare unchanged geometry
before and after treatment in fixed, neutral lighting. These captures share
the Deep camera positions and aim. SceneCapture2D has a narrower horizontal
view than the gameplay camera at 16:9. The study omits water optics.
"""

from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT/"Tools/Vale"))
from Biomes import support
from Hamlet import workshop
from Water import assets, deposits
from common import ACTORS, MAPS, metres, static_mesh

SAVED = PROJECT/"Saved/ValeWater/Deposits"
LEVEL = "/Game/Vale/Water/Tests/L_Deposits"
REPORT = SAVED/"Study.json"
VIEWS = [
    ("02", (-200.824, -12.723, -1.), -165., -5., 80.),
    ("04", (-208.841, -14.871, -2.91), 139., -8., 79.),
    ("06", (-204.706, -16.238, -2.1), -26., 4., 91.),
    ("08", (-199.788, -16.587, 2.1), 119., -20., 83.),
    ("09", (-205.265, -12.878, -.4), -145., 1., 73.),
    ("15", (-203.111, -10.149, -3.799), -145., 1.94, 79.),
]


def terrain():
    index = support.SAVED/"AsterSupport.json"
    if index.is_file():
        _, _, grid = support.load(index)
        return SimpleNamespace(ground=grid["height"])
    from landform import Terrain, OUT
    from Water.field import HydroField
    return Terrain(HydroField.load(OUT/"Aster.json"))


def geometry(world):
    """Include collision profiles, mounts, section count and the master mesh."""
    rows = []
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.StaticMeshActor):
        comp = actor.static_mesh_component
        x, y, z = actor.get_actor_location().to_tuple()
        r = actor.get_actor_rotation()
        scale = actor.get_actor_scale3d()
        tf = [round(v*10000.) for v in (x, y, z, r.pitch, r.yaw, r.roll, scale.x, scale.y, scale.z)]
        rows.append((sorted(str(tag) for tag in actor.tags), comp.static_mesh.get_path_name(), tf,
                     comp.get_num_materials(), actor.get_actor_enable_collision(),
                     str(comp.get_collision_enabled()), str(comp.get_collision_profile_name())))
    return sha256(json.dumps(sorted(rows)).encode()).hexdigest()


def create(t):
    assets.backup(LEVEL.removeprefix(assets.ROOT))
    world = MAPS.new_blank_map(False)
    for tag, name, pos, yaw, size, solid in deposits.placements(t):
        static_mesh(workshop.mesh_path(name), pos, tag, yaw=yaw, scale=size,
                    solid=solid, folder="SubmergedStone", tags=[tag])
    before = geometry(world)
    study = deposits.install(world, t)
    assert deposits.install(world, t) == deposits.inspect(world, t) == study
    assert geometry(world) == before
    if not MAPS.save_map(world, LEVEL):
        raise RuntimeError(f"Could not save {LEVEL}")
    REPORT.write_text(json.dumps(dict(geometry=before, stone=study), indent=2))


def ground_proxy(t):
    """Transient metre-grid sample from the real bed, for contact inspection."""
    actor = ACTORS.spawn_actor_from_class(u.DynamicMeshActor, u.Vector(), u.Rotator())
    actor.set_actor_enable_collision(False)
    comp = actor.get_dynamic_mesh_component()
    buf = u.GeometryScriptSimpleMeshBuffers()
    points, faces, normals, uv = [], [], [], []
    width = 69
    for j in range(89):
        for i in range(width):
            x, y = i-233, j-64
            z = t.ground(x, y)
            a, b = (t.ground(x-1, y)-t.ground(x+1, y))*.5, (t.ground(x, y-1)-t.ground(x, y+1))*.5
            d = (1.+a*a+b*b)**.5
            points.append(metres((x, y, z)))
            normals.append(u.Vector(a/d, b/d, 1./d))
            uv.append(u.Vector2D(x*.39, y*.39))
            if i and j:
                n = width*j+i
                faces.extend((u.IntVector(n-width-1, n-1, n), u.IntVector(n-width-1, n, n-width)))
    buf.vertices, buf.normals, buf.triangles, buf.uv0 = points, normals, faces, uv
    buf.vertex_colors = [u.LinearColor(.37, .334, .231, 1.)]*len(points)
    comp.get_dynamic_mesh().append_buffers_to_mesh(buf, 0)
    comp.set_material(0, assets.load(deposits.SOURCES["Gneiss"]))


def capture(world, folder, args):
    label, xyz, yaw, pitch, fov = args
    p, r = metres(xyz), u.Rotator(0., pitch, yaw)
    rig = ACTORS.spawn_actor_from_class(u.SceneCapture2D, p, r)
    rig.set_actor_location_and_rotation(p, r, False, True)
    camera = rig.get_component_by_class(u.SceneCaptureComponent2D)
    target = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    try:
        camera.set_editor_properties(dict(capture_every_frame=False, capture_on_movement=False,
            fov_angle=fov, always_persist_rendering_state=True, texture_target=target,
            capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR))
        pp = camera.get_editor_property("post_process_settings")
        for key, value in dict(auto_exposure_min_brightness=0., auto_exposure_max_brightness=0.,
                               auto_exposure_bias=.1, motion_blur_amount=0., bloom_intensity=0.,
                               vignette_intensity=0.).items():
            pp.set_editor_property("override_"+key, True)
            pp.set_editor_property(key, value)
        camera.set_editor_property("post_process_settings", pp)
        for _ in range(5):
            camera.capture_scene()
        u.RenderingLibrary.export_render_target(world, target, str(folder), "Deep_"+label+".png")
    finally:
        camera.set_editor_property("texture_target", None)
        u.RenderingLibrary.release_render_target2d(target)
        ACTORS.destroy_actor(rig)


def study(world, t, fallback):
    from Hamlet.capture import illuminate
    survey = deposits.atlas(t.ground)
    import presshouse
    _, slots, _ = deposits._mounted(world, t, presshouse.Presshouse(), survey)
    before = geometry(world)
    ground_proxy(t)
    illuminate(world)
    climate = assets.load(deposits.CLIMATE)
    params = {"Weather": (.08, .11, .38, 1.), "Watershed": (8.36, 9.3, .38, .31)}
    original = {key: u.MaterialLibrary.get_vector_parameter_value(world, climate, key) for key in params}
    pairs = [(comp, i, comp.static_mesh.get_material(i), comp.get_material(i)) for comp, i, *_ in slots]
    try:
        for key, value in params.items():
            u.MaterialLibrary.set_vector_parameter_value(world, climate, key, u.LinearColor(*value))
        u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        # A commandlet can finish loading the level before proxy registration.
        # Refresh the transient editor components, never the source meshes.
        for actor in u.GameplayStatics.get_all_actors_of_class(world, u.StaticMeshActor):
            comp = actor.static_mesh_component
            mesh = comp.static_mesh
            comp.set_editor_property("static_mesh", None)
            if fallback:
                comp.set_editor_property("disallow_nanite", True)
            comp.set_editor_property("static_mesh", mesh)
            comp.set_visibility(True)
        for film in (False, True):
            for comp, i, stone, patina in pairs:
                comp.set_material(i, patina if film else stone)
            u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            folder = SAVED/("Film" if film else "Raw")
            folder.mkdir(exist_ok=True, parents=True)
            for view in VIEWS:
                capture(world, folder, view)
                u.log(f"VALE_BED {'film' if film else 'raw'} Deep {view[0]}")
        assert geometry(world) == before
        deposits.inspect(world, t)
    finally:
        for key, value in original.items():
            u.MaterialLibrary.set_vector_parameter_value(world, climate, key, value)


def main():
    opts = u.SystemLibrary.get_command_line().lower().split()
    t = terrain()
    SAVED.mkdir(exist_ok=True, parents=True)
    if "-valedepositsbuild" in opts:
        create(t)
    expected = json.loads(REPORT.read_text())
    world = MAPS.load_map(LEVEL)
    assert world and expected["geometry"] == geometry(world)
    report = deposits.inspect(world, t)
    assert expected["stone"] == report
    assert report["treated"] > 0 and min(report["overrides"].values()) > 0
    if "-valedepositsstudy" in opts:
        if "-nullrhi" in opts:
            raise RuntimeError("The study needs -AllowCommandletRendering")
        study(world, t, "-valedepositsfallback" in opts)
    u.log(f"VALE_BED PASS verified {report} geometry={expected['geometry']}")


if __name__ == "__main__":
    main()
