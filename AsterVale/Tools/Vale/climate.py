"""Create the shared environmental state and a low-cost local precipitation material."""
from pathlib import Path
import sys
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import M, V, new, save, log, place, load, backup

ROOT = "/Game/Vale/Climate/"


def collection():
    asset, edit = new(ROOT+"MPC_Vale", u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew)
    # Append only. Existing material collection expressions depend on the
    # original parameter GUIDs and on the position of each vector.
    params=list(asset.get_editor_property("vector_parameters"))
    names = [str(x.get_editor_property("parameter_name")) for x in params]
    vectors=[("Weather", (0., .18, .24, 1.)), ("Watershed", (8.33, 14., .38, .08)),
             ("Harvest", (.88, .05, 0., .91))]
    assert names == [key for key,_ in vectors[:len(names)]], names
    if len(params)<len(vectors):
        if not edit:
            backup(ROOT+"MPC_Vale")
            asset.modify()
        for name, defaults in vectors[len(params):]:
            param=u.CollectionVectorParameter()
            param.set_editor_properties({"parameter_name": name, "default_value":u.LinearColor(*defaults)})
            params.append(param)
        asset.set_editor_property("vector_parameters",params)
        save(asset)
    names = [str(x.get_editor_property("parameter_name")) for x in asset.get_editor_property("vector_parameters")]
    assert names == ["Weather", "Watershed","Harvest"], names
    return asset


def rainfall():
    """Short drops catch the sky. Attenuate at night to avoid glowing rain."""
    from surfaces import Graph
    refresh="-RefreshRain" in u.SystemLibrary.get_command_line().split()
    g=Graph("M_Rain",refresh,folder=ROOT)
    if not g.edit:
        return g.mat
    g.mat.set_editor_properties(dict(blend_mode=u.BlendMode.BLEND_TRANSLUCENT, two_sided=True,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,use_translucency_vertex_fog=True))
    rgb=g.code("Reflected skylight", """
return float3(.68,.75,.783)*(.021+Air.a*(1.46-.31*Air.r));
""",Air=g.climate())
    alpha=g.code("Short arcs of reflected light", """
float a=saturate(1.-UV.y);
return .29*a*(1.-.57*abs(UV.x*2.-1.))*(.5+.5*Air.r);
""",1,UV=g.node("TextureCoordinate"),Air=g.climate())
    g.out(rgb,"EMISSIVE_COLOR")
    g.out(alpha,"OPACITY")
    return g.finish()


def star_colour(refresh=False):
    """Unlit stellar points. The existing atmosphere still provides the sky."""
    from surfaces import Graph
    g=Graph("M_Sidereal",refresh,folder=ROOT)
    if not g.edit:
        return g.mat
    g.mat.set_editor_properties(dict(blend_mode=u.BlendMode.BLEND_ADDITIVE,two_sided=True,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,use_translucency_vertex_fog=True,
        apply_cloud_fogging=True))
    glow=g.code("Unresolved stars with a soft diffraction fringe", """
float2 q = UV*2.-1.;
float r = dot(q,q);
float above = smoothstep(.042,.32,-ToEye.z);
float dark = 1.-smoothstep(.0,.28,Lit);
float atten = dark*(1.-smoothstep(.22,.85,Cloud))*above;
float mask=exp2(-9.8*r)+.074*exp2(-3.9*r);
return Chromaticity.rgb*atten*mask*Power;
""",UV=g.node("TextureCoordinate"),ToEye=g.node("CameraVectorWS"),
        Chromaticity=g.node("VertexColor"),Power=g.scalar("Stellar irradiance",.89),
        Lit=g.code("Daylight","return W.a;",1,W=g.climate()),
        Cloud=g.code("Cloud","return W.a;",1,W=g.climate("Watershed")))
    g.out(glow,"EMISSIVE_COLOR")
    g.out(g.scalar("Transparency",1.),"OPACITY")
    return g.finish()


def sky():
    """Movable lights bound to the life clock, with a second atmosphere light at night."""
    for primary,rotation,lux in ((True,(-28.,-58.),16.),(False,(-33.,133.),0.)):
        actor=place(u.DirectionalLight,(0,0,100),"Sun" if primary else "Moon",folder="Sky",
                    tags=["Vale.Sun" if primary else "Vale.Moon"],pitch=rotation[0],yaw=rotation[1])
        beam=actor.light_component
        beam.set_mobility(u.ComponentMobility.MOVABLE)
        beam.set_editor_properties(dict(atmosphere_sun_light=True,atmosphere_sun_light_index=0 if primary else 1,
                                         light_source_angle=.67 if primary else .82,
                                         light_color=(u.Color(r=255,g=246,b=236,a=255) if primary else
                                                      u.Color(r=169,g=204,b=255,a=255)),
                                         cast_cloud_shadows=primary,cloud_shadow_strength=.44,
                                         cloud_shadow_extent=13.))
        beam.set_intensity(lux)
    place(u.SkyAtmosphere,(0,0,0),"Air column",folder="Sky")
    dome=place(u.SkyLight,(0,0,105),"Ambient sky",folder="Sky").light_component
    dome.set_mobility(u.ComponentMobility.MOVABLE)
    dome.set_editor_properties(dict(real_time_capture=True, intensity=1.37,cubemap_resolution=128))
    haze=place(u.ExponentialHeightFog,(0,0,4.8),"Valley mist",folder="Sky")
    fog=haze.get_component_by_class(u.ExponentialHeightFogComponent)
    fog.set_editor_properties(dict(fog_density=.0145,fog_height_falloff=.24,start_distance=320.,
        volumetric_fog_distance=11800.,volumetric_fog_scattering_distribution=.49))
    fog.set_volumetric_fog(True)
    clouds=place(u.VolumetricCloud,(0,0,0),"Maritime front",folder="Sky")
    layer=clouds.get_component_by_class(u.VolumetricCloudComponent)
    cloud=load("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
    layer.set_editor_properties(dict(material=cloud,layer_bottom_altitude=2.24,layer_height=4.2,
        view_sample_count_scale=.74,shadow_view_sample_count_scale=.52))
    log("Cloud controls "+str(M.get_scalar_parameter_names(cloud)))
    camera=place(u.PostProcessVolume,(0,0,40),"Eye adaptation",folder="Sky")
    camera.set_editor_property("unbound",True)
    lens=camera.get_editor_property("settings")
    for key,value in dict(auto_exposure_bias=-.39,auto_exposure_min_brightness=-4.15,
                          auto_exposure_max_brightness=8.,auto_exposure_speed_up=3.1,
                          auto_exposure_speed_down=1.72,bloom_intensity=.33,vignette_intensity=.19,
                          local_exposure_shadow_contrast_scale=.78,local_exposure_highlight_contrast_scale=.84,
                          lens_flare_intensity=0.,motion_blur_amount=0.).items():
        lens.set_editor_property("override_"+key,True)
        lens.set_editor_property(key,value)
    camera.set_editor_property("settings",lens)
    star_colour("-RefreshStars" in u.SystemLibrary.get_command_line().split())


if __name__=="__main__":
    log(f"{collection().get_name()} + {rainfall().get_name()} ready")
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    log("Texture types "+str([p for p in dir(u.MaterialSamplerType) if "SAMPLER" in p]))
    sky()
    log("Sky rig passed")
