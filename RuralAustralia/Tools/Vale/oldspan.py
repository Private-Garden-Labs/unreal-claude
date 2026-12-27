"""Modular, partially flooded pack bridge at the former crossing of the Aster.

Reuse the same vault, settlement stonework and signal tags as the living town.
Road chainage increases along the bridge's +X axis. All elevations are metres.
"""
from dataclasses import dataclass
from math import cos, sin, sqrt, radians, hypot, floor
from random import Random
from Hamlet.joinery import Design, DRIFT, OAK, STONE, IRON, MOSS, BRASS, ASH, mix
from memorials import vault, dry_course, STONE_HI, VERDIGRIS
from strata import package
import basin


@dataclass(frozen=True)
class Packway:
    origin:tuple
    yaw:float
    lake:float
    deck:float
    bays:int
    lost:tuple
    seed:int

    def point(self,x,y,z):
        c,s=cos(radians(self.yaw)),sin(radians(self.yaw))
        return self.origin[0]+c*x-s*y,self.origin[1]+s*x+c*y,z

    def at(self,h,x,y,offset=0.):
        a,b,_=self.point(x,y,0.)
        return a,b,h(a,b)+offset


STEP=8.
WIDTH=3.12
RADIUS=3.19
SPRING=-4.06
THICK=.456
# Gauge datum and chainage follow the old painted track, not a road spline.
MERE=Packway((-188.8822857,-38.5111126),105.,4.8,3.54,5,(2,),447)


def barrel(kit):
    m=kit.mesh("Pack_Arch")
    vault(m,0.,-.5*WIDTH,SPRING,RADIUS,THICK,WIDTH,25)
    # Continuous core between the voussoirs and the cambered paving, concealed
    # behind individual spandrel courses. Sample each chord of the outer ring.
    outside=RADIUS+THICK-.035
    for i in range(-14,14):
        x0,x1=i*4./14.,(i+1)*4./14.
        a,b=[SPRING+sqrt(max(0.,outside**2-x*x)) for x in (x0,x1)]
        m.prism("gneiss",[(x0,-1.37,a),(x1,-1.37,b),(x1,-1.37,-.208),(x0,-1.37,-.208)],(0,2.74,0),DRIFT)
    for side in (-1,1):
        for row in range(12):
            z=-3.885+row*.306
            w=sqrt(max(0.,outside**2-(z-SPRING)**2))
            if w>3.74:
                continue
            n=max(1,int((4.-w)/.52))
            tone=mix(MOSS,DRIFT,min(1.,.11*row))
            for a,b in ((-4.,-w),(w,4.)):
                dry_course(m,a,b,side*1.418,z,.309,.245,tone,n)
        m.box("rock",0.,side*1.52,-.213,7.99,.23,.198,STONE_HI,.018)
        # A few broken rail bases sit alongside the surviving stone kerb.
        for j in range(9):
            x=-3.56+j*.889
            if (j*5+side)%9<2:
                continue
            m.box("rock",x,side*1.467,.105,.882,.26,.23,m.varied(STONE,.23),.029)
    for i in range(11):
        x=-4.+(i+.5)*(8./11)
        m.box("paving",x,0.,-.12,8./11-.004,3.176,.231,m.varied(DRIFT,.22),.013)


def pier(kit):
    # The pivot is at deck level. The buried tail gives 9 m of foundation.
    m=kit.mesh("Pack_Pier")
    m.box("gneiss",0,0,-6.53,1.58,3.11,5.08,DRIFT,.034)
    for r in range(14):
        z=-8.945+r*.348
        depth=3.15 if r not in (4,13) else 3.32
        for sign in (-1,1):
            shift=.04*(r%2)
            m.prism("gneiss",[(-.779,sign*(depth/2-.05),z),(.779,sign*(depth/2-.05),z),
                         (shift,sign*(depth/2+1.04),z)],(0,0,.342),m.varied(MOSS,.27))
        m.box("rock",0.,0.,z+.176,1.694+(r%3)*.008,depth,.34,m.varied(DRIFT,.18),.02)
    m.box("rock",0.,0.,-4.096,1.86,3.35,.181,STONE_HI,.02)


def cap(kit):
    m=kit.mesh("Pack_Cap")
    # Old trail posts emerge at the lowest mark in late summer.
    m.box("gneiss",0,0,.134,.626,.652,.297,MOSS,.028)
    for i in range(4):
        m.box("rock",0,0,.395+i*.24,.497,.5,.239,m.varied(DRIFT,.25),.031)
    m.turned(0.,0.,1.214,[(0.,.39),(.076,.384),(.201,.314),(.33,.185),(.34,.048)],STONE_HI,"rock",8,False)
    m.turned(0.,0.,1.55,[(0.,.062),(.064,.062),(.078,.038),(.146,.034)],VERDIGRIS,"metal",10)


def approach(kit,long):
    # Two battered stone ramps at opposite gradients. The upper ends disappear
    # into the local grade. Mix the paving tone from wet moss to lichen.
    m=kit.mesh("Pack_South" if long else "Pack_North")
    count,rise=(27,1.65) if long else (18,1.89)
    for i in range(count):
        x=.56*(i+.5)
        height=rise*i/count
        base=height-4.75
        tone=mix(MOSS,ASH,i/count*.72)
        m.box("gneiss",x,0.,.5*(base+height)-.17,.562,2.98,4.75,m.varied(tone,.16),.017)
        split=m.rng.uniform(-.88,.8)
        for a,b in ((-1.54,split),(split,1.54)):
            m.box("paving",x,(a+b)*.5,height-.113,.55,b-a-.017,.218,m.varied(tone,.33),.022)
        for side in (-1,1):
            if m.rng.random()<.77:
                m.box("rock",x,side*1.39,height+.125,.552,.327,.321,m.varied(tone,.23),.034)


def broken(kit):
    m=kit.mesh("Pack_Breach")
    # At a failed span each surviving half has lost the voussoirs beyond its
    # springing. A taper of bedding stones remains bonded to the adjoining pier.
    for side in (-1,1):
        for j in range(13):
            z=SPRING+j*.307
            extent=1.46-.042*j+sin(j*3.2)*.082
            m.box("gneiss",side*(4.-.5*extent),0.,z+.15,extent,3.05,.303,m.varied(STONE,.32),.036)
        for k in range(6):
            with m.frame((side*(3.52+m.rng.uniform(-.31,.27)),m.rng.uniform(-1.22,1.19),-.105),
                         m.rng.uniform(0,179)):
                m.box("rock",0.,0.,0.,.66,.35,m.rng.uniform(.25,.49),m.varied(MOSS,.27),.053)


def milepost(kit):
    m=kit.mesh("Pack_Vow")
    m.box("gneiss",0.,0.,-.09,.9,.81,.79,MOSS,.076)
    m.box("rock",0.,0.,.402,.78,.71,.22,DRIFT,.037)
    m.box("rock",0.,0.,.974,.622,.52,.964,STONE_HI,.045)
    m.prism("rock",[(-.31,-.26,1.438),(.31,-.26,1.438),(0.,-.26,1.741)],(0,.52,0),DRIFT)
    m.box("metal",0.,-.265,1.,.43,.038,.66,VERDIGRIS,.012)
    # A bronze twig with five pairs of leaves, repeated on the surviving post.
    m.rod((-.023,-.302,.749),(.064,-.302,1.25),.013,BRASS,"metal")
    for j in range(5):
        h=.781+j*.092
        x=-.023+.017*j
        for side in (-1,1):
            m.prism("metal",[(x,-.313,h),(x+.065*side,-.313,h+.072),
                    (x+.129*side,-.313,h+.074),(x+.094*side,-.313,h+.028)],(0,.021,0),BRASS)
    for x in (-.18,.18):
        for z in (.71,1.29):
            m.rod((x,-.279,z),(x,-.312,z),.014,IRON,"metal")


def design(seed=7352):
    kit=Design("Mere",seed)
    barrel(kit)
    pier(kit)
    cap(kit)
    approach(kit,True)
    approach(kit,False)
    broken(kit)
    milepost(kit)
    return kit


def layout(ground,p=MERE):
    """Reuse the kit on any aligned underwater or dry crossing with matching grade."""
    if p.bays<2 or any(k>=p.bays or k<0 for k in p.lost):
        raise ValueError(p)
    rng=Random(p.seed)
    parts=[]
    def place(mesh,x,y,z,yaw=0.,scale=1.,signal=None):
        parts.append((mesh,p.point(x,y,z),p.yaw+yaw,scale,signal))
    for j in range(p.bays+1):
        x=j*STEP
        a,b,z=p.at(ground,x,0.)
        if z<p.deck-8.94 or z>p.deck-.1:
            raise ValueError(f"Pier {j} needs a revised footing at {a}, {b} and Z {z}")
        place("Pack_Pier",x,0,p.deck)
        if j<p.bays:
            place("Pack_Breach" if j in p.lost else "Pack_Arch",x+STEP*.5,0.,p.deck)
        for side in (-1,1):
            if j in (0,p.bays) or (j+side)%3==0:
                place("Pack_Cap",x,side*1.386,p.deck-.026,rng.uniform(-9.,9.))
    place("Pack_South",0.,0.,p.deck,180.)
    place("Pack_North",STEP*p.bays,0.,p.deck)
    for x,y,tag in [(-15.27,1.87,"Orchard"),(10.24+STEP*p.bays,-1.89,"Masons")]:
        z=p.at(ground,x,y)[2]
        place("Pack_Vow",x,y,z,83. if y>0 else -88.,1.,tag)
    # Old orchard stools follow planting rows. Only the wet remnants remain.
    for row in range(4):
        for col in range(6):
            x=-15.26+row*3.56+rng.uniform(-.65,.45)
            y=-5.-col*3.7+rng.uniform(-.55,.55)
            z=p.at(ground,x,y)[2]
            if z>=p.lake+.42 or rng.random()<.16:
                continue
            key=rng.choice(("RottenTreeStump_01","TreeStump_01","BirchTreeStump_01","RottenTreeStump_02"))
            place(package(key),x,y,z-.19,rng.uniform(0.,360.),rng.uniform(.91,1.92))
    return parts


def install(t,refresh=False):
    from Hamlet import workshop
    from common import static_mesh,log
    kit=design()
    writer=workshop.Writer(refresh=refresh)
    writer.bake_all(kit)
    rows=layout(t.ground)
    for i,(name,loc,yaw,size,tag) in enumerate(rows):
        mesh=writer.assets.get(name,name)
        tags=[f"Vale.Pack.{i:02}"]
        if tag:
            tags.append("Vale.Signal."+tag)
        static_mesh(mesh,loc,"Orchard crossing "+str(i+1),yaw=yaw,scale=size,folder="OldRoad",
                    visible=255.,tags=tags)
    log(f"Flooded pack bridge and orchard, {len(rows)} pieces")
    return len(rows)


if __name__=="__main__":
    from landform import Terrain,OUT
    from Water.field import HydroField
    t=Terrain(HydroField.load(OUT/"Aster.json"))
    kit=design()
    placed=layout(t.ground)
    assert len(set(placed))==len(placed) and placed==layout(t.ground)
    assert sum(k=="Pack_Arch" for k,*_ in placed)==4
    for name,p,yaw,size,tag in placed:
        x,y,z=p
        if tag or name.startswith("/"):
            assert t.space(x,y)>.3,(name,p,t.space(x,y))
    print(len(kit.meshes),"meshes,",len(placed),"placements, markers",[p for *_,p in placed if p])
