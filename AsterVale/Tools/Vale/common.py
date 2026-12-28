"""Shared guards for headless region tools. Write to project-owned packages only."""
from pathlib import Path
from datetime import datetime
import shutil
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SAVED = PROJECT / "Saved" / "Vale"
SAVED.mkdir(parents=True, exist_ok=True)
BACKUP = SAVED / "Before" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
LIB = u.get_editor_subsystem(u.EditorAssetSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
MAPS = u.EditorLoadingAndSavingUtils
TOOLS = u.AssetToolsHelpers.get_asset_tools()
M = u.MaterialEditingLibrary
V = u.Vector


def log(msg):
    u.log(f"VALE_WORLD {msg}")


def backup(path):
    if not path.startswith("/Game/Vale/") or ".." in path:
        raise ValueError(f"Unexpected package {path}")
    relative = Path(path[6:].split(".")[0])
    stem = PROJECT / "Content" / relative
    for src in stem.parent.glob(stem.name+".*"):
        dst = BACKUP / relative.parent / src.name
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def load(path):
    value = u.load_asset(path)
    if not value:
        raise RuntimeError(f"Missing asset {path}")
    return value


def new(path, cls, factory, *, refresh=False):
    if not path.startswith("/Game/Vale/"):
        raise ValueError(path)
    if LIB.does_asset_exist(path):
        value = load(path)
        if refresh:
            backup(path)
            value.modify()
        return value, refresh
    folder, name = path.rsplit("/", 1)
    value = TOOLS.create_asset(name, folder, cls, factory())
    if not value:
        raise RuntimeError(f"Cannot create {path}")
    return value, True


def save(value):
    path = value.get_path_name()
    if not path.startswith("/Game/Vale/") or not LIB.save_loaded_asset(value, False):
        raise RuntimeError(f"Cannot save {path}")
    return value


def metres(p):
    return V(*(a*100. for a in p[:3]))


def place(cls, xyz, name, *, yaw=0., pitch=0., roll=0., tags=(), folder="Sites"):
    obj = ACTORS.spawn_actor_from_class(cls, metres(xyz), u.Rotator(roll, pitch, yaw))
    if not obj:
        raise RuntimeError(f"Cannot place {name}")
    obj.set_actor_label(name)
    obj.set_folder_path("Vale/"+folder)
    obj.set_editor_property("tags", ["Vale.Generated."+folder, *tags])
    return obj


def static_mesh(asset, xyz, name, *, scale=1., solid=True, visible=0., movable=False, **kwargs):
    obj = place(u.StaticMeshActor, xyz, name, **kwargs)
    comp = obj.static_mesh_component
    if movable:
        comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_editor_property("static_mesh", load(asset) if isinstance(asset,str) else asset)
    obj.set_actor_scale3d(V(*(scale if isinstance(scale, (tuple,list)) else (scale,)*3)))
    if not solid:
        comp.set_collision_profile_name("NoCollision")
        obj.set_actor_enable_collision(False)
    if visible:
        comp.set_cull_distance(visible*100.)
    return obj


def fill(xyz, name, tag, folder, cd, radius, colour, *, source=.45, soft=.64, specular=.09,
         distance=38.2, fade=11.8, night=False):
    """Local indirect-light approximation. Distances are in metres, strength in candelas.

    The climate controller attenuates day bounces at dawn, in cloud and at
    dusk. Night fittings shut off during the day. Neither kind feeds the
    volumetric fog or a second round of indirect lighting.
    """
    if not (0.<cd<=160. and 0.<source<=soft<radius<distance and 0.<fade<distance):
        raise ValueError(f"Unbounded local light {name}")
    a=place(u.PointLight,xyz,name,folder=folder,tags=["Vale.Lamp" if night else "Vale.DayBounce",tag])
    c=a.get_component_by_class(u.PointLightComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_editor_properties(dict(intensity_units=u.LightUnits.CANDELAS,
        use_inverse_squared_falloff=True,source_radius=source*100.,soft_source_radius=soft*100.,
        volumetric_scattering_intensity=0.,indirect_lighting_intensity=0.,specular_scale=specular,
        max_draw_distance=distance*100.,max_distance_fade_range=fade*100.))
    c.set_light_color(u.LinearColor(*colour,1.))
    c.set_intensity(cd)
    c.set_attenuation_radius(radius*100.)
    c.set_cast_shadows(False)
    c.set_visibility(not night)
    return a
