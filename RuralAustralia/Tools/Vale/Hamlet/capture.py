"""Offscreen Unreal renders of the reopened building study. No game map changes."""
import sys
from pathlib import Path
import unreal as u
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import fixture
from Hamlet.workshop import ACTORS, SAVED, MPC, load, log

V,R = u.Vector,u.Rotator
SHOTS = [
    ("Mill","mill",(-15.42,-14.513,4.025),(0.,-.6,4.33),59),
    ("Farm","farm",(-14.451,8.981,2.073),(-.8,0.,3.489),61),
    ("Cottage","cottage",(-13.912,-7.118,2.424),(-1.1,0.,3.225),59),
    ("Keeper","keeper",(-13.996,5.691,2.011),(-1.11,0.,3.33),64),
    ("Cabin","cabin",(-13.232,8.991,2.163),(-.75,0.,2.414),54),
    ("Upland","upland",(-14.125,7.863,2.164),(-1.005,0.,3.114),60),
    ("Well","well",(-5.011,-3.992,1.996),(0.,0.,1.427),54),
    ("Market","market",(-10.722,-4.622,1.812),(0.,0.,1.774),55),
    ("Shed","shed",(-10.629,-5.408,1.926),(0.,-.28,1.934),54),
    ("Barn","barn",(-10.932,5.022,1.973),(0.,0.,1.976),56),
    ("Door","cottage",(-7.883,1.682,1.69),(-3.23,.672,1.735),62),
    ("Wheel","mill",(-5.738,-12.289,1.664),(.521,-6.518,1.428),52),
    ("Room","farm",(-2.401,-1.247,1.937),(1.835,2.055,1.342),77),
    ("Works","mill",(-2.749,.237,1.952),(.78,-2.613,1.533),74),
    ("Loft","mill",(-1.718,.61,1.777),(.637,4.185,2.38),77),
    ("Barrow","farm",(-6.882,3.98,1.45),(-4.71,2.52,.59),57),
    ("Stoop","farm",(-6.48,.67,1.49),(-4.834,.015,.32),56),
    ("Butt","farm",(-6.771,-5.71,1.464),(-4.268,-4.662,.611),53),
    ("Bench","cottage",(-6.3,-4.27,1.51),(-3.85,-2.58,.617),59),
    ("Flour","mill",(-1.237,-1.401,1.726),(.665,-1.705,.768),57),
    ("Stall","market",(-3.641,3.484,1.672),(-.916,2.215,1.163),59),
    ("Wash","farm",(11.17,-3.775,1.809),(3.511,0.,1.709),67),
    ("Pots","farm",(.337,-1.218,1.844),(3.26,.826,1.625),68),
    ("Flue","keeper",(-6.34,-8.143,7.935),(.941,0.,9.265),45),
    ("Mallard","mill",(-4.341,-9.173,.066),(-3.853,-7.412,-.476),52),
    ("Shoal","mill",(-5.258,-11.67,.757),(-3.85,-7.412,-.377),75),
    ("Garden","farm",(-5.92,4.173,1.486),(-4.063,3.257,1.238),53),
    ("Net","keeper",(-6.707,2.994,1.59),(-4.596,2.165,1.256),61)
]

DETAILS = [
    ("Sign","mill",(-6.34,-1.591,2.38),(-4.633,1.714,3.019),53),
    ("Staff","mill",(-2.872,-9.67,1.171),(.014,-7.707,.17),47),
    ("Apron","mill",(-6.49,-2.16,1.447),(-4.253,-1.531,1.54),49),
    ("Beans","farm",(1.483,-8.712,1.502),(0.,-5.816,.939),57),
    ("Basket","keeper",(-6.74,-3.22,1.658),(-4.31,-2.053,1.39),57),
    ("MarketTable","market",(-3.23,-2.664,1.557),(-1.181,-2.11,.96),59),
    ("Sheaves","barn",(-4.914,3.226,1.321),(-2.356,1.975,.676),47),
    ("Herbs","cottage",(-5.964,1.764,1.04),(-3.924,2.656,.37),56),
    ("Creel","shed",(-3.482,-1.469,1.614),(-1.214,-2.004,1.113),42),
    ("Pails","well",(-2.914,1.091,1.534),(0.,0.,1.183),56)
]


def illuminate(world):
    # A raking key and much softer skylight fill reveal construction defects.
    lights = []
    for yaw,pitch,lux,col,shadow in ((29,-33,6.9,(1.,.905,.746),True),
                                     (143,-47,1.23,(.71,.855,1.),False),
                                     (-70,-35,1.64,(.78,.89,1.),False)):
        a = ACTORS.spawn_actor_from_class(u.DirectionalLight,V(0,0,1800),R(0,pitch,yaw))
        c = a.get_component_by_class(u.DirectionalLightComponent)
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_intensity(lux)
        c.set_light_color(u.LinearColor(*col,1.))
        c.set_cast_shadows(shadow)
        if shadow:
            c.set_editor_property("atmosphere_sun_light",True)
        lights.append(c)
    ACTORS.spawn_actor_from_class(u.SkyAtmosphere,V())
    sky = ACTORS.spawn_actor_from_class(u.SkyLight,V(0,0,3500)).light_component
    sky.set_mobility(u.ComponentMobility.MOVABLE)
    sky.set_editor_property("source_type",u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.set_editor_property("cubemap",load("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.set_intensity(.47)
    return lights


def render(world,shot,destination,width):
    label,kind,eye,point,fov = shot
    site = next(s for s in fixture.SITES if s["kind"]==kind)
    camera,target = fixture.anchor(site,eye),fixture.anchor(site,point)
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor,u.StaticMeshActor):
            actor.set_actor_hidden_in_game(site["name"] not in actor.get_actor_label())
    camera_view(world,label,camera,target,fov,destination,width)


def camera_view(world,label,camera,target,fov,destination,width):
    rotation = u.MathLibrary.find_look_at_rotation(camera,target)
    a = ACTORS.spawn_actor_from_class(u.SceneCapture2D,camera,rotation)
    a.set_actor_location_and_rotation(camera,rotation,False,True)
    c = a.get_component_by_class(u.SceneCaptureComponent2D)
    c.set_editor_properties({"capture_every_frame":False, "capture_on_movement":False, "fov_angle":float(fov),
                             "always_persist_rendering_state":True,"capture_source":u.SceneCaptureSource.SCS_FINAL_COLOR_LDR})
    target = u.RenderingLibrary.create_render_target2d(world,width,round(width*.63),u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.set_editor_property("texture_target",target)
    pp = c.get_editor_property("post_process_settings")
    for key,value in dict(auto_exposure_min_brightness=0.,auto_exposure_max_brightness=0.,
                          auto_exposure_bias=.26,bloom_intensity=.10,motion_blur_amount=0.).items():
        pp.set_editor_property("override_"+key,True)
        pp.set_editor_property(key,value)
    c.set_editor_property("post_process_settings",pp)
    for _ in range(3):
        c.capture_scene()
    u.RenderingLibrary.export_render_target(world,target,str(destination),label+".png")
    u.RenderingLibrary.release_render_target2d(target)
    ACTORS.destroy_actor(a)
    log("Rendered "+label)


def main():
    if "-hamletreopen" in u.SystemLibrary.get_command_line().lower():
        fixture.main()
    if not u.EditorLoadingAndSavingUtils.load_map(fixture.MAP):
        raise RuntimeError(f"Run the fixture check first: {fixture.MAP}")
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    destination = SAVED/"Images"
    destination.mkdir(exist_ok=True,parents=True)
    opts = u.SystemLibrary.get_command_line().lower().split()
    shots = SHOTS
    if "-hamletdress" in opts:
        from Hamlet import weirfold, dressing
        weirfold.dress(world,fixture.SITES,existing_only=True)
        dressing.verify(world,fixture.SITES)
        shots = SHOTS + DETAILS
    wanted = next((set(k.split("=")[1].split(",")) for k in opts if k.startswith("-hamletshots=")),set())
    width = next((int(k.split("=")[1]) for k in opts if k.startswith("-hamletwidth=")),1344)
    if not 640 <= width <= 3840:
        raise ValueError(f"Unreasonable capture width {width}")
    # The headless editor can finish loading a map before its mesh proxies
    # are registered. Flush async work and recreate only transient render state.
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    meshes = [a for a in ACTORS.get_all_level_actors() if isinstance(a,u.StaticMeshActor)]
    if not meshes:
        raise RuntimeError("The study has no static meshes")
    registered = {}
    fallback = "-hamletfallback" in opts
    if fallback:
        log("Using the full-detail fallback on transient inspection components only.")
    for actor in meshes:
        c = actor.static_mesh_component
        asset = c.get_editor_property("static_mesh")
        if not asset:
            raise RuntimeError(f"No mesh in {actor.get_actor_label()}")
        registered[asset.get_path_name()] = asset
        c.set_editor_property("static_mesh",None)
        if fallback:
            c.set_editor_property("disallow_nanite",True)
        c.set_editor_property("static_mesh",asset)
        c.set_visibility(True)
        actor.set_actor_hidden_in_game(False)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    kit = [obj for name,obj in registered.items() if name.startswith("/Game/Vale/Hamlet/Meshes/")]
    nanite = [obj for obj in kit if obj.has_valid_nanite_data()]
    missing = [obj.get_name() for obj in kit
               if obj.get_editor_property("nanite_settings").get_editor_property("enabled") and obj not in nanite]
    if missing:
        raise RuntimeError(f"No rendered Nanite data for {missing}")
    log(f"Registered {len(meshes)} study meshes. First bounds {meshes[0].get_actor_bounds(False)}")
    log(f"Rendered study has valid Nanite data on {len(nanite)} of {len(kit)} kit meshes.")
    lights = illuminate(world)
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.08,.38,1.))
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Watershed",u.LinearColor(8.36,9.3,.38,.31))
    if "-hamletdusk" not in opts:
        for shot in shots:
            if not wanted or shot[0].lower() in wanted:
                render(world,shot,destination,width)
    if "-hamletdusk" in opts or "-hamletpair" in opts:
        for i,light in enumerate(lights):
            light.set_intensity((.22,.117,.086)[i])
        for a in ACTORS.get_all_level_actors():
            if a.actor_has_tag("Vale.Lamp"):
                a.get_component_by_class(u.PointLightComponent).set_visibility(True)
        u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.77,.5,.018))
        destination = SAVED/"Dusk"
        destination.mkdir(exist_ok=True,parents=True)
        if "-hamletpair" in opts:
            wanted = {"mill","farm","door","room","market","works","sign","basket","staff"}
        for shot in shots:
            if not wanted or shot[0].lower() in wanted:
                render(world,shot,destination,width)
    if "-hamletfitting" in opts:
        from Hamlet import fitting
        fitting.main()
    if "-hamletlights" in opts:
        from Hamlet import study
        study.bridge(illuminate, camera_view, width)
    if "-hamletlower" in opts:
        from Hamlet import study
        study.alternate(illuminate, camera_view, width, "-hamletdress" in opts)


if __name__=="__main__":
    main()
