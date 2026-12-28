"""Sparse underwater detritus with no spawned particle systems or CPU tick.

The geometry planner runs in ordinary Python. Editor calls are local to
place() and inspect(). The parent scene builder owns backup, save and reload.
Each actor follows an existing Vale catchment gauge without changing the
WaterInfo terrain, collisions, sunlight or the underlying water material.
"""

from dataclasses import dataclass
from math import ceil, cos, floor, hypot, isfinite, pi, radians, sin, sqrt
from random import Random

from . import survey


# Default 60 cm gauge span at stages 0..1, quantised in 2 cm steps.
LOW, HIGH = -.22, .38
# Conservative swept bounds include the rotating billboard corners.
SIDE, RISE = .17, .086
WAVES = .16
CUTOFF = 15.
PREFIX = "ValeSuspension."


@dataclass(frozen=True)
class Pocket:
    """Metres. Local X runs along the bridge, local Y through the opening."""
    name: str
    origin: tuple
    yaw: float
    radii: tuple
    depths: tuple
    count: int
    seed: int
    arch: tuple = ()  # spring elevation, clear radius, barrel width

    def __post_init__(self):
        if (not all(isfinite(x) for x in (*self.origin, self.yaw, *self.radii, *self.depths, *self.arch))
                or min(self.radii) <= 0. or self.depths[1] <= self.depths[0]
                or self.depths[0] <= WAVES + RISE or not 1 <= self.count <= 400
                or len(self.arch) not in (0, 3)):
            raise ValueError(f"Invalid submerged pocket {self.name}")

    def point(self, x, y, z):
        angle = radians(self.yaw)
        c, s = cos(angle), sin(angle)
        ox, oy, oz = self.origin
        return ox + c*x-s*y, oy + s*x+c*y, oz + z

    def headroom(self, x, y):
        """Conservative underside of an arch through a complete gauge cycle."""
        if not self.arch or abs(y) > self.arch[2]*.5 + SIDE + .19:
            return float("inf")
        spring, radius, _ = self.arch
        along = abs(x) + SIDE
        if along > radius - .11:
            return -float("inf")
        return spring + sqrt((radius-.11)**2 - along**2) - HIGH - RISE - .21


@dataclass(frozen=True)
class Fleck:
    centre: tuple
    size: int
    kind: int
    seed: tuple

    def vertices(self):
        # UV bands keep the size and silhouette exact through half-precision
        # storage. The shader cancels this vertical card before reorienting it.
        x, y, z = self.centre
        radius = (.32 + .15*self.size) * .01
        for u, v in ((0., 0.), (1., 0.), (0., 1.), (1., 1.)):
            yield ((x, y+(2.*u-1.)*radius, z+(2.*v-1.)*radius),
                   (u+2.*self.size, v+2.*self.kind))


def sites():
    """Use the same pack bridge dimensions as oldspan and the actual lake datum."""
    import basin
    import oldspan
    p = oldspan.MERE
    bay = 3
    if bay >= p.bays or bay in p.lost:
        raise ValueError("The historic arch selected for suspended particles has moved")
    origin = p.point((bay+.5)*oldspan.STEP, 0., p.lake)
    fen = next(row for row in basin.hydrology()["lakes"] if row["name"] == "Snipe Fen")
    return (
        Pocket("Packway", origin, p.yaw, (2.31, 6.65), (2.86, 5.94), 176, 771,
               (p.deck+oldspan.SPRING, oldspan.RADIUS, oldspan.WIDTH)),
        Pocket("Snipe", (-93.5, 91.25, fen["level"]), -24., (5.0, 3.64), (.39, .79), 112, 863),
    )


def _limits(x, radius):
    lo, hi = x-radius, x+radius
    return (lo, *range(ceil(lo), floor(hi)+1), hi)


def _clearance(site, centre, water, ground):
    x, y, z = site.point(*centre)
    bank, level = water(x, y)
    if abs(level-site.origin[2]) > .01 or bank > -.5 or water.channel(x, y) is not None:
        return None
    # Rotated swept square, including its diagonal. The terrain is bilinear
    # over one-metre cells, so maxima occur on endpoints or grid lines.
    r = SIDE*sqrt(2.)
    floor_z = max(ground(i, j) for j in _limits(y, r) for i in _limits(x, r))
    bed = z + LOW - RISE - floor_z - .02
    top = level - WAVES - z - RISE
    if bed < .135 or top < .10 or z > site.headroom(*centre[:2]):
        return None
    return bed, top


def plan(site, water, ground):
    rng = Random(site.seed)
    flecks = []
    floor_min = top_min = float("inf")
    for _ in range(site.count*40):
        a = rng.uniform(-pi, pi)
        r = sqrt(rng.random())
        x, y = site.radii[0]*r*cos(a), site.radii[1]*r*sin(a)
        z = -rng.uniform(*site.depths)
        margins = _clearance(site, (x, y, z), water, ground)
        if margins is None:
            continue
        if any((x-p.centre[0])**2 + (y-p.centre[1])**2 + (z-p.centre[2])**2 < .056**2 for p in flecks):
            continue
        # Seed, tint and drift rate. The fen has a higher proportion of
        # decomposing leaves. Most of the material in the vault is fine silt.
        kind = int(rng.random() < (.15 if site.arch else .37))
        size = rng.randint(4, 7) if kind else rng.randint(0, 4)
        flecks.append(Fleck((x, y, z), size, kind, (rng.random(), rng.random(), rng.random())))
        floor_min = min(floor_min, margins[0])
        top_min = min(top_min, margins[1])
        if len(flecks) == site.count:
            break
    if len(flecks) != site.count:
        raise ValueError(f"Only {len(flecks)} of {site.count} safe particles in {site.name}")
    stamp = survey.digest([(p.centre, p.size, p.kind, p.seed) for p in flecks])
    return flecks, dict(count=len(flecks), fibres=sum(p.kind for p in flecks), sha=stamp,
                        min_bed_m=round(floor_min, 4), min_surface_m=round(top_min, 4),
                        within_arch=sum(abs(p.centre[1]) < site.arch[2]*.5 for p in flecks) if site.arch else 0)


def _bounds(site, particles):
    for p in particles:
        x, y, z = p.centre
        z += site.origin[2]
        yield (x-SIDE, y-SIDE, z+LOW-RISE, x+SIDE, y+SIDE, z+HIGH+RISE)


def check_masonry(site, particles):
    """Lower bound against the actual authoring triangles, in bridge space.

    The test uses conservative triangle boxes for the barrel and each
    neighbouring pier. A positive gap proves separation for every phase and
    gauge setting. A box overlap is treated as a reason to review placement.
    """
    import oldspan
    if not site.arch:
        raise ValueError("The selected pocket has no arch")
    meshes = oldspan.design().meshes
    sweeps = list(_bounds(site, particles))
    minimum = float("inf")
    count = 0
    for name, shift in (("Pack_Arch", 0.), ("Pack_Pier", -oldspan.STEP*.5), ("Pack_Pier", oldspan.STEP*.5)):
        for section in meshes[name].sections.values():
            for tri in section.triangles:
                count += 1
                xs, ys, zs = zip(*(section.positions[i] for i in tri))
                a,b,c = min(xs)+shift, min(ys), min(zs)+oldspan.MERE.deck
                d,e,f = max(xs)+shift, max(ys), max(zs)+oldspan.MERE.deck
                for lo_x,lo_y,lo_z,hi_x,hi_y,hi_z in sweeps:
                    gap = max(lo_x-d, a-hi_x, lo_y-e, b-hi_y, lo_z-f, c-hi_z)
                    minimum = min(minimum, gap)
    if minimum <= 0.:
        raise ValueError(f"{site.name} swept bound intersects a masonry triangle box")
    return dict(triangles=count, min_masonry_m=round(minimum, 4))


def check_capture(site, particles, grid, lift=0.):
    """Check all swept XY footprints against a captured Epic WaterInfo layer."""
    cells = set()
    bed = surface = float("inf")
    current = 0.
    for p in particles:
        x, y, z = site.point(*p.centre)
        r = SIDE * sqrt(2.)
        a, b = grid.texel(x-r, y-r)
        c, d = grid.texel(x+r, y+r)
        for i in range(a, c+1):
            for j in range(b, d+1):
                u, v, water, ground, encoded = grid.at(i, j)
                water -= lift
                flow = grid.velocity(u, v)
                if (encoded <= 0. or abs(water-site.origin[2]) > .05
                        or ground >= z+LOW-RISE or water-WAVES <= z+RISE
                        or not flow or hypot(*flow) > .06):
                    raise ValueError(f"{site.name} failed swept clearance at {i}, {j}")
                cells.add((i, j))
                bed = min(bed, z+LOW-RISE-ground)
                surface = min(surface, water-WAVES-z-RISE)
                current = max(current, hypot(*flow))
    return dict(wet_texels=len(cells), min_gpu_bed_m=round(bed, 4),
                min_gpu_surface_m=round(surface, 4), max_current_m_s=round(current, 4))


MATERIAL = "M_Suspended"


def _asset_name(site, stamp):
    return "SM_Silt_" + survey.key(site.name) + "_" + stamp


def _mesh(site, particles, stamp, material, refresh):
    import unreal as u
    from . import assets
    verts, normals, triangles, uv, colours = [], [], [], [], []
    for p in particles:
        base = len(verts)
        for pos, tex in p.vertices():
            verts.append(u.Vector(*(v*100. for v in pos)))
            normals.append(u.Vector(1., 0., 0.))
            uv.append(u.Vector2D(*tex))
            colours.append(u.LinearColor(*p.seed, 1.))
        triangles.append(u.IntVector(base, base+1, base+2))
        triangles.append(u.IntVector(base+2, base+1, base+3))
    return assets.mesh(_asset_name(site, stamp), material, verts, normals,
                       triangles, uv, colours, refresh=refresh)


def _records(t, region, pockets):
    if pockets is None:
        pockets = sites()
    records = {}
    for site in pockets:
        ident = PREFIX + survey.key(region) + "." + survey.key(site.name)
        if ident in records:
            raise ValueError(f"Duplicate pocket {ident}")
        particles, info = plan(site, t.water, t.ground)
        records[ident] = site, particles, info
    return records


def _existing(world, region):
    import unreal as u
    found = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.StaticMeshActor):
        for tag in actor.tags:
            key = str(tag)
            if key.startswith(PREFIX + survey.key(region) + "."):
                if key in found or actor in found.values():
                    raise RuntimeError(f"Ambiguous pocket identity {key}")
                found[key] = actor
    return found


def inspect(world, t, *, region="Aster", pockets=None):
    """Read-only check of live transforms, draw distances and material links."""
    import unreal as u
    from common import metres
    from . import assets
    expected = _records(t, region, pockets)
    found = _existing(world, region)
    if found.keys() != expected.keys():
        raise RuntimeError(f"Missing or unexpected suspended matter {expected.keys() ^ found.keys()}")
    report = {}
    for ident, (site, particles, info) in expected.items():
        actor = found[ident]
        comp = actor.static_mesh_component
        mesh = comp.static_mesh
        material = comp.get_material(0)
        rot = actor.get_actor_rotation()
        if (not actor.actor_has_tag("ValeCatchment." + survey.key(region))
                or (actor.get_actor_location()-metres(site.origin)).length() > .1
                or abs((rot.yaw-site.yaw+180.) % 360. - 180.) > .01
                or abs(rot.roll)+abs(rot.pitch) > .01
                or (actor.get_actor_scale3d()-u.Vector(1., 1., 1.)).length() > .0001):
            raise RuntimeError(f"Incorrect gauge or placement for {ident}")
        if (not mesh or mesh.get_path_name().split(".")[0] != assets.ROOT + _asset_name(site, info["sha"])
                or mesh.get_num_triangles(0) != len(particles)*2
                or not material or material.get_path_name().split(".")[0] != assets.ROOT + MATERIAL):
            raise RuntimeError(f"Incorrect particle geometry or shader on {ident}")
        if (comp.mobility != u.ComponentMobility.MOVABLE or comp.is_collision_enabled()
                or comp.get_editor_property("cast_shadow") or comp.get_editor_property("generate_overlap_events")
                or comp.get_editor_property("visible_in_ray_tracing")
                or abs(comp.get_editor_property("ld_max_draw_distance") - CUTOFF*100.) > .1):
            raise RuntimeError(f"Incorrect draw or collision settings on {ident}")
        report[site.name] = dict(info, mesh=mesh.get_name(), triangles=mesh.get_num_triangles(0))
    return report


def place(world, t, refresh=False, *, region="Aster", pockets=None):
    """Install or reposition these two meshes. The caller saves and reopens its level.

    Pass a different tuple of Pocket definitions for a different catchment.
    Hydrology is sampled from t.water (the live spline field), bed from t.ground.
    """
    import unreal as u
    from common import metres, static_mesh
    from . import assets, spill_materials
    if pockets is not None:
        pockets = tuple(pockets)
    records = _records(t, region, pockets)
    found = _existing(world, region)
    if found.keys() - records.keys():
        raise ValueError(f"Retire obsolete suspended matter explicitly {found.keys() - records.keys()}")
    graph = assets.Material(MATERIAL, refresh)
    if graph.edit:
        spill_materials.suspended(graph)
    mat = graph.save()
    gauge = "ValeCatchment." + survey.key(region)
    prepared = {key: _mesh(site, p, a["sha"], mat, refresh) for key, (site,p,a) in records.items()}
    for key, (site, _, _) in records.items():
        asset = prepared[key]
        actor = found.get(key)
        if not actor:
            actor = static_mesh(asset, site.origin, region+" | Drift beneath "+site.name,
                                yaw=site.yaw, solid=False, visible=CUTOFF, movable=True,
                                folder="Suspension", tags=[key, gauge])
        else:
            actor.modify()
            actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            actor.set_actor_location_and_rotation(metres(site.origin), u.Rotator(0., 0., site.yaw), False, True)
            actor.set_actor_scale3d(u.Vector(1., 1., 1.))
            actor.static_mesh_component.set_editor_property("static_mesh", asset)
        comp = actor.static_mesh_component
        comp.set_cast_shadow(False)
        comp.set_cull_distance(CUTOFF*100.)
        comp.set_collision_profile_name("NoCollision")
        actor.set_actor_enable_collision(False)
        comp.set_editor_properties({"affect_distance_field_lighting": False,
                                    "generate_overlap_events": False,
                                    "visible_in_ray_tracing": False,
                                    "use_as_occluder": False,
                                    "bounds_scale": 1.08})
    result = inspect(world, t, region=region, pockets=pockets)
    u.log(f"VALE_WATER {region} suspended details {result}")
    return result
