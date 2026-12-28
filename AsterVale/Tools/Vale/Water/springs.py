"""Fit short, gravity-driven springs to the heads of native Water rivers.

The head is station zero. Positive u runs downstream and v to the right.
Positions, widths and elevations are in world metres. The local h coordinate
is a height above the nominal water level at station zero. The rock author
and the water author share the same socket, including after spline edits.
"""

from dataclasses import dataclass, field
import math
from random import Random
from struct import Struct

from . import riffles, spill, suspension, survey


TAG = "ValeSpring."
OWNER = "Vale.Generated.Springs"
MATERIAL = "Springs/M_Headwater"
CUTOFF = 132.
PHASES = 24
STEPS = 19
_UV = Struct("<ee")


@dataclass(frozen=True)
class Profile:
    lip_u: float
    head: float
    impact_u: float
    width: float
    half_open: float
    skylight: float = field(default=.58,kw_only=True)


PROFILES = {
    "Greywash": Profile(-.64, .80, .71, .72, .57,skylight=.16),
    "Snowmelt": Profile(-.91, 1.26, .89, 1.28, .89,skylight=.58),
}


@dataclass(frozen=True)
class Socket(Profile):
    name: str
    origin: tuple
    axis: tuple
    grade: float
    speed: float
    radius: float
    water: object = field(compare=False, repr=False)

    @property
    def yaw(self):
        return math.degrees(math.atan2(self.axis[1], self.axis[0]))

    @property
    def right(self):
        return -self.axis[1], self.axis[0]

    def xy(self, u, v=0.):
        x, y, _ = self.origin
        c, s = self.axis
        return x+c*u-s*v, y+s*u+c*v

    def xyz(self, u, v=0., h=0.):
        return (*self.xy(u, v), self.origin[2]+h)

    def uv(self, x, y):
        p, q = x-self.origin[0], y-self.origin[1]
        c, s = self.axis
        return p*c+q*s, q*c-p*s

    def level(self, u, v=0.):
        """Nominal world water elevation, including bends past the first knot."""
        return self.water(*self.xy(u,v))[1]

    @property
    def lip(self):
        return self.xyz(self.lip_u, 0., self.head)

    @property
    def impact(self):
        return (*self.xy(self.impact_u), self.level(self.impact_u))


def socket(t, name, profile=None):
    """Return one rock aperture from a Terrain or directly from a HydroField."""
    water = getattr(t, "water", t)
    key = name.removeprefix("River_")
    spec = PROFILES[key] if profile is None else profile
    line = water.stations["rivers"]["River_"+key]
    if len(line)<2 or len(line[0])<6:
        raise ValueError(f"{key} needs two Water stations with velocity and depth")
    x,y,z,r,speed,depth = line[0][:6]
    a,b,c = line[1][:3]
    length = math.hypot(a-x,b-y)
    if not (all(math.isfinite(v) for v in (*line[0][:6],a,b,c,*vars(spec).values()))
            and length>.001 and z>=c and min(speed,depth,r,spec.head)>0.
            and spec.lip_u<0.<spec.impact_u and 0.<spec.width*.5<spec.half_open<r
            and 0.<=spec.skylight<=1.):
        raise ValueError(f"Invalid source dimensions or gradient at {key}")
    result = Socket(**vars(spec), name=key, origin=(x,y,z), axis=((a-x)/length,(b-y)/length),
                    grade=(c-z)/length, speed=speed, radius=r, water=water)
    reach = water.channel(*result.impact[:2])
    if not reach or reach.name!="River_"+key or result.impact[2]>z+.005:
        raise ValueError(f"The outlet no longer lands in {key}")
    return result


def sockets(t, profiles=PROFILES):
    return {key:socket(t,key,spec) for key,spec in profiles.items()}


# Narrow ledges part the flow into three broad runnels. Shorter filaments
# tear away at either side. Jet.launch scales the horizontal range here.
FEEDS = (
    spill.Jet(-.306, .305, .928, -.025, 1.24, .81),
    spill.Jet(-.028, .374, 1.083, .042, 3.75, .99),
    spill.Jet(.292, .304, .981, .018, 6.39, .87),
    spill.Jet(-.315, .069, .938, -.114, 7.07, .78, True),
    spill.Jet(-.142, .086, 1.132, -.063, 5.41, .83, True),
    spill.Jet(.139, .051, .912, .095, 8.19, .62, True),
    spill.Jet(.296, .081, 1.08, .069, 4.77, .77, True),
)


def _surface(s, u, v, facets):
    p = s.xy(u,v)
    if facets is None:
        # A local forecast runs without the editor. Authoring samples the
        # actual sloping triangles exported by the native Water component.
        n = math.hypot(1.,s.grade)
        return s.level(u,v), (-s.grade/n,0.,1./n)
    sample = facets.sample(*p)
    if not sample or abs(s.level(u,v)-sample[0]) > .16:
        raise ValueError(f"{s.name} loses its receiving surface at {p}")
    a,b,c = sample[1]
    x,y = s.axis
    return sample[0], (a*x+b*y,b*x-a*y,c)


@dataclass
class SpringMesh:
    source: Socket
    vertices: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    landings: list = field(default_factory=list)
    landing_normals: list = field(default_factory=list)
    contacts: list = field(default_factory=list)
    speeds: list = field(default_factory=list)
    starts: list = field(default_factory=list)
    extent: float = 0.

    @property
    def asset(self):
        return "Springs/SM_Source_"+survey.digest((self.vertices,self.faces))

    def grid(self, nx, ny, sample):
        """Local metre-space positions followed by normal, UV0 and linear RGBA."""
        for j in range(ny+1):
            for i in range(nx+1):
                raw = sample(i/nx,j/ny)
                # The LOD builder uses half UVs and byte colours. Matching
                # their precision here keeps the moving intersection stable
                # when a small phase error is amplified by the sheet curl.
                vertex = (tuple(round(v,6) for v in raw[:6])
                          + _UV.unpack(_UV.pack(*raw[6:8]))
                          + tuple(round(v*255.)/255. for v in raw[8:11])
                          + (round(self.source.skylight*255.)/255.,))
                k = len(self.vertices)
                self.vertices.append(vertex)
                if i and j:
                    self.faces.extend(((k-nx-2,k-nx-1,k-1),(k-1,k-nx-1,k)))


def _jet(patch, jet, facets):
    """Solve each column against the local water plane independently."""
    s = patch.source
    travel = s.impact_u-s.lip_u
    flight_steps = STEPS
    columns = 4 if jet.fine else 11
    velocities = {}
    def point(a,b):
        initial = s.width*(jet.centre+(a-.5)*jet.breadth)
        # A broken bedding plane sets the depth of the fissure. The narrow
        # streams fan out towards their surveyed targets after clearing rock.
        crack = 2.*initial/s.width
        head = s.head+min(.048,.038*s.width)*(
            .42*math.sin(5.1*crack+.18)+.24*math.cos(10.2*crack-.38)-.50*crack)
        outlet = initial*(.71+.078*math.sin(3.2*crack+.21))-.036*s.width
        if a not in velocities:
            reach = travel*(jet.launch+.019*math.sin(11.*initial+jet.phase))
            landing = s.lip_u+reach
            across = .78*initial+s.width*(jet.spread+.021*math.cos(15.*initial+jet.phase))
            stage,(nx,ny,nz) = _surface(s,landing,across,facets)
            drop = s.origin[2]+head-stage
            if drop<=.05:
                raise ValueError(f"{s.name} lip must stand above the receiving plane")
            time = math.sqrt(2.*drop/9.81)
            speed = reach/time
            velocities[a] = (reach,across,drop,time,speed)
            patch.speeds.append(speed)
            patch.starts.append(s.xyz(s.lip_u,outlet,head))
            patch.landings.append((*s.xy(landing,across),stage))
            c,d = s.axis
            patch.landing_normals.append((nx*c-ny*d,nx*d+ny*c,nz))
        reach,across,drop,time,speed = velocities[a]
        # Four samples sit behind the fracture and dissolve inside rock.
        # Two extra rows penetrate the receiving plane even when the last
        # visible row swings downstream on the steeper of the two channels.
        k = b*(flight_steps+6)-4.
        f = max(0., k)/flight_steps
        if f>1.:
            f = 1.+(k-flight_steps)*.084/max(.55,2.*drop+s.grade*reach)
        u = s.lip_u+reach*f+.55*min(k/4.,0.)
        v = outlet+(across-outlet)*f
        h = head-drop*f*f
        tangent = math.hypot(speed,9.81*f*time)
        normal = (9.81*f*time/tangent,0.,speed/tangent)
        x = initial*1.6+jet.phase
        y = (u-s.lip_u)/speed+.18*jet.phase
        rim = spill.smooth(0., .20 if jet.fine else .135, min(a,1.-a))
        fade = spill.smooth(-4.,-1.,k)*(1.-spill.smooth(flight_steps,flight_steps+2.,k))
        edge = 1.-spill.smooth(.53,.94,abs(crack))
        tint = (jet.density*rim*fade*(.54+.46*edge),min(f,1.),float(jet.fine),1.)
        # The cascade motion displaces in global axes. Include vertices that
        # swing into the throat from downstream, plus byte quantisation.
        amp = min(1., (tint[1]+1./255.)*1.9)*(.84+.56*tint[2])
        back = amp*(.087*1.38*abs(s.axis[0])+.079*abs(s.axis[1]))
        if u-back<=s.lip_u+.55:
            swing = amp*(.087*1.38*abs(s.axis[1])+.079*abs(s.axis[0]))
            patch.extent = max(patch.extent,abs(v)+swing)
        return u,v,h,*normal,x,y,*tint
    patch.grid(columns,flight_steps+6,point)


def _plume(t, patch, facets):
    """Set the foam on the graded river, tapering into the downstream flow."""
    s = patch.source
    def point(a,b):
        v = (a-.5)*s.width*(1.17+.38*b)
        tail = (.92+.11*math.sin(14.2*a)+.098*math.cos(21.3*a+1.1))
        reach = min(2.42,.85+.77*s.speed)*tail
        u = s.impact_u-.4+b*(reach+.4)
        x,y = s.xy(u,v)
        stage,n = _surface(s,u,v,facets)
        depth = stage-t.ground(x,y)
        edge = spill.smooth(0.,.29,min(a,1.-a))*spill.smooth(0.,.16,b)
        edge *= (1.-spill.smooth(.24,.94,b))*spill.smooth(.24,.43,depth)
        # Split the local whitewater between the falling columns. Preserve
        # the transparent return along the banks instead of a white disc.
        edge *= .58+.135*math.cos(17.6*a-.74+2.7*b)+.085*math.sin(33.*a+5.1*b)
        height = .009+edge*(.014+.025*math.exp(-((u-s.impact_u)*6.)**2))
        if edge >= .10:
            patch.contacts.append((x,y,stage))
        return (u,v,stage-s.origin[2]+height,*n, v*1.85,(u-s.impact_u)*1.62-24.,
                edge,1.,.63,1.)
    patch.grid(18,26,point)


def _drops(patch, facets):
    """Short returning beads in the low end of the existing spray band."""
    s = patch.source
    rng = Random(survey.digest(s.name))
    for j in range(round(22.*s.width)):
        u = s.impact_u+rng.uniform(-.08,.14)
        v = s.width*rng.uniform(-.29,.29)
        z = _surface(s,u,v,facets)[0]-s.origin[2]-.086
        angle = rng.uniform(-.91,.91)
        c,d = math.cos(angle),math.sin(angle)
        # Vertex colours have eight bits per channel. Avoid the launch
        # phase wrapping through zero and creating a 6 m/s geyser.
        phase = round(255.*(j%10+rng.uniform(.042,.095))/9.761)/255.
        side = rng.uniform(.006,.014)
        stride = rng.uniform(.11,.29)
        normal = (c*stride,d*stride,math.sqrt(1.-stride*stride))
        power = rng.uniform(.41,.78)
        def point(a,b):
            r = side*(2.*a-1.)
            return (u-d*r,v+c*r,z+2.7*side*(b-.5),*normal,a,b-52.,power,phase,1.,1.)
        patch.grid(1,1,point)


def plan(t,profiles=PROFILES,*,sections=None):
    """Build the same pair of local meshes for offline review and placement."""
    patches = {}
    for key,s in sockets(t,profiles).items():
        facets = riffles.Surface(sections["River_"+s.name]) if sections is not None else None
        patch = SpringMesh(s)
        for jet in FEEDS:
            _jet(patch,jet,facets)
        _plume(t,patch,facets)
        _drops(patch,facets)
        if (patch.extent>s.half_open or not patch.contacts
                or min(z-t.ground(x,y) for x,y,z in patch.landings)<=-suspension.LOW):
            raise ValueError(f"{s.name} needs a wider outlet or a deeper pool")
        patches[key] = patch
    return patches


def _shift(s,p,clock):
    """Reconstruct the shared cascade motion on a falling sheet, in world metres."""
    u,v,h,_,_,_,x,y,_,f,fine,_ = p
    phase = x*5.7+(y-clock)*12.2
    amp = min(1., round(f*255.)/255.*1.9)*(.84+.56*fine)
    a,b,c = s.xyz(u,v,h)
    return (a+amp*.087*(math.sin(phase)+.38*math.cos(phase*2.7+x)),
            b+amp*.079*math.cos(phase*.48),c+amp*.03*math.sin(phase*2.))


def swept(patch):
    """Project the last few deformed segments against the local receiving plane.

    Check actual columns, including both moving edges, at 24 points through
    just over five cycles. The GPU survey independently checks the projection.
    """
    s = patch.source
    start = index = 0
    for jet in FEEDS:
        stride = 5 if jet.fine else 12
        for column in range(stride):
            anchor = patch.landings[index]
            normal = patch.landing_normals[index]
            index += 1
            tail = [patch.vertices[start+column+row*stride] for row in range(STEPS,STEPS+7)]
            for frame in range(PHASES):
                last = None
                for p in tail:
                    pos = _shift(s,p,.113*frame)
                    distance = sum((pos[i]-anchor[i])*normal[i] for i in range(3))
                    if last is not None and height>0.>=distance:
                        w = height/(height-distance)
                        yield tuple(a+w*(b-a) for a,b in zip(last,pos))
                        break
                    last,height = pos,distance
                else:
                    raise ValueError(f"{s.name} loses water contact at phase {frame}, column {index}")
        start += stride*(STEPS+7)


def describe(patches):
    sites = {}
    for key,p in sorted(patches.items()):
        s = p.source
        sites[key] = dict(mesh=p.asset, triangles=len(p.faces), origin=list(s.origin),
                          yaw=s.yaw, grade=s.grade, speed=s.speed, width=s.width,
                            skylight_byte=round(255.*s.skylight),
                          lip=list(s.lip), impact=list(s.impact), axis=list(s.axis),
                          half_open=s.half_open, envelope_m=round(p.extent,4),
                          launch_m_s=[round(min(p.speeds),3),round(max(p.speeds),3)],
                          landings=len(p.landings), contacts=len(p.contacts), swept=PHASES*len(p.landings))
    return dict(sites=sites, instances=len(sites), sections=len(sites),material=MATERIAL,
                triangles=sum(q["triangles"] for q in sites.values()),
                low=suspension.LOW, high=suspension.HIGH)


def export_samples(patches,report,path):
    import json
    from pathlib import Path
    # Keep vertex order for the external LOD0 check. Geometry Script may
    # reorder vertices during the build so the game export matches by XYZ.
    points = {k:dict(landings=p.landings, contacts=p.contacts, swept=list(swept(p)),
                       planes=p.landing_normals, vertices=[v[:3]+v[6:12] for v in p.vertices])
              for k,p in patches.items()}
    target = Path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(dict(plan=report,samples=points),allow_nan=False,
                                 separators=(",",":")),encoding="utf-8")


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
                or not mesh or not mesh.get_path_name().startswith(assets.ROOT+"Springs/SM_Source_")):
            raise RuntimeError(f"Unmanaged or duplicate source actor {labels}")
        found[labels[0]] = actor
    return found


def _matches(actor,row):
    import unreal as u
    from . import assets
    if not actor:
        return False
    comp = actor.static_mesh_component
    mesh = comp.static_mesh
    mat = comp.get_material(0)
    loc,rot = actor.get_actor_location(),actor.get_actor_rotation()
    yaw_error = (rot.yaw-row["yaw"]+180.)%360.-180.
    return (mesh.get_path_name().split(".")[0]==assets.ROOT+row["mesh"]
            and mesh.get_num_triangles(0)==row["triangles"]
            and mesh.get_editor_property("allow_cpu_access")
            and mat and mat.get_path_name().split(".")[0]==assets.ROOT+MATERIAL
            and abs(yaw_error)+abs(rot.roll)+abs(rot.pitch)<.005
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
        raise RuntimeError(f"Unexpected spring sites {sorted(found.keys()^expected.keys())}")
    for key,actor in found.items():
        if not _matches(actor,expected[key]):
            raise RuntimeError(f"Incorrect spring geometry, gauge or visibility at {key}")
    return report


def inspect(world,t,*,region="Aster",profiles=PROFILES,samples=None):
    """Verify all loaded placements against the live native spline facets."""
    patches = plan(t,profiles,sections=riffles.water_sections(region))
    report = _check(world,region,describe(patches))
    if samples is not None:
        export_samples(patches,report,samples)
    return report


def material(refresh=False):
    from . import assets,spill_materials
    graph = assets.Material(MATERIAL,refresh)
    if graph.edit:
        spill_materials.curtain(graph,spring=True)
    return graph.save()


def install(world,t,*,region="Aster",profiles=PROFILES,names=None):
    """Update owned sources. The caller covers the lip, saves and reloads.

    Partial builds require all untouched actors to match the current river.
    A new mesh name follows a changed flight path or receiving surface.
    Existing mesh assets can be referenced by older maps and are retained.
    """
    import unreal as u
    from common import metres, static_mesh
    from . import assets
    patches = plan(t,profiles,sections=riffles.water_sections(region))
    report = describe(patches)
    active = set(patches) if names is None else set(names)
    previous = _existing(world,region)
    if active-patches.keys() or previous.keys()-patches.keys():
        raise ValueError("Unexpected spring identities. Check active profiles before placing")
    changes = {key for key,row in report["sites"].items() if not _matches(previous.get(key),row)}
    if changes-active:
        raise RuntimeError(f"Stale spring outside the requested selection {sorted(changes-active)}")
    finish = material() if changes else None
    prepared = {}
    for key in sorted(changes):
        patch = patches[key]
        existing = assets.LIB.does_asset_exist(assets.ROOT+patch.asset)
        mesh = riffles._mesh(patch,finish,False)
        if not mesh.get_editor_property("allow_cpu_access"):
            if existing:
                assets.backup(patch.asset)
            mesh.modify()
            mesh.set_editor_property("allow_cpu_access",True)
            assets.save(mesh)
        prepared[key] = mesh
    for key,mesh in prepared.items():
        s = patches[key].source
        actor = previous.get(key)
        if actor is None:
            actor = static_mesh(mesh,s.origin,region+" | "+key+" spring",yaw=s.yaw,
                                movable=True,solid=False,folder="Springs",visible=CUTOFF,
                                tags=[TAG+survey.key(region)+"."+key,"ValeCatchment."+survey.key(region)])
        else:
            actor.modify()
            actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            actor.set_actor_location_and_rotation(metres(s.origin),u.Rotator(0.,0.,s.yaw),False,True)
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
                                    "use_as_occluder": False,
                                    "bounds_scale": 1.24})
    _check(world,region,report)
    u.log(f"VALE_WATER {region} sources {sorted(patches)} updates={sorted(prepared)} "
          f"triangles={report['triangles']}")
    return report
