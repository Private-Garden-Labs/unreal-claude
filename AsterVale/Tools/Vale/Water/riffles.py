"""Short standing crests on exposed, shallow runs. All distances in metres.

Plan off the sampled Epic Water curves, never an XY placement list. Pure
Python planning and readback use the same local tests. Only install and
inspection import Unreal. The caller owns backup and saving of the map.
"""

from dataclasses import dataclass
from math import ceil, dist, floor, hypot, isfinite, sin, sqrt
from random import Random

from . import survey


PREFIX = "ValeRiffle."
MATERIAL = "Riffles/M_StandingWater"
OWNER = "Vale.Generated.Riffles"
CUTOFF = 73.
# Falling stage in a 60 cm gauge range is at most 22 cm. Give visible
# crests clearance at low stage even at the edge of a cell.
MIN_DEPTH = .32
# The half-precision WaterInfo target already rounds the surface down.
# Leave just enough separation for a grazing view of two translucent layers.
BIAS = .007


@dataclass(frozen=True)
class Profile:
    """A minimum gradient, local speed, spacing and stability seed.

    streams can restrict a pass to named HydroField river IDs. An empty
    tuple includes all rivers. Keep the profile fixed for partial rebakes.
    """
    grade: float = .036
    speed: float = 1.52
    separation: float = 22.
    seed: int = 117
    streams: tuple = ()

    def __post_init__(self):
        if not (0. < self.grade < 1. and 0. < self.speed < 4. and 10. <= self.separation <= 90.):
            raise ValueError("Invalid riffle grade, speed or spacing")


def ramp(lo, hi, x):
    u = min(1., max(0., (x-lo)/(hi-lo)))
    return u*u*(3.-2.*u)


@dataclass(frozen=True)
class Shoal:
    stream: str
    xyz: tuple
    forward: tuple
    width: float
    speed: float
    grade: float
    depth: float
    across: float
    score: float
    seed: int

    @property
    def key(self):
        return self.stream + "_" + survey.digest(self.xyz[:2])[:10]

    def point(self, along, lateral):
        dx, dy = self.forward
        return (self.xyz[0]+along*dx-lateral*dy,
                self.xyz[1]+along*dy+lateral*dx)


def _candidates(t, profile):
    # A scoured pocket can sit beneath a registered boulder. Landscape
    # depth alone then overstates the opening available to a crest. The
    # obstacle response already breaks the current through narrow slots.
    # Let the nearest open shelf compete for the standing wave instead.
    chutes = tuple(getattr(t,"rock_chutes",()))
    for u,v,r in chutes:
        if not (isfinite(u) and isfinite(v) and isfinite(r) and r>0.):
            raise ValueError("Rock chutes need finite XY and a positive radius")
    for name, points in sorted(t.water.stations["rivers"].items()):
        if profile.streams and name not in profile.streams:
            continue
        for i, p in enumerate(points):
            if not (0 < i < len(points)-1 and len(p) >= 6 and p[4] >= profile.speed):
                continue
            x, y, z, radius, speed, _ = p[:6]
            if radius < 1.25 or max(abs(x), abs(y)) > t.half - 6.:
                continue
            if any((x-u)**2+(y-v)**2 <= r*r for u,v,r in chutes):
                continue
            if min(dist(p[:2], end[:2]) for end in (points[0], points[-1])) < 6.:
                continue
            a, b = points[i-1], points[i+1]
            dx, dy = b[0]-a[0], b[1]-a[1]
            run = hypot(dx, dy)
            if run < .05:
                continue
            grade = (a[2]-b[2])/run
            if grade < profile.grade:
                continue
            dx, dy = dx/run, dy/run
            # Estimate the local ratio of current speed to shallow gravity
            # wave speed across the channel. Reject quiet water and dry shoals.
            probes = []
            for slot in (-.64, -.43, -.22, 0., .22, .43, .64):
                across = radius*slot
                sx, sy = x-dy*across, y+dx*across
                depth = z-t.ground(sx, sy)
                if not MIN_DEPTH < depth < 1.9:
                    continue
                ratio = speed / sqrt(9.81*depth)
                energy = (ramp(MIN_DEPTH, .53, depth) * ramp(.41, .96, ratio) *
                          (1.-.52*abs(slot)))
                probes.append((energy, depth, across))
            if len(probes) < 3:
                continue
            best, depth, across = max(probes)
            if best < .095:
                continue
            seed = int(survey.digest((name, x, y, profile.seed))[:12], 16)
            # Width contraction and slope favour the most energetic bank.
            # Bounded position-based variation prevents uniform spacing.
            squeeze = max(-.16, min(.28, (a[3]-b[3]) / run))
            energy = .64*best + .36*sum(v[0] for v in probes)/len(probes)
            score = energy*(1.+squeeze)*sqrt(grade)*speed*Random(seed).uniform(.73, 1.31)
            yield Shoal(name, (x, y, z), (dx, dy), radius*2., speed, grade,
                        depth, across, score, seed)


def select(t, profile=Profile()):
    """Local maxima are stable outside one neighbourhood of an edit.

    A global top-N list could evict an untouched shoal on another river.
    Winner selection never depends on which other peaks have been accepted.
    """
    # One cell spans the exclusion radius, so a candidate can only lose to
    # another in the same or an adjacent cell, even across a river junction.
    radius = profile.separation
    cells = {}
    peaks = list(_candidates(t, profile))
    def cell(p):
        return floor(p.xyz[0]/radius), floor(p.xyz[1]/radius)
    for site in peaks:
        cells.setdefault(cell(site), []).append(site)
    for site in peaks:
        x,y = cell(site)
        neighbours = (other for i in range(x-1,x+2) for j in range(y-1,y+2)
                      for other in cells.get((i,j), ()))
        if not any((other.score, other.seed) > (site.score, site.seed)
                   and dist(site.xyz[:2], other.xyz[:2]) < radius for other in neighbours):
            yield site


@dataclass
class Patch:
    site: Shoal
    vertices: list
    faces: list
    strands: int = 0

    @property
    def origin(self):
        return self.site.xyz

    @property
    def asset(self):
        return "Riffles/SM_Riffle_" + survey.digest((self.vertices, self.faces))


def water_sections(region):
    """Reconstruct UE 5.9's WaterInfo cross sections in world metres.

    The Water mesh interpolates triangles between adaptive stations. On a
    tight bend, projecting to the closest spline chord instead can leave
    foam floating visibly above the outside bank. Match AddVerticesForRiverSplineStep
    in WaterBodyRiverComponent.cpp, including its 5 cm squared-error threshold.
    No access to editor-only render buffers is required.
    """
    import unreal as u
    from . import vale_water as W
    result = {}
    for key, body in sorted(W._actors(region).items()):
        if not isinstance(body, u.WaterBodyRiver):
            continue
        scale = body.get_actor_scale3d()
        rot = body.get_actor_rotation()
        if (scale-u.Vector(1., 1., 1.)).length() > .0001 or abs(rot.pitch)+abs(rot.roll) > .0001:
            raise RuntimeError(f"Expected upright, unscaled WaterBodyRiver on {key}")
        s = body.get_water_spline()
        component = body.get_water_body_component()
        line = s.convert_spline_to_poly_line_with_distances(W.WORLD, 25.)
        if not line or len(line[1]) < 2:
            raise RuntimeError(f"Missing Water surface on {key}")
        sections = []
        for d in line[1]:
            p = s.get_location_at_distance_along_spline(d, W.WORLD)
            a = s.get_tangent_at_distance_along_spline(d, W.WORLD)
            b = s.get_up_vector_at_distance_along_spline(d, W.WORLD)
            dx, dy, dz = a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x
            k = s.get_input_key_value_at_distance_along_spline(d)
            r = component.get_river_width_at_spline_input_key(k)*.005/hypot(dx, dy, dz)
            # A rolled channel still has the same height on both banks.
            sections.append([(p.x*.01+side*dx*r, p.y*.01+side*dy*r, p.z*.01)
                             for side in (-1., 1.)])
        result[key] = sections
    return result


class Surface:
    """Barycentric stage and unit normal of the highest covering facet."""

    def __init__(self, sections):
        self.bins = {}
        for (a,b), (c,d) in zip(sections, sections[1:]):
            self._add(a,d,b)
            self._add(a,c,d)

    def _add(self, a, b, c):
        u,v,w = (p-q for p,q in zip(b,a))
        i,j,k = (p-q for p,q in zip(c,a))
        det = u*j-i*v
        if abs(det) < 1.e-7:
            return
        nx,ny = (v*k-w*j)/det, (w*i-u*k)/det
        h = hypot(nx, ny, 1.)
        facet = (a, j/det, -i/det, -v/det, u/det, w, k, (nx/h, ny/h, 1./h))
        def bins(axis):
            coords = (a[axis], b[axis], c[axis])
            return range(floor(min(coords)/4.), floor(max(coords)/4.)+1)
        for x in bins(0):
            for y in bins(1):
                self.bins.setdefault((x,y), []).append(facet)

    def sample(self, x, y):
        hit = None
        for (u,v,z),a,b,c,d,e,f,n in self.bins.get((floor(x/4.), floor(y/4.)), ()):
            m = a*(x-u)+b*(y-v)
            k = c*(x-u)+d*(y-v)
            if m >= -1.e-7 and k >= -1.e-7 and m+k <= 1.0000001:
                stage = z + m*e + k*f
                if hit is None or stage > hit[0]:
                    hit = stage, n
        return hit


def _strand(t, patch, along, lateral, span, slope, bend, seed, surface):
    """Emit one bowed, fragmentary rib and a wake that tapers downstream."""
    site = patch.site
    rng = Random(seed)
    crest = .08 + .087*site.speed
    lee = rng.uniform(.72, 1.33)*min(2.42, .62+.55*site.speed)
    columns = max(8, ceil(span/.154))
    rows = max(10, ceil((crest+lee)/.147))
    points = []
    phase = rng.random()
    chirp = 6.28*phase
    base = len(patch.vertices)
    energy = ramp(.32, 1.08, site.speed/sqrt(9.81*site.depth))
    weight = rng.uniform(.76, 1.)*(.46+.47*energy+.18*ramp(.04, .27, site.grade))
    for j in range(rows+1):
        flow = (j/rows)*(crest+lee)-crest
        tail = max(0., flow/lee)
        for i in range(columns+1):
            s = (i/columns-.5)*2.
            broad = sin(4.5*s+chirp)
            ripple = sin(9.2*s-chirp+.5*broad)
            y = lateral + .5*span*s + tail*(.058*s+.061*slope)
            front = bend*(1.-s*s)+slope*s+.092*broad+.029*ripple
            x = along + front + flow*(.9+.11*broad+.061*ripple)
            wx, wy = site.point(x, y)
            q = t.water.channel(wx, wy)
            if not q or q.name != site.stream or abs(q.stage-site.xyz[2]+site.grade*x) > .27:
                return False
            if surface is not None:
                hit = surface.sample(wx, wy)
                if not hit or abs(hit[0]-q.stage) > .22:
                    return False
                stage,normal = hit
            else:
                # Offline forecasts without a native section survey can
                # still estimate the placement and upper draw budget.
                stage = q.stage
                vx, vy, vz = q.velocity
                h = max(.01, hypot(vx, vy))
                n = (-vx*vz/h**2, -vy*vz/h**2, 1.)
                length = hypot(*n)
                normal = tuple(a/length for a in n)
            depth = stage - t.ground(wx, wy)
            mask = (ramp(MIN_DEPTH, .55, depth)*ramp(2.35, 1.4, depth)*
                    ramp(.15, .55, -q.bank)*ramp(1., .57, abs(s))*
                    ramp(-crest, -.007, flow)*ramp(1., .39, tail))
            # C.g encodes current in 4 m/s units.
            row = (wx-site.xyz[0], wy-site.xyz[1], stage-site.xyz[2]+BIAS,
                   *normal, flow, y, min(1., weight*mask),
                   min(.999, site.speed*.25), phase, 1.)
            points.append(tuple(round(value, 5) for value in row))
    if sum(p[8] > .07 for p in points) < .20*len(points):
        return False

    segments = []
    for j in range(rows):
        for i in range(columns):
            a = j*(columns+1) + i
            b = a + columns+1
            for triangle in ((a, a+1, b), (a+1, b+1, b)):
                p,q,r = (points[k] for k in triangle)
                cross = (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
                if cross >= -.00001:
                    return False
                segments.append(tuple(base+k for k in triangle))
    patch.vertices.extend(points)
    patch.faces.extend(segments)
    patch.strands += 1
    return True


def patch_at(t, site, surface=None):
    patch = Patch(site, [], [])
    rng = Random(site.seed)
    width = min(2.62, .41*site.width)
    # One main crest, broken and offset smaller returns and a downstream
    # run. Every strand has separate shear, span, bow and wake length.
    sign = -1. if site.across > 0 else 1.
    offset = site.across
    for j in range(rng.randint(3, 5)):
        primary = j == 0
        along = rng.uniform(-.31, .19) if primary else (-1.42, .58, 1.61, -2.37)[j-1] + rng.uniform(-.34, .34)
        lateral = offset if primary else offset + sign*site.width*rng.uniform(.09, .43)
        lateral = max(-.277*site.width, min(.277*site.width, lateral))
        span = width * rng.uniform(.83, 1.06) if primary else width*rng.uniform(.38, .82)
        span = min(span, .86*site.width-2.*abs(lateral))
        _strand(t, patch, along, lateral, span, rng.uniform(-.34, .34),
                rng.uniform(-.23, .42), rng.randrange(1 << 30), surface)
    return patch


def plan(t, profile=Profile(), *, sections=None):
    """Forecast with t.water alone, or conform to a specific native survey."""
    sites = {}
    surfaces = {k: Surface(rows) for k,rows in (sections or {}).items()}
    for site in select(t, profile):
        patch = patch_at(t, site, surfaces[site.stream] if sections is not None else None)
        if not patch.faces:
            continue
        if site.key in sites:
            raise ValueError(f"Duplicated riffle station {site.key}")
        sites[site.key] = patch
    return sites


def locality(point, bounds, profile):
    if bounds is None:
        return True
    if len(bounds) != 4 or not all(isfinite(a) for a in bounds):
        raise ValueError("Expected finite riffle bounds")
    a,b,c,d = bounds
    if a > c or b > d:
        raise ValueError("Inverted riffle bounds")
    x,y = point[:2]
    reach = profile.separation + 8.
    return a-reach <= x <= c+reach and b-reach <= y <= d+reach


def budget(sites):
    """Conservative visible section and triangle bounds from a square lattice.

    Inflate visibility by the half-diagonal of a 16 m cell and patch radius.
    Terrain occlusion and viewing direction can only lower this bound.
    """
    counts = {}
    step = 16
    for patch in sites.values():
        x,y,_ = patch.origin
        extent = max(hypot(p[0], p[1]) for p in patch.vertices)
        radius = CUTOFF + extent + step*sqrt(.5)
        for ix in range(floor((x-radius)/step), ceil((x+radius)/step)+1):
            for iy in range(floor((y-radius)/step), ceil((y+radius)/step)+1):
                if hypot(x-ix*step, y-iy*step) <= radius:
                    c,d = counts.get((ix, iy), (0,0))
                    counts[ix, iy] = c+1, d+len(patch.faces)
    return dict(patches=len(sites), draw_distance_m=CUTOFF,
                total_triangles=sum(len(p.faces) for p in sites.values()),
                max_visible_sections=max((v[0] for v in counts.values()), default=0),
                max_visible_triangles=max((v[1] for v in counts.values()), default=0))


def describe(sites):
    rows = {}
    for key, patch in sorted(sites.items()):
        s = patch.site
        rows[key] = dict(mesh=patch.asset, xyz=list(s.xyz), width=round(s.width, 3),
                         speed=round(s.speed, 3), grade=round(s.grade, 4), depth=round(s.depth, 3),
                         strands=patch.strands, triangles=len(patch.faces))
    return dict(sites=rows, **budget(sites))


def reconcile(expected, previous, bounds=None, profile=Profile()):
    """Only update changed sites. A partial build must also account for removals.

    Both inputs map station IDs to the xyz and mesh fields from describe().
    Unreported changes outside the working area are errors, never stale output.
    """
    if bounds is not None:
        locality((0., 0.), bounds, profile)
    if not previous:
        bounds = None
    change = {"place": [], "remove": [], "retain": []}
    for key in sorted(expected.keys() | previous.keys()):
        before, after = previous.get(key), expected.get(key)
        if (before and after and before["mesh"] == after["mesh"]
                and dist(before["xyz"], after["xyz"]) < .001):
            change["retain"].append(key)
            continue
        if not all(locality(row["xyz"], bounds, profile) for row in (before,after) if row):
            raise RuntimeError(f"Changed riffle outside edit bounds {key}. Widen the survey or rebuild in full")
        change["place" if after else "remove"].append(key)
    return change


def _existing(world, region):
    import unreal as u
    from . import assets
    prefix = PREFIX + survey.key(region) + "."
    gauge = "ValeCatchment." + survey.key(region)
    found = {}
    rows = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.StaticMeshActor):
        for tag in actor.tags:
            if not str(tag).startswith(prefix):
                continue
            k = str(tag)[len(prefix):]
            if not k or k in found or actor in found.values():
                raise RuntimeError(f"Ambiguous riffle identity {tag}")
            mesh = actor.static_mesh_component.static_mesh
            if (not actor.actor_has_tag(OWNER) or not actor.actor_has_tag(gauge)
                    or not mesh or not mesh.get_path_name().startswith(assets.ROOT + "Riffles/SM_Riffle_")):
                raise RuntimeError(f"Cannot manage an unrelated mesh with tag {tag}")
            p = actor.get_actor_location()
            found[k] = actor
            rows[k] = dict(mesh=mesh.get_path_name().split(".")[0][len(assets.ROOT):],
                           xyz=(p.x*.01, p.y*.01, p.z*.01))
    return found, rows


def _check(world, region, expected):
    import unreal as u
    from . import assets
    found, rows = _existing(world, region)
    diff = reconcile(expected["sites"], rows)
    if diff["place"] or diff["remove"]:
        raise RuntimeError(f"Stale riffle placement {diff}")
    for key,actor in found.items():
        comp = actor.static_mesh_component
        mat = comp.get_material(0)
        rot = actor.get_actor_rotation()
        if (not mat or mat.get_path_name().split(".")[0] != assets.ROOT + MATERIAL
                or comp.static_mesh.get_num_triangles(0) != expected["sites"][key]["triangles"]
                or abs(rot.yaw)+abs(rot.roll)+abs(rot.pitch) > .01
                or (actor.get_actor_scale3d()-u.Vector(1.,1.,1.)).length() > .0001):
            raise RuntimeError(f"Incorrect riffle geometry on {key}")
        if (comp.mobility != u.ComponentMobility.MOVABLE or comp.is_collision_enabled()
                or comp.get_editor_property("cast_shadow") or comp.get_editor_property("generate_overlap_events")
                or comp.get_editor_property("visible_in_ray_tracing")
                or abs(comp.get_editor_property("ld_max_draw_distance")-100.*CUTOFF) > .1):
            raise RuntimeError(f"Incorrect riffle gauge or draw settings on {key}")
    return expected


def inspect(world, t, *, region="Aster", profile=Profile(), samples=None):
    """Check all sites against the current Water and terrain after reloading.

    Optional samples is a JSON path in the caller's evidence directory. It
    allows check_riffles.py to compare rendered WaterInfo to the baked geometry.
    """
    sites = plan(t, profile, sections=water_sections(region))
    report = _check(world, region, describe(sites))
    if samples is not None:
        export_samples(sites, report, samples)
    return report


def export_samples(sites, report, path):
    import json
    from pathlib import Path
    points = {}
    for key,patch in sites.items():
        x,y,z = patch.origin
        points[key] = [(round(x+p[0],5), round(y+p[1],5), round(z+p[2]-BIAS,5))
                       for p in patch.vertices if p[8] >= .1]
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dict(plan=report, samples=points), allow_nan=False,
                                 separators=(",", ":")), encoding="utf-8")


def _mesh(patch, material, refresh):
    import unreal as u
    from . import assets
    return assets.mesh(patch.asset, material,
                       [u.Vector(*(100.*a for a in p[:3])) for p in patch.vertices],
                       [u.Vector(*p[3:6]) for p in patch.vertices],
                       [u.IntVector(*f) for f in patch.faces],
                       [u.Vector2D(*p[6:8]) for p in patch.vertices],
                       [u.LinearColor(*p[8:]) for p in patch.vertices], refresh=refresh)


def place(world, t, refresh=False, *, bounds=None, region="Aster", profile=Profile()):
    """Update owned, non-colliding gauged crests. The caller saves the map.

    A new region gets a full placement. A local change moves, adds or retires
    only affected crests. Old mesh packages may be used by other saved maps
    and are deliberately retained. Pass refresh=True only for source changes.
    """
    import unreal as u
    from common import ACTORS, metres, static_mesh
    from . import assets, spill_materials
    if refresh and bounds is not None:
        raise ValueError("Refresh the shared riffle material in a full build")
    sites = plan(t, profile, sections=water_sections(region))
    report = describe(sites)
    previous, existing = _existing(world, region)
    change = reconcile(report["sites"], existing, bounds, profile)
    prepared = {}
    if sites and (change["place"] or refresh):
        graph = assets.Material(MATERIAL, refresh)
        if graph.edit:
            spill_materials.riffle(graph)
        material = graph.save()
        for key in sites if refresh else change["place"]:
            prepared[key] = _mesh(sites[key], material, refresh)
    prefix = PREFIX + survey.key(region) + "."
    gauge = "ValeCatchment." + survey.key(region)
    for key in change["place"]:
        site = sites[key]
        actor = previous.get(key)
        if actor is None:
            actor = static_mesh(prepared[key], site.origin, region+" | Riffle "+key,
                                solid=False, visible=CUTOFF, movable=True, folder="Riffles",
                                tags=[prefix+key, gauge])
        else:
            actor.modify()
            actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            actor.set_actor_location_and_rotation(metres(site.origin), u.Rotator(), False, True)
            actor.set_actor_scale3d(u.Vector(1.,1.,1.))
            actor.static_mesh_component.set_editor_property("static_mesh", prepared[key])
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
    for key in change["remove"]:
        if not ACTORS.destroy_actor(previous[key]):
            raise RuntimeError(f"Could not retire managed riffle {key}")
    _check(world, region, report)
    u.log(f"VALE_WATER {region} riffles {budget(sites)} updates={change}")
    return dict(report, updates=change)
