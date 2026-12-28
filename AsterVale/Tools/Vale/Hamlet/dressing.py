"""An independently placeable layer of occupational and garden details.

The owning assembly saves its own map. All opt-ins, exclusions and support
heights are resolved before creating any actors. Existing geometry and
unrelated plots are never replaced when a single site is redressed.
"""
from dataclasses import dataclass
from Hamlet import gardens, millwright, weirfold, yard
from Hamlet.joinery import Design, add, rotate


TAG="Vale.Generated.Dress"
# Fixed seeds per recipe keep an edit to the beans from changing the wickerwork.
MAKERS={
    "Yard_ClimbingBeans":(gardens.trellis,341,True),
    "Yard_HangingBasket":(gardens.basket,437,False),
    "Yard_HerbPots":(gardens.herbs,513,True),
    "Yard_Sheaves":(gardens.sheaves,549,False),
    "Yard_RiverStaff":(yard.staff,633,False),
    "Yard_MillSign":(yard.mill_sign,647,False),
    "Yard_WorkApron":(yard.apron,659,False),
    "Yard_BreadCloth":(yard.stall_cloth,744,False),
    "Yard_Creel":(yard.creel,771,False),
    "Yard_Yoke":(yard.yoke,891,False),
}


def recipe(keys=None):
    stock=Design("Dressing",1183)
    for name in sorted(MAKERS if keys is None else set(keys)):
        make,seed,solid=MAKERS[name]
        stock.rng.seed(seed)
        make(stock.mesh(name,solid))
    return stock


@dataclass(frozen=True)
class Detail:
    key:str
    pivot:tuple
    yaw:float=0.
    distance:float=61.
    # Footing half lengths for freestanding pieces. Wall and beam fittings
    # are placed relative to the house, regardless of the exterior grade.
    foot:tuple=()
    fall:float=.105


def details(s):
    """Design coordinates in metres, before handedness and site rotation."""
    for flag in ("dress","trade"):
        if flag in s and type(s[flag]) is not bool:
            raise ValueError(f"{flag} must be a boolean")
    if not s.get("dress",True):
        return
    occupied=s.get("occupied",True)
    garden=s.get("garden",occupied)
    trade=s.get("trade",occupied)
    kind=s["variant"]
    if kind=="mill":
        # Board and gauge stay in place when the mill is shut.
        u,v=millwright.PIVOT
        yield Detail("Yard_RiverStaff",(u-.628,v-1.159,s.get("water",-.61)),distance=93.)
        yield Detail("Yard_MillSign",(-4.,1.723,2.994),distance=104.)
        if trade:
            yield Detail("Yard_WorkApron",(-4.,-1.591,2.146))
    if kind=="farm" and garden:
        yield Detail("Yard_ClimbingBeans",(0.,-5.846,0.),180.,69.,(1.09,.284),.107)
    if kind=="cottage" and garden:
        yield Detail("Yard_HerbPots",(-3.924,2.656,0.),90.,53.,(.683,.224),.055)
    if kind=="keeper":
        if garden:
            yield Detail("Yard_HangingBasket",(-4.666,-2.163,2.656),19.)
        if trade:
            yield Detail("Yard_Creel",(-4.074,-2.25,.787),90.,44.)
    if kind=="cabin" and garden:
        yield Detail("Yard_HangingBasket",(-4.466,2.748,2.656),53.)
    if kind=="upland" and trade:
        yield Detail("Yard_Sheaves",(-3.731,-2.612,0.),90.,62.,(.526,.312),.058)
    if kind=="barn" and trade:
        yield Detail("Yard_Sheaves",(-2.356,1.975,0.),87.,62.,(.526,.312),.058)
    if kind=="shed" and trade:
        yield Detail("Yard_Creel",(-1.214,-2.004,.955),90.,42.)
    if kind=="market" and trade:
        yield Detail("Yard_BreadCloth",(-1.301,-1.986,.889))
        yield Detail("Yard_HangingBasket",(-1.503,2.683,2.685),-38.)
    if kind=="well" and trade:
        yield Detail("Yard_Yoke",(0.,0.,0.),distance=48.)


def resolve(s,piece,ground=None):
    a=weirfold.position(s,piece.pivot)
    if not ground or not piece.foot:
        return a
    # Suppress the whole object on an unsuitable slope. The surrounding
    # schedule and random seeds are independent of this decision.
    w,d=piece.foot
    samples=[]
    for i in (-1,0,1):
        for j in (-1,0,1):
            p=add(piece.pivot,rotate((w*i,d*j,0.),piece.yaw))
            x,y,z=weirfold.position(s,p)
            samples.append(ground(x,y)-z)
    if max(samples)-min(samples)>piece.fall or max(abs(v) for v in samples)>.245:
        return None
    h=(max(samples)+min(samples))*.5
    return a[0],a[1],a[2]+h


def schedule(sites,t=None):
    ground=getattr(t,"ground",t)
    if ground is not None and not callable(ground):
        raise ValueError("Provide the regional terrain, a ground sampler or None")
    for s in weirfold.validate(sites):
        for piece in details(s):
            pivot=resolve(s,piece,ground)
            if pivot:
                yield s,piece,pivot


def assets(keys,refresh=False,existing_only=False):
    from Hamlet import workshop
    writer=workshop.Writer(refresh=refresh,existing_only=existing_only)
    keys=set(keys)
    missing=set()
    for key in sorted(keys):
        path=workshop.mesh_path(key)
        if not refresh and workshop.LIB.does_asset_exist(path):
            writer.assets[key]=workshop.load(path)
        else:
            missing.add(key)
    if missing:
        if existing_only:
            raise RuntimeError(f"Run the dressing bake first. Missing {sorted(missing)}")
        workshop.protect_kit()
        writer.bake_all(recipe(missing))
    return writer.assets


def place(world,sites,t=None,*,refresh=False,existing_only=False):
    import unreal as u
    from Hamlet import workshop
    editor=workshop.ACTORS
    if not world or u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()!=world:
        raise ValueError("Expected the current Unreal editor world")
    sites=weirfold.validate(sites)
    requests=list(schedule(sites,t))
    meshes=assets((piece.key for _,piece,_ in requests),refresh,existing_only)
    scope={weirfold.site_tag(s) for s in sites}
    old=[a for a in editor.get_all_level_actors()
         if a.actor_has_tag(TAG) and any(a.actor_has_tag(tag) for tag in scope)]
    generated=[]
    try:
        for s,piece,p in requests:
            hand=millwright.hand(s)
            yaw=s["yaw"]+hand*piece.yaw
            actor=editor.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*(k*100. for k in p)),
                                                u.Rotator(0.,0.,yaw))
            if not actor:
                raise RuntimeError(f"Unable to place {piece.key}")
            generated.append(actor)
            actor.set_actor_label(f"{s['name']} | {piece.key}")
            actor.set_folder_path("Vale/Hamlet/"+s["name"].replace("/","_")+"/Details")
            actor.set_editor_property("tags",[TAG,weirfold.site_tag(s)])
            c=actor.static_mesh_component
            c.set_editor_property("static_mesh",meshes[piece.key])
            if hand<0:
                actor.set_actor_scale3d(u.Vector(1.,-1.,1.))
            if not MAKERS[piece.key][2]:
                c.set_collision_profile_name("NoCollision")
                actor.set_actor_enable_collision(False)
            c.set_editor_property("bounds_scale",1.17)
            c.set_cull_distance(piece.distance*100.)
    except Exception:
        if generated:
            editor.destroy_actors(generated)
        raise
    if old and not editor.destroy_actors(old):
        raise RuntimeError("Could not remove the previous dressing")
    workshop.log(f"Placed {len(generated)} details using {len(meshes)} meshes. Replaced {len(old)}.")
    return generated


def verify(world,sites,t=None):
    """Read back transforms, material links, collisions and exact site membership."""
    from Hamlet import workshop
    sites=weirfold.validate(sites)
    scope={weirfold.site_tag(s) for s in sites}
    found=[a for a in workshop.ACTORS.get_all_level_actors() if a.actor_has_tag(TAG)
           and any(a.actor_has_tag(k) for k in scope)]
    remaining=set(a.get_path_name() for a in found)
    for s,piece,p in schedule(sites,t):
        group=[a for a in found if a.actor_has_tag(weirfold.site_tag(s))
               and a.static_mesh_component.get_editor_property("static_mesh").get_name()=="SM_WF_"+piece.key]
        if len(group)!=1:
            raise RuntimeError(f"Found {len(group)} copies of {piece.key} at {s['name']}")
        a=group[0]
        remaining.remove(a.get_path_name())
        q=a.get_actor_location()
        if max(abs(x*100.-y) for x,y in zip(p,(q.x,q.y,q.z)))>.1:
            raise RuntimeError(f"{piece.key} moved after placement")
        hand=millwright.hand(s)
        error=a.get_actor_rotation().yaw-s["yaw"]-hand*piece.yaw
        if abs(a.get_actor_scale3d().y-hand)>.001 or abs((error+180.)%360.-180.)>.01:
            raise RuntimeError(f"Incorrect hand or rotation on {piece.key}")
        if bool(a.get_actor_enable_collision())!=MAKERS[piece.key][2]:
            raise RuntimeError(f"Collision mismatch on {piece.key}")
        mesh=a.static_mesh_component.get_editor_property("static_mesh")
        if not all(slot.material_interface for slot in mesh.get_editor_property("static_materials")):
            raise RuntimeError(f"Missing material on {piece.key}")
    if remaining:
        raise RuntimeError(f"Unexpected dressing actors {sorted(remaining)}")
    workshop.log(f"Dressing PASS. {len(found)} verified details on {len(sites)} sites.")
    return len(found)
