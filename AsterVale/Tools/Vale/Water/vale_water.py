"""Idempotent editor placement of Epic Water regions, with strict reload checks.

All author-facing dimensions are metres, velocity is m/s. The caller owns map
loading, backup and saving. See README.md and check_water.py for examples.
"""

import math
import unreal as u

from . import assets, survey

EDITOR = u.get_editor_subsystem(u.EditorActorSubsystem)
WORLD = u.SplineCoordinateSpace.WORLD
SIM = "/WaterAdvanced/Niagara/Systems/Grid2D_SW_WaterBody"
CHANNEL = "/WaterAdvanced/Niagara/DataChannels/NDC_ShallowWater"


def _xyz(p):
    return u.Vector(*(x * 100. for x in p[:3]))


def _actors(region):
    prefix = f"ValeWater.{survey.key(region)}."
    result = {}
    for actor in EDITOR.get_all_level_actors():
        for raw in actor.tags:
            tag = str(raw)
            if not tag.startswith(prefix):
                continue
            k = tag[len(prefix):]
            if k in result:
                raise RuntimeError(f"Duplicated managed actor {tag}. Check the saved level")
            result[k] = actor
    return result


def _put(existing, region, ident, cls, position, record, yaw=0., extra_tags=()):
    actor = existing.pop(ident, None)
    if actor is None:
        actor = EDITOR.spawn_actor_from_class(cls, _xyz(position), u.Rotator(0., 0., yaw))
    if not actor:
        raise RuntimeError(f"Water spawn failed for {ident}")
    if actor.get_class() != (cls.static_class() if hasattr(cls, "static_class") and isinstance(cls, type) else cls):
        raise RuntimeError(f"Actor type conflict for {ident}: {actor.get_class().get_name()}")
    actor.modify()
    actor.set_actor_location_and_rotation(_xyz(position), u.Rotator(0., 0., yaw), False, True)
    actor.set_actor_label(f"{region} Water | {ident.replace('_', ' ')}")
    actor.set_folder_path(f"Vale/{survey.key(region)}/Water")
    tags = [str(t) for t in actor.tags if not str(t).startswith(("ValeWater.", "Survey.", "ValeCatchment."))]
    tags.extend([f"ValeWater.{survey.key(region)}.{ident}", "Survey." + survey.digest(record), *extra_tags])
    actor.set_editor_property("tags", list(dict.fromkeys(tags)))
    return actor


def _zone(zone, plan):
    zone.set_editor_property("zone_extent", u.Vector2D(*(d * 100 for d in plan["extent"])))
    zone.set_editor_property("render_target_resolution", u.IntPoint(*plan["resolution"]))
    zone.set_editor_property("auto_include_landscapes_as_terrain", True)
    mesh = zone.get_editor_property("water_mesh")
    mesh.set_editor_properties({"tile_size": plan["tile"] * 100., "tessellation_factor": 5,
                                "lod_scale": 1.65, "far_distance_mesh_extent": 0.})


def _points(kind, record):
    if kind in ("Lake", "Ocean"):
        return [(x, y, record["level"]) for x, y in record["points"]]
    return record["points"]


def read_field(region="Aster", *, spacing=2.5, band=56., cell=6.):
    """Snapshot live Water splines for Biomes. Call again after moving a knot.

    The subdivisions restart at every authored knot. Editing a tributary won't
    change station spacing for unrelated downstream reaches in changed_bounds().
    """
    from .field import HydroField
    if spacing <= 0.:
        raise ValueError("Sampling spacing must be positive")
    rivers, lakes, oceans = {}, {}, {}
    for ident, body in sorted(_actors(region).items()):
        if not isinstance(body, (u.WaterBodyLake, u.WaterBodyRiver, u.WaterBodyOcean)):
            continue
        lake = not isinstance(body, u.WaterBodyRiver)
        spline, c = body.get_water_spline(), body.get_water_body_component()
        n = spline.get_number_of_spline_points()
        knots = [spline.get_location_at_spline_point(i, WORLD) for i in range(n)]
        keys = []
        for i in range(n if lake else n - 1):
            chord = (knots[(i + 1) % n] - knots[i]).length() * .01
            count = max(2, math.ceil(chord / spacing))
            keys.extend(i + j / count for j in range(count))
        if not lake:
            keys.append(float(n - 1))
        samples = []
        for k in keys:
            p = spline.get_location_at_spline_input_key(k, WORLD)
            point = (round(p.x * .01, 4), round(p.y * .01, 4))
            if not lake:
                # The fourth entry is the radius used for bank distance. Keep
                # speed and depth in the snapshot for other ecological tools.
                point += (round(p.z * .01, 4), round(c.get_river_width_at_spline_input_key(k) * .005, 4),
                          round(c.get_water_velocity_at_spline_input_key(k) * .01, 4),
                          round(c.get_river_depth_at_spline_input_key(k) * .01, 4))
            samples.append(point)
        if isinstance(body, u.WaterBodyOcean):
            zone = c.get_editor_property("owning_water_zone")
            loc = zone.get_actor_location()
            size = zone.get_editor_property("zone_extent")
            extent = tuple(round(v * .01, 4) for v in (loc.x-size.x*.5, loc.y-size.y*.5,
                                                       loc.x+size.x*.5, loc.y+size.y*.5))
            oceans[ident] = (round(body.get_actor_location().z * .01, 4), samples, extent)
        elif lake:
            lakes[ident] = (round(body.get_actor_location().z * .01, 4), samples)
        else:
            rivers[ident] = samples
    return HydroField(rivers, lakes, oceans=oceans, band=band, cell=cell)


def capture_controls(spec):
    """Return a separate metric authoring spec from live, named Water actors.

    Keep the supplied region, fall, floating objects and custom authoring
    options. Capture only editable water control points, river metadata,
    standing water level/depth and built-in styles. A subsequent build derives
    tangents by the normal survey rules. Use read_field to retain a sampled
    copy of the exact native curves, including custom tangent handles.
    """
    from copy import deepcopy
    result = deepcopy(spec)
    region = result.get("region", "Aster")
    bodies = _actors(region)
    for kind, plural in (("River", "rivers"), ("Lake", "lakes"), ("Ocean", "ocean")):
        sources = ([result["ocean"]] if result.get("ocean") else []) if kind == "Ocean" else result[plural]
        for item in sources:
            ident = f"{kind}_{survey.key(item['name'])}"
            body = bodies.get(ident)
            if not isinstance(body, getattr(u, "WaterBody" + kind)):
                raise ValueError(f"{region} is missing the managed {ident} actor")
            spline, component = body.get_water_spline(), body.get_water_body_component()
            points = []
            if kind != "River":
                item["level"] = round(body.get_actor_location().z * .01, 4)
                item["depth"] = round(component.get_editor_property("fixed_water_depth") * .01, 4)
            for index in range(spline.get_number_of_spline_points()):
                point = spline.get_location_at_spline_point(index, WORLD)
                values = (point.x, point.y)
                if kind == "River":
                    values += (point.z,
                               component.get_river_width_at_spline_input_key(index),
                               component.get_river_depth_at_spline_input_key(index),
                               component.get_water_velocity_at_spline_input_key(index))
                elif abs(point.z * .01 - item["level"]) > .01:
                    raise ValueError(f"{ident} control {index} is off the standing water plane")
                points.append(tuple(round(value * .01, 4) for value in values))
            item["points"] = points
            material = component.get_water_material()
            style = material.get_name().removeprefix("MI_") if material else None
            if style not in survey.SURFACES[kind]:
                raise ValueError(f"{ident} has no supported profile for {material}")
            if style != kind or "style" in item:
                item["style"] = style
            survey.normalize(kind, item)
    return result


def commit_body(body, *, dilation=None):
    """Finish a programmatic spline edit and rebuild Epic's baked WaterInfo geometry."""
    spline, component = body.get_water_spline(), body.get_water_body_component()
    spline.k2_synchronize_and_broadcast_data_change()
    # UE 5.9's K2 broadcast uses Interactive changes. Those update the
    # collision spline, but may leave a stock or previous WaterInfo mesh.
    # End the edit with a normal ValueSet event, even on an idempotent bake.
    padding = component.get_editor_property("shape_dilation") if dilation is None else 100. * dilation
    component.set_editor_property("shape_dilation", padding, u.PropertyAccessChangeNotifyMode.ALWAYS)


def _check_mesh(body, spline, ident):
    # UE skips UpdateWaterBodyRenderData with a null renderer.
    if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
        return
    parts = [p for p in body.get_components_by_class(u.StaticMeshComponent)
             if p.get_name().startswith("WaterInfoMeshComponent")]
    if len(parts) != 1 or not parts[0].static_mesh:
        raise RuntimeError(f"{ident} missing WaterInfo mesh. Use -AllowCommandletRendering for level generation")
    part = parts[0]
    bounds = part.static_mesh.get_bounding_box()
    # WaterInfoMeshComponent reports its parent's bounds, even if the
    # contained mesh is stale. Check the actual static mesh instead.
    origin = part.get_world_location()
    for i in range(spline.get_number_of_spline_points()):
        p = spline.get_location_at_spline_point(i, WORLD) - origin
        if any(not (getattr(bounds.min, axis) - 15. <= getattr(p, axis) <= getattr(bounds.max, axis) + 15.)
               for axis in ("x", "y", "z")):
            raise RuntimeError(f"{ident} stale WaterInfo mesh at knot {i} {p} outside {bounds}")


def _body(body, kind, record, zone, materials, waves):
    c, spline = body.get_water_body_component(), body.get_water_spline()
    if not c.get_editor_property("water_info_material") or not c.get_editor_property("underwater_post_process_material"):
        raise RuntimeError("Water editor spawn factory did not initialize output materials")
    c.modify()
    spline.modify()
    body.set_editor_property("generate_overlap_events_during_level_streaming", True)
    # All children follow this root when the catchment gauge changes. Water's
    # collision and WaterInfo mesh generators inherit their root's mobility.
    c.set_mobility(u.ComponentMobility.MOVABLE)
    spline.set_mobility(u.ComponentMobility.MOVABLE)
    # This landscape's heightfield is already carved from the same survey. Keep
    # WaterZone's landscape depth capture, avoid applying a second brush cut.
    c.set_editor_property("affects_landscape", False)
    c.set_water_zone_override(zone)
    c.set_water_material(materials[record.get("style", kind)])
    c.set_editor_property("overlap_material_priority", int(record.get("priority", 1 if kind == "River" else 0)))
    c.set_editor_property("collision_height_offset", 14.)
    points = _points(kind, record)
    spline.set_spline_points([_xyz(p) for p in points], WORLD, False)
    # CURVE_CLAMPED in 5.9 returns zero horizontal tangents at the open ends.
    # Epic's river mesher uses cross(tangent, up) to extrude the banks, so a
    # zero endpoint tangent would pinch the entire width at inlets and falls.
    smooth = record.get("smooth", True)
    mode = u.SplinePointType.CURVE if smooth else u.SplinePointType.LINEAR
    for i in range(len(points)):
        spline.set_spline_point_type(i, mode, False)
    if kind == "River":
        for i in range(0 if smooth else len(points) - 1, len(points)):
            spline.set_tangent_at_spline_point(i, _xyz(survey.river_tangent(points, i)), WORLD, False)
    spline.update_spline()
    # Rebuild metadata before the first indexed setter. Water 5.9 indexes its
    # four parallel curves directly and assumes they already contain every key.
    spline.k2_synchronize_and_broadcast_data_change()
    if kind == "River":
        c.set_lake_transition_material(materials["Inlet"])
        if "Estuary" in materials:
            c.set_ocean_transition_material(materials["Estuary"])
        for i, (x, y, z, width, depth, speed) in enumerate(points):
            c.set_river_width_at_spline_input_key(i, width * 100)
            c.set_river_depth_at_spline_input_key(i, depth * 100)
            c.set_water_velocity_at_spline_input_key(i, speed * 100)
            c.set_audio_intensity_at_spline_input_key(i, min(1., abs(speed) * .44))
    else:
        depth = record["depth"] * 100
        curve = c.get_editor_property("curve_settings")
        curve.set_editor_property("channel_depth", depth)
        c.set_editor_property("curve_settings", curve)
        c.set_editor_property("fixed_water_depth", depth)
        wave_name, mask_depth = assets.WAVES[record.get("style", kind)]
        c.set_editor_property("target_wave_mask_depth", mask_depth)
        if kind == "Ocean":
            size = zone.get_editor_property("zone_extent")
            c.set_editor_property("ocean_extents", size)
            c.set_editor_property("collision_extents", u.Vector(.5 * size.x, .5 * size.y, depth + 800.))
        # Lake depth has no setter. The plugin's metadata default is 150 cm.
        # Set the entire curve, so a query with no loaded Landscape still has
        # the same depth as the channel collision.
        meta = u.find_object(body, "WaterSplineMetadata")
        meta.set_editor_property("Depth", u.InterpCurveFloat([
            u.InterpCurvePointFloat(float(i), depth, 0., 0., u.InterpCurveMode.CIM_LINEAR)
            for i in range(len(points))]))
        for i in range(len(points)):
            c.set_water_velocity_at_spline_input_key(i, 0.)
            c.set_audio_intensity_at_spline_input_key(i, .08)
        body.water_waves.set_editor_property("WaterWavesAsset", waves[wave_name])
    commit_body(body, dilation=record.get("dilation", 2.4))
    for part in body.get_components_by_class(u.SceneComponent):
        if part.mobility != u.ComponentMobility.MOVABLE:
            part.set_mobility(u.ComponentMobility.MOVABLE)


def _dress(actor, asset):
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_editor_property("static_mesh", asset)
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("generate_overlap_events", False)
    comp.set_cast_shadow(False)
    comp.set_editor_property("affect_distance_field_lighting", False)
    comp.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)


def _plunges(records):
    sites = []
    for kind, item in records.values():
        if kind != "Falls":
            continue
        site = u.ValePlunge()
        site.set_editor_properties({"lip": _xyz(item["lip"]), "pool": _xyz(item["pool"]),
                                    "width": item["width"] * 100.})
        sites.append(site)
    return sites


def build(rivers, lakes, *, falls=(), floats=(), ocean=None, region="Aster", interactions=True,
          refresh=False, prune=False):
    """Create/update a region in the current level. Prune only explicit managed omissions."""
    records = survey.prepare(rivers, lakes, falls, floats, ocean)
    plan = survey.zone_plan(records)
    existing = _actors(region)
    expected = {"Zone", *records}
    if interactions:
        expected.add("Touch")
    stale = set(existing) - expected
    if stale and not prune:
        raise RuntimeError(f"Existing water actors omitted {sorted(stale)}. Pass prune=True for deliberate removal")

    styles = {r.get("style", k) for k, r in records.values() if k in ("River", "Lake", "Ocean")}
    if rivers:
        styles.add("Inlet")
        if ocean:
            styles.add("Estuary")
    if ocean and any(isinstance(actor, u.WaterBodyOcean) and actor not in existing.values()
                     for actor in EDITOR.get_all_level_actors()):
        raise ValueError("This world already contains a WaterBodyOcean. Reuse its region")
    mats = {style: assets.water_surface(style, refresh) for style in sorted(styles)}
    wave_names = {assets.WAVES[style][0] for style in styles if style in assets.WAVES}
    waves = {name: assets.wave_asset(name, refresh) for name in sorted(wave_names)}
    if floats:
        from .timber import driftwood
        timber = driftwood(refresh)
    if falls:
        from .cascades import cascade
        sheets = {ident: cascade(item, refresh) for ident, (kind, item) in records.items() if kind == "Falls"}
    if interactions:
        ripple = assets.ripple_material(refresh)
        simulation, channel = assets.load(SIM), assets.load(CHANNEL)
        manager = u.ValeWaterInteractions

    zone = _put(existing, region, "Zone", u.WaterZone, plan["location"], plan)
    _zone(zone, plan)
    tag = "ValeCatchment." + survey.key(region)
    for ident, (kind, item) in records.items():
        if kind == "Ocean":
            location = (*plan["location"][:2], item["level"])
            body = _put(existing, region, ident, u.WaterBodyOcean, location, item, extra_tags=(tag,))
            _body(body, kind, item, zone, mats, waves)
        elif kind in ("Lake", "River"):
            cls = u.WaterBodyLake if kind == "Lake" else u.WaterBodyRiver
            body = _put(existing, region, ident, cls, _points(kind, item)[0], item, extra_tags=(tag,))
            _body(body, kind, item, zone, mats, waves)
        elif kind == "Float":
            x, y, z = item["location"]
            log = _put(existing, region, ident, timber.generated_class(), (x, y, z + item.get("release", .12)), item,
                       yaw=item["yaw"], extra_tags=(tag, "ValeDriftwood"))
            log.set_editor_property("generate_overlap_events_during_level_streaming", True)
        elif kind == "Falls":
            lip, pool = item["lip"], item["pool"]
            yaw = math.degrees(math.atan2(pool[1] - lip[1], pool[0] - lip[0]))
            actor = _put(existing, region, ident, u.StaticMeshActor, lip, item, yaw, (tag,))
            _dress(actor, sheets[ident])
    if interactions:
        touch = _put(existing, region, "Touch", manager, plan["location"], plan)
        touch.set_editor_properties({"managed_zone": zone, "catchment_tag": tag,
                                     "ripple_material": ripple, "simulation_system": simulation,
                                     "collision_data_channel": channel})
        if hasattr(u, "ValePlunge"):
            touch.set_editor_property("plunges", _plunges(records))
        elif falls:
            u.log_warning("Rebuild RuralExplorer to add local plunge-pool impulses")
    for actor in existing.values():
        if not EDITOR.destroy_actor(actor):
            raise RuntimeError(f"Cannot prune managed actor {actor}")
    return verify(rivers, lakes, falls=falls, floats=floats, ocean=ocean, region=region, interactions=interactions)


def verify(rivers, lakes, *, falls=(), floats=(), ocean=None, region="Aster", interactions=True):
    """Call after reopening a map. Checks the live engine state, not the input tags alone."""
    records = survey.prepare(rivers, lakes, falls, floats, ocean)
    actors = _actors(region)
    expected = {"Zone", *records}
    if interactions:
        expected.add("Touch")
    if set(actors) != expected:
        raise RuntimeError(f"{region} Water actor mismatch: {set(actors) ^ expected}")
    zone = actors["Zone"]
    plan = survey.zone_plan(records)
    extent = zone.get_editor_property("zone_extent")
    if math.dist((extent.x, extent.y), tuple(a * 100 for a in plan["extent"])) > .2:
        raise RuntimeError(f"{region} has incorrect WaterZone bounds")
    report = {}
    if interactions:
        for name in ("ripple_material", "simulation_system", "collision_data_channel"):
            if not actors["Touch"].get_editor_property(name):
                raise RuntimeError(f"Missing interaction asset {name}")
        if actors["Touch"].get_editor_property("managed_zone") != zone:
            raise RuntimeError(f"{region} missing linked water zone")
        if hasattr(u, "ValePlunge"):
            sites = actors["Touch"].get_editor_property("plunges")
            expected_sites = _plunges(records)
            if len(sites) != len(expected_sites) or any(
                (a.lip-b.lip).length() > .1 or (a.pool-b.pool).length() > .1 or abs(a.width-b.width) > .1
                for a, b in zip(sites, expected_sites)):
                raise RuntimeError(f"{region} missing or stale plunge contacts. Rebuild the water actors")
    for ident, (kind, item) in records.items():
        actor = actors[ident]
        if "Survey." + survey.digest(item) not in map(str, actor.tags):
            raise RuntimeError(f"{ident} stale survey")
        if interactions and not actor.actor_has_tag("ValeCatchment." + survey.key(region)):
            raise RuntimeError(f"{ident} missing gauge membership")
        if interactions and actor.root_component.mobility != u.ComponentMobility.MOVABLE:
            raise RuntimeError(f"{ident} static root cannot respond to runoff")
        if kind == "Float":
            if not actor.static_mesh.static_mesh or len(actor.buoyancy.buoyancy_data.pontoons) != 4:
                raise RuntimeError(f"{ident} missing timber or buoyancy")
            bi = actor.static_mesh.get_editor_property("body_instance")
            if not bi.get_editor_property("bSimulatePhysics") or abs(bi.get_editor_property("MassInKgOverride") - 49.) > .05:
                raise RuntimeError(f"{ident} physics configuration changed")
            continue
        if kind == "Falls":
            if not actor.static_mesh_component.static_mesh or actor.static_mesh_component.is_collision_enabled():
                raise RuntimeError(f"{ident} missing sheet or obstructing player")
            continue
        c, spline = actor.get_water_body_component(), actor.get_water_spline()
        points = _points(kind, item)
        if spline.get_number_of_spline_points() != len(points) or spline.is_closed_loop() != (kind != "River"):
            raise RuntimeError(f"{ident} invalid spline")
        _check_mesh(actor, spline, ident)
        if c.get_editor_property("owning_water_zone") != zone or c.get_editor_property("affects_landscape"):
            raise RuntimeError(f"{ident} lost zone or attempted a second terrain cut")
        if str(c.get_collision_profile_name()) != "WaterBodyCollision" or not c.get_editor_property("generate_overlap_events"):
            raise RuntimeError(f"{ident} missing WaterBodyCollision")
        if not c.get_editor_property("water_info_material") or not c.get_editor_property("underwater_post_process_material"):
            raise RuntimeError(f"{ident} missing WaterInfo or underwater material")
        if c.get_water_material().get_name() != "MI_" + item.get("style", kind):
            raise RuntimeError(f"{ident} surface material changed")
        if kind in ("Lake", "Ocean"):
            wave_name, mask_depth = assets.WAVES[item.get("style", kind)]
            assets.verify_waves(actor.water_waves.get_editor_property("WaterWavesAsset"), wave_name)
            if abs(c.get_editor_property("target_wave_mask_depth") - mask_depth) > .1:
                raise RuntimeError(f"{ident} has a stale wave mask")
        collision_count = len(c.get_collision_components(True))
        if kind == "Ocean":
            if not isinstance(actor, u.WaterBodyOcean) or collision_count < 1:
                raise RuntimeError(f"{ident} missing Epic ocean collision")
            if c.get_editor_property("ocean_extents") != extent:
                raise RuntimeError(f"{ident} ocean coverage does not match zone")
        elif collision_count != (1 if kind == "Lake" else len(points) - 1):
            raise RuntimeError(f"{ident} unexpected collision section count {collision_count}")
        for i, point in enumerate(points):
            p = spline.get_location_at_spline_point(i, WORLD)
            if math.dist((p.x, p.y, p.z), tuple(q * 100 for q in point[:3])) > .3:
                raise RuntimeError(f"{ident} knot {i} position changed")
            if kind == "River":
                if spline.get_tangent_at_spline_point(i, WORLD).length2d() < .1:
                    raise RuntimeError(f"{ident} knot {i} zero bank tangent")
                actual = (c.get_river_width_at_spline_input_key(i), c.get_river_depth_at_spline_input_key(i),
                          c.get_water_velocity_at_spline_input_key(i))
                if math.dist(actual, tuple(q * 100 for q in point[3:])) > .2:
                    raise RuntimeError(f"{ident} knot {i} velocity, depth or width changed")
            sample = c.get_water_surface_info_at_location(p, True)
            if not sample or abs(sample[0].z - p.z) > .5 or sample[3] < 0:
                raise RuntimeError(f"{ident} invalid sample at knot {i}")
        report[ident] = (len(points), collision_count, c.get_water_material().get_name())
    u.log(f"VALE_WATER {region} verified {report} falls={len(falls)} floats={len(floats)} zone={plan}")
    return actors
