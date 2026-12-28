"""Entrained air under an overfall, fitted to the actual stream landings.

Each plunge pool uses one movable mesh section. Its convex shells only
bound pixel coverage. The material integrates a moving veil of small air
bubbles through the submerged ray segment in front of the visible bed.
This layer complements the individual rising drops in spill.py. It does
not add a collision hull, a flow emitter, a shadow or a tick.
"""

from dataclasses import dataclass
import math

from . import spill, survey, suspension


TAG = "ValeAeration."
OWNER = "Vale.Generated.Aeration"
MATERIAL = "Plumes/M_Entrained"
CUTOFF = 28.
TOP = .12
# Circumscribe the analytic ellipsoid, including at a ring midpoint.
LONGITUDES, LATITUDES, HULL = 12, 8, 1.066
# Index in spill.FEEDS, position across the active stream, depth fraction
# and travel after entry. The outer two sparse sprays stay clear.
CORES = (
    # Keep the shallow branch above the submerged scarp and on the wet
    # side of the small landing rock by the first pair of jets.
    (1, .49, .49, .032), (1, .836, .69, .109),
    (2, .17, .64, .094), (2, .39, .98, .156), (2, .55, .81, .318),
    (2, .77, .77, .105), (3, .28, .62, .201), (3, .60, .89, .083),
    (3, .80, .53, .239),
)


@dataclass(frozen=True)
class Patch:
    asset: str
    origin: tuple
    cores: tuple
    clearances: tuple
    vertices: tuple
    faces: tuple


def decode(colour):
    """Reconstruct exactly the centimetre data available in the material."""
    red, green, blue, alpha = colour
    if not all(isinstance(v,int) and 0 <= v <= 255 for v in colour) or blue <= 0:
        raise ValueError(f"Bad plume data {colour}")
    rz, phase = blue*.01, alpha/255.
    return (((red-128)*.03, (green-128)*.03, -rz-TOP),
            ((.59+.13*phase)*rz, (.75-.16*phase)*rz, rz))


def _asset(cores):
    return "Plumes/SM_Air_"+survey.digest((cores,HULL,LONGITUDES,LATITUDES,TOP))


def shell(data, vertices, faces):
    """One closed, low fidelity shell. Do not duplicate the tip triangles."""
    centre, radii = decode(data)
    base = len(vertices)
    n,m = LONGITUDES,LATITUDES
    for j in range(m+1):
        pitch = math.pi*(j/m-.5)
        pole = j in (0,m)
        for i in range(1 if pole else n+1):
            u,v = (.5 if pole else i/n), j/m
            yaw = math.tau*u
            d = math.cos(pitch)*math.cos(yaw), math.cos(pitch)*math.sin(yaw), math.sin(pitch)
            pos = tuple(x+HULL*r*p for x,r,p in zip(centre,radii,d))
            normal = tuple(p/r for p,r in zip(d,radii))
            length = math.hypot(*normal)
            vertices.append((*pos, *(v/length for v in normal), u, v, *(k/255. for k in data)))
    tip = len(vertices)-1
    for j in range(m-1):
        for i in range(n):
            p = base+1+j*(n+1)+i
            if j == 0:
                faces.append((base,p+1,p))
            if j == m-2:
                faces.append((p,p+1,tip))
            else:
                faces.extend(((p,p+1,p+n+1),(p+1,p+n+2,p+n+1)))


def _limits(t,origin,data,boxes):
    """Cover both terrain diagonals under a conservative footprint.

    The centre and radius move together with the stage. A fixed solid
    therefore has to miss the whole vertical sweep through the gauge.
    """
    from .talus import _lower
    (x,y,z),(rx,ry,rz) = decode(data)
    x,y,z = x+origin[0],y+origin[1],z+origin[2]+suspension.LOW
    def negative(i,j):
        return -t.ground(i,j)
    gap = math.inf
    for i in range(-6,7):
        for j in range(-6,7):
            r2 = (max(0.,abs(i)-.5)**2+max(0.,abs(j)-.5)**2)/36.
            if r2 <= 1.:
                h = z-rz*math.sqrt(1.-r2)
                gap = min(gap,h+_lower(negative,x+rx*i/6.,y+ry*j/6.))
    for (x0,x1),(y0,y1),(z0,z1) in boxes:
        r2 = (max(0.,x0-x,x-x1)/rx)**2+(max(0.,y0-y,y-y1)/ry)**2
        if r2 <= 1.:
            extent = rz*math.sqrt(1.-r2)
            gap = min(gap,max(z-extent-z1,z0-z-extent-(suspension.HIGH-suspension.LOW)))
    return gap


def plan(t,falls):
    """Clip the low-gauge envelope to the bed and any fitted plunge talus."""
    patches = {}
    for site in falls:
        fall = spill.Fall.from_site(site)
        if not fall.entrainment:
            continue
        name = survey.key(site["name"])
        if name in patches:
            raise ValueError(f"Duplicate plunge site {name}")
        lip,origin = site["lip"],tuple(site["pool"])
        length = math.dist(lip[:2],origin[:2])
        a,b = (origin[0]-lip[0])/length,(origin[1]-lip[1])/length
        boxes = ()
        if site["name"] == "Seven Veils":
            from . import talus
            boxes = tuple(talus._box(row) for row in talus.placements(t))
        vertices,faces,cores,gaps = [],[],[],[]
        for k,(index,s,scale,advance) in enumerate(CORES):
            (u,v,_),_,_,_ = fall.vertex(spill.FEEDS[index],s,fall.flight)
            u += advance-length
            x,y = origin[0]+u*a-v*b,origin[1]+u*b+v*a
            dx,dy = round((x-origin[0])/.03),round((y-origin[1])/.03)
            distance,level = t.water(origin[0]+dx*.03,origin[1]+dy*.03)
            if distance > -.35 or abs(level-origin[2]) > .071:
                continue
            radius = round(min(.68,.038*9.81*fall.flight)*scale*100.)
            for cm in range(radius,23,-2):
                row = (128+dx,128+dy,cm,(39+71*k+fall.seed)%256)
                gap = _limits(t,origin,row,boxes)
                if gap >= .16:
                    cores.append(row)
                    gaps.append(round(gap,5))
                    shell(row,vertices,faces)
                    break
        if len(cores)<3:
            raise ValueError(f"{name} has no deep, open pool for the falling jets")
        patches[name] = Patch(_asset(cores),origin,tuple(cores),tuple(gaps),
                              tuple(vertices),tuple(faces))
    return patches


def describe(patches):
    sites = {}
    for name,p in patches.items():
        sites[name] = dict(mesh=p.asset,origin=list(p.origin),cores=[list(c) for c in p.cores],
                           clearance_m=min(p.clearances),triangles=len(p.faces),
                           depth_m=TOP+.02*max(c[2] for c in p.cores))
    return dict(sites=sites,instances=len(sites),material=MATERIAL,
                triangles=sum(q["triangles"] for q in sites.values()),
                volumes=sum(len(q["cores"]) for q in sites.values()))


def measure(record,grid,lift):
    """Intersect every ellipsoid with all touched WaterInfo texel rectangles.

    Check the full submerged chord against the captured bed at the lowest
    gauge and against the actual water level at this stage. Distances to
    the surface are invariant when surface and mesh move by the same lift.
    """
    if (not suspension.LOW-.001 <= lift <= suspension.HIGH+.001
            or record["material"]!=MATERIAL or record["instances"]!=len(record["sites"])
            or record["triangles"]!=sum(s["triangles"] for s in record["sites"].values())):
        raise ValueError("Invalid plume survey or gauge")
    total,checked,wet = 0,0,0
    findings,sites = [],{}
    for name,site in record["sites"].items():
        floor = stage = math.inf
        x0,y0,z0 = site["origin"]
        if (site["mesh"]!=_asset(site["cores"]) or not all(math.isfinite(q) for q in (x0,y0,z0))
                or site["triangles"]!=2*LONGITUDES*(LATITUDES-1)*len(site["cores"])
                or not math.isfinite(site["clearance_m"]) or site["clearance_m"]<.16):
            raise ValueError(f"{name} has a stale mesh or an invalid fitted depth")
        tested = set()
        for data in site["cores"]:
            (x,y,z),(rx,ry,rz) = decode(data)
            x,y,z = x0+x,y0+y,z0+z
            ia,ja = grid.texel(x-rx,y-ry)
            ib,jb = grid.texel(x+rx,y+ry)
            hits = 0
            for j in range(ja,jb+1):
                for i in range(ia,ib+1):
                    a,b = grid.world(i,j)
                    r2 = ((max(0.,abs(a-x)-.5*grid.dx)/rx)**2
                          +(max(0.,abs(b-y)-.5*grid.dy)/ry)**2)
                    if r2>1.:
                        continue
                    extent = rz*math.sqrt(1.-r2)
                    _,_,level,bed,encoded = grid.at(i,j)
                    if not all(math.isfinite(q) for q in (level,bed,encoded)):
                        raise ValueError(f"Bad WaterInfo values under {name}")
                    clearance,cover = z-extent+suspension.LOW-bed,level-lift-z-extent
                    floor,stage = min(floor,clearance),min(stage,cover)
                    checked += 1
                    hits += 1
                    tested.add((i,j))
                    wet += int(encoded>0. and clearance>=.08 and cover>=.025)
            if not hits:
                raise ValueError(f"{name} has an empty volume")
            total += 1
        if not tested:
            raise ValueError(f"{name} has no wet plume volume")
        sites[name] = dict(bed_m=floor,cover_m=stage,texels=len(tested))
        if floor<.08 or stage<.025:
            findings.append(f"{name} entrained air touches the bed or emerges above the waterline")
    if total!=record["volumes"] or checked!=wet:
        findings.append(f"Entrained air failed {checked-wet} wet contacts, {total} volumes found")
    return dict(sites=sites,volumes=total,checked=checked,wet=wet,findings=findings)


def material(refresh=False):
    from . import assets, spill_materials
    graph = assets.Material(MATERIAL,refresh)
    if graph.edit:
        spill_materials.plume(graph)
    return graph.save()


def _existing(world,region):
    import unreal as u
    from . import assets
    prefix = TAG+survey.key(region)+"."
    found = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
        labels = [str(tag)[len(prefix):] for tag in actor.tags if str(tag).startswith(prefix)]
        if not labels:
            continue
        mesh = actor.static_mesh_component.static_mesh
        if (len(labels)!=1 or not labels[0] or labels[0] in found or not actor.actor_has_tag(OWNER)
                or not actor.actor_has_tag("ValeCatchment."+survey.key(region))
                or not mesh or not mesh.get_path_name().startswith(assets.ROOT+"Plumes/SM_Air_")):
            raise RuntimeError(f"Unmanaged or duplicate aeration actor {labels}")
        found[labels[0]] = actor
    return found


def _matches(actor,row):
    import unreal as u
    from . import assets
    if not actor:
        return False
    comp = actor.static_mesh_component
    mesh,mat = comp.static_mesh,comp.get_material(0)
    loc,rot = actor.get_actor_location(),actor.get_actor_rotation()
    return (mesh.get_path_name().split(".")[0]==assets.ROOT+row["mesh"]
            and mesh.get_num_triangles(0)==row["triangles"]
            and mesh.get_num_sections(0)==1
            and mat and mat.get_path_name().split(".")[0]==assets.ROOT+MATERIAL
            and mat.get_editor_property("disable_depth_test")
            and mat.get_editor_property("two_sided")
            and mat.get_editor_property("translucency_lighting_mode")==
                u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL
            and abs(rot.yaw)+abs(rot.roll)+abs(rot.pitch)<.005
            and math.dist((loc.x*.01,loc.y*.01,loc.z*.01),row["origin"])<.001
            and (actor.get_actor_scale3d()-u.Vector(1.,1.,1.)).length()<.0001
            and comp.mobility==u.ComponentMobility.MOVABLE and not comp.is_collision_enabled()
            and not any(comp.get_editor_property(q) for q in ("cast_shadow","generate_overlap_events",
                                                               "visible_in_ray_tracing","use_as_occluder"))
            and abs(comp.get_editor_property("ld_max_draw_distance")-100.*CUTOFF)<.1)


def _check(world,region,report):
    found = _existing(world,region)
    expected = report["sites"]
    if found.keys()!=expected.keys():
        raise RuntimeError(f"Unexpected aeration sites {sorted(found.keys()^expected.keys())}")
    for key,actor in found.items():
        if not _matches(actor,expected[key]):
            raise RuntimeError(f"Incorrect plume geometry, gauge or visibility at {key}")
    return report


def inspect(world,t,falls,*,region="Aster"):
    """Check the reopened map against the same fitted stream landings."""
    return _check(world,region,describe(plan(t,falls)))


def install(world,t,falls,*,region="Aster",refresh=False):
    """Fit the optional volume to each enabled drop. Caller owns map saves."""
    import unreal as u
    from common import metres, static_mesh
    from . import riffles
    patches = plan(t,falls)
    report = describe(patches)
    previous = _existing(world,region)
    if previous.keys()-patches.keys():
        raise ValueError("Retire the unused Aeration actors before removing a plume site")
    changes = {key for key,row in report["sites"].items() if refresh or not _matches(previous.get(key),row)}
    if changes:
        source = material(refresh)
        prepared = {key:riffles._mesh(patches[key],source,refresh) for key in sorted(changes)}
        for key,mesh in prepared.items():
            origin = patches[key].origin
            actor = previous.get(key)
            if actor is None:
                actor = static_mesh(mesh,origin,region+" | "+key+" plunge",
                                    movable=True,solid=False,folder="Aeration",visible=CUTOFF,
                                    tags=[TAG+survey.key(region)+"."+key,"ValeCatchment."+survey.key(region)])
            else:
                actor.modify()
                actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
                actor.set_actor_location_and_rotation(metres(origin),u.Rotator(0.,0.,0.),False,True)
                actor.set_actor_scale3d(u.Vector(1.,1.,1.))
                actor.static_mesh_component.set_editor_property("static_mesh",mesh)
            comp = actor.static_mesh_component
            comp.set_cast_shadow(False)
            comp.set_cull_distance(CUTOFF*100.)
            comp.set_collision_profile_name("NoCollision")
            actor.set_actor_enable_collision(False)
            comp.set_editor_properties({"affect_distance_field_lighting": False,
                                        "generate_overlap_events": False,
                                        "visible_in_ray_tracing": False,
                                        "use_as_occluder": False})
    _check(world,region,report)
    u.log(f"VALE_WATER {region} aeration {sorted(patches)} updates={sorted(changes)} "
          f"triangles={report['triangles']}")
    return report
