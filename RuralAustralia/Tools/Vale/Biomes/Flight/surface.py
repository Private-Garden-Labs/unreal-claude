"""Pigmentation, wing hinges, weather-dependent activity and host sway."""

COLOUR = """
float3 base = Tint;
float u = Coords.x;
float v = Coords.y;
if (Part > .45)
{
    bool blue = Part < .74;
    float light = .81 + .19*smoothstep(.03,.55,v);
    float veins = abs(frac(u * (blue ? 4. : 7.) + .085*sin(4.*v)) - .5);
    float ribs = smoothstep(.0,.039,veins);
    if (blue)
    {
        float bar = smoothstep(.74,.82,u) * smoothstep(.74,.79,v) * (1.-smoothstep(.88,.9,v));
        float cells = smoothstep(.0,.062,abs(frac(v*15.+u*.64)-.5));
        float mark = max(bar,max(smoothstep(.95,.995,u), 1.-smoothstep(.013,.029,u)));
        base *= (.71+.29*ribs)*(.79+.21*cells);
        base = lerp(base,float3(.019,.046,.054),mark);
    }
    else
    {
        float3 coal = float3(.024,.012,.008);
        float3 pale = float3(.72,.58,.41);
        float margin = 1.-smoothstep(.018,.089,u);
        if (Part > .91)
        {
            float spot = 1.-smoothstep(.044,.064,length((Coords-float2(.59,.43))*float2(1.2,1.)));
            spot = max(spot,1.-smoothstep(.045,.065,length(Coords-float2(.34,.32))));
            spot = max(spot,1.-smoothstep(.029,.049,length(Coords-float2(.76,.55))));
            spot = max(spot,1.-smoothstep(.036,.054,length(Coords-float2(.263,.62))));
            spot = max(spot,1.-smoothstep(.041,.062,length(Coords-float2(.51,.705))));
            spot = max(spot,1.-smoothstep(.029,.046,length(Coords-float2(.735,.755))));
            margin = max(spot,max(1.-smoothstep(.06,.19,u),smoothstep(.81,.88,v)));
        }
        else
        {
            float edge = min(u,1.-v);
            float orange = smoothstep(.073,.11,edge)*(1.-smoothstep(.20,.29,edge+.041*cos(32.*u)));
            base = lerp(float3(.084,.033,.019),float3(.88,.193,.018),orange);
            margin = max(margin,smoothstep(.948,.984,v));
        }
        base = lerp(base,coal,max(margin,smoothstep(.94,.986,u)));
        base *= .75+.25*ribs;
        float fringe = max(smoothstep(.972,.99,v),1.-smoothstep(.008,.028,u));
        base = lerp(base,pale,fringe*(.42+.35*cos(77.*(u+v))));
    }
    base *= light;
}
return saturate(base);
"""

MOVEMENT = """
// Body, forewing and hindwing are separate vertex sets with shared pivots.
bool blue = Part > .14 && Part < .74;
bool rear = Part > .61 && Part < .91;
float3 pos = Root;
float now = SurveyTime < 0. ? Elapsed : SurveyTime;
float tau = 6.28318530718;
float phase = Seed*tau;
float cycle = frac(now*(blue ? .172+.053*Seed : .087+.061*Seed)+Seed);
float warmth = smoothstep(7., 15., Site.g);
float light = smoothstep(.14,.72,Climate.a);
float shelter = (1.-smoothstep(.065,.55,Climate.r))*(1.-smoothstep(.55,.93,Climate.b));
float season = (1.-saturate(Life.b))*(.36+.64*saturate(Life.a));
float activity = saturate(warmth*light*shelter*season);
float launch = smoothstep(.099,.245,cycle)*(1.-smoothstep(.766,.96,cycle));
float flight = launch*activity;
float beat = now*tau*(blue ? 18.+3.7*Seed : 6.4+2.7*Seed)+phase;
if (Part > .45)
{
    float side = pos.y < 0. ? -1. : 1.;
    float hinge = rear ? .398 : .425;
    float span = abs(pos.y)-.06;
    float camber = pos.z-hinge;
    float stroke = sin(beat - (rear ? .84 : .0) - .17*span);
    float open = .77+.61*sin(phase+now*1.72);
    float rest = blue ? .397 : lerp(1.462, open, activity);
    float flap = lerp(rest,blue ? .094+.39*stroke : .38+.993*stroke,smoothstep(.014,.54,flight));
    float arm = span*cos(flap)-camber*sin(flap);
    float sweep = blue ? 1.392*(1.-smoothstep(.016,.69,flight)) : .0;
    float shoulder = rear ? -.12 : .085;
    float chord = pos.x-shoulder;
    pos.z = hinge+span*sin(flap)+camber*cos(flap);
    pos.y = side*(.06 + arm*cos(sweep) + chord*sin(sweep));
    pos.x = shoulder + chord*cos(sweep)-arm*sin(sweep);
}
// Follow the local curve tangent. Fold back toward the perch as light or
// warmth fades and before gusts, frost or rain close the flight window.
float t = phase + now*(blue ? 2.71 : 1.48)*(1.+.33*Seed);
float k = 1.63*t-phase;
float reach = blue ? 57. : 38.;
float2 arc = float2(.72*sin(t)+.18*sin(k),.55*cos(t)+.17*sin(2.*t));
float2 velocity = float2(.72*cos(t)+.2934*cos(k),-.55*sin(t)+.34*cos(2.*t));
float2 heading = lerp(float2(1.,0.), velocity, smoothstep(.08,.75,flight));
heading *= rsqrt(max(dot(heading,heading),1.e-5));
float pitch = flight*(blue ? .061 : .18)*cos(k);
float bodyX = cos(pitch)*pos.x-sin(pitch)*pos.z;
pos.z = cos(pitch)*pos.z+sin(pitch)*pos.x;
pos.xy = float2(heading.x*bodyX-heading.y*pos.y, heading.y*bodyX+heading.x*pos.y);
float altitude = blue ? 18.+5.7*cos(k) : 31.+11.*sin(k)+4.2*cos(t*.85);
pos.xy += reach*arc*flight;
pos.z += altitude*flight;
return pos-Root;
"""

WIND = """
float2 xy = World.xy;
float swell = sin(dot(xy, float2(.0046,.0023)) - Clock*1.72);
float crossWind = sin(dot(xy, float2(-.0082,.0094)) - Clock*2.83);
float bend = saturate(Flex) * Strength;
float drift = bend * (.27 + .48*swell + .18*crossWind);
return float3(4.72*drift, 1.91*drift + bend*.64*crossWind, -.52*drift*drift);
"""


def build(material):
    import unreal as u
    from ..Botany.author import CLIMATE, GRASS_WIND, checked
    tools = u.MaterialEditingLibrary
    tools.delete_all_material_expressions(material)
    material.set_editor_properties(dict(two_sided=True, used_with_instanced_static_meshes=True,
                                        dithered_lod_transition=True, always_evaluate_world_position_offset=True,
                                        max_world_position_offset_displacement=110.))

    def node(kind, **kwargs):
        cls = getattr(u, "MaterialExpression"+kind)
        n = checked(tools.create_material_expression(material, cls, 0, 0), kind)
        if kwargs:
            n.set_editor_properties(kwargs)
        return n

    def connect(source, target, key, pin=""):
        checked(tools.connect_material_expressions(source, pin, target, key), f"{target.get_name()} {key}")

    def output(n, field):
        checked(tools.connect_material_property(n, "", getattr(u.MaterialProperty, "MP_"+field)), field)

    def code(description, text, width=3, **kwargs):
        inputs = []
        for label in kwargs:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", label)
            inputs.append(pin)
        n = node("Custom", description=description, inputs=inputs, code=text,
                 output_type=getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        for label, src in kwargs.items():
            connect(src[0], n, label, src[1]) if isinstance(src, tuple) else connect(src, n, label)
        return n

    vertex = node("VertexColor")
    pigment = code("Spots, scale fringes and venation", COLOUR,
                   Tint=vertex, Part=(vertex, "A"), Coords=node("TextureCoordinate"))
    output(pigment, "BASE_COLOR")
    output(node("Constant", r=.48), "ROUGHNESS")
    output(node("Constant", r=.31), "SPECULAR")
    climate = checked(u.load_asset(CLIMATE), CLIMATE)
    weather, site, season = (node("CollectionParameter", collection=climate, parameter_name=k)
                             for k in ("Weather", "Watershed", "Harvest"))
    local = node("LocalPosition", included_offsets=u.PositionIncludedOffsets.EXCLUDE_OFFSETS,
                 local_origin=u.LocalPositionOrigin.INSTANCE)
    timer = node("Time")
    seed = node("PerInstanceCustomData", data_index=0, const_default_value=.39)
    flex = node("PerInstanceCustomData", data_index=1, const_default_value=.3)
    survey_time = node("ScalarParameter", parameter_name="StudySeconds", default_value=-1.)
    change = code("Flight, landing and wing folding", MOVEMENT, Part=(vertex, "A"), Root=local,
                  Climate=weather, Life=season, Site=site, Elapsed=timer, SurveyTime=survey_time, Seed=seed)
    delta = node("Transform", transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    connect(change, delta, "")
    strength = code("Follow the host plant", "return clamp(.38 + 2.32 * saturate(Atmosphere.b), 0.0, 1.5);",
                    width=1, Atmosphere=weather)
    wind = code("Meadow and reed sway", WIND, Clock=timer, Flex=flex, Strength=strength,
                World=node("WorldPosition", world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS))
    combined = node("Add")
    connect(delta, combined, "A")
    connect(wind, combined, "B")
    breeze = node("MaterialFunctionCall")
    checked(breeze.set_material_function(checked(u.load_asset(GRASS_WIND), GRASS_WIND)), "grass wind")
    scale = node("Multiply", const_b=.23)
    connect(strength, scale, "A")
    connect(scale, breeze, "WindIntensity")
    connect(flex, breeze, "WindWeight")
    connect(node("Constant", r=.24), breeze, "WindSpeed")
    connect(combined, breeze, "AdditionalWPO")
    output(breeze, "WORLD_POSITION_OFFSET")
    from ..Contact.install import retain
    retain(material)
    tools.layout_material_expressions(material)
