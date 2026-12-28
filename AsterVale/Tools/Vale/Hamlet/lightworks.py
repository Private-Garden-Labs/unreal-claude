"""An optional civic project fitted to the four end caps of a segmental bridge.

These actors live in the assembling map. No material, mesh or map is saved
here. Runtime controls reveal the four lights only after the recorded work.
"""
from dataclasses import dataclass
from Hamlet.joinery import add, rotate


TAG = "Vale.Generated.Lightworks"
LANTERN = "Vale.Bridge.Lantern"
LIGHT = "Vale.Bridge.Light"
BRIDGE = "Vale.Crossing.Crossing_Bell"
SCALE = (1.68, 1.76, 1.42)


@dataclass(frozen=True)
class Mount:
    label: str
    point: tuple
    yaw: float
    light: bool = False


def plan(centre=(38., -.6, 9.58), yaw=0., *, span=18.2, width=3.82):
    """Metres. Local Y follows the deck. Basis and dimensions match crossings.arch."""
    if span < 8. or width < 2.8:
        raise ValueError("Bridge too small for the stone caps")
    for end in (-1, 1):
        for side in (-1, 1):
            # The bracket grows out of the coping. Keep each glass pane
            # clear of the masonry and face it toward approaching walkers.
            x = side * (width * .5 - .13 - .176)
            y = end * (span * .5 - .48)
            z = .83
            p = add(centre, rotate((x, y, z), yaw))
            a = yaw + side * 90.
            name = ("West" if end < 0 else "East") + (" N" if side > 0 else " S")
            yield Mount(name, p, a)
            if end == side:
                # The glass centre is 216 mm from the original wall plate.
                lamp = add(p, rotate((0., .216 * SCALE[1], 0.), a))
                yield Mount(name + " glow", lamp, a, True)


def _anchor(world, bridge):
    import unreal as u
    from Hamlet import workshop
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world() != world:
        raise ValueError("Supply the current editor world")
    found = [a for a in workshop.ACTORS.get_all_level_actors() if a.actor_has_tag(bridge)]
    if len(found) != 1:
        raise ValueError(f"Expected a single {bridge} before fitting its lanterns")
    a = found[0]
    v, r, s = a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale3d()
    if max(abs(r.pitch), abs(r.roll), abs(s.x-1.), abs(s.y-1.), abs(s.z-1.)) > .001:
        raise ValueError("Bell Bridge needs a level, unscaled root")
    return (v.x / 100., v.y / 100., v.z / 100.), r.yaw


def _inventory(bridge):
    from Hamlet import workshop
    return [a for a in workshop.ACTORS.get_all_level_actors()
            if a.actor_has_tag(TAG) and a.actor_has_tag(bridge + ".Works")]


def _slot(spec):
    return "Vale.Bridge.Mount." + spec.label.replace(" ", ".")


def place(world, bridge=BRIDGE, **dimensions):
    """Rebuild this bridge's dormant project with the existing wall lantern."""
    import unreal as u
    from Hamlet import workshop
    actors = workshop.ACTORS
    props = list(plan(*_anchor(world, bridge), **dimensions))
    asset = workshop.load(workshop.mesh_path("Lantern"))
    before = _inventory(bridge)
    made = []
    try:
        for spec in props:
            pos = u.Vector(*(100. * value for value in spec.point))
            actor = actors.spawn_actor_from_class(u.PointLight if spec.light else u.StaticMeshActor,
                                                  pos, u.Rotator(0., 0., spec.yaw))
            if not actor:
                raise RuntimeError(f"Unable to fit bridge light {spec.label}")
            made.append(actor)
            actor.set_actor_label("Bell Bridge | " + spec.label)
            actor.set_folder_path("Vale/Crossings/Lanterns")
            actor.set_editor_property("tags", [TAG, bridge + ".Works", _slot(spec),
                                               LIGHT if spec.light else LANTERN])
            actor.set_actor_enable_collision(False)
            if spec.light:
                c = actor.get_component_by_class(u.PointLightComponent)
                c.set_mobility(u.ComponentMobility.MOVABLE)
                c.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
                c.set_intensity(38.)
                c.set_light_color(u.LinearColor(1., .488, .176, 1.))
                c.set_attenuation_radius(410.)
                c.set_cast_shadows(False)
                c.set_visibility(False)
            else:
                c = actor.static_mesh_component
                c.set_collision_profile_name("NoCollision")
                c.set_editor_property("static_mesh", asset)
                actor.set_actor_scale3d(u.Vector(*SCALE))
                c.set_cast_shadow(False)
                c.set_cull_distance(17500.)
                actor.set_actor_hidden_in_game(True)
    except Exception:
        if made:
            actors.destroy_actors(made)
        raise
    if before and not actors.destroy_actors(before):
        raise RuntimeError("Unable to replace the previous bridge lights")
    workshop.log(f"Installed {len(made)} dormant bridge actors. Replaced {len(before)}.")
    return made


def verify(world, bridge=BRIDGE, **dimensions):
    import unreal as u
    from Hamlet import workshop
    props = list(plan(*_anchor(world, bridge), **dimensions))
    group = _inventory(bridge)
    if len(group) != len(props):
        raise RuntimeError(f"Expected {len(props)} bridge actors, found {len(group)}")
    mesh = workshop.load(workshop.mesh_path("Lantern"))
    for spec in props:
        found = [a for a in group if a.actor_has_tag(_slot(spec))]
        if len(found) != 1 or not found[0].actor_has_tag(LIGHT if spec.light else LANTERN):
            raise RuntimeError(f"Missing or duplicated bridge light {spec.label}")
        actor = found[0]
        v = actor.get_actor_location()
        if actor.get_actor_enable_collision() or max(
                abs(100. * k - n) for k, n in zip(spec.point, (v.x, v.y, v.z))) > .1:
            raise RuntimeError(f"Bridge clearance changed at {spec.label}")
        if spec.light:
            c = actor.get_component_by_class(u.PointLightComponent)
            if (not c or c.get_editor_property("mobility") != u.ComponentMobility.MOVABLE
                    or c.get_editor_property("cast_shadows") or c.get_editor_property("visible")
                    or c.get_editor_property("intensity_units") != u.LightUnits.CANDELAS
                    or abs(c.get_editor_property("intensity") - 38.) > .01):
                raise RuntimeError(f"Active or incorrectly configured point light at {spec.label}")
        else:
            scale = actor.get_actor_scale3d()
            if (not actor.get_editor_property("hidden") or
                    actor.static_mesh_component.get_editor_property("static_mesh") != mesh or
                    abs((actor.get_actor_rotation().yaw - spec.yaw + 180.) % 360. - 180.) > .01 or
                    max(abs(k - n) for k, n in zip(SCALE, (scale.x, scale.y, scale.z))) > .001):
                raise RuntimeError(f"Lantern fit or initial visibility changed at {spec.label}")
    workshop.log("Bridge PASS. Four fitted lanterns and two movable, unshadowed points. Initially dark.")
    return len(group)
