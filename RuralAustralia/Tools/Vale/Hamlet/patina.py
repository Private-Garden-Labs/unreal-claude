"""Surface wear keyed to actual plinths, sill corners, rainwater pipes and mill parts.

For these finishes the fourth vertex channel is the fraction left clean. A
value of one gives the unexposed version, including clean interior plaster.
"""
from math import sin, cos, exp, hypot
from Hamlet.joinery import tint


def clamp(a):
    return min(1.,max(0.,a))


def exposure(x,z,openings,half,upper=False):
    """Fixed erosion pattern from the wall layout, independent of world position."""
    depth=clamp(1.02-1.42*z+.091*sin(x*4.82)+.088*cos(2.98*x+z*2.7))
    tide=.743*depth**.66
    # A wider dark foot below the rainwater elbows, tapering to narrow streaks.
    spout=.22-half
    column=.113+.055*cos(z*5.82+x)+.324*clamp(.65-z)
    drip=exp(-((x-spout+.027*sin(z*9.))/column)**2)*(.72+.14*sin(x+z*7.5))
    # Flow takes the sill, then drips from its two projecting ends.
    for center in openings:
        for sill in ((.965,4.06) if upper else (.965,)):
            dz=sill-z
            if -.08<dz<1.516:
                extent=abs(x-center)
                stripe=exp(-((extent-.638+.026*sin(z*9.))/.122)**2)
                wash=clamp(.79-extent)*.431
                drip=max(drip, (.768*stripe+wash)*clamp(1.-dz*.673))
    return clamp(max(tide,drip))


def timber(mesh,wheel=False):
    """Retain the plank grain UVs. Water-worn floats stay darker than the spokes."""
    section=mesh.sections.pop("wood",None)
    if not section:
        return
    for i,(x,y,z) in enumerate(section.positions):
        if wheel:
            stain=.249+.591*clamp((hypot(x,z)-1.51)/.52)
        else:
            stain=.09+.481*clamp(1.-z*2.64)+.11*clamp((z-1.11)*4.7)
        section.colours[i]=(*section.colours[i][:3],1.-clamp(stain))
    mesh.sections["millwood" if wheel else "joinery"]=section


def masonry(mesh):
    """Weather the outside support up to the waterline in wheel-local coordinates."""
    section=mesh.sections["gneiss"]
    for i,(x,y,z) in enumerate(section.positions):
        wet=clamp((-z-.934+.027*sin(13.*x-7.*y))*.933)
        c=tint(section.colours[i][:3],.827)
        section.colours[i]=(*c,1.-wet)


# Two differently scaled readings from actual stone or wood maps break up
# the pigment and the boundary of the damp band. No per-building texture.
SAMPLE = """
float base = saturate(dot(Grain.rgb,float3(.296,.578,.126)));
float detail = saturate(dot(Flecks.rgb,float3(.296,.578,.126)));
float damp = saturate((1.-Clean)*(.61+1.32*detail)+.26*Climate.g);
float moss = smoothstep(.16,.76,(1.-Clean)*(.14+1.83*(1.-detail)));
"""

FINISH = {
    "gneiss":"""
float mineral = .064+.626*pow(max(base,.001),.652);
float grain = smoothstep(.042,.253,detail);
float3 sun = Tint.rgb * (mineral+.032*grain) * (.909+.18*grain);
float3 stone = lerp(sun, sun*float3(.462,.593,.378), moss*.713);
return stone * (1.-.583*damp);
""",
    "lime":"""
float3 plaster = Tint.rgb*(.411+.253*base+.049*detail);
return lerp(plaster,plaster*float3(.474,.472,.303),saturate(damp+.157*moss));
""",
    "joinery":"""
float3 timber = Grain.rgb*Tint.rgb*(.968+.37*detail);
float grey = dot(timber,float3(.296,.578,.126));
return lerp(timber,grey*float3(.713,.697,.616),.354*damp)*(1.-.37*damp);
""",
    "millwood":"""
float3 timber = Grain.rgb*Tint.rgb*(.874+.28*detail);
float mark = -199.+2.*round((Water.b-.38)*30.);
float splash = 1.-smoothstep(mark-4.,mark+59.,Pixel.z-Anchor.z);
float3 patina = lerp(float3(1.,1.,1.),float3(.533,.614,.437),.73*moss);
return timber * patina * (1.-.38*damp) * (1.-.352*splash);
"""
}


def shade(name,u,node,wire,finish,base,colour,collection):
    def custom(label,source,**args):
        pins=[]
        for key in args:
            item=u.CustomInput()
            item.set_editor_property("input_name",key)
            pins.append(item)
        op=node("Custom",inputs=pins,description=label,code=source,
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for key,value in args.items():
            wire(value,op,key,"A" if key=="Clean" else "")
        return op

    weather=node("CollectionParameter",collection=collection,parameter_name="Weather")
    uv=wire(node("TextureCoordinate"),node("Multiply",const_b=2.761),"A")
    flecks=node("TextureSample",texture=base.get_editor_property("texture"),
                sampler_type=base.get_editor_property("sampler_type"))
    wire(uv,flecks,"UVs")
    more={}
    if name=="millwood":
        more=dict(Pixel=node("WorldPosition"),Anchor=node("ActorPositionWS"),
                  Water=node("CollectionParameter",collection=collection,parameter_name="Watershed"))
    colour_out=custom("Shelter, runoff and mineral wear",SAMPLE+FINISH[name],Grain=base,
                   Flecks=flecks,Tint=colour,Clean=colour,Climate=weather,**more)
    finish(colour_out,"BASE_COLOR")
