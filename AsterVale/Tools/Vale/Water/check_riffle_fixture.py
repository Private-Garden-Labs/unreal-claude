"""Private headwater crests. The material-only branch never opens a level.

With rendered commandlets this creates L_Riffles and optionally a no-crest
L_QuietRun comparison. Pass -ValeWaterRead in a fresh process for readback.
"""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, check_water, riffles, spill_materials, water_shaders
from Water import vale_water as W


SAVED = check_water.SAVED
REGION = check_water.REGION
PROFILE = riffles.Profile(grade=.022, speed=1.44, separation=14.)
PAIR = ("Tests/L_QuietRun", "Tests/L_Riffles")
MAPS = u.EditorLoadingAndSavingUtils


def material(read):
    if not read:
        graph = assets.Material(riffles.MATERIAL, True)
        spill_materials.riffle(graph)
        graph.save()
    mat = assets.load(assets.ROOT + riffles.MATERIAL)
    nodes = assets.M.get_material_expressions(mat)
    found = {n.get_editor_property("code").strip() for n in nodes
             if isinstance(n, u.MaterialExpressionCustom)}
    if not {water_shaders.RIFFLE.strip(), water_shaders.SWELL.strip()} <= found:
        raise ValueError(f"Stale standing wave code in {mat}")
    if not (mat.get_editor_property("blend_mode") == u.BlendMode.BLEND_TRANSLUCENT and
            not mat.get_editor_property("two_sided") and
            mat.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_DEFAULT_LIT):
        raise ValueError(f"Invalid surface on {mat}")
    for prop in ("BASE_COLOR", "OPACITY", "ROUGHNESS", "SPECULAR", "WORLD_POSITION_OFFSET"):
        source = assets.M.get_material_property_input_node(mat, getattr(u.MaterialProperty, "MP_" + prop))
        if not source:
            raise ValueError(f"Missing material pin {prop} on {mat}")
    u.log(f"VALE_WATER verified {mat.get_path_name()} nodes={len(nodes)} read_only={read}")


def camera(t, patch):
    site = patch.site
    x,y,z = site.xyz
    a,b = site.point(4.72,-1.7)
    eye = u.Vector(100.*a,100.*b,100.*(z+1.93))
    x,y = site.point(.27,.29*site.across)
    aim = u.Vector(100.*x,100.*y,100.*z)
    obj = W.EDITOR.spawn_actor_from_class(u.CameraActor, eye, u.MathLibrary.find_look_at_rotation(eye,aim))
    obj.set_actor_label("Spill shoal")
    obj.set_editor_property("auto_activate_for_player", u.AutoReceiveInput.PLAYER0)
    lens = obj.get_component_by_class(u.CameraComponent)
    lens.set_editor_properties({"field_of_view": 66., "constrain_aspect_ratio": False})
    return dict(eye_cm=list(eye.to_tuple()), target_cm=list(aim.to_tuple()), fov=66.,
                ground_m=t.ground(a,b), site=site.key)


def field():
    water = W.read_field(REGION, spacing=1.)
    return SimpleNamespace(water=water, half=126., ground=lambda x,y: check_water.slope(water,x,y))


def edit(world, t, actors, opts):
    """Move one river knot and restore it, keeping a downstream patch intact."""
    params = dict(profile=PROFILE, region=REGION)
    before = riffles.place(world, t, **params)
    repeated = riffles.place(world, t, **params)
    assert not repeated["updates"]["place"] and not repeated["updates"]["remove"]
    objects = riffles._existing(world, REGION)[0]
    [witness] = [k for k in objects if k.startswith("River_Below_")]
    spline = actors["River_Spill"].get_water_spline()
    p = spline.get_location_at_spline_point(2, W.WORLD)
    spline.set_location_at_spline_point(2, p+u.Vector(900.,0.,0.), W.WORLD, True)
    W.commit_body(actors["River_Spill"])
    changed = field()
    bounds = changed.water.changed_bounds(t.water, margin=2.)
    assert bounds and not riffles.locality(before["sites"][witness]["xyz"], bounds, PROFILE)
    shifted = riffles.place(world, changed, bounds=bounds, **params)
    assert shifted["updates"]["place"] and shifted["updates"]["remove"]
    assert witness in shifted["updates"]["retain"]
    assert riffles._existing(world, REGION)[0][witness] == objects[witness]
    W.build(**opts)
    restored = field()
    assert restored.water.changed_bounds(t.water) is None
    rebuilt = riffles.place(world, restored, bounds=bounds, **params)
    assert rebuilt["sites"] == before["sites"]
    assert riffles._existing(world, REGION)[0][witness] == objects[witness]
    return dict(bounds=bounds, retained=witness, partial=shifted["updates"],
                restored=rebuilt["updates"], repeated=repeated["updates"])


def verify(name, opts, evidence):
    world = MAPS.load_map(assets.ROOT + name)
    assert world
    W.verify(**opts)
    [tripod] = u.GameplayStatics.get_all_actors_of_class(world, u.CameraActor)
    assert (tripod.get_actor_location()-u.Vector(*evidence["camera"]["eye_cm"])).length() < .05
    assert len(u.GameplayStatics.get_all_actors_of_class(world, u.Landscape)) == 1
    [player] = u.GameplayStatics.get_all_actors_of_class(world, u.PlayerStart)
    assert player.actor_has_tag("WadeTest")
    if name == PAIR[0]:
        assert not riffles._existing(world, REGION)[0]
    else:
        result = riffles.inspect(world, field(), profile=PROFILE, region=REGION,
                                  samples=SAVED/"Riffles.samples.json")
        assert result == evidence["riffles"]


def main():
    args = u.SystemLibrary.get_command_line().lower().split()
    read = "-valewaterread" in args
    if "-valerifflematerial" in args:
        material(read)
        return
    if not read and "-nullrhi" in args:
        raise RuntimeError("The fixture needs rendered Landscape and WaterInfo geometry")
    path = SAVED/"Riffles.json"
    opts = check_water.fixture()
    names = PAIR if "-valerifflepair" in args else PAIR[1:]
    if not read:
        result = {}
        for name in names:
            assets.backup(name)
            world = MAPS.new_blank_map(False)
            actors = W.build(**opts)
            t = field()
            plan = riffles.plan(t, PROFILE, sections=riffles.water_sections(REGION))
            focus = max(plan.values(), key=lambda p:p.site.speed)
            if name == PAIR[1]:
                result["edit"] = edit(world,t,actors,opts)
                result["riffles"] = riffles.describe(plan)
            check_water.terrain(t.water)
            tripod = camera(t,focus)
            assert result.setdefault("camera",tripod) == tripod
            assert MAPS.save_map(world, assets.ROOT + name)
            verify(name, opts, result)
        path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    else:
        result = json.loads(path.read_text(encoding="utf-8"))
        for name in names:
            verify(name, opts, result)
    material(True)
    u.log(f"VALE_WATER riffle fixture passed {list(names)} fresh={read} "
          f"patches={result['riffles']['patches']} edits={result['edit']}")


if __name__ == "__main__":
    main()
