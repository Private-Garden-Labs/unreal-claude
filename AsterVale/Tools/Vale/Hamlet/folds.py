"""Terrain-fitted pasture gates and dry stone. Positions are in world metres.

Generate a line of stock bays with run(), attach gate() or basin(), then
use the same list for reserve(), place() and verify(). The default plan
follows Greenbank and the old sheep station below Glass Tarn.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, degrees, hypot, isfinite, radians, sin
from Hamlet import drystone
from Hamlet.joinery import add, mix, rotate

TAG="Vale.Generated.Fold"
PREFIX="Vale.Fold."
SOUND=("Fold_Rake","Fold_Throughs","Fold_Ridge")
BROKEN=("Fold_Heel","Fold_Breach","Fold_Tumble")
PINS=("Fold_Gate","Fold_Posts")
BOWLS=("Fold_StoneBasin","Fold_DryBasin")
# Extra ways from the actual lane and tarn trail to the gates and open ground.
WALKS=(
    ("Greenbank gate",.732,[(-13.,-34.),(-13.207,-31.51),(-12.93,-28.71)]),
    ("Fold entrance",.79,[(-4.,-34.),(-3.92,-31.42),(-3.72,-28.),(3.21,-26.),(6.08,-25.72)]),
    ("Shepherds gate",.714,[(305.,-35.),(307.886,-31.85),(308.08,-29.65),(308.18,-26.)]),
    ("Lost return",.714,[(312.,-25.),(316.71,-26.57),(317.35,-28.91),(317.46,-31.72)]),
)


@dataclass(frozen=True)
class Mount:
    name:str
    mesh:str
    xyz:tuple
    yaw:float=0.
    pitch:float=0.
    stretch:float=1.

    def local(self,x,y,z=0.):
        # Positive Unreal pitch lifts the +X socket. Keep water level and
        # gateposts vertical, even on banks that need pitched wall sections.
        s,c=sin(radians(self.pitch)),cos(radians(self.pitch))
        return add(self.xyz,rotate((x*self.stretch*c-z*s,y,x*self.stretch*s+z*c),self.yaw))

    @property
    def tag(self):
        return PREFIX+self.name

    @property
    def reach(self):
        return 116. if self.mesh in BOWLS else (179. if self.mesh in BROKEN else 217.)


def angle(a,b):
    return degrees(atan2(b[1]-a[1],b[0]-a[0]))


def run(ground,key,points,*,sequence=SOUND):
    """Match both ends of each bay to the surveyed slope. Reject short pins."""
    if len(points)<2 or not sequence or not set(sequence)<=set(SOUND+BROKEN+("Fold_Creep",)):
        raise ValueError(f"{key} needs a line of wall bays")
    out=[]
    for a,b in zip(points,points[1:]):
        if any(len(p)!=2 or not all(map(isfinite,p)) for p in (a,b)):
            raise ValueError("A survey pin needs two finite coordinates")
        span=hypot(a[0]-b[0],a[1]-b[1])
        count=max(1,round(span/drystone.SPAN))
        if not 1.643<=span/count<=3.312:
            raise ValueError(f"{key} has short or badly spaced pins at {a}, {b}")
        for i in range(count):
            u,v=mix(a,b,i/count),mix(a,b,(i+1)/count)
            low,high=ground(*u),ground(*v)
            pitch=degrees(atan2(high-low,span/count))
            if not all(map(isfinite,(low,high))) or abs(pitch)>14.:
                raise ValueError(f"{key} has a steep or unsurveyed wall at {u}")
            j=len(out)
            mesh=sequence[j%len(sequence)]
            centre=(*mix(u,v,.5),(low+high)*.5)
            out.append(Mount(key+"."+str(j+1),mesh,centre,angle(u,v),pitch,
                             hypot(span/count,high-low)/drystone.SPAN))
    return out


def gate(ground,key,hinge,heading,*,ruin=False):
    """The jamb is 2.56 m along the heading. The leaf rests to the left."""
    x,y=hinge
    u,v,_=add((x,y,0.),rotate((drystone.GATE,0.,0.),heading))
    h=ground(x,y)
    if abs(ground(u,v)-h)>.208:
        raise ValueError(f"Gate {key} crosses a steep bank")
    return Mount(key,PINS[int(ruin)],(x,y,h),heading)


def basin(ground,key,centre,heading,*,dry=False):
    """Fit the two footings while keeping the rim and the water horizontal."""
    points=[add((*centre,0.),rotate((x,y,0.),heading)) for x in (-.68,0.,.68) for y in (-.348,.348)]
    levels=[ground(x,y) for x,y,_ in points]
    if max(levels)-min(levels)>.214:
        raise ValueError(f"Trough {key} needs a flatter site")
    return Mount(key,BOWLS[int(dry)],(*centre,(min(levels)+max(levels))*.5),heading)


def aster(t):
    g=t.ground
    plan=run(g,"Greenbank.Lane",[(-23.61,-29.56),(-20.9,-30.858),(-14.69,-31.588)])
    plan.append(gate(g,"Greenbank.Gate",(-14.5,-31.58),3.12))
    plan+=run(g,"Greenbank.Close",[(-11.756,-31.43),(-5.71,-31.462)],
              sequence=("Fold_Ridge","Fold_Rake","Fold_Creep"))
    plan+=run(g,"Greenbank.Pen",[(-2.024,-31.408),(3.36,-30.73),(7.63,-30.087),
             (8.05,-25.69),(6.94,-22.81),(2.052,-21.663),(3.547,-23.356)],
              sequence=("Fold_Throughs","Fold_Creep","Fold_Ridge","Fold_Rake","Fold_Throughs","Fold_Ridge"))
    plan.append(basin(g,"Greenbank.Spring",(5.481,-28.714),8.56))

    plan+=run(g,"Shepherds.Trail",[(300.683,-28.792),(303.48,-29.437),(306.61,-29.69)],
              sequence=("Fold_Tumble","Fold_Heel"))
    plan.append(gate(g,"Shepherds.Posts",(306.80,-29.692),.726,ruin=True))
    plan+=run(g,"Shepherds.Breach",[(309.527,-29.658),(312.416,-29.686),(315.482,-29.392)],
              sequence=("Fold_Breach","Fold_Tumble"))
    plan+=run(g,"Shepherds.Horn",[(319.224,-28.681),(321.306,-27.286),(322.18,-24.642),
             (321.41,-21.879),(319.297,-20.347),(317.23,-19.513)],
              sequence=("Fold_Tumble","Fold_Breach","Fold_Heel","Fold_Breach","Fold_Tumble"))
    plan.append(basin(g,"Shepherds.Basin",(313.111,-30.942),12.,dry=True))
    return plan


@dataclass(frozen=True)
class Box:
    x:float
    y:float
    c:float
    s:float
    hx:float
    hy:float

    def position(self,u,v):
        return self.x+self.c*u-self.s*v,self.y+self.s*u+self.c*v

    def distance(self,x,y):
        dx,dy=x-self.x,y-self.y
        a,b=abs(dx*self.c+dy*self.s)-self.hx,abs(dy*self.c-dx*self.s)-self.hy
        return hypot(max(0.,a),max(0.,b)) if a>0. or b>0. else max(a,b)

    def corners(self):
        return [self.position(i*self.hx,j*self.hy) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]

    def radius(self,c,s):
        return abs(c*self.c+s*self.s)*self.hx+abs(c*self.s-s*self.c)*self.hy

    def margin(self,other):
        """One proven separating plane suffices, even at rotated field corners."""
        return max(abs((self.x-other.x)*u+(self.y-other.y)*v)
                   -self.radius(u,v)-other.radius(u,v)
                   for u,v in ((self.c,self.s),(-self.s,self.c),(other.c,other.s),(-other.s,other.c)))

    def pasture(self,ellipse):
        """Exact closest edge in scaled axes, conservative distance in metres."""
        cx,cy,a,b=ellipse
        if min(a,b)<=0.:
            raise ValueError("Invalid grazing radius")
        if self.distance(cx,cy)<=0.:
            return -min(a,b)
        corners=[((x-cx)/a,(y-cy)/b) for x,y in self.corners()]
        best=float("inf")
        for (x,y),(u,v) in zip(corners,corners[1:]+corners[:1]):
            dx,dy=u-x,v-y
            f=max(0.,min(1.,-(x*dx+y*dy)/(dx*dx+dy*dy)))
            best=min(best,hypot(x+dx*f,y+dy*f))
        return (best-1.)*min(a,b)


@lru_cache(maxsize=1)
def dimensions():
    from Hamlet.outwork import bounds
    return {k:bounds(m) for k,m in drystone.recipe().meshes.items()}


def boxes(item):
    """Use separate gate leaf and post envelopes so the opening stays usable."""
    c,s=cos(radians(item.yaw)),sin(radians(item.yaw))
    if item.mesh in PINS:
        yield Box(*item.xyz[:2],c,s,.211,.271)
        yield Box(*item.local(drystone.GATE,0.)[:2],c,s,.211,.271)
        if item.mesh=="Fold_Gate":
            u,v=cos(radians(item.yaw+159.)),sin(radians(item.yaw+159.))
            x,y,_=item.local(.05,.27)
            yield Box(x+u*1.164,y+v*1.164,u,v,1.392,.174)
        return
    (x0,x1),(y0,y1),(z0,z1)=dimensions()[item.mesh]
    a=radians(item.pitch)
    xs=[x*item.stretch*cos(a)-z*sin(a) for x in (x0,x1) for z in (z0,z1)]
    x=(min(xs)+max(xs))*.5
    y=(y0+y1)*.5
    dx,dy,_=rotate((x,y,0.),item.yaw)
    yield Box(item.xyz[0]+dx,item.xyz[1]+dy,c,s,(max(xs)-min(xs))*.5,(y1-y0)*.5)


def checked(plan):
    names=set()
    for item in plan:
        if (not item.name or item.name.casefold() in names or len(item.name)>90 or
                not item.name.isascii() or not item.name.replace(".","").isalnum()):
            raise ValueError(f"Invalid or duplicate pasture mount {item.name}")
        names.add(item.name.casefold())
        if (item.mesh not in drystone.CATALOG or len(item.xyz)!=3 or
            not all(map(isfinite,(*item.xyz,item.yaw,item.pitch,item.stretch))) or
            not .67<=item.stretch<=1.43 or abs(item.pitch)>14. or
            (item.mesh in PINS+BOWLS and (item.stretch!=1. or item.pitch!=0.))):
            raise ValueError(f"Invalid pasture geometry or pose {item.name}")
        yield item


def reserve(t,plan=None):
    """Keep tall PCG growth off the walls. Leave the pasture and landform alone."""
    plan=aster(t) if plan is None else list(plan)
    shapes=[b for item in checked(plan) for b in boxes(item)]
    for b in shapes:
        limit=hypot(b.hx,b.hy)+5.
        for x,y,k in t.space.rect(b.x-limit,b.y-limit,b.x+limit,b.y+limit):
            gap=b.distance(x,y)
            t.space.data[k]=min(t.space.data[k],gap-.397)
            if gap<1.46:
                t.herb_space.data[k]=min(t.herb_space.data[k],gap-.064)
    return len(plan)


def inspection(t,plan=None,*,pastures=None,walks=None,trees=None):
    """Clear flock, full paths, tree trunks, crops, yard pads and high water."""
    from Hamlet.survey import path_samples
    default=plan is None
    if default:
        import basin as region
        if trees is None:
            trees=[(x,y,.65*s+.14) for _,x,y,_,s,_ in region.STANDARDS]
        if pastures is None:
            pastures=[(x,y,a,b) for _,x,y,a,b,_ in region.PASTURES]
        if walks is None:
            walks=WALKS
    plan=list(checked(aster(t) if default else plan))
    fields=[Box(x,y,c,s,a+.51,b+.51) for x,y,c,s,a,b in t.parcels.fields]
    yards=[Box(x-.8*c,y-.8*s,c,s,a+2.01,b+1.23) for x,y,c,s,a,b,_,_ in t.parcels.pads]
    paths=list(path_samples([(str(i),r,pts) for i,(r,pts,_) in enumerate(t.paths)]))
    ways=list(path_samples(walks or ()))
    answer={}
    for item in plan:
        row=dict(mesh=item.mesh,xyz=item.xyz,yaw=item.yaw,pitch=item.pitch,stretch=item.stretch)
        envelopes=list(boxes(item))
        def gap(samples):
            # Reject only nearby routes. Sampling at six per metre overstates
            # their distance by at most 1/12 m.
            return min((b.distance(x,y)-radius-1/12 for b in envelopes for _,x,y,radius in samples
                        if abs(x-b.x)<12 and abs(y-b.y)<12),default=6.)
        row["path"]=gap(paths)
        row["approach"]=gap(ways)
        row["grazing"]=min((b.pasture(e) for b in envelopes for e in pastures or ()),default=6.)
        row["tree"]=min((b.distance(x,y)-r for b in envelopes for x,y,r in trees or ()),default=6.)
        row["parcel"]=min((b.margin(other) for b in envelopes for other in fields+yards),default=6.)
        contacts=[(t.ground(x,y),*t.water(x,y)) for b in envelopes
                  for x,y in [*b.corners(),(b.x,b.y)]]
        row["bank"]=min(d for _,d,_ in contacts)
        row["freeboard"]=min(g-z for g,_,z in contacts)-.38
        if item.mesh not in PINS+BOWLS:
            errors=[z-t.ground(x,y) for x,y,z in
                    (item.local(u*.2,v*.313) for u in range(-6,7) for v in (-1,0,1))]
            row["base_error"]=max(map(abs,errors))
            if row["base_error"]>.204:
                raise ValueError(f"{item.name} needs a shorter footing, measured {row['base_error']:.3f} m")
        for key,bound in (("path",.21),("approach",.045),("grazing",.084),("tree",.42),
                          ("parcel",.48),("bank",1.14),("freeboard",.23)):
            if not isfinite(row[key]) or row[key]<bound:
                raise ValueError(f"{item.name} {key} margin {row[key]:.3f} m, expected {bound:.3f} m")
        answer[item.name]=row
    return answer

def _world(world):
    import unreal as u
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()!=world:
        raise ValueError("Expected the current Unreal editor world")


def stock(keys,*,bake=False,refresh=False):
    """Use only the installed slate, timber and hardware finishes."""
    from Hamlet import workshop
    keys=set(keys)
    if not keys<=drystone.CATALOG.keys() or (refresh and not bake):
        raise ValueError("Invalid asset request for the pasture")
    assets={}
    missing=[]
    for key in sorted(keys):
        path=workshop.mesh_path(key)
        if workshop.LIB.does_asset_exist(path) and not refresh:
            assets[key]=workshop.load(path)
        elif bake:
            missing.append(key)
        else:
            raise RuntimeError(f"Bake the pasture library first. Missing {path}")
    if missing:
        d=drystone.recipe(missing)
        for label in sorted({k for m in d.meshes.values() for k in m.sections}):
            surface=(workshop.SOURCE+"/M_PO_"+workshop.BASE[label] if label in workshop.BASE
                     else workshop.ROOT+"/Finishes/M_WF_"+label.capitalize())
            if not workshop.LIB.does_asset_exist(surface):
                raise RuntimeError(f"Missing pasture finish {surface}")
        workshop.protect_kit()
        writer=workshop.Writer(refresh=refresh)
        writer.bake_all(d)
        if writer.written!=len(missing):
            raise RuntimeError("The pasture library changed during assembly")
        assets.update(writer.assets)
    return assets


def place(world,t,plan=None,*,refresh=False):
    """Own only the mounted Fold layer. Existing map packages remain unsaved."""
    import unreal as u
    from Hamlet import workshop
    _world(world)
    if plan is not None:
        plan=list(plan)
    inspection(t,plan)
    plan=aster(t) if plan is None else plan
    assets=stock((item.mesh for item in plan),bake=refresh,refresh=refresh)
    editor=workshop.ACTORS
    old=[a for a in editor.get_all_level_actors() if a.actor_has_tag(TAG)]
    created=[]
    try:
        for item in plan:
            position=u.Vector(*(100.*k for k in item.xyz))
            actor=editor.spawn_actor_from_class(u.StaticMeshActor,position,u.Rotator(0.,item.pitch,item.yaw))
            if not actor:
                raise RuntimeError(f"Cannot place {item.name}")
            created.append(actor)
            actor.set_actor_label(item.name.replace("."," | "))
            actor.set_actor_scale3d(u.Vector(item.stretch,1.,1.))
            actor.set_folder_path("Vale/Hamlet/Folds/"+item.name.split(".")[0])
            actor.set_editor_property("tags",[TAG,item.tag])
            mesh=actor.static_mesh_component
            mesh.set_editor_property("static_mesh",assets[item.mesh])
            mesh.set_cull_distance(item.reach*100.)
    except Exception:
        if created:
            editor.destroy_actors(created)
        raise
    if old and not editor.destroy_actors(old):
        raise RuntimeError("Unable to retire previous pasture assemblies")
    workshop.log(f"Placed {len(created)} pasture assemblies using {len(assets)} meshes. Replaced {len(old)}.")
    return created


def verify(world,t,plan=None):
    """Read back attachment identity, pose, level, material and collision."""
    import unreal as u
    from Hamlet import workshop
    _world(world)
    if plan is not None:
        plan=list(plan)
    inspection(t,plan)
    plan=aster(t) if plan is None else plan
    actors=[a for a in workshop.ACTORS.get_all_level_actors() if a.actor_has_tag(TAG)]
    if len(actors)!=len(plan):
        raise RuntimeError(f"Expected {len(plan)} pasture assemblies, found {len(actors)}")
    for item in plan:
        found=[a for a in actors if a.actor_has_tag(item.tag)]
        if len(found)!=1:
            raise RuntimeError(f"Expected one {item.tag}")
        a=found[0]
        actors.remove(a)
        c=a.static_mesh_component
        asset=c.get_editor_property("static_mesh")
        if not asset or asset.get_path_name().partition(".")[0]!=workshop.mesh_path(item.mesh):
            raise RuntimeError(f"Missing mesh {item.name}")
        body=asset.get_editor_property("body_setup")
        if (not a.get_actor_enable_collision() or not body or
            body.get_editor_property("collision_trace_flag")!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE):
            raise RuntimeError(f"Missing pasture collision {item.name}")
        p=a.get_actor_location()
        r=a.get_actor_rotation()
        size=a.get_actor_scale3d()
        if (max(abs(v*100.-w) for v,w in zip(item.xyz,(p.x,p.y,p.z)))>.1 or
            abs((r.yaw-item.yaw+180.)%360.-180.)>.01 or
            max(abs(r.roll),abs(r.pitch-item.pitch))>.01 or
            max(abs(size.x-item.stretch),abs(size.y-1.),abs(size.z-1.))>.0001):
            raise RuntimeError(f"Pose mismatch {item.name}")
        slots=asset.get_editor_property("static_materials")
        if not slots or not all(slot.material_interface for slot in slots):
            raise RuntimeError(f"Missing finish {item.name}")
    workshop.log(f"Fold PASS. {len(plan)} pasture assemblies, complete collision and clear gates.")
    return len(plan)
