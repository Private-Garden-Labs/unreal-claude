"""An interlocked boulder chamber and an open, wind-cut spring.

All dimensions here are in metres in the local frame of an Epic river's
first reach. The same stone library and aperture fitter also work on steeper
rivers. The sides and roofs are solid all the way around.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from math import atan,degrees
from random import Random

from bedding import basis
from Water import springs
from . import gneiss

TAG="Vale.Cleft."
OWNER="Vale.Generated.Cleft"


@dataclass(frozen=True)
class Piece:
    role:str
    key:str
    # centre, half extents and delta from the source yaw
    p:tuple
    ext:tuple
    yaw:float=0.
    pitch:float=0.
    roll:float=0.

    def axes(self):
        return tuple(tuple(s*x for x in row) for row,s in zip(basis(self.yaw,self.pitch,self.roll),self.ext))

    def transform(self,s):
        return gneiss.path(self.key),s.xyz(*self.p),s.yaw+self.yaw,self.pitch,self.roll,self.ext

    def points(self):
        """Actual welded-section vertices, in the river's local frame."""
        (a,b,c),(d,e,f),(g,h,i)=self.axes()
        u,v,w=self.p
        for x,y,z in gneiss.block(self.key).sections[gneiss.FINISH].positions:
            yield u+a*x+d*y+g*z,v+b*x+e*y+h*z,w+c*x+f*y+i*z

    def against(self,index,limit,positive=True):
        """Put the closest vertex on a plane without changing the piece."""
        bound=(min if positive else max)(pt[index] for pt in self.points())
        p=list(self.p)
        p[index]+=limit-bound
        return replace(self,p=tuple(p))


def aperture(s):
    """The back overlaps the hidden start of all seven runs of broken water."""
    a,h=s.lip_u,s.head
    w=s.half_open
    # The stratum at the back is just behind the visible break in the flow.
    yield Piece("source","Mullion",(0.,-.13,.56*h),(1.72,1.96+w,1.71),2.,-3.,6.).against(0,a-.045,False)
    yield Piece("sill","Platter",(a-.92,.04,0.),(1.09,w+.61,.36),-3.,-12.,4.).against(2,h-.243,False)
    yield Piece("apron","Hew",(a-.72,-.09,.5*h-.53),(1.,w+.83,.57),4.,-9.,5.)
    # An inclined jamb each side, with a different end fracture. Leave
    # space for the moving edges of the jet, including the flood position.
    for side,key,reach,rise,angle in ((-1,"Crow",1.57,1.9,19.),(1,"Keel",1.04,1.48,-12.)):
        # A lower, broken right jamb keeps the opening off the centreline.
        jaw=Piece("jaw",key,(a-.51+.29*side,0.,h-.34-.22*side),
                  (reach,.93,rise),-11.-7.*side,angle,-12.*side)
        yield jaw.against(1,side*(w+.026),side>0)
    # Footwall at the river and uneven headwall. A deep black seam between
    # the two makes the water issue from inside the rock.
    yield Piece("cap","Spall",(a-1.01,-.24,0.),(2.04,w+1.83,.77),-8.,3.,-9.).against(2,h+.417)
    yield Piece("shoulder","Spur",(-3.92,.94,2.77),(2.5,4.92,3.54),-2.,-9.,7.).against(0,a-.46,False)
    yield Piece("shoulder","Hew",(-5.,-1.72,5.04),(3.8,5.52,3.68),-6.,-21.,-12.).against(0,a-.8,False)


def arch(s):
    # A tilted slab, followed by two chockstones and a fallen shelf
    # pinched between opposite walls. Gaps admit direct light to the brook.
    pitch=degrees(atan(s.grade))
    if s.name=="Greywash":
        blocks=(
            # key, station, lateral shift, rise above the water, half extents, orientation
            ("Keel",   -.8, -.37, 7.59, (4.72,7.63,3.45),  7., -3.,  7.),
            ("Mullion",5.04, .71, 7.12, (3.83,8.48,2.91),-11.,  6.,-10.),
            ("Platter",12.3,-1.34,8.69, (5.21,9.34,3.55), 14., -4.,  9.),
            ("Wedge", 17.1, 1.65, 8.44, (4.17,8.03,3.73),-11.,-12., 16.),
            ("Crow", 26.84,-.63, 7.34, (3.72,9.54,2.94),  8.,  4., -8.),
            ("Hew",  30.72, 4.34, 9.71, (3.92,7.71,4.06),-26., -3.,-15.),
        )
    else:
        blocks=(
            ("Crow", -2.41, -.72, 7.80, (4.27,7.46,3.49), -14.,  7., 13.),
            ("Spall",-5.19, 3.21,10.14, (5.44,6.17,3.36),  22., -3.,-14.),
        )
    for key,u,v,rise,size,turn,tilt,lean in blocks:
        level=s.level(u)-s.origin[2]
        yield Piece("roof",key,(u,v,level+rise),size,turn,pitch+tilt,lean)


def shoulders(s):
    """Deep-seated blocks and basal shards on both sides of the fault."""
    ice=s.name=="Snowmelt"
    rng=Random(44812 if ice else 194601)
    rand=rng.uniform
    pitch=degrees(atan(s.grade))
    for sign in (-1,1):
        u=-2.6
        k=None
        while u<(24. if ice else 47.):
            key=rng.choice([n for n in gneiss.KEYS if n!=k])
            k=key
            a,b,c=rand(2.26,4.45),rand(1.93,3.13),rand(3.83,6.6)
            # Choose the shoulder according to the real wet channel, not an
            # assumed constant-width cylinder. A passable shingle edge runs
            # along the right wall. The other bank falls away into the water.
            offset=(.025 if not ice else .073)*max(0.,u-4.)
            lip=rand(1.43,2.72) if sign<0 else rand(3.21,3.81)
            if u<.1:
                lip=s.half_open+rand(.49,.83)
            elif ice:
                lip=max(lip,2.42)
            centre=(u,0.,s.level(u)-s.origin[2]+c*rand(.43,.78))
            toe=Piece("buttress",key,centre,(a,b,c),rand(-18.,21.),pitch+rand(-14.,19.),rand(-16.,16.))
            toe=toe.against(1,sign*lip+offset,sign>0)
            yield toe
            # Glacial plucking shears the upper faces along another joint.
            v=sign*rand(6.83,8.63)+offset
            z=s.level(u)-s.origin[2]+rand(8.,12.45)
            shoulder=Piece("wall",rng.choice(gneiss.KEYS),(u+rand(-1.3,1.3),v,z),
                 (a*rand(1.,1.45),b*rand(1.36,1.68),rand(4.,6.62)),rand(-29.,29.),pitch+rand(-16.,26.),rand(-19.,19.))
            bound=sign*rand(2.85,4.24)+offset
            yield shoulder.against(1,bound,sign>0)
            u+=a*rand(1.04,1.51)
        # Fill the shorter shady hollows, leaving alternating runnels clear.
        for j in range(18 if ice else 29):
            u=rand(.24,23. if ice else 45.)
            v=sign*rand(1.65 if sign<0 else 3.5,4.54)+(.073 if ice else .025)*max(0.,u-4.)
            if ice and sign<0:
                v-=.95
            a=rand(.38,1.63)
            b=a*rand(.33,.9)
            c=a*rand(.41,2.33)
            levels=s.level(u)-s.origin[2]
            stone=Piece("foot",rng.choice(gneiss.KEYS),(u,v,levels+c*rand(.03,.52)),(a,b,c),
                        rand(-42.,37.),pitch+rand(-23.,22.),rand(-28.,30.))
            # The right margin is wide enough for a shoulder camera.
            limit=3.08 if sign>0 else (.93 if not ice else 1.9)
            if sign*(v-sign*limit)<a+b+c*.6:
                stone=stone.against(1,sign*max(limit,abs(v)-b),sign>0)
            yield stone


def layout(s):
    return (*aperture(s),*arch(s),*shoulders(s))


def rows(t):
    return {name:layout(s) for name,s in springs.sockets(t).items()}


def batches(s,items):
    """One draw group per stone shape and local material instance."""
    groups=defaultdict(list)
    for row in items:
        groups[s.name+"_"+row.key].append(row.transform(s))
    return dict(groups)


def install(world,t,refresh=False,finish=False):
    import unreal as u
    from common import load,log,metres
    from . import mineral,section
    sites=springs.sockets(t)
    finishes=mineral.install(sites,refresh,finish)
    counts={}
    for name,s in sites.items():
        items=layout(s)
        section.measure(t,s,items)
        for key,poses in batches(s,items).items():
            transforms=[u.Transform(metres(p),u.Rotator(r,pitch,yaw),u.Vector(*ext))
                        for _,p,yaw,pitch,r,ext in poses]
            group=u.ValeEditorTasks.make_group(world,load(poses[0][0]),transforms,154000,True)
            assert group and group.get_instance_count()==len(poses)
            group.set_material(0,finishes[name])
            a=group.get_owner()
            a.set_actor_label(key)
            a.set_folder_path("Vale/Cleft")
            # Deliberately separate from ValeWaterTerrain. The stream still
            # has a surface under a bridge, an arch or a suspended rock.
            a.set_editor_property("tags",[OWNER,TAG+key])
            counts[key]=len(poses)
        log(f"{name} supported stones {len(items)}")
    from . import daylight
    if "Greywash" in sites:
        daylight.install(sites["Greywash"])
    return counts


def inspect(world,t):
    from itertools import product
    from math import dist
    import unreal as u
    from common import load
    from . import mineral,section
    sites=springs.sockets(t)
    report=dict(triangles=mineral.check(sites),rivers={},batches={})
    pending={}
    for name,s in sites.items():
        items=layout(s)
        report["rivers"][name]=section.measure(t,s,items)
        pending.update(batches(s,items))
    worst=0.
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
        keys=[str(n)[len(TAG):] for n in a.tags if str(n).startswith(TAG)]
        if not keys:
            continue
        key,=keys
        expected=pending.pop(key)
        group,=a.get_components_by_class(u.InstancedStaticMeshComponent)
        finish=load(gneiss.ROOT+"MI_Cleft_"+key.split("_")[0])
        if (not a.actor_has_tag(OWNER) or a.actor_has_tag("ValeWaterTerrain")
                or not group.is_collision_enabled() or group.get_material(0)!=finish
                or group.get_instance_count()!=len(expected) or not group.get_editor_property("cast_shadow")
                or group.static_mesh.get_path_name().partition(".")[0]!=expected[0][0]):
            raise ValueError(f"Unmatched block group {key}")
        report["batches"][key]=len(expected)
        for j in range(len(expected)):
            tf=group.get_instance_transform(j,True)
            p=(tf.translation*.01).to_tuple()
            row=min(expected,key=lambda r:dist(p,r[1]))
            expected.remove(row)
            _,centre,yaw,pitch,roll,ext=row
            axes=basis(yaw,pitch,roll)
            for q in product((-1.,1.),repeat=3):
                point=tuple(centre[i]+sum(a[i]*size*k for a,size,k in zip(axes,ext,q)) for i in range(3))
                actual=u.MathLibrary.transform_location(tf,u.Vector(*q)*100.)
                worst=max(worst,dist(point,(actual*.01).to_tuple()))
    if pending or worst>.003:
        raise ValueError(f"Unmatched positions {list(pending)} corner error {worst:.5f}m")
    from . import daylight
    if "Greywash" in sites:
        report["bounce"]=daylight.inspect(world,sites["Greywash"])
    return dict(report,worst_corner_mm=round(worst*1000.,3))
