"""UE Custom expressions for the reusable wake, bank and cascade materials.

Colour expressions output linear RGB and coverage in alpha. Time is seconds,
pixel depth centimetres, and pressure-strip tangents metres per second.
"""

from .spill import PRESSURE

NOISE = """
struct Swirl
{
    float hash(float2 p) {
        float3 v=frac(p.xyx*float3(.1031,.1030,.0973));
        v+=dot(v,v.yzx+33.33);
        return frac((v.x+v.y)*v.z);
    }
    float value(float2 p) {
        float2 i=floor(p), f=frac(p);
        f=f*f*(3.-2.*f);
        return lerp(lerp(hash(i),hash(i+float2(1,0)),f.x),
                    lerp(hash(i+float2(0,1)),hash(i+1.),f.x),f.y);
    }
} cloud;
"""

SWELL = """
// Centimetres. A small standing pressure hump with travelling capillary
// wrinkles. Keep the breaking wave attached to its shoal, even at low stage.
float phase=6.283185*C.b;
float flow=4.*C.g;
float turn=phase+UV.y*5.7+Clock*2.9;
float front=UV.x+.038*sin(turn)+.023*sin(UV.y*10.1-.94*Clock);
float crown=1.-smoothstep(.03,.34,abs(front));
float wave=sin(14.4*(UV.x-.43*flow*Clock)+phase+.43*cos(turn));
float heave=(1.61+.56*sin(turn))*crown+.29*wave;
return float3(0.,0.,heave*C.r);
"""

RIFFLE = NOISE + """
// UV is in local metres. The fold stays at the hydraulic step while small
// foam cells drift downstream. Keep open patches of water through the rib.
float phase=6.283185*C.b;
float flow=4.*C.g;
float farFade=1.-smoothstep(3700.,6800.,Depth);
float soften=smoothstep(710.,3150.,Depth);
float turn=phase+UV.y*5.7+Clock*2.9;
float front=UV.x+.038*sin(turn)+.023*sin(UV.y*10.1-.94*Clock);
float2 settled=float2(UV.x*2.43,UV.y*4.62)+phase;
float arc=cloud.value(settled+float2(-.52*Clock,.11*Clock));
float flank=front+.156*(arc-.5);
float crown=1.-smoothstep(.012,.223+.065*arc,abs(flank));
float trail=smoothstep(.011,.22,flank)*(1.-smoothstep(.25,1.67,flank));
float2 drift=float2(UV.x-.64*Clock*flow,UV.y)+float2(phase,.051*sin(turn));
float pocket=cloud.value(drift*float2(3.2,5.6));
float2 torn=drift+float2(.072*(arc-.5),.084*(pocket-.5));
float lace=Texture2DSample(Foam,FoamSampler,torn*float2(.92,1.51)).r;
float fleck=Texture2DSample(Foam,FoamSampler,torn*2.48+.071*pocket).g;
float bubbles=cloud.value(torn*float2(23.6,31.9)+float2(-Clock,.14*phase));
float detail=lerp(bubbles,.5,soften);
float density=.26*arc+.29*pocket+.25*detail+.13*lace+.07*fleck;
float air=smoothstep(.345,.683,density+.087*crown);
float holes=smoothstep(.11,.77,pocket+.18*lace);
float gloss=smoothstep(.22,.74,detail+.23*fleck);
float pressure=(.68+.26*holes)*crown;
float wake=(.11+.42*holes)*trail;
float film=(.06+.81*air)*(.23+.65*gloss+.12*lace);
float opacity=farFade*C.r*saturate((pressure+wake)*film);
float3 tint=lerp(float3(.077,.132,.107),float3(.366,.437,.405),.17+.54*air+.19*gloss);
return float4(tint,opacity);
"""

WAKE = NOISE + """
// Hand and foot splashes retain clear concentric ripples. UV0 gives
// pressure strips their local current in metres per second.
float speed=length(Velocity);
if (speed<.05) return float4(C.rgb,.84*C.a);
float2 tangent=Velocity/max(speed,.01);
float2 side=float2(-tangent.y,tangent.x);
float2 plane=float2(dot(tangent,P.xy),dot(side,P.xy))*.01;
float2 current=plane-float2(.54*Clock*speed,0.);
float turn=cloud.value(current*float2(2.42,3.8));
float2 folded=current+float2(.061*sin(Clock+4.5*turn),.148*(turn-.5));
float patch=cloud.value(folded*float2(5.3,7.6));
float bubble=cloud.value(folded*float2(27.5,35.9)+float2(.82*Clock,1.9*patch));
float lace=Texture2DSample(Foam,FoamSampler,folded*float2(.83,1.24)+.07*turn).r;
float fleck=Texture2DSample(Foam,FoamSampler,folded*2.35+.19*patch-.17*Clock).g;
float density=.30*turn+.31*patch+.25*bubble+.075*lace+.065*fleck;
float coat=smoothstep(.475,.72,density);
float holes=smoothstep(.21,.76,bubble+.18*fleck);
float opacity=C.a*(.015+.94*coat*(.29+.79*holes));
float3 pale=lerp(float3(.21,.37,.31),float3(.74,.87,.82),.19+.81*holes);
// A sparse, slower drift of leaf fragments rides the sheltered portions.
// Only the part intersecting a wet, active ribbon can appear.
float2 litter=(plane-float2(.18*Clock*speed,.028*turn))*3.8;
float2 cell=floor(litter);
float seed=cloud.hash(cell+52.1);
float seed2=cloud.hash(cell-17.2);
float2 local=frac(litter)-float2(.28+.44*seed2,.28+.44*seed);
float angle=6.28*seed2+.52*sin(.94*Clock+4.*seed);
float2 along=float2(cos(angle),sin(angle));
float2 xy=float2(dot(local,along),dot(local,float2(-along.y,along.x)));
xy.y+=xy.x*xy.x*.55;
float scale=.53+.43*seed2;
float outline=abs(xy.x)*5.5+abs(xy.y)*13.4;
float leaf=(1.-smoothstep(.49*scale,scale,outline))*smoothstep(.77,.85,seed);
leaf*=smoothstep(.014,.23,C.a);
float3 ochre=lerp(float3(.121,.050,.016),float3(.42,.245,.042),seed2);
return float4(lerp(pale,ochre,leaf),saturate(opacity+.68*leaf));
"""

# The same phase drives displacement and the moving glint. Two overlapping
# broken arcs travel out from different impact points. Their local phase
# speeds include the downstream current, about 1.5 m/s in the surveyed pool.
PRESSURE_FRONT = f"""
    float reach=smoothstep({PRESSURE[2]},1.42,p.y)*(1.-smoothstep(3.41,{PRESSURE[3]},p.y));
    reach*=1.-smoothstep(1.03,{PRESSURE[1]},abs(p.x-{PRESSURE[0]}));
    float bend=sin(2.73*p.x+.87*p.y-3.13*Clock);
    float lead=length(float2(.82*(p.x-.27),p.y+.33));
    float echo=length(float2(.94*(p.x+1.16),p.y+.81));
    float front=sin(3.45*(lead-2.91*Clock)+.47*bend);
    front+=.43*sin(5.04*(echo-2.52*Clock)-.66*bend);
"""

FALL = NOISE + """
float distant=smoothstep(3600.,11000.,Depth);
if (UV.y < -63.) {
    // Surface distance is quantised in 13.5 cm bands in U. Birth is near
    // the base of an eddy, and the final fraction fades below the surface.
    float band=floor(UV.x*.5);
    float2 d=float2(UV.x-2.*band-.5,UV.y+67.5);
    float age=frac(Clock*(.19+.17*frac(C.g*9.761))+C.g);
    float r=length(d);
    float rim=smoothstep(.25,.39,r)*(1.-smoothstep(.39,.50,r));
    float spec=1.-smoothstep(.024,.121,length(d-float2(.11,.29)));
    float fade=smoothstep(.015,.16,age)*(1.-smoothstep(.72,1.,age));
    fade*=1.-smoothstep(600.,1700.,Depth);
    float shell=.068*(1.-smoothstep(.1,.48,r))+.57*rim+.86*spec;
    return float4(float3(.31,.67,.67)+.47*spec+.14*rim,C.r*fade*saturate(shell));
}
if (UV.y < -47.) {
    float2 d=UV+float2(-.5,51.5);
    float vz=236.+381.*frac(C.g*9.761);
    float age=frac(Clock*490./vz+C.g);
    float r=length(d);
    float halo=1.-smoothstep(.04,.44,r);
    float rim=smoothstep(.14,.28,r)*(1.-smoothstep(.28,.48,r));
    float opacity=(.64*halo+.25*rim)*smoothstep(.0,.064,age)*(1.-smoothstep(.72,1.,age));
    return float4(.72,.86,.89,C.r*opacity);
}
if (UV.y < -31.) {
    float2 d=UV+float2(-.5,35.5);
    float age=frac(Clock*(.163+.065*C.g)+C.g);
    float2 drift=d*3.1-float2(.15,.43)*Clock+44.*C.g;
    float a=cloud.value(drift);
    float b=cloud.value(drift*2.8+a*2.7-.16*Clock);
    float c=cloud.value(drift*8.6+1.4*b);
    float2 w=d+.105*(float2(b,c)-.5);
    float mask=(1.-smoothstep(.027,.225,dot(w,w)))*saturate(2.-8.*dot(d,d));
    float plume=smoothstep(.0,.23,age)*(1.-smoothstep(.46,1.,age));
    float density=.46*a+.34*b+.20*c;
    return float4(float3(.38,.47,.51)+.26*density,
                  mask*plume*(.054+.66*smoothstep(.25,.87,density))*C.r*(1.+.82*distant));
}
if (UV.y < -15.) {
    float2 p=float2(UV.x,UV.y+24.);
    float r=cloud.value(p*float2(.78,.93)-float2(.12,1.14)*Clock);
    float swirl=cloud.value(p*float2(1.42,.84)+r*.91-float2(-.31,.84)*Clock);
    float2 q=p+float2(.73*(r-.5),.85*(swirl-.5));
    float stream=cloud.value(q*float2(5.3,1.7)-float2(.0,1.57)*Clock);
    float flecks=cloud.value(q*float2(13.6,6.1)+2.71*stream-3.1*Clock);
    float lace=Texture2DSampleLevel(Foam,FoamSampler,q*float2(.57,.33)-float2(0.,.39)*Clock,0.).r;
    float fresh=1.-smoothstep(.07,2.4,abs(q.y));
    float foam=smoothstep(.36,.76,.19*r+.28*stream+.21*flecks+.32*lace+.25*fresh);
    float opacity=saturate(C.r*(.034+foam*(.71+.52*swirl+.33*distant)));
    float3 spray=lerp(float3(.16,.32,.31),float3(.74,.87,.89),foam);
""" + PRESSURE_FRONT + """
    float ridge=smoothstep(.53,1.21,front+.21*(r-.5));
    float trough=smoothstep(.46,1.15,-front);
    float breaks=smoothstep(.31,.77,.24*flecks+.35*swirl+.41*stream);
    float shimmer=reach*C.r*(.18+.53*breaks)*(.71*ridge+.56*trough);
    float3 water=lerp(float3(.023,.074,.071),float3(.41,.62,.64),ridge);
    float visible=shimmer*(1.-opacity);
    return float4((spray*opacity+water*visible)/max(.0001,opacity+visible),opacity+visible);
}
float2 q=UV-float2(0.,Clock);
float2 st=q*float2(.29,1.34);
float billow=cloud.value(float2(UV.x*1.87,q.y*4.7)+.09*Clock);
float drift=.31*C.g*(billow-.5);
float stripe=cloud.value(float2((UV.x+drift)*12.4,q.y*5.7));
float spatter=cloud.value(float2((UV.x+drift)*37.,q.y*22.)+2.8*billow);
float fleck=Texture2DSample(Foam,FoamSampler,st+float2(drift,.23*billow)).r;
float curl=cloud.value(st*float2(7.7,9.3)+.31*stripe+.34*billow);
float pulse=.5+.5*sin(6.8*UV.x+3.4*billow+1.4*cos(2.8*Clock+UV.x));
float bubble=.27*billow+.23*stripe+.15*spatter+.17*fleck+.18*curl;
float churn=smoothstep(.30,.655,bubble);
float core=.31+.135*C.g+.48*churn;
float strand=.88*smoothstep(.35,.65,bubble)*(.58+.42*spatter);
float air=saturate(.035+.27*C.g+.18*C.b+.55*churn+.08*pulse);
float crown=smoothstep(.015,.31,C.g+.088*(billow-.5));
float3 tint=lerp(float3(.052,.109,.115),float3(.65,.76,.79),air*air);
float breakup=lerp(1.,.51+.49*pulse,smoothstep(.04,.76,C.g));
// Keep the crest attached. At a distance reduce the opacity of the
// thinnest strands before filtering merges them into a single sheet.
float edge=smoothstep(.014,.36+.17*stripe,C.r);
float veil=C.r*lerp(1.,edge,.26+.35*distant);
float transmission=lerp(.67,1.,crown)*lerp(1.,.93-.54*C.b,distant);
float unruly=cloud.value(float2(.98*UV.x+.65*billow,q.y*1.6-.41*Clock));
float veilLight=lerp(1.,.57+.56*unruly,distant);
return float4(tint*(.64+.36*crown)*veilLight,veil*breakup*transmission*lerp(core,strand,C.b));
"""

_SKYLIGHT = """
float brightness=(UV.y < -63.) ? .14 : (UV.y < -47.) ? .115 :
                 (UV.y < -31.) ? .045 : (UV.y < -15.) ? .115 : .024;
"""
GLOW = _SKYLIGHT + """return Tint*brightness;
"""
SOURCE_GLOW = _SKYLIGHT + """
// Constant vertex alpha per source is the share of the open sky visible
// in this socket. The surface still receives the actual local lighting.
return Tint*(brightness*saturate(C.a));
"""

MOTION = """
if (UV.y < -63.) {
    float band=floor(UV.x*.5);
    float rise=14.+13.5*band;
    float age=frac(Clock*(.19+.17*frac(C.g*9.761))+C.g);
    float sway=sin(10.*age+C.g*25.)+cos(19.*age+4.1*C.g)*.62;
    float2 normal=float2(-N.y,N.x);
    return float3(N.xy*(18.+46.*C.g)*age+normal*8.6*sway,age*rise);
}
if (UV.y < -47.) {
    float vz=236.+381.*frac(C.g*9.761);
    float life=vz/490.;
    float t=frac(Clock/life+C.g)*life;
    float outSpeed=111.+213.*frac(C.g*41.);
    float streak=(UV.y+51.5)*.011;
    return float3(N.xy*outSpeed*(t+streak),t*(vz-490.*t)+streak*(vz-980.*t));
}
if (UV.y < -31.) {
    float age=frac(Clock*(.163+.065*C.g)+C.g);
    float trail=(82.+174.*C.g)*age;
    float rise=121.*age+23.*sin(4.5*age+9.*C.g);
    return float3(N.xy*trail+float2(-N.y,N.x)*24.*cos(2.*Clock+C.g*14.),rise);
}
if (UV.y < -15.) {
    float2 p=float2(UV.x,UV.y+24.);
    float arc=sin(dot(p,float2(2.42,4.36))-Clock*5.91);
    float cap=cos(dot(p,float2(-5.3,3.54))-Clock*4.21+1.77*arc);
    float churn=sin(dot(p,float2(7.7,6.01))-Clock*8.74+.94*cap);
    float shock=1.-smoothstep(.14,1.89,abs(p.y));
""" + PRESSURE_FRONT + """
    float chop=2.3*arc+1.9*cap+1.6*churn;
    float runout=lerp(chop,.54*chop+3.45*front,reach);
    return float3(0.,0.,C.r*(runout+shock*7.9*max(churn,0.)*abs(cap)));
}
float phase=UV.x*5.7+(UV.y-Clock)*12.2;
float swing=sin(phase)+.38*cos(phase*2.7+UV.x);
float amount=saturate(C.g*1.9)*(.84+.56*C.b);
return float3(swing*8.7,cos(phase*.48)*7.9,sin(phase*2.)*3.)*amount;
"""

WET_UV = """
return float2(Pos.x+.51*Pos.z,Pos.y+.84*Pos.z)*.0083;
"""

# Epic's directional light function projects a flat plane. Use the same
# local derivative as the wake, with a second tile for temporal filtering.
# All positions are in world cm. The original upper fade still applies.
LEVEL = """
return Anchor.z+Bias-dot(Grade.xy,Pos.xy-Anchor.xy);
"""

CAUSTICS = """
float2 dims=Layout.xy;
float next=fmod(floor(Frame)+1.,dims.x*dims.y);
float2 index=float2(fmod(next,dims.x),floor(next/dims.x));
float2 uv=(index+frac(UV*dims))/dims;
float after=Texture2DSampleLevel(Atlas,AtlasSampler,uv,0.).r;
float energy=max(0.,lerp(Current.r,after,frac(Frame)));
float focus=smoothstep(.22,1.58,energy);
float farFade=1.-smoothstep(185.,610.,Depth);
float2 r=(Pos.xy-Anchor.xy)/1470.;
float local=1.-smoothstep(.31,1.,dot(r,r));
return 1.-.49*saturate(Grade.z)*farFade*local*(1.-focus);
"""

WET = """
float3 d=Pos-Origin;
float level=d.z+dot(d.xy,Grade.xy);
float edge=1.-smoothstep(.61,.99,length(d.xy)/max(Width,1.));
float grit=dot(Bed.rgb,float3(.17,.18,.65));
float stain=dot(Bed.rgb,float3(.42,.33,.25));
float h=level+5.6*(grit-.5)+1.2*sin(.19*Pos.x+.027*Pos.y+.21*Pos.z);
float wet=1.-smoothstep(.0,7.,h);
float margin=1.-smoothstep(.0,max(Grade.z,3.)+3.,h);
float depth=smoothstep(-30.,-12.,h);
float silt=margin*(1.-wet)*smoothstep(.34,.81,stain);
float3 tint=lerp(float3(.008,.015,.013),float3(.083,.047,.016),silt);
float opacity=(.22*margin+.24*wet)*edge*depth*(.72+.38*grit);
return float4(tint,saturate(opacity));
"""

# Suspended silt is carried on local, gauge-following cards. All distances in
# the two expressions below are centimetres. The circular excursions are
# bounded by the placement checks in suspension.py, including the corners.
DRIFT = """
float2 band=floor((UV+.25)*.5);
float2 d=2.*(UV-2.*band)-1.;
float radius=.32+.15*band.x;
float3 lateral=float3(-N.y,N.x,0.);
float3 vertical=float3(0.,0.,1.);
float3 baked=radius*(lateral*d.x+vertical*d.y);
if (Eye.z>Stage.z-4.) return -baked;
float t=Clock*(.41+.36*C.b)+6.28*C.g;
float angle=6.28*C.r+.83*sin(t*.71)+.3*cos(t*1.41);
float3 motion=N*(9.3*sin(t)+2.2*sin(2.2*t+6.28*C.r));
motion+=lateral*(5.4*cos(.85*t)+1.4*sin(2.6*t+.7*angle));
motion+=vertical*(3.2*sin(t*.4+6.6*C.r)+1.4*cos(1.61*t));
float3 viewDir=Eye-(P-baked+motion);
float horizontal=length(viewDir.xy);
float3 side=horizontal<.1?lateral:float3(-viewDir.y,viewDir.x,0.)/max(horizontal,.1);
float3 other=cross(viewDir,side);
other/=max(length(other),.001);
float ca=cos(angle), sa=sin(angle);
float2 spin=float2(ca*d.x-sa*d.y,sa*d.x+ca*d.y);
float grain=lerp(1.92,1.52,band.y);
return (side*spin.x+other*spin.y)*radius*grain+motion-baked;
"""

SEDIMENT = """
float2 band=floor((UV+.25)*.5);
float2 d=saturate(UV-2.*band)*2.-1.;
float immersed=smoothstep(4.,31.,Stage.z-Eye.z);
float visible=immersed*smoothstep(27.,62.,Depth)*(1.-smoothstep(625.,1260.,Depth));
float3 grit=lerp(float3(.14,.20,.153),float3(.62,.57,.37),C.g);
float3 husk=lerp(float3(.094,.049,.014),float3(.42,.256,.108),C.g);
float2 p=float2(d.x,d.y+.41*(d.x*d.x-.32));
float fibre=1.-smoothstep(.42,.98,abs(p.x)+abs(p.y)*(1.7+1.6*C.r));
float mote=1.-smoothstep(.11,.87,length(d*float2(.89+.41*C.b,1.1-.27*C.g)));
float mask=lerp(mote*(.26+.26*C.r),fibre*(.38+.29*C.b),band.y);
float3 hue=lerp(grit,husk*(1.+.17*smoothstep(-.2,.1,p.y)),band.y);
return float4(hue,mask*visible);
"""

# Player spray uses the same transient geometry as the swim controller.
# Air has a hollow centre, a thin lower reflection and a small upper glint.
# Stroke droplets have a denser core stretched by their projected velocity.
BREATH = """
float air=step(1.5,UV.x);
float2 d=2.*(UV-float2(2.*air,0.))-1.;
float r=length(d);
float feather=clamp(.53*fwidth(r),.045,.16);
float disc=1.-smoothstep(.90-feather,.90+feather,r);
float edge=smoothstep(.57-feather,.85,r);
float upper=1.-smoothstep(.021,.235+feather,length(d-float2(-.34,.40)));
float lower=(1.-smoothstep(.05,.35+feather,abs(d.x-.19)))*smoothstep(.16,.68,-d.y);
float lens=(1.-smoothstep(.08,.84,r))*(.60+.40*d.y);
float shell=.055+.52*edge+.74*upper+.38*lower;
float spray=.22+.64*lens+.27*edge+.53*upper;
float alpha=C.a*disc*saturate(lerp(spray,shell,air))*smoothstep(8.,36.,Depth);
float3 tint=C.rgb*lerp(.83,.43+.39*edge,air)+.64*upper+.27*lower;
return float4(tint,alpha);
"""

# One section carries horizontal rings and sparse, vertical splash crowns.
# R is contact age, G its random azimuth, B drop size and A the bank/range
# fade. Geometry follows the surface, so camera motion never pans a texture.
RAIN = """
float age=C.r;
float strength=(.60+.40*C.b)*C.a*smoothstep(18.,58.,Depth);
float phase=6.283185*C.g;
float2 axis=float2(cos(phase),sin(phase));
float2 d=UV-float2(UV.x>2.?4.:0.,0.);
float r=length(d);
float aa=clamp(.39*fwidth(r),.018,.197);
float lod=smoothstep(380.,1650.,Depth);
float3 pale=float3(.26,.37,.391);
float3 dark=float3(.0019,.0051,.0042);
if (UV.x>2.) {
    // Narrow central jet and the broken rim of the returning crown.
    // Position is normalised to the maximum rise of this particular drop.
    float t=saturate(age/.35);
    float2 p=float2(d.x,.5+.5*d.y);
    float side=p.x<0.?-1.:1.;
    float delay=.085*(1.+side*axis.x);
    float u=saturate(t+delay);
    float head=3.48*u*(1.-u);
    float2 outer=float2(side*(.091+.62*u),head*(.49+.32*side*axis.y));
    float width=.032+.052*lod+aa*.37;
    float2 bead=(p-outer)*float2(1.11,.81);
    float spray=1.-smoothstep(.013,.054+width,length(bead));
    float arc=3.32*t*(1.-t);
    float2 core=float2(p.x-.114*axis.x*t,p.y-arc);
    float jet=1.-smoothstep(.017,.048+width,length(core*float2(1.,.51)));
    float stem=(1.-smoothstep(.0,.051+width,abs(core.x)))*(1.-smoothstep(arc,arc+.04,p.y));
    float bowl=1.-smoothstep(.01,.071+width,abs(abs(core.x)-(.048+.72*p.y)));
    bowl*=1.-smoothstep(.015,.37,p.y);
    float edge=1.-smoothstep(.78,.97,max(abs(d.x),d.y));
    float fade=smoothstep(.0,.07,t)*(1.-smoothstep(.41,.99,t));
    float alpha=.66*spray+.71*jet+.19*stem+.18*bowl;
    float boost=.57+.31*lod;
    return float4(pale*(.78+.49*jet),strength*edge*fade*saturate(alpha)*boost);
}
// A capillary wave reflects narrow arcs of sky. Only the facets tilted
// toward the eye catch a bright reflection. The receding side is dimmer
// and the trailing ripple loses contrast before the leading one.
float2 along=d/max(.045,r);
float2 eye=Sight.xy/max(.03,length(Sight.xy));
float2 basis=lerp(eye,axis,smoothstep(.71,.99,abs(Sight.z)));
float bearing=dot(basis,along);
float face=dot(along,axis);
float crosswind=dot(along,float2(-axis.y,axis.x));
float arc=sin(8.42*face+3.15*age+phase)+.61*cos(15.7*crosswind+5.27*age);
float torn=smoothstep(-.86,.19,arc+.2*crosswind);
r+=.038*dot(d,axis)*dot(d,float2(-axis.y,axis.x))+.020*arc*age;
float w=aa+.016+.016*lod;
float lead=1.-smoothstep(.003,.031+w,abs(r-.728));
float valley=1.-smoothstep(.012,.065+w*.85,abs(r-.617));
float trailing=1.-smoothstep(.006,.026+w,abs(r-(.317+.214*age)));
float bead=1.-smoothstep(.00,.218+w,r);
float fringe=1.-smoothstep(.83,.974,r);
float flash=bead*(1.-smoothstep(.07,.31,age));
float spec=smoothstep(.62,1.,abs(bearing)+.19*face);
float mirror=(.16+.84*spec)*(.16+.84*torn);
float echo=smoothstep(.05,.24,age)*(1.-smoothstep(.35,.76,age));
float crest=(.14+.66*mirror)*lead+.34*mirror*echo*trailing+.68*flash;
float hollow=valley*(.19+.23*abs(bearing))*(.47+.53*torn);
float3 tint=lerp(dark,pale*(.37+.53*mirror+.24*flash),saturate(crest/max(.07,crest+hollow)));
float fade=1.-smoothstep(.09,.95,age);
float alpha=fringe*strength*fade*saturate(crest+hollow)*(.63+.27*lod);
return float4(tint,alpha);
"""
PLUME = NOISE + r"""
// One convex shell per turbulent core. Keep only the back intersection,
// including when the lens itself is inside the underwater current.
float3 offset=P-Eye;
float distanceToShell=max(.01,length(offset));
float wet=smoothstep(2.,21.,Pool.z-Eye.z)*(1.-smoothstep(1020.,2090.,distanceToShell));
[branch] if(wet<.001) return 0.;
float4 packed=floor(C*255.+.5);
float3 centre=Pool+float3((packed.rg-128.)*3.,-packed.b-12.);
float3 radius=float3(.59+.13*C.a,.75-.16*C.a,1.)*max(1.,packed.b);
float3 eyeScaled=(Eye-centre)/radius;
float3 ray=offset/(radius*distanceToShell);
float invA=rcp(dot(ray,ray));
float mid=-dot(eyeScaled,ray)*invA;
float h2=(1.-dot(eyeScaled,eyeScaled))*invA+mid*mid;
[branch] if(distanceToShell<mid || h2<=0.) return 0.;
float halfPath=sqrt(h2);
float entry=max(0.,mid-halfPath);
// Scene depth is along view Z. Convert to ray length before cutting the
// submerged interval at a swimmer or a protruding boulder.
float leave=min(mid+halfPath,Scene*distanceToShell/max(.1,Depth)-.8);
[branch] if(leave<=entry) return 0.;
float3 q=eyeScaled+ray*((entry+leave)*.5);
float phase=C.a*6.283185;
float2 sheet=float2(q.y+.68*q.x,q.z+.16*q.x);
float2 turn=float2(sin(sheet.y*4.8+Clock*3.2+phase),cos(sheet.x*5.-Clock*2.7+phase));
float envelope=smoothstep(.04,1.,1.-dot(q,q)+.15*turn.x+.13*turn.y);
float2 st=sheet*float2(.35,.225)+.047*turn+phase;
float lod=clamp(log2(max(1.,distanceToShell/136.)),0.,4.);
// Downward boil and a slower upward return. The two samples never depend
// on screen derivatives inside a divergent ray-volume intersection.
float2 curl=Texture2DSampleLevel(Foam,FoamSampler,st+float2(.036,.395)*Clock,lod).rg;
float2 bead=Texture2DSampleLevel(Foam,FoamSampler,(st+.081*curl)*float2(2.82,3.8)
                                 -float2(.104,.285)*Clock,lod+.7).rg;
float fleck=saturate(dot(bead,float2(.83,.57))+.29*curl.y);
float cloudy=saturate(.165+.68*curl.x+.33*fleck+.22*turn.y+.15*turn.x);
// The entrained air descends in filaments. Let water show through between
// those filaments even on long rays through several overlapping cores.
// The upward return is slower and breaks into sparse millimetre bubbles.
float2 churn=sheet*float2(6.6,3.04)+float2(.21,3.71)*Clock+phase+.53*turn;
float strand=cloud.value(churn);
float voids=cloud.value(churn*1.72-float2(.28,8.2)*Clock);
float pockets=smoothstep(.32,.84,.59*strand+.28*voids+.13*fleck);
float spark=cloud.value(sheet*float2(58.,43.)-float2(2.,11.)*Clock+phase+.38*turn);
float pin=smoothstep(.76,.97,spark)*(1.-smoothstep(240.,690.,distanceToShell));
float cap=1.-smoothstep(.26,.97,-q.z+.1*turn.y);
float scatter=(.022+.074*envelope+.34*pockets+.31*pin)*cap*(.51+.49*cloudy);
float tau=(leave-entry)*scatter/radius.z;
float3 tint=lerp(float3(.34,.38,.38),float3(.88,.92,.93),
                 saturate(.11+.42*cloudy+.33*pockets+.31*pin+.12*q.z));
return float4(tint,wet*(1.-exp(-tau))*(.36+.64*envelope));
"""

