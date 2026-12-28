"""Light, wind-driven details. All motion is local, with no per-frame Python calls."""
from math import cos, sin, tau, pi
from Hamlet.joinery import (OAK, OILED, SMOKED, DRIFT, ASH, HAY, STONE, IRON, BRASS, WHITE,
                            colour, tint, unit, sub, cross)
from Hamlet.hearth import BLUE, CREAM, LINEN, PLUM

MOVING = {"smoke","wash","fowl","wake","mooring"}

# Vertex inputs are in Unreal centimetres. The water step is the same rounded
# two-centimetre offset as the Water adapter. The heading follows the derivative
# of the swim path, with a second period for dipping and lifting the head.
SWIM = """
float phase = frac(dot(Anchor.xy,float2(.00171,.00091)))*6.2831853;
float t = Seconds*(.274 + .028*cos(phase)) + phase;
float3 p = BirdLocal;
float dip = pow(saturate(sin(.583*t+phase)),20.)*.76;
float head = smoothstep(7.,15.,p.z)*smoothstep(4.,15.,p.x);
float a = head*(dip+.035*sin(Seconds*3.1+phase));
float2 brow = p.xz - float2(9.,6.5);
p.xz += float2(brow.x*cos(a)+brow.y*sin(a),brow.y*cos(a)-brow.x*sin(a))-brow;
float2 fwd = normalize(float2(cos(t),-.56*sin(t)));
float2 pos = float2(48.*sin(t),26.88*cos(t));
p.xy = float2(fwd.x*p.x-fwd.y*p.y,fwd.y*p.x+fwd.x*p.y) + pos;
p.z += 2.*round((Gauge.b-.38)*30.) + .632*sin(Seconds*2.83+phase);
return p - BirdLocal;
"""

PLUME = """
float h = saturate(UV.y);
float shift = .067*sin(h*10.1-Seconds*.87)+.039*sin(h*21.1-Seconds*1.5);
float x = abs(UV.x-.5-shift*h);
float stream = smoothstep(.01,.17,h)*(1.-smoothstep(.48,1.,h));
float w = (1.-smoothstep(.045,.39,x))*(1.-smoothstep(.29,.49,x));
float q = 6.283*(h*3.66-Seconds*.23);
float mist = .61+.19*sin(q+UV.x*4.)+.143*sin(q*2.249+cos(7.*UV.x))+.055*cos(q*3.84+UV.x*29.);
return saturate(stream*w*mist*.149)*(1.-Climate.r*.36);
"""


def material(name,u,asset,node,wire,finish,collection):
    def custom(label,source,n,**arguments):
        inputs = []
        for key in arguments:
            pin = u.CustomInput()
            pin.set_editor_property("input_name",key)
            inputs.append(pin)
        expr = node("Custom",description=label,inputs=inputs,code=source,
                    output_type=getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(n)))
        for key,source in arguments.items():
            wire(source,expr,key,"A" if key=="Free" else "")
        return expr

    def offset_local(expr):
        op = node("Transform",transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                  transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        finish(wire(expr,op),"WORLD_POSITION_OFFSET")

    time = node("Time")
    uv = node("TextureCoordinate")
    weather = node("CollectionParameter",collection=collection,parameter_name="Weather")
    colour = node("VertexColor")
    if name=="mooring":
        from Hamlet import moorings
        moorings.material(u,node,wire,finish,custom,offset_local,collection,time,colour,weather)
        return
    if name in ("smoke","wake"):
        asset.set_editor_properties({"blend_mode":u.BlendMode.BLEND_TRANSLUCENT, "two_sided":True,
                                     "shading_model":u.MaterialShadingModel.MSM_UNLIT})
        finish(custom("Reflected sky", "return Pigment.rgb*(.035 + .78*Climate.a);",3,
                      Pigment=colour, Climate=weather),"EMISSIVE_COLOR")
    else:
        if name=="wash":
            finish(custom("Warp and weft", """
float2 threads = UV * float2(607.3,717.2);
float2 detail = sin(threads) * saturate(1.-fwidth(threads)*.28);
return Pigment.rgb * (.922+.063*(detail.x+detail.y)+.018*cos(UV.x*128.+sin(UV.y*26.))) * (1.-.19*Climate.g);
""",3,UV=uv,Pigment=colour,Climate=weather),"BASE_COLOR")
        else:
            finish(colour,"BASE_COLOR")
        finish(node("Constant",r=.87 if name=="wash" else .62),"ROUGHNESS")
    if name=="smoke":
        finish(custom("Dissipating smoke",PLUME,1,UV=uv,Seconds=time,Climate=weather),"OPACITY")
        finish(custom("Plume in the valley wind", """
float h = UV.y;
float phase = dot(Anchor.xy,float2(.003,.007));
float sway = (10. + 59.*Climate.b) * sin(Seconds*.32+phase+4.*h);
return h*h*float3(87.+246.*Climate.b+sway,30.+sway*.46,9.*cos(Seconds*.31+phase));
""",3,UV=uv,Seconds=time,Climate=weather,Anchor=node("ActorPositionWS")),"WORLD_POSITION_OFFSET")
    elif name=="wash":
        asset.set_editor_property("two_sided",True)
        offset_local(custom("Breeze below the pegs", """
float t = UV.x * 6.8 + UV.y * 1.81 - Seconds * 2.67;
return float3((3.+13.*Climate.b)*sin(t),.44*cos(t),1.71*cos(.84*t))*UV.y*UV.y;
""",3,UV=uv,Seconds=time,Climate=weather))
    elif name in ("wake","fowl"):
        if name=="wake":
            finish(custom("Broken bow ripples", """
return .39 * pow(saturate(1.-abs(UV.x-.46)*2.),2.1) *
       sin(3.141592*UV.y) * (.73+.27*cos(Seconds*2.45+UV.y*16.));
""",1,UV=uv,Seconds=time),"OPACITY")
        local = wire(node("WorldPosition"),node("TransformPosition",
                     transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                     transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL))
        offset_local(custom("Paddling and dipping",SWIM,3,Seconds=time,BirdLocal=local,
                       Anchor=node("ActorPositionWS"),
                       Gauge=node("CollectionParameter",collection=collection,parameter_name="Watershed")))


def smoke(m):
    """Three soft tapered volumes meeting just above the flue."""
    for sheet in range(3):
        with m.frame((0,0,0),sheet*60):
            def point(i,side):
                h = i/17
                return (side*(.107+h*1.13),.089*sin(6.*h+sheet),4.862*h)
            for i in range(17):
                m.face("smoke",[point(i,-1),point(i,1),point(i+1,1),point(i+1,-1)],
                       (.47,.481,.476),[(0,i/17),(1,i/17),(1,(i+1)/17),(0,(i+1)/17)])


def laundry(m):
    """A pinned sheet, shirt and apron at the back of a farm. X faces away from the house."""
    for side in (-1,1):
        m.post(0,side*3.112,-.244,2.351,.072,c=DRIFT)
        m.box("rock",0,side*3.112,.064,.148,.156,.165,ASH)
    def z(y):
        return 2.067+.175*(y/3.112)**2
    for i in range(20):
        y = (i-10)*.3112
        m.rod((0,y,z(y)),(0,y+.3112,z(y+.3112)),.006,HAY,n=5)
    items = [(-2.87,.612,.902,BLUE,"pinafore"),(-2.032,1.763,1.469,LINEN,"sheet"),
             (-.109,.644,.893,PLUM,"smock"),(.789,.997,.683,CREAM,"shirt"),
             (2.052,.529,.961,BLUE,"towel")]
    for index,(left,width,height,tone,shape) in enumerate(items):
        nx,nz=24,22
        def point(u,v):
            spread=1.
            drop=.0
            if shape=="pinafore":
                # A narrow bib widens into a gathered apron above the waist.
                spread=.504+.071*v+.397*min(1.,max(0.,(v-.267)*7.))
            elif shape=="smock":
                spread=.652+.353*v
                drop=.075*(sin(pi*u)**14+.39*abs(2*u-1.))*(1.-v)**2
            elif shape=="shirt":
                spread=1.018-.118*v
                drop=(.089*sin(pi*u)**12+.076*abs(2*u-1.))*(1.-v)**3
            fullness=.029*sin(pi*u)+.011*cos(2*pi*u+index+.61*v)
            y=left+width*(.5+(u-.5)*spread)+v*v*sin(2.17*u+index)*.036
            arch=sin(u*6.28*width+index)
            x=.013+(.006+.048*v**.63)*sin(u*19.81*width+index+.663*v)+.074*v*v
            x+=.023*sin(u*37.*width+.6*v+index)*v**.51
            return x,y,z(y)-height*v+.029*v*arch-.72*fullness-drop

        def normal(u,v):
            du=sub(point(min(1.,u+.01),v),point(max(0.,u-.01),v))
            dv=sub(point(u,min(1.,v+.01)),point(u,max(0.,v-.01)))
            return unit(cross(du,dv))

        edge=.28 if shape=="shirt" else .082
        for position in (edge,1.-edge):
            x,y,_=point(position,0.)
            m.box("wood",x,y,z(y)-.028,.033,.026,.148,HAY,.002)
            m.box("metal",x,y,z(y)-.012,.035,.029,.008,IRON)

        for j in range(nz):
            for i in range(nx):
                if shape=="shirt" and j>=7 and not 5<=i<19:
                    continue
                uv=[(i/nx,j/nz),((i+1)/nx,j/nz),((i+1)/nx,(j+1)/nz),(i/nx,(j+1)/nz)]
                hem=j in (0,nz-1) or i in (0,nx-1)
                col=tint(tone,.81 if hem else .967+.033*sin(i*1.1+index))
                if shape=="towel" and j in (2,4,17,19):
                    col=tint(CREAM,.627)
                if shape=="sheet" and j in (2,18):
                    col=tint(BLUE,1.21)
                if shape=="shirt" and i in (11,12):
                    col=tint(tone,.726)
                if shape=="pinafore" and j==8:
                    col=tint(BLUE,.543)
                m.face("wash",[point(u,v) for u,v in uv],col,uv,[normal(u,v) for u,v in uv])
