"""Read-only arch and alternative-bank views in temporary Unreal worlds."""
from math import ceil, floor, hypot
from Hamlet.joinery import unit, colour


def inspection_proxy():
    """Scene captures can run in a single render frame without Nanite readbacks."""
    import unreal as u
    from Hamlet.workshop import ACTORS
    if "-hamletfallback" not in u.SystemLibrary.get_command_line().lower().split():
        return
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor,u.StaticMeshActor):
            c=actor.static_mesh_component
            mesh=c.get_editor_property("static_mesh")
            c.set_editor_property("static_mesh",None)
            c.set_editor_property("disallow_nanite",True)
            c.set_editor_property("static_mesh",mesh)


def bridge(illuminate, camera_view, width):
    import unreal as u
    from Hamlet import fixture, lightworks
    from Hamlet.workshop import SAVED, MPC, load
    world = fixture.MAPS.new_blank_map(False)
    _, group = fixture.bridge(world)
    inspection_proxy()
    lights = illuminate(world)
    folder = SAVED/"Images"
    folder.mkdir(exist_ok=True, parents=True)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")

    def shoot(name, eye=(37.2,-12.56,11.24), target=(38.,-7.663,10.48), fov=59.):
        def as_cm(xyz):
            return u.Vector(*(v*100. for v in xyz))
        camera_view(world, name, as_cm(eye), as_cm(target), fov, folder, width)

    for i, light in enumerate(lights):
        light.set_intensity((.22, .117, .086)[i])
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.77,.5,.018))
    shoot("BridgeBefore")
    for a in group:
        if a.actor_has_tag(lightworks.LANTERN):
            a.set_actor_hidden_in_game(False)
        elif a.actor_has_tag(lightworks.LIGHT):
            a.get_component_by_class(u.PointLightComponent).set_visibility(True)
    shoot("BridgeAfter")
    for i, light in enumerate(lights):
        light.set_intensity((6.9, 1.23, 1.64)[i])
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.08,.38,1.))
    for a in group:
        if a.actor_has_tag(lightworks.LIGHT):
            a.get_component_by_class(u.PointLightComponent).set_visibility(False)
    shoot("LampBracket", (37.901,-10.816,11.218), (36.685,-9.22,10.418), 49.)


def survey_meshes(field, sites, grade, lanes):
    """Metre-grid land, a stage marker, and three measured walking corridors."""
    x0 = floor(min(s["x"] for s in sites))-17
    y0 = floor(min(s["y"] for s in sites))-17
    x1 = ceil(max(s["x"] for s in sites))+17
    y1 = ceil(max(s["y"] for s in sites))+17
    nx = x1-x0+1
    ground, water, normals, land, wet = [], [], [], [], []
    for y in range(y0,y1+1):
        for x in range(x0,x1+1):
            d,z = field(x,y)
            i = len(ground)
            ground.append((x,y,grade(x,y)))
            dx,dy = grade.gradient(x,y)
            normals.append(unit((-dx,-dy,1.)))
            water.append((x,y,z))
            if x<x1 and y<y1:
                faces = [(i,i+nx,i+1), (i+1,i+nx,i+nx+1)]
                land.extend(faces)
                if d<1.6:
                    wet.extend(faces)
    yield ground, normals, land, "/Game/Vale/Materials/MI_AsterGround", (1.,1.,1.)
    yield water, [(0.,0.,1.)]*len(water), wet, "/Game/PostOffice/M_PO_flat", colour("355651")
    paths, walk = [], []
    for _, width, pts in lanes:
        for (x,y), (end_x,end_y) in zip(pts,pts[1:]):
            dx,dy = end_x-x,end_y-y
            distance = hypot(dx,dy)
            steps = max(1,ceil(distance*4.))
            for j in range(steps+1):
                for k in range(7):
                    side = width*(k-3)/3.
                    px,py = x+dx*j/steps-dy*side/distance, y+dy*j/steps+dx*side/distance
                    # Match the triangle below the point, including steep banks.
                    lo, bot = floor(px),floor(py)
                    tx,ty = px-lo,py-bot
                    if tx+ty<=1.:
                        height = (1.-tx-ty)*grade(lo,bot)+tx*grade(lo+1,bot)+ty*grade(lo,bot+1)
                    else:
                        height = (tx+ty-1.)*grade(lo+1,bot+1)+(1.-ty)*grade(lo+1,bot)+(1.-tx)*grade(lo,bot+1)
                    i = len(paths)
                    paths.append((px,py,height+.022))
                    if j<steps and k<6:
                        walk.extend(((i,i+1,i+7),(i+1,i+8,i+7)))
    yield paths, [(0.,0.,1.)]*len(paths), walk, "/Game/PostOffice/M_PO_concrete_floor", colour("968567")


def alternate(illuminate, camera_view, width, details):
    """Place the Lower Weir proof, including the opposite wheel hand, without a map save."""
    import unreal as u
    from Water.field import HydroField
    from Hamlet import lower_weir, survey, weirfold, fixture, dressing
    from Hamlet.workshop import ACTORS, SAVED, MPC, load
    field = HydroField.load(survey.source_file())
    sites, lanes = lower_weir.layout(field)
    grade = lower_weir.footing(field, sites)
    world = fixture.MAPS.new_blank_map(False)
    weirfold.build(world, sites, existing_only=True)
    if details:
        weirfold.dress(world, sites, grade, existing_only=True)
        dressing.verify(world, sites, grade)
    fixture.verify(world,sites)
    inspection_proxy()
    for points, normals, triangles, material, tint in survey_meshes(field,sites,grade,lanes):
        actor = ACTORS.spawn_actor_from_class(u.DynamicMeshActor,u.Vector(),u.Rotator())
        component = actor.get_dynamic_mesh_component()
        actor.set_actor_enable_collision(False)
        buffers = u.GeometryScriptSimpleMeshBuffers()
        buffers.vertices = [u.Vector(x*100.,y*100.,z*100.) for x,y,z in points]
        buffers.normals = [u.Vector(*p) for p in normals]
        buffers.triangles = [u.IntVector(*p) for p in triangles]
        buffers.uv0 = [u.Vector2D(x*.33,y*.33) for x,y,z in points]
        buffers.vertex_colors = [u.LinearColor(*tint,1.)]*len(points)
        component.get_dynamic_mesh().append_buffers_to_mesh(buffers,0)
        component.set_material(0,load(material))
    illuminate(world)
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.17,.23,1.))
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Watershed",u.LinearColor(8.36,9.3,.38,.31))
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    folder = SAVED/"Images"
    folder.mkdir(exist_ok=True,parents=True)
    for name,eye,target,fov in (
        ("LowerWeir",(-27.,-26.,29.),(-.6,8.5,2.),65.),
        ("LowerRace",(-12.2,-15.78,5.25),(-.11,-1.34,3.535),62.),
        ("SpindleRow",(-8.6,11.5,2.52),(-3.472,4.145,2.691),79.)):
        camera_view(world,name,fixture.anchor(sites[0], eye),fixture.anchor(sites[0], target),
                    fov,folder,width)
