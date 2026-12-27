"""The wheel, drive train, loft and sack hoist share their physical datums."""
from math import atan2, cos, degrees, hypot, pi, radians, sin, tau
from Hamlet.joinery import (X,Y,Z,OAK,OILED,SMOKED,DRIFT,ASH,HAY,STONE,IRON,BRASS,INK,CREAM,
                            add,sub,mul,cross,unit,length,tint,colour)
from Hamlet import roofs, wares, frames

RADIUS = 2.15
PIVOT = (.6,-6.55)
LOFT = 3.415


def axle(water):
    return (*PIVOT,water+RADIUS-.16)


def hand(site):
    """The authored wheel sits on -Y. Reflect the entire mill to use the other bank."""
    return -1 if site.get("wheel_side") == "+Y" else 1


def anchored_mill(field, name, river, near, *, wheel_side="-Y", inset=.79, freeboard=.68):
    """Seat the wheel just within the selected Water ribbon, facing downstream.

    'near' is a survey hint in world metres. Always survey the full footprint
    after placement. A sharp river bend may require a nearby straighter reach.
    """
    if wheel_side not in ("-Y","+Y") or not .05 <= freeboard <= 1.02:
        raise ValueError("Invalid wheel bank or plot freeboard")
    x,y,*_=min(field.stations["rivers"][river],
               key=lambda knot:hypot(knot[0]-near[0],knot[1]-near[1]))
    flow=field.channel(x,y)
    if flow is None or flow.name!=river or not .55<inset<flow.width*.5:
        raise ValueError(f"{river} is too narrow or another channel crosses at the chosen station")
    dx,dy,_=flow.velocity
    if hypot(dx,dy)<.01:
        raise ValueError("Choose a reach with a clear current")
    angle=atan2(-dy,-dx)
    c,s=cos(angle),sin(angle)
    site=dict(name=name,kind="mill",wheel_side=wheel_side,water=-freeboard,yaw=degrees(angle))
    wet=hand(site)*(flow.width*.5-inset)
    wx,wy=x-s*wet,y+c*wet
    level=field.channel(wx,wy)
    if level is None or level.name!=river:
        raise ValueError("Wheel would leave the selected river")
    extent=wet-hand(site)*PIVOT[1]
    site.update(x=x-c*PIVOT[0]-s*extent,y=y-s*PIVOT[0]+c*extent,z=level.stage+freeboard)
    return site


def cut_race(ground, site):
    """Grade the water channel beneath a mill wheel on the region's metre grid."""
    from Biomes.habitat import ramp
    if site.get("kind")!="mill":
        raise ValueError("A wheel race requires a mill plot")
    angle=radians(site.get("yaw",0.))
    c,s=cos(angle),sin(angle)
    u,v=PIVOT[0],(PIVOT[1]-.1)*hand(site)
    cx,cy=site["x"]+c*u-s*v,site["y"]+s*u+c*v
    bed=site["z"]+site.get("water",-.61)-.68
    for x,y,k in ground.rect(cx-3.6,cy-3.6,cx+3.6,cy+3.6):
        a,b=x-cx,y-cy
        w=ramp(3.25,1.52,abs(a*c+b*s))*ramp(1.48,.5,abs(b*c-a*s))
        h=ground.data[k]
        if w and h>bed:
            ground.data[k]=h+(bed-h)*w


def radial(r,a,w):
    return r*cos(a),w,r*sin(a)


def felloe(m,r,thickness,w,depth,c,mat="wood",n=24):
    """Segmented felloes following the wheel circumference in its XZ plane."""
    half = pi/n
    along = 2*r*sin(half)
    for i in range(n):
        a = (i+.5)*tau/n
        pos = radial(r*cos(half),a,w)
        side = (-sin(a),0,cos(a))
        m.block(mat,pos,(side,radial(1,a,0),Y),(along+.006,thickness,depth),m.varied(c,.115))


def wheel(m):
    """Twin oak rims with a locally rotating Y axle. Radius includes floats."""
    for side in (-1,1):
        y = .462*side
        felloe(m,1.862,.188,y,.137,OILED)
        felloe(m,1.924,.068,y+.078*side,.028,IRON,"metal")
        felloe(m,1.788,.047,y+.071*side,.018,DRIFT)
        m.rod((0,y-.103,0),(0,y+.103,0),.391,OILED,n=16)
        m.rod((0,y-.117,0),(0,y+.117,0),.30,IRON,"metal",16)
        for i in range(12):
            a = i*tau/12
            m.beam(radial(.178,a,y),radial(1.924,a,y),.116,.152,m.varied(OAK),chamfer=.009)
            m.beam(radial(.997,a,y),radial(1.789,a+.227,y),.082,.085,OILED)
            m.beam(radial(.997,a,y),radial(1.789,a-.227,y),.082,.085,OILED)
            for radius in (.222,1.829):
                face = y+side*(.119 if radius < 1 else .093)
                m.rod(radial(radius,a,face),radial(radius,a,face+.033*side),.034,IRON,"metal",6)
    for i in range(24):
        a = i*tau/24
        out, sweep = radial(1,a+.12,0), (-sin(a+.12),0,cos(a+.12))
        # Tenoned floats set slightly on the bias.
        m.block("wood",radial(1.984,a,0),(out,Y,sweep),(.329,1.087,.053),m.varied(DRIFT),.006)
        m.block("wood",radial(1.996,a,0),(out,Y,sweep),(.108,.933,.099),m.varied(OILED))
        if i%3==0:
            m.rod(radial(1.595,a,-.467),radial(1.595,a,.467),.044,SMOKED,n=8)
    m.rod((0,-.741,0),(0,.741,0),.182,OAK,n=12)
    for sign in (-1,1):
        m.rod((0,.65*sign,0),(0,.744*sign,0),.20,IRON,"metal",16)


def bearings(m):
    # Independent bearing pier. The long tail lets it seat on a variable river bed.
    m.box("rock",0,-1.167,-1.93,.949,.502,3.301,(.262,.243,.192))
    # Coursed masonry surrounds the core down into the riverbed. The
    # bearing cap overhangs its face to shed the shaft's spray.
    for sign in (-1,1):
        with m.frame((0,-1.167+.238*sign,0),0 if sign>0 else 180):
            frames.rough_stones(m,-.523,.523,-2.548,-.314,rows=9,width=.447)
        with m.frame((.456*sign,-1.167,0),-90 if sign>0 else 90):
            frames.rough_stones(m,-.282,.282,-2.548,-.314,rows=9,width=.407)
    m.box("rock",0,-1.167,-.249,1.224,.719,.161,DRIFT,.018)
    m.rod((0,-1.59,0),(0,2.60,0),.13,SMOKED,n=14)
    for y in (-1.162,1.061):
        m.box("wood",0,y,-.079,.857,.288,.202,OILED,.011)
        m.box("wood",0,y,.128,.825,.285,.15,DRIFT,.007)
        for side in (-1,1):
            m.rod((side*.287,y,-.302),(side*.287,y,.249),.037,IRON,"metal",6)
            m.rod((side*.287,y,.192),(side*.287,y,.221),.059,IRON,"metal",6)
    m.rod((0,-1.625,0),(0,-1.436,0),.16,IRON,"metal",10)
    # Inside, the wheel shaft drives the stone nut through a large pit wheel.
    y = 2.115
    felloe(m,.788,.178,y,.16,OILED,n=32)
    for i in range(8):
        a = i*tau/8
        m.beam(radial(.094,a,y),radial(.77,a,y),.094,.109,OAK)
    for i in range(32):
        a = i*tau/32
        m.beam(radial(.789,a,y+.079),radial(.789,a,y+.206),.081,.078,DRIFT)
    m.rod((0,y-.115,0),(0,y+.149,0),.23,IRON,"metal",12)
    m.rod((0,2.611,0),(0,2.681,0),.154,IRON,"metal",8)


def works(m):
    # Hurst frame on independent foundations.
    for sign in (-1,1):
        for end in (-1,1):
            x,y = .6+sign*1.013,-3.04+end*.714
            m.post(x,y,.318,1.16,.176,c=OILED,chamfer=.008)
            m.box("rock",x,y,.427,.277,.271,.221,STONE,.02)
        m.box("wood",.6,-3.04+sign*.714,1.076,2.38,.19,.193,OAK)
    m.box("boards",.6,-3.04,1.216,2.376,1.723,.141,ASH)
    for z,col in ((1.281,STONE),(1.513,ASH)):
        m.rod((.6,-3.04,z),(.6,-3.04,z+.211),.762,col,"rock",28)
        m.rod((.6,-3.04,z+.086),(.6,-3.04,z+.125),.768,IRON,"metal",28,caps=False)
    m.rod((.6,-3.04,1.71),(.6,-3.04,1.825),.118,IRON,"metal")
    for x in (-.351,1.551):
        m.post(x,-3.04,1.21,2.30,.111,c=DRIFT)
    m.box("wood",.6,-3.04,2.238,2.112,.106,.133,OAK)
    # Board hopper, empty at its centre, and the meal chute.
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    for i, (x,y) in enumerate(corners):
        a,b = corners[(i+1)%4]
        points = [(.6+.117*x,-3.04+.117*y,1.916),(.6+.117*a,-3.04+.117*b,1.916),
                  (.6+.479*a,-3.04+.479*b,2.534),(.6+.479*x,-3.04+.479*y,2.534)]
        m.face("boards",points,ASH)
        m.face("boards",list(reversed(points)),OAK)
        m.beam(points[2],points[3],.066,c=OILED)
    m.rod((.6,-3.04,1.827),(.6,-3.04,1.935),.111,OAK)
    for dx in (-.102,.102):
        m.beam((.6+dx,-2.36,1.481),(.6+dx,-1.789,1.16),.054,.155,DRIFT)
    m.beam((.6,-2.36,1.413),(.6,-1.789,1.09),.18,.047,ASH)
    wares.sack(m,.584,-1.672,.32,1.072,stitch=colour("5e757c"))
    # Count completed loads on a slate tied to the left hopper post.
    with m.frame((-.399,-2.945,1.779),23.):
        m.box("wood",0,0,.199,.473,.043,.363,DRIFT,.007)
        m.box("plain",0,.022,.201,.427,.012,.311,colour("303731"))
        for x in (-.135,.135):
            m.rod((x,.004,.377),(0.,-.017,.509),.005,SMOKED,n=5)
        for h,n in ((.274,5),(.138,3)):
            for k in range(n):
                x=-.151+.061*k
                m.beam((x,.029,h-.041),(x+.013,.029,h+.039),.004,.008,CREAM,"plain")
            if n==5:
                m.beam((-.174,.029,h-.039),(.12,.029,h+.035),.005,.009,CREAM,"plain")
        m.box("wood",.0,.049,.036,.438,.073,.028,OILED)
        m.rod((.077,.059,.058),(.159,.066,.059),.009,CREAM,"plain",6)
    # Furrows in the spare, upright stone.
    x,y,z = 2.96,-3.71,.977
    m.rod((x,y,z),(x+.222,y,z),.671,STONE,"rock",26)
    m.rod((x-.008,y,z),(x,y,z),.111,INK,"plain",14)
    for i in range(19):
        a = i*tau/19
        m.beam((x-.006,y+.197*cos(a),z+.197*sin(a)),(x-.006,y+.619*cos(a+.19),z+.619*sin(a+.19)),.018,.016,DRIFT,"rock")
    for k in range(5):
        wares.sack(m,3.21,-1.429+k*.462,.32,m.rng.uniform(.91,1.17),compact=True)
    wares.sack(m,2.811,-.894,.32,1.12,compact=True)
    m.place("Barrel",(3.11,1.45,.32))
    m.place("Barrel",(2.669,1.94,.32))


def loft(m):
    """Eighteen 17.2 cm rises. A half loft and an open well over the machinery."""
    t = LOFT
    m.box("boards",.025,2.329,t-.078,7.44,2.781,.156,DRIFT)
    m.box("boards",3.092,4.413,t-.079,1.213,1.386,.158,DRIFT)
    for x in (-3.309,-1.611,.142,1.881,3.34):
        m.box("wood",x,2.342,t-.232,.141,2.78,.164,OAK)
    m.box("wood",0,.998,t-.158,7.49,.182,.276,OILED)
    # Access to the loft landing is from the right-hand side of the main room.
    y = 4.398
    count,step = 18,.285
    rise = (t-.32)/count
    for i in range(count):
        x = 2.485-(count-i-.5)*step
        z = .32+(i+1)*rise
        m.box("boards",x,y,z-.037,step+.026,1.27,.074,m.varied(ASH),.004)
        m.box("wood",x-step*.5+.017,y,z-rise*.5-.031,.055,1.229,rise,OAK)
    for side in (-1,1):
        yy = y+side*.601
        m.beam((-2.68,yy,.284),(2.495,yy,t-.071),.123,.163,OILED)
        m.beam((-2.668,yy,1.278),(2.495,yy,t+.945),.093,.096,OAK,chamfer=.009)
        for i in (0,4,8,12,16,18):
            z = .32+i*rise
            m.post(-2.648+i*step,yy,z-.095,z+1.02,.089,c=OILED)
    for i in range(8):
        x = -3.558+i*.999
        m.post(x,.995,t-.058,t+.979,.086,c=OAK)
    for h in (.344,.904):
        m.box("wood",0,.995,t+h,7.37,.091,.077,OILED,.006)
        m.box("wood",-.591,3.664,t+h,6.12,.091,.077,OILED,.006)
    for i in range(7):
        m.post(-3.561+i*.997,3.664,t-.067,t+.98,.082,c=OAK)
    for j in range(5):
        wares.sack(m,-2.843+.472*j,1.68,t,1.032,compact=True)
    m.place("Barrel",(-2.904,2.342,t))


def hoist(m,roof):
    """Clad projecting sack hoist. Place in front wall coordinates."""
    m.box("wood",0,.612,3.514,2.361,1.498,.231,OILED)
    for sign in (-1,1):
        m.beam((sign*.978,.041,2.965),(sign*.978,1.141,3.463),.14,.161,OAK)
        m.post(sign*1.019,.667,3.559,5.975,.149,1.278,DRIFT,"siding")
        m.post(sign*1.016,1.279,3.55,5.99,.171,c=OILED)
    m.box("plain",0,1.117,4.801,1.947,.088,2.432,INK)
    for side in (-1,1):
        for i in range(6):
            m.box("wood",side*(i+.5)*.148,1.204,4.761,.143,.109,2.22,m.varied(OAK))
        for z in (3.844,5.661):
            m.box("wood",side*.453,1.269,z,.858,.081,.109,DRIFT)
        m.beam((side*.806,1.273,3.899),(side*.105,1.273,5.605),.083,.112,DRIFT)
    peak = 6.01
    m.prism("siding",[(-1.138,1.315,5.86),(1.138,1.315,5.86),(0,1.315,6.982)],(0,-1.641,0),DRIFT)
    with roof.frame(m.at((0,.382,0)),m.yaw):
        roofs.gable_roof(roof,1.084,1.071,peak,.888,roofs.GRAPHITE,.228,.226,rafters=False)
    m.box("wood",0,.713,5.915,.168,2.632,.226,OILED,.008)
    m.beam((0,1.325,6.501),(0,1.848,5.995),.122,.132,OAK)
    m.rod((-.045,1.848,5.812),(.045,1.848,5.812),.164,IRON,"metal",16)
    m.rod((-.079,1.848,5.812),(.079,1.848,5.812),.038,BRASS,"metal",8)
    for y in (1.701,1.994):
        m.rod((0,y,5.805),(0,y,4.138),.019,HAY,n=7)
    m.rod((-.041,1.845,4.124),(.041,1.845,4.124),.166,OAK,n=12)
    m.rod((0,1.845,4.112),(0,1.845,3.781),.021,IRON,"metal",7)
    wares.sack(m,0,1.845,3.098,1.109,suspended=True)
