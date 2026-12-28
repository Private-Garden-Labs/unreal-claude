"""Material graph builders for overfalls, stone wakes and the damp channel edge."""

import unreal as u

from . import assets, water_shaders as shader


def _link(source, target, name="", output=""):
    if not assets.M.connect_material_expressions(source, output, target, name):
        raise RuntimeError(f"Cannot connect {source.get_name()}[{output}] to {target.get_name()}[{name}]")


def _foam(graph):
    return graph.node("TextureObject",
                      texture=assets.load("/Water/Textures/Foam/T_WaterFlow_03_Foam_Tiled"),
                      sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)


def _outputs(graph, rgba, fade=0.):
    """Reuse the same sampled values for the colour and coverage of a patch."""
    rgb = graph.node("ComponentMask", r=True, g=True, b=True, a=False)
    alpha = graph.node("ComponentMask", r=False, g=False, b=False, a=True)
    _link(rgba, rgb)
    _link(rgba, alpha)
    graph.attach("BASE_COLOR", rgb)
    if fade > 0.:
        graph.fade(alpha, fade)
    else:
        graph.attach("OPACITY", alpha)
    return rgb


def _vertex_tint(graph):
    vertex = graph.node("VertexColor")
    # UE exposes the RGB and alpha of a vertex as separate output pins.
    rgba = graph.node("AppendVector")
    _link(vertex, rgba, "A")
    _link(vertex, rgba, "B", "A")
    return rgba


def wake(graph):
    """Preserve stroke rings at zero velocity, advect foam at real current sites."""
    coverage = graph.code("Breaking foam and slow organic fragments", shader.WAKE, 4,
                          P=graph.node("WorldPosition"), C=_vertex_tint(graph),
                          Velocity=graph.node("TextureCoordinate"),
                          Clock=graph.node("Time"), Foam=_foam(graph))
    _outputs(graph, coverage)
    graph.attach("ROUGHNESS", graph.node("Constant", r=.37))
    graph.attach("SPECULAR", graph.node("Constant", r=.24))


def breath(graph):
    """Refract light around a breath bubble or a faster, denser stroke bead."""
    graph.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    rgba = graph.code("Air meniscus and falling drops", shader.BREATH, 4,
                      UV=graph.node("TextureCoordinate"), C=_vertex_tint(graph),
                      Depth=graph.node("PixelDepth"))
    tint = _outputs(graph, rgba, fade=3.)
    graph.attach("EMISSIVE_COLOR", graph.code("Reflected sky", "return Tint*.109;", 3, Tint=tint))
    graph.attach("SPECULAR", graph.node("Constant", r=.39))
    graph.attach("ROUGHNESS", graph.node("Constant", r=.14))


def rain(graph):
    """Local raindrop contacts, using separate age and bank coverage channels."""
    graph.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    graph.mat.set_editor_property("enable_responsive_aa", True)
    rgba = graph.code("Rain rings, reflected troughs and returning beads", shader.RAIN, 4,
                      UV=graph.node("TextureCoordinate"), C=_vertex_tint(graph),
                      Depth=graph.node("PixelDepth"), Sight=graph.node("CameraVectorWS"))
    tint = _outputs(graph, rgba, fade=.65)
    graph.attach("EMISSIVE_COLOR", graph.code("Soft sky reflection", "return Tint*.026;", 3, Tint=tint))
    graph.attach("SPECULAR", graph.node("Constant", r=.077))
    graph.attach("ROUGHNESS", graph.node("Constant", r=.185))


def riffle(graph):
    """Broken, flow-oriented crests with a stationary pressure front."""
    graph.mat.set_editor_properties({"shading_model": u.MaterialShadingModel.MSM_DEFAULT_LIT,
                                     "two_sided": False})
    terms = dict(UV=graph.node("TextureCoordinate"), C=graph.node("VertexColor"),
                 Clock=graph.node("Time"))
    rgba = graph.code("Drifting bubbles over a stationary fold", shader.RIFFLE, 4,
                      Foam=_foam(graph), Depth=graph.node("PixelDepth"), **terms)
    _outputs(graph, rgba, fade=1.6)
    graph.attach("ROUGHNESS", graph.node("Constant", r=.295))
    graph.attach("SPECULAR", graph.node("Constant", r=.215))
    graph.attach("WORLD_POSITION_OFFSET",
                 graph.code("Shoal pressure and small wrinkles", shader.SWELL, 3, **terms))


def curtain(graph,*,spring=False):
    """One draw for the streams, the impact patch, the airborne spray and the bubbles."""
    uv = graph.node("TextureCoordinate")
    clock = graph.node("Time")
    colour = graph.node("VertexColor")
    flow = graph.code("Runnels, spray, recirculation and rising air", shader.FALL, 4,
                      UV=uv, Clock=clock, C=colour, Foam=_foam(graph), Depth=graph.node("PixelDepth"))
    albedo = _outputs(graph, flow, fade=11.)
    sky = (graph.code("Sky visible from spring", shader.SOURCE_GLOW, 3, Tint=albedo, UV=uv,
                      C=_vertex_tint(graph)) if spring else
           graph.code("Spray skylight", shader.GLOW, 3, Tint=albedo, UV=uv))
    graph.attach("EMISSIVE_COLOR",sky)
    graph.attach("ROUGHNESS", graph.code("Broken refraction", "return .13+.49*saturate(C.g+C.b);", C=colour))
    graph.attach("SPECULAR", graph.node("Constant", r=.21))
    graph.attach("WORLD_POSITION_OFFSET",
                 graph.code("Ballistic spray and buoyant air", shader.MOTION, 3, UV=uv,
                            C=colour, Clock=clock, N=graph.node("VertexNormalWS")))


def plume(graph):
    """Clip the integral to SceneDepth even when the back shell is behind the bed."""
    graph.mat.set_editor_properties({
        "two_sided": True, "disable_depth_test": True,
        "shading_model": u.MaterialShadingModel.MSM_DEFAULT_LIT,
        "translucency_lighting_mode": u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL})
    rgba = graph.code("Submerged plunge and recirculation", shader.PLUME, 4,
                      P=graph.node("WorldPosition"), Eye=graph.node("CameraPositionWS"),
                      Pool=graph.node("ActorPositionWS"), Depth=graph.node("PixelDepth"),
                      Scene=graph.node("SceneDepth"), C=_vertex_tint(graph),
                      Clock=graph.node("Time"), Foam=_foam(graph))
    tint = _outputs(graph, rgba)
    graph.attach("EMISSIVE_COLOR", graph.code("Scattered daylight", "return Tint*.024;", 3, Tint=tint))
    graph.attach("ROUGHNESS", graph.node("Constant", r=.73))
    graph.attach("SPECULAR", graph.node("Constant", r=.054))


def margin(graph):
    """Break up the drying waterline with the Landscape's damp soil scan."""
    graph.mat.set_editor_properties({"material_domain": u.MaterialDomain.MD_DEFERRED_DECAL,
                                     "blend_mode": u.BlendMode.BLEND_TRANSLUCENT})
    position = graph.node("WorldPosition")
    centre = graph.node("VectorParameter", parameter_name="Waterline",
                        default_value=u.LinearColor(0., 0., 0., 1.))
    grade = graph.node("VectorParameter", parameter_name="Slope",
                       default_value=u.LinearColor(0., 0., 6., 1.))
    radius = graph.node("ScalarParameter", parameter_name="Width", default_value=90.)
    soil = assets.load("/Game/Megascans/Surfaces/DriedGrassOnDampSoil/T_DriedGrassOnDampSoil_01_AoRDp")
    virtual = soil.get_editor_property("virtual_texture_streaming")
    sampler = getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + ("VIRTUAL_" if virtual else "") + "MASKS")
    grain = graph.node("TextureSample", texture=soil, sampler_type=sampler)
    _link(graph.code("Oblique projection for a rock face", shader.WET_UV, 2, Pos=position), grain, "UVs")
    tint = graph.code("Moving wet line with retained silt", shader.WET, 4,
                      Pos=position, Origin=centre, Grade=grade, Width=radius, Bed=grain)
    _outputs(graph, tint)
    graph.attach("ROUGHNESS", graph.node("Constant", r=.098))
    graph.attach("SPECULAR", graph.node("Constant", r=.51))


def suspended(graph):
    """A single shallow-water mesh per protected, slow-current pocket."""
    terms = dict(UV=graph.node("TextureCoordinate"), C=graph.node("VertexColor"),
                 Eye=graph.node("CameraPositionWS"), Stage=graph.node("ActorPositionWS"))
    colour = graph.code("Submerged silt and organic fibres", shader.SEDIMENT, 4,
                        Depth=graph.node("PixelDepth"), **terms)
    tint = _outputs(graph, colour, fade=5.)
    graph.attach("EMISSIVE_COLOR", graph.code("Diffuse water light", "return Tint*.048;", 3, Tint=tint))
    graph.attach("ROUGHNESS", graph.node("Constant", r=.74))
    graph.attach("SPECULAR", graph.node("Constant", r=.08))
    graph.attach("WORLD_POSITION_OFFSET",
                 graph.code("Slow suspended drift in sheltered water", shader.DRIFT, 3,
                            P=graph.node("WorldPosition"), N=graph.node("VertexNormalWS"),
                            Clock=graph.node("Time"), **terms))
