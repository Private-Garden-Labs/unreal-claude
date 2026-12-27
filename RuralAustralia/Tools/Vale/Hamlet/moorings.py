"""An anchored clinker skiff and narrow dock fittings for a timber landing.

The skiff's origin lies on its design waterline. The long axis is +Y.
Both painters reach the surveyed jetty piles. Vertex alpha blends from
zero around a pile to one at a cleat, keeping both ends attached.
"""
from math import cos, floor, pi, sin, tau

from Hamlet import commons
from Hamlet.joinery import (ASH, BRASS, DRIFT, IRON, OAK, OILED, SMOKED,
                            add, colour, cross, dot, mix, mul, sub, tint)

# Deck stock from crossings.timber. Planks sit at zero, head ferrules at +.23.
SPAN = 13.4
WIDTH = 2.27
POST = WIDTH/2-.16
STEP = (SPAN-.3)/round(SPAN/2)
WATER = -.71
BERTH = (2.10, 1.5*STEP, WATER)
PORT = POST-BERTH[0]
HEIGHT = -WATER
MAX_HEAVE = .025
TAR, CREAM, BRONZE, ROPE, OCHRE = map(colour,("302920","e1d6b1","786041","b49663","a7512a"))
PITCH, STRAKE, DEAL, BILGE, GREY = map(colour,("393834","245050","a07b4f","69533e","766e60"))

# Keep stage in step with AValeWaterInteractions::Tick. The 60 cm gauge
# span is quantized to 2 cm with Unreal's floor(x + .5) tie rule.
BOB = """
float weight = saturate(Free);
float level = 2.*floor((saturate(Gauge.b)-.38)*30.+.5);
float breeze = saturate(Climate.b);
float swing = .37+.63*breeze;
float phase = Seconds*(1.72 + .26*breeze);
float roll = (.019*sin(phase+.19) + .008*cos(phase*1.78))*swing;
float pitch = (.006*cos(phase*.79) + .002*sin(phase*1.62))*swing;
float heave = (1.63*sin(phase) + .68*cos(phase*1.416))*swing;
float3 p = Hull;
float2 side = float2(p.x*cos(roll)-p.z*sin(roll),p.z*cos(roll)+p.x*sin(roll));
p.xz = side;
float2 rise = float2(p.y*cos(pitch)-p.z*sin(pitch),p.z*cos(pitch)+p.y*sin(pitch));
p.yz = rise;
p.z += level + heave;
p.x += swing*(1.34*sin(Seconds*.717)+.713*sin(phase*.5));
p.y += swing*1.74*sin(Seconds*.617);
float3 offset = (p-Hull)*weight;
// A little more line in the bight as the boat rises to the deck.
offset.z -= level*.27*4.*weight*(1.-weight);
return offset;
"""

GRAIN = """
float3 plank = max(Grain.rgb, float3(.014,.014,.014));
float tone = dot(plank, float3(.299,.587,.114));
float wear = lerp(.754,1.26,saturate((tone-.038)*4.03));
return Pigment.rgb*wear*(1.-.197*Climate.g);
"""


def stage(gauge):
    return .02 * floor((min(1.,max(0.,gauge))-.38)*30.+.5)


def material(u, node, wire, finish, custom, offset_local, collection, time, pigment, climate):
    """Reuse the kit's CC0 oak scan and World climate material collection."""
    texture=u.load_asset("/Game/PostOffice/T_rough_wood_diff")
    if not texture:
        raise RuntimeError("The skiff needs the same rough wood texture as the workshop.")
    sampler="SAMPLERTYPE_VIRTUAL_COLOR" if texture.get_editor_property("virtual_texture_streaming") else "SAMPLERTYPE_COLOR"
    grain=node("TextureSample", texture=texture, sampler_type=getattr(u.MaterialSamplerType,sampler))
    finish(custom("Wetted lapstrake planks",GRAIN,3,Grain=grain,Pigment=pigment,Climate=climate),"BASE_COLOR")
    finish(node("Constant",r=.688),"ROUGHNESS")
    local=wire(node("WorldPosition"),node("TransformPosition",
               transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
               transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL))
    gauge=node("CollectionParameter",collection=collection,parameter_name="Watershed")
    offset_local(custom("Moored hull, slack lines and fixed piles",BOB,3,
                        Free=pigment,Seconds=time,Climate=climate,Gauge=gauge,Hull=local))


def stripe(m,pts,c,toward):
    """Orient the four corners so the plank has an outside and an inside."""
    if dot(cross(sub(pts[1],pts[0]),sub(pts[2],pts[0])),toward)<0:
        pts=list(reversed(pts))
    m.face("mooring",pts,c)


def fairlead(m,points,radius,tone=ROPE,weights=None,mat="mooring",sides=6):
    """Mooring curves with no per-segment discontinuity in free weight."""
    section=m.sections[mat]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        start=len(section.positions)
        m.rod(a,b,radius,tone,mat,sides,caps=False,smooth=True)
        if weights is None:
            continue
        axis=sub(b,a)
        for k in range(start,len(section.positions)):
            u=dot(sub(section.positions[k],m.at(a)),m.direction(axis))/dot(axis,axis)
            section.colours[k]=(*tone,weights[i+int(u>.5)])


def hull(t,i):
    # The full after section carries a square transom. The raised bow narrows
    # to the stem. Courses run from the garboard (0) to the gunwale (6).
    width=(.097,.442,.627,.769,.881,.954,1.)[i]
    height=(-.219,-.143,-.054,.049,.186,.321,.441)[i]
    beam=.739*(1.-.559*t*t-.112*t**4-.28*t**3)
    sheer=.146*t*t+.052*t**3
    return (beam*width,2.067*t-.19*t**5*(1.-i/6.),height+sheer)


def pinned(side):
    return PORT, side*STEP, HEIGHT+.115


def cleat(side):
    x,y,z=hull(side*.789,6)
    return -x,y,z+.042


def knot(m,side):
    pivot=pinned(side)
    fixed=[]
    for i in range(57):
        angle=i*tau/20.-.11
        fixed.append(add(pivot,(.119*cos(angle),.119*sin(angle),.027*(i-56)/20.)))
    fairlead(m,fixed,.014,ROPE,[0.]*len(fixed))
    tip=cleat(side)
    points=[]
    for i in range(17):
        u=i/16
        points.append(add(mix(fixed[0],tip,u),(0.,side*.022*sin(pi*u),-.106*4.*u*(1.-u))))
    fairlead(m,points,.015,ROPE,[i/16 for i in range(17)])
    m.rod(add(tip,(0.,0.,-.061)),add(tip,(0.,0.,.019)),.025,BRONZE,"mooring",9)
    m.rod(add(tip,(0.,-.076,.012)),add(tip,(0.,.076,.012)),.018,BRONZE,"mooring",8)
    for k in range(2):
        p=[add(tip,(.037*cos(tau*i/13),.04*sin(tau*i/13),k*.013-.009)) for i in range(14)]
        fairlead(m,p,.009)


def planks(m):
    ts=[sin(-pi/2+pi*j/20) for j in range(21)]
    for sign in (-1,1):
        for i,col in enumerate((PITCH,TAR,STRAKE,STRAKE,DEAL,STRAKE)):
            def course(j,upper,outer):
                x,y,z=hull(ts[j],i+int(upper))
                lap=.009 if upper else .024
                return sign*(x+lap-(0. if outer else .034)),y,z-.009*(not upper)
            for j in range(len(ts)-1):
                a,b,c,d=(course(j,False,True),course(j+1,False,True),
                         course(j+1,True,True),course(j,True,True))
                e,f,g,h=(course(j,False,False),course(j+1,False,False),
                         course(j+1,True,False),course(j,True,False))
                stripe(m,[a,b,c,d],m.varied(col,.063),(sign,0,0))
                stripe(m,[e,f,g,h],tint(GREY,.61+.056*i),(-sign,0,0))
                stripe(m,[a,b,f,e],TAR,(0,0,-1))
                if i==5:
                    stripe(m,[d,c,g,h],CREAM,(0,0,1))
                    p,q=add(c,(0.,0.,.016)),add(d,(0.,0.,.016))
                    m.beam(p,q,.061,.049,DEAL,"mooring",.006)
                if i in (3,5):
                    s=.83 if i==5 else .084
                    p,q=add(mix(a,d,s),(sign*.003,0.,0.)),add(mix(b,c,s),(sign*.003,0.,0.))
                    stripe(m,[p,q,add(q,(0,0,.022)),add(p,(0,0,.022))],CREAM,(sign,0,0))
                if i>=3 and 1<j<18:
                    p=mix(a,d,.226)
                    m.rod(p,add(p,(.007*sign,0.,0.)),.008,BRONZE,"mooring",6)
        for j in range(4,17,2):
            def rib(i):
                x,y,z=hull(ts[j],i)
                return (sign*max(.016,x-.04),y,z-.014)
            for i in range(3,6):
                m.beam(rib(i),rib(i+1),.048,.041,DEAL,"mooring")
        # A pair of bronze rowlocks riveted through the capping.
        x,y,z=hull(-.102,6)
        m.rod((sign*x,y,z-.033),(sign*x,y,z+.09),.016,BRONZE,"mooring",8)
        fairlead(m,[(sign*x,y+.053*cos(pi*i/9),z+.138-.053*sin(pi*i/9)) for i in range(10)],
                 .012,BRONZE)
    for side in (-1,1):
        def joint(i,xside):
            x,y,z=hull(side,i)
            return xside*(x+.021),y,z
        for i in range(6):
            stripe(m,[joint(i,-1),joint(i,1),joint(i+1,1),joint(i+1,-1)],
                   tint(DEAL,.44+.074*i),(0,side,0))
            stripe(m,[joint(i,1),joint(i,-1),joint(i+1,-1),joint(i+1,1)],
                   tint(DEAL,.619),(0,-side,0))
        m.beam(joint(6,-1),joint(6,1),.067,.044,CREAM,"mooring",.009)
        m.beam((0.,1.878*side,-.217),add(joint(6,0),(0.,0.,.089)),.073,.065,TAR,"mooring")
    m.beam((0,-1.884,-.213),(0,1.884,-.213),.128,.074,TAR,"mooring")
    for j in range(len(ts)-1):
        def bilge(k,side):
            x,y,z=hull(ts[k],0)
            return side*(x+.017),y,z
        stripe(m,[bilge(j,-1),bilge(j,1),bilge(j+1,1),bilge(j+1,-1)],TAR,(0,0,-1))
        # Watertight false floor above the small waves of the Mere.
        def board(k,side):
            x,y,z=hull(ts[k],4)
            return side*(x+.004),y,.161+max(0.,z-.205)
        for side in (-1,1):
            stripe(m,[board(j,0),board(j,side),board(j+1,side),board(j+1,0)],
                   m.varied(BILGE,.10),(0,0,1))


def furniture(m):
    # Three broad thwarts rest on knees. The aft stool keeps the bailer handy.
    for t in (-.658,-.047,.438):
        x,y,_=hull(t,4)
        width=x-.014
        m.box("mooring",0.,y,.318,width*2.,.243,.053,m.varied(DEAL),.008)
        for side in (-1,1):
            m.beam((side*(width-.125),y,.205),(side*(width-.081),y,.318),.049,.042,TAR,"mooring")
            for end in (-1,1):
                m.rod((side*(width-.103),y+.061*end,.344),
                      (side*(width-.103),y+.061*end,.35),.009,BRONZE,"mooring",6)
    for i in range(-3,4):
        span=2.91-.081*abs(i)
        m.box("mooring",.131*i,0.,.176,.126,span,.024,m.varied(DEAL,.28),.004)
    # A bailer cut from a half stave, with a hollow scoop and a long tang.
    with m.frame((-.169,-.723,.189),-21.):
        m.box("mooring",0,0,.012,.123,.193,.023,CREAM,.003)
        for side in (-1,1):
            m.box("mooring",.06*side,0,.044,.014,.194,.082,DEAL)
        m.box("mooring",0,.091,.045,.122,.01,.081,DEAL)
        m.rod((0,.086,.049),(0,.283,.112),.019,TAR,"mooring",8)
    for i in range(2):
        with m.frame((-.138+i*.228,.013,.377),-6.+i*8.):
            m.rod((0,-1.288,0),(0,.723,0),.023,DEAL,"mooring",11,.034)
            m.rod((0,-.418,0),(0,-.179,0),.036,BILGE,"mooring",11)
            for y in (-1.112,-.43,-.183,.58):
                m.rod((0,y,0),(0,y+.016,0),.037,CREAM,"mooring",11)
            m.prism("mooring",[(x,y,-.021) for x,y in
                     ((-.031,.665),(.031,.665),(.076,1.057),(.062,1.334),(-.062,1.334),(-.076,1.057))],
                    (0.,0.,.042),OCHRE)
            m.box("mooring",0,1.179,.022,.13,.048,.004,CREAM)
    # A patched ochre canvas shelter pulled over the bow.
    def tarp(u,v):
        x,y,z=hull(.587+v*.402,6)
        return x*u,y,z+.035+.085*(1.-u*u)+.009*sin(u*16.1+v*5.2)
    for j in range(9):
        for i in range(12):
            u,v=i/6.-1.,j/9.
            tone=CREAM if j==1 else tint(OCHRE,.84+.078*sin(3.*i+6.*j))
            pts=[tarp(q,r) for q,r in ((u,v),(u+1/6.,v),(u+1/6.,v+1/9.),(u,v+1/9.))]
            stripe(m,pts,tone,(0,0,1))
            if j==0:
                a,b=pts[:2]
                stripe(m,[a,b,add(b,(0.,0.,-.109)),add(a,(0.,0.,-.109))],tone,(0,-1,0))
    for sign in (-1,1):
        for j in (0,3,7):
            a=tarp(.90*sign,j/9)
            x,y,z=hull(.587+j/9*.402,6)
            b=(sign*(x+.066),y,z+.037)
            c=(sign*(x+.018),y,z-.066)
            fairlead(m,[a,b,c],.009,ROPE)
    for side in (-1,1):
        knot(m,side)


def skiff(m):
    planks(m)
    furniture(m)


def rack(m):
    """Dry a diamond-meshed seine in a two-bay frame over the far edge."""
    hemp=colour("6a573a")
    length=STEP-.129
    for side in (-1,1):
        y=side*length
        m.box("metal",-.034,y,.091,.131,.137,.18,IRON,.006)
        m.post(-.034,y,.071,1.923,.094,.093,m.varied(DRIFT),chamfer=.009)
        m.beam((-.034,y,.867),(-.034,y-side*.436,1.768),.055,.052,OILED)
        m.beam((.146,y,.021),(-.038,y,.601),.068,.068,OAK)
        m.rod((-.109,y,1.786),(.046,y,1.786),.029,IRON,"metal",7)
    m.rod((-.032,-length-.119,1.776),(-.032,length+.119,1.776),.049,DRIFT,n=12)
    for y in (-length,-.65,.6,length):
        for j in range(4):
            q=y+.015*(j-1.5)
            fairlead(m,[(-.032+.061*cos(i*pi/6),q,1.776+.061*sin(i*pi/6))
                        for i in range(13)],.008,ROPE,mat="cloth",sides=5)
    def sheet(u,v):
        y=(u-.5)*(2.*length-.159)
        z=1.745-.108*sin(u*pi*3.)**2-1.141*v-.29*(1.-u)*v
        x=.026+.075*v+.028*sin(21.*u+v*3.4)*v
        return x,y,z
    n=21
    for j in range(11):
        for i in range(n):
            # Diamond mesh with real openings and no translucent layer.
            u,v=(i+.5*(j%2))/n,j/11.
            for sign in (-1,1):
                s=u+sign*.5/n
                if 0.<=s<=1.:
                    m.rod(sheet(u,v),sheet(s,(j+1)/11.),.0048,m.varied(hemp,.246),"cloth",4,caps=False)
    for v in (0.,1.):
        fairlead(m,[sheet(i/(2*n),v) for i in range(2*n+1)],
                 .012,ROPE,mat="cloth",sides=5)
    for i in range(n):
        pos=sheet((i+.5)/n,0)
        c=colour("a25439") if i%5==1 else colour("ccae7a")
        m.rod(add(pos,(0.,-.047,0.)),add(pos,(0.,.047,0.)),.038,c,"cloth",8)
        m.rod(add(pos,(0.,-.013,0.)),add(pos,(0.,.013,0.)),.039,hemp,"cloth",8)
        if i%7==3:
            m.rod(pos,(0.,pos[1],1.782),.011,OILED,n=6)
        if i%2==0:
            sink=sheet((i+.5)/n,1.)
            m.rod(add(sink,(0.,0.,-.046)),sink,.024,IRON,"metal",6,.013)
    # The ends are bound to the crossbeam and the last edge of mesh.
    for u in (0.,1.):
        m.rod(sheet(u,0.),(-.031,sheet(u,0.)[1],1.789),.013,OILED,n=6)
        fairlead(m,[sheet(u,j/11.) for j in range(12)],.009,hemp,mat="cloth",sides=5)


def tackle(m):
    """Dry turns of hawser around a belaying pin and a spare bucket."""
    m.box("wood",0,-.225,.046,.319,.536,.091,OILED,.012)
    for y in (-.35,-.10):
        m.rod((0,y,.031),(0,y,.297),.039,IRON,"metal",11,.044)
    m.beam((0,-.483,.268),(0,.041,.268),.071,.055,IRON,"metal",.013)
    coil=[]
    for i in range(151):
        a=tau*i/21.
        coil.append((.106*sin(a),-.225+.222*cos(a),.101+.0191*i/21.))
    fairlead(m,coil,.0114,ROPE,mat="cloth")
    commons.pail(m,.002,.359,.002)
