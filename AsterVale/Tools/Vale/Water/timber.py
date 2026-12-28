"""Adapt Epic's four-pontoon buoyancy Blueprint to a lightweight fallen limb."""

import math
import unreal as u
from . import assets

SCAN = "/Game/Megascans/3D_Assets/OldFallenTree/SM_OldFallenTree_01"
SKIN_TAG = "ValeBuoyantSkin"


def _bark(refresh):
    m = assets.Material("M_Driftwood", refresh, translucent=False)
    if m.edit:
        uv, color = m.node("TextureCoordinate"), m.node("VertexColor")
        grain = m.code("Splintered sapwood and water-darkened scales", """
struct Grain
{
    float hash(float2 p) {
        float3 v=frac(p.xyx*float3(.1031,.1030,.0973));
        v+=dot(v,v.yzx+33.33);
        return frac((v.x+v.y)*v.z);
    }
    float value(float2 p) {
        float2 i=floor(p), f=frac(p);
        f=f*f*(3.-2.*f);
        return lerp(lerp(hash(i),hash(i+float2(1,0)),f.x),
                    lerp(hash(i+float2(0,1)),hash(i+1.),f.x),f.y);
    }
} wood;
float bend=wood.value(UV*float2(4.,8.));
float2 lines=UV*float2(4.,94.)+bend*float2(1.,4.);
float dry=wood.value(lines);
float fibre=wood.value(lines*float2(3.1,4.7));
float core=.52+.26*cos(length(UV)*427.+4.*bend)+.22*fibre;
float light=lerp(.57*dry+.22*bend+.21*fibre,core,C.g);
float3 bark=lerp(float3(.025,.013,.007),float3(.164,.127,.089),light);
float3 pale=lerp(float3(.129,.066,.028),float3(.376,.254,.123),light);
return lerp(bark,pale,max(C.g,smoothstep(.22,.74,C.r+bend*.23)))*C.b;
""", 3, UV=uv, C=color)
        m.attach("BASE_COLOR", grain)
        m.attach("ROUGHNESS", m.code("Wet timber", "return .36+.28*C.r;", C=color))
        m.attach("SPECULAR", m.node("Constant", r=.31))
    return m.save()


def _limb(refresh):
    mat = _bark(refresh)
    if not refresh and assets.LIB.does_asset_exist(assets.ROOT + "SM_Driftwood"):
        return assets.load(assets.ROOT + "SM_Driftwood")
    verts, normals, triangles, uv, colors = [], [], [], [], []

    def branch(origin, direction, radius, end_radius, seed, sides=26, steps=17):
        length = direction.length()
        axis = direction / length
        y = u.MathLibrary.cross_vector_vector(u.Vector(0, 0, 1), axis)
        y = y / y.length()
        z = u.MathLibrary.cross_vector_vector(axis, y)
        sections = []
        for i in range(steps + 1):
            t = i / steps
            center = origin + direction * t + y * (radius * .18 * math.sin(t * 5 + seed))
            center += z * (radius * .19 * math.cos(t * 4 + seed))
            r = (radius + (end_radius - radius) * t) * (1. + .059 * math.cos(t * 14 + seed))
            first = len(verts)
            for j in range(sides + 1):
                angle = math.tau * j / sides
                normal = y * math.cos(angle) + z * math.sin(angle)
                k = len(verts)
                ridges = .072 * math.sin(angle * 4 + seed + t) + .048 * math.cos(angle * 9 + t * 1.8)
                split = (t ** 10 - (1 - t) ** 10) * math.cos(8 * angle + seed) * radius * .58
                point = center + normal * (r * (1 + ridges)) + axis * split
                stripped = max(0., .87 * math.cos(angle * 3 + t * 4 + seed) * math.sin(3 * t + seed))
                verts.append(point)
                normals.append(normal)
                uv.append(u.Vector2D(t * length / 100, angle * radius / 100))
                colors.append(u.LinearColor(stripped, 0, .74 + .22 * normal.z, 1.))
                if i and j:
                    old = k - sides - 1
                    triangles.extend((u.IntVector(old - 1, k - 1, old), u.IntVector(k - 1, k, old)))
            sections.append((first, center, r))
        for sign, (first, center, r) in ((-1, sections[0]), (1, sections[-1])):
            k = len(verts)
            for j in range(-1, sides):
                angle = math.tau * j / sides
                verts.append(center if j < 0 else verts[first + j])
                uv.append(u.Vector2D() if j < 0 else u.Vector2D(math.cos(angle) * r / 100, math.sin(angle) * r / 100))
                normals.append(axis * sign)
                colors.append(u.LinearColor(1., 1., .78, 1.))
                if j >= 0:
                    a, b = k + 1 + j, k + 1 + (j + 1) % sides
                    triangles.append(u.IntVector(k, b, a) if sign > 0 else u.IntVector(k, a, b))

    branch(u.Vector(-112., 0., 0.), u.Vector(224., 0., 0.), 12.1, 8.7, 2.8)
    branch(u.Vector(-49., 0., 3.), u.Vector(-20., -13., 15.), 4.7, 2.9, .8, 11, 5)
    branch(u.Vector(41., 2., -2.), u.Vector(28., 12., 13.), 4.4, 2.3, 5.2, 11, 6)
    branch(u.Vector(77., -3., 1.), u.Vector(9., -16., 8.), 3.8, 2.7, 4.3, 10, 4)
    return assets.mesh("SM_Driftwood", mat, verts, normals, triangles, uv, colors, refresh, physical=True)


def add_scan(bp):
    """Keep Epic's physics root and attach a noncolliding Electric Dreams visual."""
    if not bp.get_path_name().startswith(assets.ROOT):
        raise RuntimeError("Only the project buoyancy derivative may be edited")
    data = u.SubobjectDataBlueprintFunctionLibrary
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    roots, children = [], []
    for handle in subs.k2_gather_subobject_data_for_blueprint(bp):
        part = data.get_object(data.get_data(handle))
        if isinstance(part, u.StaticMeshComponent):
            (children if part.component_has_tag(SKIN_TAG) else roots).append((handle, part))
    if len(roots) != 1 or len(children) > 1:
        raise RuntimeError(f"Unexpected buoyant mesh layout {roots}, {children}")
    root_handle, root = roots[0]
    if not assets.LIB.does_asset_exist(SCAN):
        if children:
            raise RuntimeError(f"Missing linked timber source {SCAN}")
        return False
    scan = assets.load(SCAN)
    box = scan.get_bounding_box()
    span = box.max.x - box.min.x
    if not 200. < span < 260.:
        raise RuntimeError(f"Unexpected scanned log dimensions {box}")
    if children:
        _, child = children[0]
    else:
        params = u.AddNewSubobjectParams()
        params.set_editor_properties({"parent_handle": root_handle, "new_class": u.StaticMeshComponent,
                                      "blueprint_context": bp})
        new_handle, failure = subs.add_new_subobject(params)
        if not data.is_handle_valid(new_handle):
            raise RuntimeError(f"Unable to add scanned log component {failure}")
        if not subs.rename_subobject(new_handle, "AlderSkin"):
            raise RuntimeError("Unable to name scanned log component")
        child = data.get_object(data.get_data(new_handle))
    if not child or any(not obj.get_path_name().startswith(assets.ROOT) for obj in (root, child)):
        raise RuntimeError("Cannot modify a shared mesh template")
    # Match the 2.24 m collision capsule without scaling its pontoons or mass.
    # The source pivot rests near the base, so center it at the buoyancy datum.
    scale = 224. / span
    offset = (box.min + box.max) * (-.5 * scale)
    child.modify()
    child.set_mobility(u.ComponentMobility.MOVABLE)
    child.set_collision_profile_name("NoCollision")
    child.set_editor_properties({"static_mesh": scan, "override_materials": [],
                                 "component_tags": [SKIN_TAG], "generate_overlap_events": False,
                                 "relative_rotation": u.Rotator(), "relative_location": offset,
                                 "relative_scale3d": u.Vector(scale, scale, scale)})
    child.set_visibility(True, False)
    root.modify()
    root.set_visibility(False, False)
    root.set_cast_shadow(False)
    return True


def verify_skin(actor):
    parts = actor.get_components_by_class(u.StaticMeshComponent)
    skins = [p for p in parts if p.component_has_tag(SKIN_TAG)]
    if len(skins) != 1:
        raise RuntimeError(f"Expected one visible driftwood component, found {len(skins)}")
    skin = skins[0]
    assert skin.get_attach_parent() == actor.static_mesh
    assert skin.static_mesh.get_path_name().split(".")[0] == SCAN
    assert not skin.is_collision_enabled() and skin.is_visible() and not actor.static_mesh.is_visible()
    assert actor.static_mesh.is_collision_enabled()
    return skin


def driftwood(refresh=False):
    """Keep Epic's root physics mesh and component layout, replace the editor cube and defaults."""
    limb = _limb(refresh)
    bp, edit = assets.prepare("BP_Driftwood", refresh, source="/Water/Blueprints/BP_BuoyancyExample")
    if not edit:
        return bp
    data = u.SubobjectDataBlueprintFunctionLibrary
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    changed = set()
    for handle in subs.k2_gather_subobject_data_for_blueprint(bp):
        part = data.get_object(data.get_data(handle))
        if not isinstance(part, (u.StaticMeshComponent, u.BuoyancyComponent)):
            continue
        if part.component_has_tag(SKIN_TAG):
            continue
        if not part.get_path_name().startswith(assets.ROOT):
            raise RuntimeError(f"Refusing to edit shared component {part}")
        part.modify()
        if isinstance(part, u.StaticMeshComponent):
            part.set_editor_property("static_mesh", limb)
            part.set_editor_property("override_materials", [])
            part.set_collision_profile_name("PhysicsActor")
            part.set_editor_property("generate_overlap_events", True)
            body = part.get_editor_property("body_instance")
            body.set_editor_properties({"bOverrideMass": True, "MassInKgOverride": 49.,
                                        "bSimulatePhysics": True, "LinearDamping": .21, "AngularDamping": .89})
            part.set_editor_property("body_instance", body)
            changed.add("mesh")
        elif isinstance(part, u.BuoyancyComponent):
            pontoons = []
            for x in (-73., 73.):
                for y in (-10., 10.):
                    p = u.SphericalPontoon()
                    p.set_editor_properties({"relative_location": u.Vector(x, y, 0.), "radius": 29.})
                    pontoons.append(p)
            settings = part.get_editor_property("buoyancy_data")
            # Epic distributes a total force coefficient of one over the four
            # pontoons. A half-immersed 29 cm sphere displaces ~51 litres.
            settings.set_editor_properties({"Pontoons": pontoons, "BuoyancyCoefficient": .94,
                "BuoyancyDamp": 550., "BuoyancyDamp2": .8, "bApplyDragForcesInWater": True,
                "DragCoefficient": 5., "bApplyRiverForces": True, "WaterShorePushFactor": .015,
                "WaterVelocityStrength": .018, "MaxWaterForce": 167.})
            part.set_editor_property("buoyancy_data", settings)
            changed.add("pontoons")
    if changed != {"mesh", "pontoons"}:
        raise RuntimeError(f"Unexpected Epic buoyancy layout {changed}")
    add_scan(bp)
    u.BlueprintEditorLibrary.compile_blueprint(bp)
    return assets.save(bp)
