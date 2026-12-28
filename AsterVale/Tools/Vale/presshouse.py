"""What the pack bridge once served. Reusable stone fruit mill and drowned carr.

The local +X axis follows the toll road. The view along +Y through each
barrel should tell part of the story. All placements use the actual bed.
"""
from dataclasses import dataclass
from math import cos, sin, tau, hypot, radians, sqrt
from random import Random

from Hamlet.joinery import Design, STONE, DRIFT, OAK, MOSS, IRON, ASH, BRASS, colour
from orchard import bole, flags, patina
from memorials import vault, dry_course, STONE_HI, VERDIGRIS
from oldspan import MERE, Packway
BOG=colour("504538")
MALT=colour("987354")


def gable(kit):
    """The twin door and loft light survive. Weathering removed the east slope."""
    from stonecraft import spandrels
    m=kit.mesh("Perry_Gable")
    face=-3.48
    wide=4.93
    m.box("gneiss",0.,0.,-.253,2.*wide+.07,7.64,.52,DRIFT,.042)
    flags(m)
    r=1.38
    h=2.24
    ring=.325
    vault(m,0.,face-.33,h,r,ring,.64,17)
    spandrels(m,0.,face,h,r,ring,.447)
    m.box("rock",0.,face-.03,.041,3.54,.99,.14,STONE_HI,.02)
    # Veneer and dressed return at the edges of the arch.
    for side in (-1,1):
        for j in range(8):
            m.box("gneiss",side*(r+.174),face,h*(j+.5)/8,.355,.628,h/8-.005,
                  m.varied(DRIFT if j<2 else STONE,.18),.028)
        m.box("rock",side*(r+.16),face,2.14,.523,.712,.188,STONE_HI,.037)
    for row in range(23):
        step=.282
        z=row*step
        tone=MOSS if row<2 else STONE if row in (1,8,15) else DRIFT
        for side in (-1,1):
            extent=min(wide,(6.61-z)*1.44+.27)
            if side==1 and row>=8:
                extent=min(extent,4.76-.26*(row-8))
            jamb=r+.334 if z<h else sqrt(max(0.,(r+ring)**2-(z-h)**2))
            if 15<=row<=18:
                jamb=max(.446,jamb)
            if extent-jamb<.13:
                continue
            n=max(1,round((extent-jamb)/m.rng.uniform(.53,.71)))
            dry_course(m,*sorted((side*jamb,side*extent)),face,z,step,.548,tone,n)
    # Lintel, notches for floor joists and two old hand-forged hinge pins.
    m.box("rock",0.,face,5.458,1.399,.71,.22,STONE_HI,.027)
    m.box("rock",.017,face,4.224,1.314,.68,.185,STONE_HI,.027)
    for side in (-1,1):
        for h in (.56,1.94):
            m.rod((side*1.578,face-.23,h),(side*1.578,face-.47,h),.045,IRON,"metal")
            m.rod((side*1.578,face-.45,h),(side*1.578,face-.45,h+.113),.029,IRON,"metal")
        for i in range(3):
            m.box("wood",side*(1.72+i*.86),face+.266,3.695,.178,.453,.211,BOG,.017)
    # The pear branch matches the copper inlay on the two toll stones.
    m.box("metal",-.012,face-.36,3.784,.373,.057,.612,VERDIGRIS,.025)
    m.rod((-.031,face-.4,3.578),(.014,face-.4,4.013),.018,BRASS,"metal")
    for j in range(4):
        x,z=-.032+.01*j,3.592+j*.089
        for side in (-1,1):
            m.prism("metal",[(x,face-.404,z),(x+.082*side,face-.404,z+.071),
               (x+.153*side,face-.404,z+.091),(x+.093*side,face-.404,z+.026)],(0,.021,0),BRASS)
    # The remaining long walls are intentionally broken. Taper each course
    # towards a lost corner, never placing a loose block above a gap.
    for side in (-1,1):
        with m.frame((side*(wide-.28),.04,0),90.):
            for row in range(11 if side<0 else 8):
                edge=3.67-row*(.35 if side<0 else .76)
                low=-3.27
                if edge-low>.35:
                    dry_course(m,low,edge,0,row*.302,.302,.546,
                               MOSS if row in (0,5) else DRIFT,round((edge-low)/.49))
    for j in range(4):
        dry_course(m,-4.41,3.72-j*1.44,3.53,j*.285,.285,.48,DRIFT,14-2*j)
    # Split oak door, thrown face down in the collapse.
    with m.frame((-3.05,-1.45,.125),-17.):
        for j in range(6):
            w=.21
            m.box("boards",-.51+j*w,.0,.013,j*.0004+w-.008,2.12-.06*j,.092,m.varied(OAK,.21),.01)
        for y in (-.72,.67):
            m.box("wood",.03,y,.103,1.275,.12,.099,BOG,.007)


def wheel(kit):
    """Millstone, a race of curved segments and a fractured oaken sweep."""
    m=kit.mesh("Perry_Roller")
    for j in range(32):
        a,b=(j+.017)*tau/32,(j+.99)*tau/32
        for inner,outer,z,depth in ((1.084,1.66,0,.259),(1.519,1.68,.22,.337),
                                     (1.057,1.186,.22,.321)):
            if j in (20,21,22,26) and z>0:
                continue
            pts=[(r*cos(t),r*sin(t),z) for r,t in ((inner,a),(outer,a),(outer,b),(inner,b))]
            m.prism("gneiss",pts,(0,0,depth),m.varied(STONE if z else DRIFT,.19))
    m.turned(0.,0.,0.,[(0,.292),(.334,.295),(.51,.21),(.65,.21)],MOSS,"rock",12)
    m.post(0,0,.635,1.437,.225,.21,BOG,chamfer=.037)
    m.rod((1.179,0.,.972),(1.487,0.,.972),.729,STONE,"rock",42)
    m.rod((-.96,0.,.972),(1.824,0.,.972),.099,BOG,"wood",8,.139)
    for x in (1.14,1.543):
        m.rod((x-.04,0.,.972),(x+.028,0.,.972),.184,IRON,"metal",10)
    m.beam((.13,0,.863),(.62,0,.563),.078,.064,IRON,"metal")


def screw(kit):
    """Conserved oak head, broken winding lever and paired thread remnants."""
    m=kit.mesh("Perry_Press")
    for side in (-1,1):
        m.box("gneiss",side*.906,0.,.135,.69,1.48,.315,MOSS,.028)
        m.post(side*.908,0.,.25,2.813,.266,.31,MALT,chamfer=.032)
        m.beam((side*.9,-.591,.26),(side*.901,0.,1.31),.145,.132,BOG,chamfer=.014)
    m.box("rock",0.,.034,.456,2.23,1.36,.293,STONE_HI,.028)
    m.box("wood",0.,.016,2.435,2.39,.32,.334,BOG,.026)
    m.box("wood",0.,.0,.786,1.534,1.205,.18,MALT,.023)
    for x in (-.495,.495):
        m.rod((x,0.,.855),(x,0.,2.978),.09,BOG,"wood",11)
        last=(x+.09,0.,.873)
        for i in range(1,221):
            t=tau*i/10
            here=(x+.09*cos(t),.09*sin(t),.873+.009*i)
            m.rod(last,here,.024,MALT,"wood",5,caps=False)
            last=here
        m.rod((x,0.,2.67),(x,0.,2.96),.148,IRON,"metal",10)
        m.rod((x-.808*x,-.754,2.832),(x+.49*x,.427,2.832),.044,OAK,"wood",8)


def fences(kit):
    m=kit.mesh("Perry_Stone")
    for j in range(5):
        edge=1.28-j*.077
        dry_course(m,-edge,edge,0.,-.382+.22*j,.22,.555,MOSS if j<2 else DRIFT,4+j%2)
    for x in (-.87,-.46,-.08,.32,.72):
        m.box("rock",x,0.,m.rng.uniform(.74,.819),.305,.576,.353,m.varied(STONE,.23),.038)
    m=kit.mesh("Perry_Ladder",collision=False)
    for s in (-1,1):
        m.beam((-.347*s,-.073,-.164),(-.231*s,1.185,3.54),.061,.086,OAK,chamfer=.021)
    for j in range(11):
        if j in (6,9):
            continue
        z=.242+.301*j
        x=.336-z*.031
        y=-.074+(z+.165)*.339
        m.rod((-x,y,z),(x,y,z),.033,MALT,"wood",8)
    m=kit.mesh("Perry_Collapse",collision=False)
    rng=m.rng
    for j in range(47):
        x,y=rng.uniform(-1.62,1.57),rng.uniform(-1.13,.97)
        with m.frame((x,y,-.211+.17*max(0.,1.-hypot(x,y))),rng.uniform(-180.,180.)):
            w,d=rng.uniform(.21,.56),rng.uniform(.152,.374)
            h=rng.uniform(.283,.576)
            m.box("rock",0,0,h*.5,w,d,h,m.varied(rng.choice((STONE,MOSS,DRIFT,ASH)),.18),.039)
    m.beam((1.473,-.373,.036),(-1.54,.72,.24),.143,.185,BOG,chamfer=.013)


def design(seed=32073):
    kit=Design("Orchard",seed)
    gable(kit)
    wheel(kit)
    screw(kit)
    fences(kit)
    for n in range(3):
        bole(kit,n)
    patina(kit)
    return kit


@dataclass(frozen=True)
class Presshouse:
    road:Packway=MERE
    offset:float=14.86
    station:float=28.
    seed:int=73019

    def frame(self,x,y,z):
        return self.road.point(self.station+x,self.offset+y,z)

    def xy(self,x,y):
        return self.frame(x,y,0)[:2]

    def protection(self,points=()):
        """Bed clearance around the press and free-standing structures."""
        c,s=cos(radians(self.road.yaw)),sin(radians(self.road.yaw))
        a,b=self.xy(0,0)
        def distance(x,y):
            u,v=x-a,y-b
            dx,dy=abs(u*c+v*s)-5.13,abs(v*c-u*s)-3.92
            return hypot(max(dx,0.),max(dy,0.))+min(max(dx,dy),0.)
        return distance,[(x,y,r) for x,y,r in points]

    def layout(self,t):
        """Exposed wall heights vary. Never grade an unrelated lake for reuse."""
        rng=Random(self.seed)
        yaw=self.road.yaw
        floors=[t.ground(*self.xy(x,y)) for x in range(-5,6) for y in range(-4,5)]
        if max(floors)-min(floors)>.39:
            raise ValueError(f"Find a level terrace to found the press house, delta {max(floors)-min(floors):.2f}")
        floor=max(floors)+.043
        plans=[]
        circles=[]
        def at(name,x,y,z=0.,face=0.,size=1.,radius=0.,fixed=False,solid=True):
            a,b=self.xy(x,y)
            p=(a,b,(floor if fixed else t.ground(a,b))+z)
            plans.append(("Perry_"+name,p,yaw+face,size,solid))
            if radius:
                circles.append((a,b,radius*size))
        at("Gable",0.,0.,fixed=True)
        at("Roller",2.63,.304,.071,-18.,fixed=True)
        at("Press",-3.03,1.88,.085,-4.,fixed=True)
        at("Ladder",2.08,-4.99,-.034,-7.,radius=.51,solid=False)
        for x,y in ((4.91,-4.81),(-3.71,-4.48),(-5.41,-2.62),(-1.82,4.52),(4.31,3.68),(5.66,1.57)):
            at("Collapse",x,y,0.,rng.uniform(-72.,34.),rng.uniform(.64,1.29),1.08,solid=False)
        for row in range(2):
            for col in range(3):
                x=-7.364-4.106*row+rng.uniform(-.416,.344)
                y=-6.371+5.372*col+rng.uniform(-.572,.219)
                if row==1 and col==1:
                    continue
                at("Bole"+str((row+col)%3),x,y,0.,rng.uniform(-177.,180.),rng.uniform(.87,1.278),.52,solid=False)
        for row in range(8):
            if row in (3,6):
                continue
            at("Stone",-12.8+row*2.15,7.194+rng.uniform(-.107,.134),-.129,
               rng.uniform(-5.,5.),rng.uniform(.92,1.04),1.26)
        return plans,circles


def shore(t,model,avoid):
    """Lag gravel beside the old abutments and the pools of the fen. Keep the surveyed swim lanes clear."""
    import shingle
    rng=Random(model.seed+417)
    coast=("MossyForestBoulder_03","MossyForestBoulder_07","MossyForestRock_02",
           "NordicBeachRock_01","MossyForestBoulder_06","MossyForestRock_01")
    # Offsets are in the old survey. Gravel eroded out of the embankment
    # collects close to the piers and to the former approach to the mill.
    centres=[]
    for j in range(6):
        for side in (-1,1):
            x,y,_=model.road.point(j*8.,side*rng.uniform(2.94,4.2),0)
            centres.append((x,y,1.67,.88,model.road.yaw+74.,False))
    for u,v in ((-6.,2.),(7.,-4.),(-8.6,-4.),(5.3,-4.67),(7.2,2.1),(8.2,3.8),
                (-19.,-5.),(2.,6.5),(9.,7.),(-7.12,9.3),(-13.5,8.4),(16.,12.8)):
        centres.append((*model.xy(u,v),2.56,1.37,model.road.yaw+rng.uniform(-22.,21.),False))
    for x,y in ((-94.7,93.1),(-95.6,90.68),(-92.1,89.43),(-90.7,94.52),(-89.11,87.),
                (-88.6,89.7),(-89.5,93.34),(-90.5,96.),(-94.3,96.9),(-89.82,99.)):
        centres.append((x,y,1.13,.37,rng.uniform(18.,47.),True))
    for x,y,w,size,direction,fen in centres:
        a=radians(direction)
        c,s=cos(a),sin(a)
        for j in range(16):
            u,v=rng.gauss(0,w),rng.gauss(0,.41*w)
            dx,dy=x+u*c-v*s,y+u*s+v*c
            z=t.ground(dx,dy)
            if z>(4.08 if fen else 2.92):
                continue
            scale=size*rng.uniform(.19,.62 if j else 1.24)
            r=scale*.84
            if avoid(dx,dy)<=r:
                continue
            k=rng.choice(coast[:2] if j==0 else coast)
            if k=="NordicBeachRock_01":
                scale*=1.24
            yield k,(dx,dy,z-scale*.112),rng.uniform(-180.,180.),rng.uniform(-12.,15.),rng.uniform(-8.,8.),(
                scale,scale*rng.uniform(.74,1.19),scale*rng.uniform(.78,1.07))
        for j in range(6):
            u,v=rng.gauss(.21,w),rng.gauss(0,.5*w)
            dx,dy=x+u*c-v*s,y+u*s+v*c
            for key,point,heading,p,r,width in shingle.cluster(t,rng,dx,dy,(c,s),w*.71,
                                                    .78 if fen else 1.73,rng.randrange(9,24)):
                if point[2]<(4.52 if fen else 3.5) and avoid(*point[:2])>.03:
                    yield key,point,heading,p,r,width


def scene(t,model):
    from Biomes.Botany import aquatic
    plans,circles=model.layout(t)
    protect,discs=model.protection(circles)
    region=t.region({})
    filters=aquatic.protection(region,reserves=discs)
    avoid=aquatic.distance(region,filters,protect)
    rocks=list(shore(t,model,avoid))
    for key,(x,y,z),yaw,p,r,size in rocks:
        if not key.startswith("SmallStonesPack"):
            discs.append((x,y,size[0]*(.26 if key=="NordicBeachRock_01" else .62)))
    return plans,rocks,dict(clearance=protect,reserves=discs)


def install(world,t,refresh=False,model=Presshouse()):
    from Hamlet import workshop
    from common import static_mesh,log
    from Biomes.Botany import aquatic
    import strata
    plans,bed,habitat=scene(t,model)
    tools=workshop.Writer(refresh=refresh)
    tools.bake_all(design())
    for i,(name,loc,yaw,size,solid) in enumerate(plans):
        static_mesh(tools.assets[name],loc,"Perry mill "+str(i+1),yaw=yaw,scale=size,folder="Perry",
                    solid=solid,visible=130.,tags=[f"Vale.Perry.{i:02}"])
    counts=strata.groups(world,bed,layer="Perry",name="Bed",solid=False,visible=72.,shadow=False)
    plants=aquatic.place(world,t.region({}),colonies=True,**habitat)
    log(f"Orchard {len(plans)} fitted modules and {sum(counts.values())} pieces of lag gravel")
    return plants,counts


def inspect(world,t,model=Presshouse()):
    from common import metres
    from Biomes.Botany import aquatic
    import unreal as u
    plans,_=model.layout(t)
    seen=set()
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
        tags=[str(k) for k in a.tags if str(k).startswith("Vale.Perry.")]
        if not tags:
            continue
        key,=tags
        i=int(key.rsplit(".",1)[-1])
        assert i>=0 and i not in seen
        name,p,rot,size,solid=plans[i]
        assert a.static_mesh_component.static_mesh.get_name().endswith(name)
        assert (a.get_actor_location()-metres(p)).length()<1.
        assert abs(a.get_actor_scale3d().x-size)<.0002
        seen.add(i)
    assert len(seen)==len(plans),(seen,len(plans))
    return aquatic.inspect(world,t.region({}))


if __name__=="__main__":
    from landform import Terrain,OUT
    from Water.field import HydroField
    from Biomes.Botany import aquatic
    from collections import Counter
    t=Terrain(HydroField.load(OUT/"Aster.json"))
    m=Presshouse()
    rows,rocks,options=scene(t,m)
    kit=design()
    triangles=sum(len(s.triangles) for mesh in kit.meshes.values() for s in mesh.sections.values())
    assert len(rows)==len(set(rows)) and set(kit.meshes)=={row[0] for row in rows}
    assert (rows,rocks)==scene(t,m)[:2]
    region=t.region({})
    plants=aquatic.sample(region,**options)
    print(len(kit.meshes),triangles,len(rows),len(rocks),len(options["reserves"]),len(plants))
    print(Counter(k for k,*_ in rocks))
    print(aquatic.describe(plants))
