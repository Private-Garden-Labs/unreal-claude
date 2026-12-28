"""Small mixed groups of mallards beside actual Water splines.

The artist chooses a neighbourhood. Dry banks, steep reaches, turbulent
mid-channel flow and deep water are rejected before creating any actors.
The swim, head movement and ripples are driven by shared material code.
"""
from dataclasses import dataclass
from math import atan2, cos, sin, tau, radians, degrees, hypot, isfinite, ceil
from Hamlet.joinery import Design, add, sub, mul, unit, cross, colour, tint, mix

BLACK = colour("171817")
CREAM = colour("e4d8bb")
TEAL = colour("15413a")
BRONZE = colour("763e2a")
SPECULUM = colour("243b70")
OCHRE = colour("aa834b")
RUSSET = colour("62402c")
TAG = "Vale.Waterfowl"


def loft(m, profile, tone, n=16, y=0.):
    """Elliptical cross-sections x, z, half width, half height. Front is +X."""
    def point(i,j):
        x,z,a,b = profile[i]
        t = tau*j/n
        return x, y+a*cos(t), z+b*sin(t)

    def normal(i,j):
        tangent = sub(point(i,j+1),point(i,j-1))
        along = sub(point(min(i+1,len(profile)-1),j),point(max(i-1,0),j))
        return unit(cross(tangent,along))

    for i in range(len(profile)-1):
        for j in range(n):
            col = tone(i,(j+.5)*tau/n) if callable(tone) else tone
            ring = ((i,j),(i,j+1),(i+1,j+1),(i+1,j))
            m.face("fowl",[point(k,t) for k,t in ring],col,
                   smooth=[normal(k,t) for k,t in ring])
    for i,sign in ((0,-1),(-1,1)):
        col = tone(i,0.) if callable(tone) else tone
        m.face("fowl",[point(i,sign*j) for j in range(n)],col)


def wake(m):
    """Pairs of narrow, diverging bow waves. Zero opacity at both ends."""
    for side in (-1,1):
        for wave in range(2):
            def point(s,t):
                x = .182-.746*t-.042*wave
                width = .034+.029*t
                y = .019+.196*t**.48+.071*t*t+.052*wave+(s-.46)*width
                return x,side*y,.016-.004*t
            for i in range(16):
                uv = [(0,i/16),(1,i/16),(1,(i+1)/16),(0,(i+1)/16)]
                m.face("wake",[point(*p) for p in uv],(.63,.77,.744),uv)


def bird(m, drake):
    """Bill, cap, neck ring, breast, folded flights and speculum."""
    def body(i,a):
        if not drake:
            return m.varied(mix(OCHRE,RUSSET,.47+.162*sin(4*a+2.6*i)),.22)
        if i >= 7 and sin(a)>-.55:
            return BRONZE
        if i <= 2:
            return CREAM if i==1 and sin(a)>.31 else BLACK
        return m.varied(colour("c1bba8") if sin(a)<.52 else colour("817664"),.052)

    loft(m,[(-.281,.121,.023,.005),(-.249,.106,.045,.009),(-.199,.068,.071,.036),
            (-.157,.041,.086,.055),(-.097,.033,.097,.072),(-.021,.031,.103,.08),
            (.041,.033,.102,.081),(.088,.037,.089,.073),(.132,.043,.071,.067),
            (.168,.047,.044,.049),(.181,.05,.019,.027)],body,20)
    for side in (-1,1):
        def wing(i,a):
            if i<2:
                return BLACK
            if i<5 and sin(a)<.05:
                return SPECULUM if i==3 else CREAM
            if not drake:
                return m.varied(mix(OCHRE,RUSSET,.53+.26*sin(5*a+2.2*i)),.28)
            return m.varied(colour("958d7d"),.127)
        loft(m,[(-.246,.112,.006,.003),(-.213,.097,.013,.008),(-.172,.081,.017,.021),
                (-.155,.079,.022,.026),(-.104,.076,.029,.035),(-.092,.075,.031,.038),
                (-.036,.075,.036,.042),(.019,.074,.032,.039),(.051,.073,.019,.029),
                (.069,.072,.005,.012)],wing,16,side*.067)
        for k in range(6):
            # Layered shafts of the secondary feathers sit just above the flank.
            a,b = -.076+.018*k,.055+.004*k
            c = colour("544b3d") if drake else colour("c39a61")
            m.rod((a-.035,.095*side,b+.007),(a+.027,.1*side,b-.003),.0025,c,"fowl",5,.0004)
    if drake:
        for i in (-1,1):
            m.rod((-.206,.009*i,.096),(-.232,.008*i,.132),.006,BLACK,"fowl",6)
            m.rod((-.232,.008*i,.132),(-.215,.008*i,.14),.006,BLACK,"fowl",6,.002)
    # The upper bill and the dark terminal nail sit over a thin bottom plate.
    neck = BRONZE if drake else OCHRE
    m.rod((.104,0,.068),(.119,0,.126),.071,neck,"fowl",18,.044,smooth=True)
    m.rod((.117,0,.119),(.122,0,.136),.047,CREAM if drake else OCHRE,"fowl",18,.043,smooth=True)
    m.rod((.121,0,.132),(.133,0,.193),.044,TEAL if drake else OCHRE,"fowl",18,.054,smooth=True)

    def head(i,a):
        if drake:
            return mix(TEAL,colour("226755"),max(0.,cos(a*3.+.42))*.37)
        return RUSSET if sin(a)>.63 or .0<sin(a)<.35 else colour("bc9364")

    loft(m,[(.074,.197,.021,.022),(.085,.199,.037,.041),(.106,.201,.049,.054),
            (.131,.201,.055,.061),(.156,.203,.053,.061),(.18,.201,.045,.052),
            (.2,.196,.035,.037),(.209,.192,.023,.019)],head,20)
    bill = colour("cfaf4b") if drake else colour("a36637")
    loft(m,[(.184,.187,.029,.011),(.207,.182,.033,.013),(.234,.177,.034,.01),
            (.268,.175,.035,.008),(.285,.174,.022,.006),(.289,.174,.011,.003)],bill,14)
    loft(m,[(.2,.171,.026,.004),(.236,.167,.031,.005),(.272,.168,.03,.004),
            (.286,.171,.016,.002)],tint(bill,.52),12)
    loft(m,[(.277,.181,.009,.002),(.284,.18,.01,.003),(.291,.177,.006,.002)],BLACK,10)
    for side in (-1,1):
        m.rod((.219,.017*side,.19),(.226,.016*side,.19),.0022,BLACK,"fowl",6)
        for y,z,r,shade in ((.047,.218,.0104,colour("735a37")),(.05,.218,.0087,BLACK),
                            (.053,.221,.0023,CREAM)):
            x = .166 if shade==CREAM else .163
            m.rod((x,side*(y-.005),z),(x,side*(y+.001),z),r,shade,"fowl",12)
    wake(m)


def library():
    d = Design("Mallard",7025)
    bird(d.mesh("Drake",False),True)
    bird(d.mesh("Duck",False),False)
    return d


@dataclass(frozen=True)
class Roost:
    name: str
    x: float
    y: float
    z: float
    yaw: float
    depth: float
    shore: float


def habitat(field, colonies, ground=None):
    """Return placements in metres. Call ground(x,y) for actual bed elevation if supplied."""
    flock, names = [], set()
    for request in colonies:
        name, cx, cy = request["name"], request["x"], request["y"]
        count, radius = request.get("count",3),request.get("radius",22.)
        if not name or not isinstance(name,str) or name.casefold() in names:
            raise ValueError(f"Missing or duplicate colony {name}")
        names.add(name.casefold())
        if not isinstance(count,int) or not 1<=count<=32 or not 1<=radius<=60 or not all(
                isfinite(v) for v in (cx,cy)):
            raise ValueError(f"Invalid neighbourhood for {name}")
        # A local stencil estimates shelf depth and water-surface grade. Prefer
        # low, gently shelving margins rather than an arbitrary open-water XY.
        local = [knot for reach in getattr(field,"stations",{}).get("rivers",{}).values()
                 for knot in reach if len(knot)>=5 and
                 hypot(knot[0]-cx,knot[1]-cy)<radius+knot[3]+1.]
        choices, spacing = [], .48
        width = ceil(radius/spacing)
        for i in range(-width,width+1):
            for j in range(-width,width+1):
                distance = spacing*hypot(i,j)
                if distance>radius:
                    continue
                x,y = cx+i*spacing, cy+(j+.217*sin(1.43*i))*spacing
                if any(hypot(x-a,y-b)<r for a,b,r in request.get("exclude",())):
                    continue
                d,z = field(x,y)
                if not -3.4<d<-1.29:
                    continue
                # Keep out of the central 55 percent of a sampled channel.
                # Fast sections are excluded all the way to their banks.
                if any(hypot(x-k[0],y-k[1])<k[3]*(1. if abs(k[4])>1.55 else .55) for k in local):
                    continue
                depth = z-ground(x,y) if ground else -.29*d
                if not .33<depth<1.047:
                    continue
                x0,x1 = field(x-.5,y), field(x+.5,y)
                y0,y1 = field(x,y-.5), field(x,y+.5)
                slope = hypot(x1[1]-x0[1],y1[1]-y0[1])
                if slope>.032:
                    continue
                heading = atan2(x1[0]-x0[0],y0[0]-y1[0])
                # Keep the whole paddling ellipse and a 30 cm body radius in water.
                valid = True
                for k in range(10):
                    t = tau*k/10
                    a,b = .811*cos(t),.581*sin(t)
                    px,py = x+a*cos(heading)-b*sin(heading),y+a*sin(heading)+b*cos(heading)
                    edge,level = field(px,py)
                    if edge>-.64 or abs(level-z)>.03 or (ground and level-ground(px,py)<.226):
                        valid=False
                        break
                if valid:
                    score = distance*.127 + abs(d+1.79)*.41 + abs(depth-.528)*1.24 + 6.7*slope
                    choices.append((score,Roost(name,x,y,z,degrees(heading),depth,-d)))
        for _,seat in sorted(choices,key=lambda item:item[0]):
            if any(hypot(seat.x-other.x,seat.y-other.y)<1.86 for other in flock):
                continue
            flock.append(seat)
            count-=1
            if not count:
                break
    return flock


def place(world, field, colonies, *, ground=None, refresh=False, refresh_materials=False):
    """Update named waterfowl groups only. Omit a bird when no safe margin remains."""
    import unreal as u
    from Hamlet import workshop, weirfold
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()!=world:
        raise ValueError("Expected the current Unreal editor world")
    colonies = list(colonies)
    seats = habitat(field,colonies,ground)
    editor = workshop.ACTORS
    scope = {weirfold.site_tag(c) for c in colonies}
    old = [a for a in editor.get_all_level_actors()
           if a.actor_has_tag(TAG) and any(a.actor_has_tag(t) for t in scope)]
    writer = workshop.Writer(refresh,refresh_materials)
    writer.bake_all(library())
    placed = []
    try:
        for index,seat in enumerate(seats):
            name = "Drake" if index%3==0 else "Duck"
            pos = u.Vector(100.*seat.x,100.*seat.y,100.*seat.z)
            actor = editor.spawn_actor_from_class(u.StaticMeshActor,pos,u.Rotator(0.,0.,seat.yaw))
            if not actor:
                raise RuntimeError(f"Failed to place {seat.name} {name}")
            placed.append(actor)
            actor.set_actor_label(f"{seat.name} | {name} {index+1:02d}")
            actor.set_folder_path("Vale/Fauna/"+seat.name.replace("/","_"))
            actor.set_editor_property("tags",[TAG,weirfold.site_tag(dict(name=seat.name))])
            comp = actor.static_mesh_component
            comp.set_editor_property("static_mesh",writer.assets[name])
            comp.set_editor_property("bounds_scale",5.2)
            comp.set_collision_profile_name("NoCollision")
            actor.set_actor_enable_collision(False)
            comp.set_cull_distance(5900.)
            workshop.log(f"{seat.name} {name} xyz ({seat.x:.2f},{seat.y:.2f},{seat.z:.2f})"
                         f" depth {seat.depth:.2f} m, margin {seat.shore:.2f} m")
    except Exception:
        if placed:
            editor.destroy_actors(placed)
        raise
    if old and not editor.destroy_actors(old):
        raise RuntimeError("Could not replace the previous flock")
    wanted = sum(c.get("count",3) for c in colonies)
    workshop.log(f"Found habitat for {len(placed)} of {wanted} birds, {len(old)} replaced.")
    return placed
