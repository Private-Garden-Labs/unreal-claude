"""Short-range, shadowless window bounce for occupied houses.

The authoring intensity is in candelas at clear noon. The environment
controller applies a single weather and daylight gain in the range [0,1].
The tight light spheres meet neither the walls nor the sloping roof.
"""
from dataclasses import dataclass
from math import hypot
from Hamlet import dwellings, millwright, weirfold

TAG = "Vale.DayBounce"
LAYER = "Vale.Generated.Daylight"
LIMIT_CM = 2300.
FADE_CM = 600.


@dataclass(frozen=True)
class Bounce:
    key: str
    home: str
    slot: str
    point: tuple
    cd: float
    radius: float


def clearance(h,p):
    x,y,z = p
    along = h.y-abs(y) if h.ridge_x else h.x-abs(x)
    slope = (h.eave + along*h.pitch - z) / hypot(1.,h.pitch)
    return min(h.x-abs(x), h.y-abs(y), slope)


def local(h):
    # Stay off the table's centreline and behind its chairs. The first
    # daylight study put the mill fill beside the tally instead of over it,
    # bleaching the writing while the cabinet and wool basket stayed dark.
    if h.key=="Mill":
        return (("Hopper",(-.584,-1.62,2.964),4.6),
                ("Stair",(1.185,.553,1.618),6.4),
                ("Loft",(-.239,2.121,millwright.LOFT+1.723),6.1))
    if h.key=="Farm":
        return (("Spindle",(-1.208,-2.61,1.786),5.7),
                ("Table",(.24,1.765,2.194),4.8))
    if h.key=="Keeper":
        return (("Spindle",(-.135,-1.46,1.493),5.6),
                ("Table",(.25,1.26,2.075),4.4))
    return (("Spindle",(-.818,-1.788,1.841),5.1),
            ("Table",(.308,1.296,2.273),4.1))


def plan(sites):
    """Only supplied named plots belong to this pass, including vacancies."""
    keys, schedule = set(), []
    for s in weirfold.validate(sites):
        key = weirfold.site_tag(s)
        keys.add(key)
        h = dwellings.HOMES.get(s["variant"])
        if not h or not s.get("occupied",True):
            continue
        for slot,p,cd in local(h):
            radius = min(3.21,clearance(h,p)-.09)
            if radius<2.1:
                raise ValueError(f"{s['name']} needs a different daylight position for {slot}")
            schedule.append(Bounce(key,s["name"],slot,weirfold.position(s,p),cd,radius))
    return keys,schedule


def _find(world,sites):
    import unreal as u
    from Hamlet import workshop
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()!=world:
        raise ValueError("Expected the current Unreal editor world")
    keys,schedule = plan(sites)
    actors = [a for a in workshop.ACTORS.get_all_level_actors()
              if a.actor_has_tag(LAYER) and any(a.actor_has_tag(k) for k in keys)]
    return actors,schedule


def place(world, sites):
    """Replace the window bounce of the specified plots only. No package writes."""
    import unreal as u
    from Hamlet import workshop
    old,schedule = _find(world,sites)
    editor = workshop.ACTORS
    made = []
    try:
        for b in schedule:
            a = editor.spawn_actor_from_class(u.PointLight,u.Vector(*(q*100. for q in b.point)),u.Rotator())
            if not a:
                raise RuntimeError(f"Unable to install daylight in {b.home}")
            made.append(a)
            a.set_actor_label(f"{b.home} | Daylight {b.slot}")
            a.set_folder_path("Vale/Hamlet/"+b.home.replace("/","_"))
            a.set_editor_property("tags",[LAYER,TAG,b.key,"Vale.Bounce."+b.slot])
            c = a.get_component_by_class(u.PointLightComponent)
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_editor_properties(dict(intensity_units=u.LightUnits.CANDELAS,
                use_inverse_squared_falloff=True,source_radius=42.,soft_source_radius=51.,
                volumetric_scattering_intensity=0.,indirect_lighting_intensity=0.,
                specular_scale=.12,max_draw_distance=LIMIT_CM,max_distance_fade_range=FADE_CM))
            c.set_light_color(u.LinearColor(1.,.927,.836,1.))
            c.set_intensity(b.cd)
            c.set_attenuation_radius(100.*b.radius)
            c.set_cast_shadows(False)
    except Exception:
        if made:
            editor.destroy_actors(made)
        raise
    if old and not editor.destroy_actors(old):
        raise RuntimeError("Unable to replace the previous daylight mounts")
    workshop.log(f"Installed {len(made)} daytime window fills. Replaced {len(old)}.")
    return made


def inspect(world,sites):
    """Validate identities, bounds, peak intensities and cost on map readback."""
    import unreal as u
    from Hamlet import workshop
    actors,schedule = _find(world,sites)
    if len(actors)!=len(schedule):
        raise RuntimeError(f"Expected {len(schedule)} indoor daylight points and found {len(actors)}")
    for b in schedule:
        matches = [a for a in actors if a.actor_has_tag(b.key) and a.actor_has_tag("Vale.Bounce."+b.slot)]
        if len(matches)!=1:
            raise RuntimeError(f"Expected one {b.slot} light in {b.home}")
        a = matches[0]
        actors.remove(a)
        pos = a.get_actor_location()
        c = a.get_component_by_class(u.PointLightComponent)
        if (not c or not a.actor_has_tag(TAG) or a.actor_has_tag("Vale.Lamp")
                or max(abs(v*100.-w) for v,w in zip(b.point,(pos.x,pos.y,pos.z)))>.1
                or c.get_editor_property("mobility")!=u.ComponentMobility.MOVABLE
                or c.get_editor_property("cast_shadows")
                or not c.get_editor_property("use_inverse_squared_falloff")
                or c.get_editor_property("intensity_units")!=u.LightUnits.CANDELAS
                or abs(c.get_editor_property("intensity")-b.cd)>.005
                or abs(c.get_editor_property("attenuation_radius")-100.*b.radius)>.01
                or c.get_editor_property("max_draw_distance")!=LIMIT_CM
                or c.get_editor_property("max_distance_fade_range")!=FADE_CM
                or c.get_editor_property("volumetric_scattering_intensity")!=0.
                or c.get_editor_property("indirect_lighting_intensity")!=0.):
            raise RuntimeError(f"Unexpected {b.slot} daylight settings in {b.home}")
    workshop.log(f"Daylight PASS. {len(schedule)} bounded points, no shadows or fog scattering.")
    return len(schedule)
