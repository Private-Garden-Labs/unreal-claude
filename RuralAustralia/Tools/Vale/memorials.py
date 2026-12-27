"""Shared flood marks and the two generations of Weirfold's warning tower.

The square stone base, open arches, broken courses, lime wash and timber cap are
generated with the settlement's stock. The movable bronze has its pivot at the
headstock so the normal game can ring it when the river closes the low ford.
"""
from math import cos,sin,pi
from Hamlet.joinery import (Design,DRIFT,ASH,STONE,OAK,OILED,IRON,BRASS,MOSS,
                            colour,mix,add)
import basin
import stonecraft
from Hamlet import patina

STONE_HI=(.89,.87,.79)
SLATE=(.17,.23,.27)
VERDIGRIS=colour("4e796c")
METAL=colour("8e6541")
ALARM=colour("bb3823")


def vault(m,x,y,h,r,wall,depth,blocks=15):
    """Individual wedge stones in a semicircular opening, in a plane facing +Y."""
    for i in range(blocks):
        extra=.085 if i==blocks//2 else 0
        low=pi*(i+.014)/blocks
        high=pi*(i+.986)/blocks
        profile=[(x+cos(angle)*radius,y,h+sin(angle)*radius) for angle,radius in (
            (low,r),(low,r+wall+extra),(high,r+wall+extra),(high,r))]
        m.prism("rock",profile,(0,depth+extra*.78,0),m.varied(STONE_HI,.16))


def dry_course(m,x0,x1,y,z,h,depth,tone,n,decay=0.):
    if x1<=x0:
        return
    widths=[m.rng.uniform(.31,1.) for _ in range(n)]
    length=sum(widths)
    x=x0
    for w in widths:
        b=w/length*(x1-x0)
        if m.rng.random()>=decay:
            m.box("rock",x+b*.5,y+m.rng.uniform(-.027,.023),z+h*.5,b-.007,
                  depth+m.rng.uniform(-.026,.03),h-.008,m.varied(tone,.24),.025)
        x+=b


def belfry(kit,ruined):
    name="Signal_Ruin" if ruined else "Signal_Watch"
    m=kit.mesh(name)
    m.box("gneiss",0,0,-1.47,3.761,3.761,2.96,DRIFT,.05)
    if not ruined:
        m.box("paving",0,0,.068,3.76,3.76,.13,DRIFT,.019)
    for face in range(4):
        with m.frame((0,0,0),face*90):
            front=face%2==1
            r=.71 if front else .59
            count=[14,23,9,21][face] if ruined else 27
            stonecraft.plinth(m,face,front or ruined,ruined)
            for row in range(count):
                # Stone quoins interlock at the corners with the perpendicular wall.
                e=1.86 if (face+row)%2==1 else 1.37
                base=row*.29-.29
                lower=base<3.19
                opening=0.
                if lower and (front or ruined):
                    opening=r if base<2.1 else max(0.,r*r-(base-2.1)**2)**.5
                if row in range(16,23):
                    opening=.35 if base<5.4 else max(0.,.35*.35-(base-5.4)**2)**.5
                damaged=ruined and row>=count-5
                spans=[(-e,-opening),(opening,e)] if opening else [(-e,e)]
                for lo,hi in spans:
                    if damaged:
                        if lo<0:
                            lo+=m.rng.uniform(0.,min(.55,e-opening-.11))
                        if hi>0:
                            hi-=m.rng.uniform(0.,min(.55,e-opening-.11))
                    stonecraft.wall_course(m,lo,hi,row,face,ruined=ruined,top=row==count-1)
                if ruined and row==count-1 and face in (1,3):
                    m.beam((-1.4,1.2,base+.24),(.64,.74,base+.13),.18,.19,DRIFT)
            if (front or ruined) and count>11:
                stonecraft.arch_stones(m,r,2.1,.268,.654,15,ruined)
                stonecraft.jambs(m,r,ruined)
                if not ruined:
                    stonecraft.plaque(m)
            if count>=22:
                stonecraft.arch_stones(m,.35,5.4,.17,.631,11,ruined)
                if not ruined:
                    m.box("boards",0,1.4,4.99,.74,.1,1.63,OILED,.011)
                    for i in range(7):
                        m.beam((-.34,1.6,4.47+i*.157),(.34,1.6,4.47+i*.157),.122,.088,DRIFT)
            if not ruined:
                # Shallow weather hood carried on corbels.
                m.box("gneiss",0,1.82,7.53,4.06,.53,.2,ASH,.02)
                for x in (-1.36,-.5,.5,1.36):
                    m.post(x,1.82,7.02,7.5,.19,.28,DRIFT,"gneiss",.017)
                m.box("wood",0,1.61,7.75,3.85,.35,.31,OILED,.012)
                for x in (-1.46,1.46):
                    m.post(x,1.5,7.82,10.24,.24,.22,c=OAK,chamfer=.015)
                    m.beam((x,1.49,9.12),(x*.4,1.49,10.18),.151,.14,DRIFT)
                    m.beam((x,1.49,8.48),(x*.37,1.49,7.79),.151,.13,OILED)
                m.box("wood",0,1.51,10.27,3.92,.31,.29,OAK,.014)
                m.box("wood",0,1.51,8.41,3.15,.095,.134,DRIFT,.012)
                for i in range(-6,7):
                    m.post(i*.21,1.52,7.85,8.42,.053,c=OILED,chamfer=.005)
                # Four pitched planes, flaring above the cornice.
                for bottom,top,rad,cap in ((10.39,10.82,2.29,1.61),(10.82,13.43,1.61,.14)):
                    stonecraft.roof_plane(m,bottom,top,rad,cap)
                stonecraft.bind(m)
                m.box("wood",0,2.195,10.37,4.53,.152,.168,OILED,.015)
                for x in (-1.27,1.27):
                    m.beam((x,1.49,10.),(x,2.19,10.39),.104,.094,DRIFT)
    if ruined:
        # A splintered mezzanine, with three tenons remaining in the masonry.
        for x in (-1.25,-.64,-.14):
            m.beam((x,1.62,3.33),(x+.17,m.rng.uniform(-1.3,-.58),m.rng.uniform(2.5,3.3)),.19,.21,DRIFT)
        for i in range(22):
            p=m.rng.uniform(-2.2,2.2),m.rng.choice((-1,1))*m.rng.uniform(.94,2.4),.065
            with m.frame(p,m.rng.uniform(0,359)):
                stonecraft.fieldstone(m,0.,0.,-.142,m.rng.uniform(.23,.58),.34,m.rng.uniform(.196,.446),weather=1.,cap=True)
    else:
        m.turned(0,0,13.35,[(0,.267),(.18,.17),(.35,.114),(.57,.042),(.85,.024)],VERDIGRIS,"metal",18)
        m.rod((0,0,13.97),(0,0,14.46),.033,BRASS,"metal")
        stonecraft.interior(m)
        m.box("wood",0,0,3.61,3.25,3.25,.25,DRIFT)
        m.box("boards",0,0,7.7,3.44,3.44,.24,DRIFT)
        m.beam((0,-1.66,10.1),(0,1.66,10.1),.29,.21,OILED)
    patina.timber(m)
    return m


def bell(kit):
    m=kit.mesh("Signal_Bronze",False,movable=True)
    m.rod((0,-.8,0),(0,.81,0),.108,DRIFT,"wood",10)
    m.box("wood",0,0,-.08,.32,1.14,.24,OILED,.02)
    for y in (-.48,.48):
        m.box("metal",0,y,-.079,.35,.064,.263,IRON,.013)
    # A ribbed lip with a hollow mouth. Keep the inside distinct from the waist.
    outer=[(-1.32,.741),(-1.27,.749),(-1.22,.706),(-1.21,.677),(-1.18,.679),(-1.12,.608),
           (-1.02,.566),(-.83,.469),(-.54,.399),(-.47,.398),(-.45,.421),(-.426,.414),
           (-.412,.396),(-.36,.391),(-.326,.371),(-.274,.231),(-.224,.131)]
    for i,((a,r),(b,q)) in enumerate(zip(outer,outer[1:])):
        tone=VERDIGRIS if 5<i<10 or i in (0,11) else METAL
        m.rod((0,0,a),(0,0,b),r,tone,"metal",36,q,caps=False,smooth=True)
    m.rod((0,0,-1.34),(0,0,-.483),.668,IRON,"metal",36,.303)
    m.rod((0,0,-1.47),(0,0,-1.22),.044,IRON,"metal",12)
    m.turned(0,0,-1.61,[(0,.04),(.032,.068),(.149,.132),(.206,.074),(.237,.04)],BRASS,"metal",16)

    stonecraft.roller(m)


def gauge(kit):
    m=kit.mesh("Signal_Staff")
    m.post(0,0,-1.72,1.24,.152,.167,DRIFT,chamfer=.012)
    for face in (0.,180.):
        with m.frame((0,0,0),face):
            m.box("metal",0,.083,.237,.129,.014,1.42,colour("eadcae"),.005)
            for i in range(-9,20):
                mark=.05*i
                m.box("plain",.012 if i%2 else 0.,.094,mark,.054 if i%2 else .108,.006,
                      .013 if i%5 else .026,IRON if i<4 else ALARM)
            m.box("plain",0,.094,.18,.13,.01,.021,ALARM)
    m.box("metal",0,0,1.17,.208,.218,.14,VERDIGRIS,.012)
    m.turned(0,0,1.24,[(0,.081),(.06,.069),(.17,.016)],BRASS,"metal")


def cairn(kit):
    m=kit.mesh("Signal_Cairn")
    for row in range(10):
        count=9-(row//2)
        radius=.436-.034*row
        for i in range(count):
            angle=360*(i+.33*(row%3))/count
            with m.frame((0,0,0),angle):
                m.box("rock",0,radius,.124*row-.13,radius*6./count,m.rng.uniform(.229,.30),
                      m.rng.uniform(.13,.162),m.varied(STONE,.23),.048)
    m.turned(0,0,1.04,[(0,.37),(.057,.34),(.21,.158),(.29,.146)],DRIFT,"rock",12)
    m.rod((0,0,1.308),(0,0,1.338),.233,BRASS,"metal",32)
    for i in range(32):
        with m.frame((0,0,0),360*i/32):
            m.box("metal",0,.169,1.338,.009,.056 if i%4 else .098,.008,IRON)
    m.prism("metal",[(-.038,0,1.34),(.036,0,1.34),(0,.175,1.34)],(0,0,.011),VERDIGRIS)


def layout(t):
    kit=Design("Lookouts",735)
    for ruined in (False,True):
        belfry(kit,ruined)
    bell(kit)
    stonecraft.sally(kit)
    stonecraft.vane(kit)
    gauge(kit)
    cairn(kit)
    watch,ruin=basin.TOWERS
    positions=[
        ("Signal_Watch",watch,0.,"Tower"),("Signal_Bronze",add(watch,(0,0,9.96)),0.,"Bell"),
        ("Signal_Pull",add(watch,(.935,.967,1.095)),0.,"Pull"),
        ("Signal_Vane",add(watch,(0.,0.,14.22)),67.,"Vane"),
        ("Signal_Ruin",ruin,33.,"OldBell"),
        ("Signal_Staff",(-25.08,1.25,6.81),-21.,"Gauge"),
        ("Signal_Staff",(41.21,5.08,7.92),12.,"UpperGauge"),
        ("Signal_Cairn",(50.,169.5,t.ground(50.,169.5)),0.,"Summit"),
        ("Signal_Cairn",(287.,-32.,t.ground(287.,-32.)),0.,"Tarn")]
    return kit,positions


def build(t,refresh=False):
    from Hamlet import workshop
    from common import static_mesh,log
    kit,positions=layout(t)
    writer=workshop.Writer(refresh=refresh)
    writer.bake_all(kit)
    for name,p,yaw,tag in positions:
        moves=tag in ("Bell","Pull","Vane")
        static_mesh(writer.assets[name],p,tag,yaw=yaw,folder="Signals",movable=moves,solid=not moves,
                    tags=["Vale.Signal."+tag],visible=1280. if tag in ("Tower","OldBell") else 390.)
    stonecraft.lighting(basin.TOWERS[0])
    log(f"{len(positions)} flood marks and lookouts")
