"""An opt-in farm, trading and waterfront layer.

Build the library in an isolated commandlet first. The regional assembly
only installs the baked meshes and owns all map backup and saving. Either
use the Weirfold survey or supply a sequence built from individual groups.
"""
from dataclasses import dataclass
from math import hypot, isfinite
from Hamlet import dressing, fieldwork, moorings
from Hamlet.joinery import Design, add, rotate


TAG="Vale.Generated.Outwork"
PREFIX="Vale.Work."
# Recipe, independent seed, collision, visible distance (metres).
STOCK={
    "Work_Cart":(fieldwork.cart,1331,True,128.),
    "Work_FieldGate":(fieldwork.gate,1407,True,113.),
    "Work_HayRake":(fieldwork.implements,1421,True,83.),
    "Work_Weighhouse":(fieldwork.weighhouse,1557,True,157.),
    "Work_WallSeat":(fieldwork.seatwall,1638,True,101.),
    "Work_Sieves":(fieldwork.process,1664,True,88.),
    "Work_SaltCrates":(fieldwork.freight,1695,True,84.),
    "Work_Skiff":(moorings.skiff,1771,False,135.),
    "Work_Seine":(moorings.rack,1789,True,115.),
    "Work_Tackle":(moorings.tackle,1979,True,82.),
}
# Reuse an existing yard asset without changing its package or actor ownership.
REUSE={"Yard_Sheaves":(None,None,False,92.)}
ALL={**STOCK,**REUSE}


@dataclass(frozen=True)
class Item:
    name:str
    mesh:str
    point:tuple
    yaw:float=0.

    def local(self,p):
        return add(self.point,rotate(p,self.yaw))

    @property
    def identity(self):
        return PREFIX+self.name


def recipe(keys=None):
    stock=Design("Outwork",947)
    for name in sorted(STOCK if keys is None else set(keys)):
        maker,seed,solid,_=STOCK[name]
        stock.rng.seed(seed)
        maker(stock.mesh(name,solid))
    return stock


def footing(key,mesh,ground,origin,yaw,pivot,heading=0.,*,size=(.31,.25),fall=.093):
    """Anchor a level object by its sole. Reject a crossing on a steep bank."""
    x,y,z=add(origin,rotate((*pivot,0.),yaw))
    angle=yaw+heading
    def heights(samples):
        for dx,dy in samples:
            u,v,_=add((x,y,z),rotate((dx,dy,0.),angle))
            yield ground(u,v)
    if mesh=="Work_Cart":
        points=[(0.,-.737),(0.,.737)]
    elif mesh=="Work_FieldGate":
        points=[(0.,0.)]
    else:
        points=[(i*size[0],j*size[1]) for i in (-1,0,1) for j in (-1,0,1)]
    zs=list(heights(points))
    if not all(map(isfinite,zs)) or max(zs)-min(zs)>fall:
        raise ValueError(f"{key} needs a more level footing. Found {min(zs):.3f} to {max(zs):.3f} m.")
    z=min(zs)-.002 if mesh=="Work_Cart" else (min(zs)+max(zs))*.5
    return Item(key,mesh,(x,y,z),angle)


def headland(ground,plot,key="Greenbank"):
    """Match the first gate on the +Y boundary from crossings.boundary().

    The leaf swings outward against its own fence to leave standing crops
    and the centre of the stock entrance clear.
    """
    x,y,a,b,yaw=plot
    spacing=a/max(2,round(2.*a/4.95))
    if a<11.2 or not 2.45<=spacing<=2.81:
        raise ValueError("This gate and cart need a broad headland with a 2.45 to 2.81 m bay.")

    def fit(suffix,mesh,pivot,heading=0.,**options):
        return footing(key+"."+suffix,mesh,ground,(x,y,0.),yaw,pivot,heading,**options)
    return [
        fit("Hinges","Work_FieldGate",(.004,b+.13),159.),
        fit("Cart","Work_Cart",(-10.325,b+1.476),21.,fall=.053),
        fit("Rack","Work_HayRake",(-3.844,b+.836),size=(.818,.321)),
        fit("Barley","Yard_Sheaves",(-6.804,b+.869),-6.,size=(.522,.315)),
        fit("Oats","Yard_Sheaves",(4.931,b+1.056),9.,size=(.522,.315)),
    ]


def market(ground,site,key="Exchange"):
    """A Weirfold-scale weighing bay beside an existing two-bay corn exchange."""
    origin=site["x"],site["y"],site["z"]
    def fit(suffix,mesh,pivot,heading=0.,**options):
        return footing(key+"."+suffix,mesh,ground,origin,site["yaw"],pivot,heading,**options)
    return [
        fit("Scales","Work_Weighhouse",(-1.219,-5.251),size=(1.295,.663)),
        fit("Freight","Work_SaltCrates",(-3.174,1.931),6.,size=(.539,.329),fall=.036),
        fit("Seat","Work_WallSeat",(-7.605,-2.774),81.,size=(1.139,.268)),
    ]


def mill(ground,site,key="Millrace"):
    side=-1 if site.get("wheel_side") == "+Y" else 1
    origin=site["x"],site["y"],site["z"]
    return [
        footing(key+".Sieves","Work_Sieves",ground,origin,site["yaw"],
                (-4.77,-3.24*side),90.,size=(.692,.263)),
        footing(key+".Wall","Work_WallSeat",ground,origin,site["yaw"],
                (-13.2,6.31*side),-2.*side,size=(1.142,.268),fall=.18),
    ]


def wharf(deck,yaw,key="Mere"):
    """Surveyed timber jetty, 13.4 by 2.27 m, 71 cm above normal lake stage."""
    def part(suffix,mesh,p):
        return Item(key+"."+suffix,mesh,add(deck,rotate(p,yaw)),yaw)
    return [
        part("Skiff","Work_Skiff",moorings.BERTH),
        part("Drying","Work_Seine",(-.938,-1.5*moorings.STEP,0.)),
        part("Hawser","Work_Tackle",(-.887,.946*moorings.STEP,0.)),
    ]


def aster(t):
    import basin
    first=lambda kind:next(s for s in basin.SITES if s["kind"]==kind)
    return (headland(t.ground,basin.FIELDS[0])+market(t.ground,first("market"))+
            mill(t.ground,first("mill"))+wharf((-171.,-49.1,5.51),-2.))


def validate(plan):
    names=set()
    for item in plan:
        if (not item.name or item.name.casefold() in names or not item.name.isascii() or
                not item.name.replace(".","").isalnum() or len(item.name)>90):
            raise ValueError(f"Bad or repeated work location {item.name}")
        names.add(item.name.casefold())
        if item.mesh not in ALL or len(item.point)!=3 or not all(map(isfinite,(*item.point,item.yaw))):
            raise ValueError(f"Invalid work placement {item.name}")


def bounds(mesh):
    points=[p for section in mesh.sections.values() for p in section.positions]
    return tuple((min(v),max(v)) for v in zip(*points))


def at_water(item,t):
    # All four gauge extremes, including the lowest river stage and a 16 cm
    # allowance for the full wave envelope. Test only the hull, not the ropes.
    clearance=float("inf")
    for x in (-.81,0.,.81):
        for i in range(-5,6):
            u,v,z=item.local((x,i*.436,0.))
            edge,water=t.water(u,v)
            if edge>-.72 or abs(water-z)>.013:
                raise ValueError(f"{item.name} needs a sheltered lake matching its deck height")
            floor=t.ground(u,v)
            clearance=min(clearance,z+moorings.stage(0.)-.16-.25-.068-floor)
    if clearance<.18:
        raise ValueError(f"{item.name} needs deeper water under its keel")
    return clearance


def inspection(t,plan=None,*,allowance=.1):
    """Conservative path margins, on the full width of every authored track."""
    from Hamlet import survey
    plan=aster(t) if plan is None else list(plan)
    validate(plan)
    names={item.mesh for item in plan}
    meshes=recipe(names.intersection(STOCK)).meshes
    meshes.update(dressing.recipe(names.intersection(REUSE)).meshes)
    routes=[(str(i),width,pts) for i,(width,pts,_) in enumerate(t.paths)]
    samples=list(survey.path_samples(routes))
    boxes={k:bounds(m) for k,m in meshes.items()}
    items={}
    for item in plan:
        a,b,c=boxes[item.mesh]
        x,y,z=item.point
        # The nearest 1/6 m route sample can overestimate clearance by 1/12 m.
        def gap(px,py,rad):
            u,v,_=rotate((px-x,py-y,0.),-item.yaw)
            return hypot(max(a[0]-u,0.,u-a[1]),max(b[0]-v,0.,v-b[1]))-rad-1/12
        margin=min((gap(px,py,r) for _,px,py,r in samples if abs(px-x)<14 and abs(py-y)<14),default=6.)
        row=dict(mesh=item.mesh,point=item.point,yaw=item.yaw,path_margin_m=margin)
        if margin<allowance:
            raise ValueError(f"{item.name} path clearance {margin:.3f} m")
        if item.mesh=="Work_Skiff":
            row["bed_margin_m"]=at_water(item,t)
        if item.mesh=="Work_Cart":
            for dx,dy in ((0.,-.737),(0.,.737),(.811,-.44),(.811,.44)):
                u,v,h=item.local((dx,dy,0.))
                if not -.08<t.ground(u,v)-h<.061:
                    raise ValueError(f"{item.name} is not seated")
        items[item.name]=row
    return dict(actors=items,meshes={key:dict(bounds_m=boxes[key],triangles=sum(
        len(s.triangles) for s in mesh.sections.values())) for key,mesh in meshes.items()})


def stock(keys,*,bake=False,refresh=False):
    """Create only this layer's own missing packages, or require them on disk."""
    from Hamlet import workshop
    keys=set(keys)
    if not keys<=ALL.keys() or (refresh and not bake):
        raise ValueError("Invalid asset request for the work layer")
    meshes={}
    build=set()
    for key in sorted(keys):
        path=workshop.mesh_path(key)
        exists=workshop.LIB.does_asset_exist(path)
        if key in STOCK and (not exists or refresh) and bake:
            build.add(key)
        elif exists:
            meshes[key]=workshop.load(path)
        else:
            raise RuntimeError(f"Missing work asset {path}. Bake the library before installing.")
    if build:
        design=recipe(build)
        materials={label for mesh in design.meshes.values() for label in mesh.sections}
        for label in sorted(materials-{"mooring"}):
            package=(workshop.SOURCE+"/M_PO_"+workshop.BASE[label] if label in workshop.BASE
                     else workshop.ROOT+"/Finishes/M_WF_"+label.capitalize())
            if not workshop.LIB.does_asset_exist(package):
                raise RuntimeError(f"Missing existing finish {package}")
        workshop.protect_kit()
        writer=workshop.Writer(refresh=refresh)
        if "mooring" in materials:
            writer.materials["mooring"]=workshop.new_surface("mooring",refresh=refresh)
        writer.bake_all(design)
        meshes.update(writer.assets)
    return meshes


def place(world,t,plan=None,*,refresh=False):
    """Replace the work layer only. Do not edit the existing settlement packages."""
    import unreal as u
    from Hamlet import workshop
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()!=world:
        raise ValueError("Expected the current Unreal editor world")
    plan=aster(t) if plan is None else list(plan)
    inspection(t,plan)
    meshes=stock((item.mesh for item in plan),bake=refresh,refresh=refresh)
    editor=workshop.ACTORS
    old=[a for a in editor.get_all_level_actors() if a.actor_has_tag(TAG)]
    created=[]
    try:
        for item in plan:
            p=u.Vector(*(100.*k for k in item.point))
            actor=editor.spawn_actor_from_class(u.StaticMeshActor,p,u.Rotator(0.,0.,item.yaw))
            if not actor:
                raise RuntimeError(f"Cannot place {item.name}")
            created.append(actor)
            actor.set_actor_label(item.name.replace("."," | "))
            actor.set_folder_path("Vale/Hamlet/Work/"+item.name.split(".")[0])
            actor.set_editor_property("tags",[TAG,item.identity])
            c=actor.static_mesh_component
            c.set_editor_property("static_mesh",meshes[item.mesh])
            _,_,solid,reach=ALL[item.mesh]
            if not solid:
                actor.set_actor_enable_collision(False)
                c.set_collision_profile_name("NoCollision")
            if item.mesh=="Work_Skiff":
                c.set_editor_property("bounds_scale",2.05)
            c.set_cull_distance(reach*100.)
    except Exception:
        if created:
            editor.destroy_actors(created)
        raise
    if old and not editor.destroy_actors(old):
        raise RuntimeError("Unable to retire previous work assemblies")
    workshop.log(f"Placed {len(created)} work assemblies using {len(meshes)} meshes. Replaced {len(old)}.")
    return created


def verify(world,t,plan=None):
    """Read back identity, work surface, transforms and collision after reopening."""
    import unreal as u
    from Hamlet import workshop
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()!=world:
        raise ValueError("Expected the current Unreal editor world")
    plan=aster(t) if plan is None else list(plan)
    validate(plan)
    actors=[a for a in workshop.ACTORS.get_all_level_actors() if a.actor_has_tag(TAG)]
    if len(actors)!=len(plan):
        raise RuntimeError(f"Expected {len(plan)} work assemblies and found {len(actors)}")
    for item in plan:
        found=[a for a in actors if a.actor_has_tag(item.identity)]
        if len(found)!=1:
            raise RuntimeError(f"Expected a single {item.identity}")
        a=found[0]
        actors.remove(a)
        pose=a.get_actor_location()
        direction=a.get_actor_rotation()
        c=a.static_mesh_component
        mesh=c.get_editor_property("static_mesh")
        if not mesh or mesh.get_path_name().partition(".")[0]!=workshop.mesh_path(item.mesh):
            raise RuntimeError(f"Missing mesh on {item.name}")
        if (max(abs(v*100.-w) for v,w in zip(item.point,(pose.x,pose.y,pose.z)))>.1 or
                abs((direction.yaw-item.yaw+180.)%360.-180.)>.01 or
                max(abs(direction.roll),abs(direction.pitch))>.01):
            raise RuntimeError(f"Pose mismatch on {item.name}")
        if bool(a.get_actor_enable_collision())!=ALL[item.mesh][2]:
            raise RuntimeError(f"Collision mismatch on {item.name}")
        slots=mesh.get_editor_property("static_materials")
        if not slots or not all(slot.material_interface for slot in slots):
            raise RuntimeError(f"Missing finish on {item.name}")
        if item.mesh=="Work_Skiff" and (len(slots)!=1 or
                slots[0].material_interface.get_name()!="M_WF_Mooring" or
                c.get_editor_property("bounds_scale")<2.):
            raise RuntimeError("The skiff requires floating geometry and bounds for the whole tide")
    workshop.log(f"Work PASS. {len(plan)} unique assemblies, no duplicate mounts.")
    return len(plan)
