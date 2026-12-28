"""Two managed beds beside Snipe Fen and a drying rail at Greenbank.

Local +X follows the row of sacks. The rack, supporting posts and two
different rain screens share the centre of the existing farm skid. The
bundle's +X axis follows the stem from the cut to the seed head. This
keeps the original grip at its folded waist. Distances are in metres.
"""
from math import cos, sin, tau, pi, hypot
from random import Random

from Hamlet.joinery import (Design, OAK, OILED, DRIFT, IRON, ASH, CREAM, BRASS,
                            colour, tint, mix, add, sub, mul, unit, cross, X, Y, Z)
from Hamlet.handwork import cord, patch
from Hamlet.loom import MADDER, SLATE, FLAX, STRAW

WET=tuple(map(colour,("5f7039","767739","687133","738552","818037","927f3d")))
GOLD=tuple(map(colour,("9c7d41","b29252","96723e","ac9257","a38649","b5a16b")))
EARTH=colour("4f422c")
RUST=colour("8a2c20")
SILK=colour("ddca96")
SAGE=colour("6a774f")


def handful(m,dry):
    """54 tapering culms, tight at the grip and flared below both ties."""
    rng=m.rng
    for i in range(54):
        angle=i*2.39996323
        spread=((i+.4)/54)**.51
        d=(0.,cos(angle),sin(angle))
        low,high=rng.uniform(-.635,-.571),rng.uniform(.484,.695)
        def section(x,r,sag=0.):
            return add((x,0.,-sag),mul(d,r*spread))
        a=section(low,rng.uniform(.092,.128),.017)
        b,c=section(-.143,.064),section(.123,.067)
        bend=section(high*.84,.111,.022)
        tip=section(high,rng.uniform(.113,.176),rng.uniform(.036,.104))
        width=rng.uniform(.0051,.0084)
        stalk=m.varied(rng.choice(GOLD if dry else WET),.194)
        m.rod(a,b,width,tint(stalk,.90),"cloth",5,width*.93,smooth=True)
        m.rod(b,c,width*.93,stalk,"cloth",5,width*.93,caps=False,smooth=True)
        m.rod(c,bend,width*.93,tint(stalk,1.08),"cloth",4,width*.72,caps=False,smooth=True)
        m.rod(bend,tip,width*.72,tint(stalk,1.19),"cloth",4,width*.28,smooth=True)
        m.rod(add(a,(-.0012,0.,0.)),a,width*.58,tint(stalk,.37),"cloth",4)
        if i%4==0:
            # Thin seed sprays break the far edge. Keep the centre clear of
            # tangled seed heads where Iona actually gathers the stems.
            for j in range(5):
                phi=angle+j*2.15
                root=mix(bend,tip,j*.188)
                apex=add(root,(rng.uniform(.051,.105),.024*cos(phi),.028*sin(phi)-.024))
                m.rod(root,apex,.0041,m.varied(SILK,.23),"cloth",4,.0014,caps=False)
    for j,x in enumerate((-.143,.121)):
        # Flax lashings carry the same red tracer as the loom warp.
        r=.067 if j==0 else .069
        for line in range(3):
            loop=[(x+.009*(line-1)+.0023*cos(a*3.),r*cos(a),r*sin(a))
                  for a in (tau*k/19 for k in range(19))]
            cord(m,loop,.0055,(RUST,FLAX,MADDER)[line],reference=X,sides=5,loop=True)
        cord(m,[(x-.01,r,0.),(x+.015,r+.023,-.01),(x+.027,r+.04,-.071),
                (x+.058,r+.036,-.104)],.0059,FLAX,reference=X,sides=4)


def stubble(m):
    """Low, cut, hollow stalks. Sink the roots into the surveyed slope."""
    rng=m.rng
    for i in range(17):
        cx,cy=rng.uniform(-.456,.456),rng.uniform(-.253,.253)
        height=rng.uniform(.176,.291)
        for j in range(6):
            a=tau*(j+rng.random())/6
            r=rng.uniform(.021,.071)
            top=(cx+cos(a)*r,cy+sin(a)*r,height*rng.uniform(.69,1.22))
            base=(cx+.48*cos(a)*r,cy+.48*sin(a)*r,-.107)
            width=rng.uniform(.0054,.0112)
            m.rod(base,top,width,rng.choice(WET),"cloth",5,width*.9,smooth=True)
            m.rod(top,add(top,(0.,0.,.0047)),width*.912,rng.choice(GOLD),"cloth",5)
            m.rod(add(top,(0.,0.,.0046)),add(top,(0.,0.,.006)),width*.59,EARTH,"cloth",5)
        for j in range(2):
            a=rng.random()*tau
            root=(cx+.14*cos(a),cy+.121*sin(a),-.065)
            mid=add(root,(.019*cos(a),.018*sin(a),.168))
            tip=add(mid,(.098*cos(a),.098*sin(a),.173))
            m.rod(root,mid,.011,SAGE,"cloth",4,.008,caps=False)
            m.rod(mid,tip,.008,rng.choice(WET),"cloth",4,.0008,caps=False)


def thread(m):
    """A red hank tied to a cleft peg at the near edge of the refuge."""
    point=(.074,.042,1.495)
    m.rod((0.,0.,-.241),point,.037,m.varied(DRIFT),"wood",10,.027)
    m.beam((.058,.026,1.25),(-.061,.024,1.464),.039,.028,OILED,chamfer=.004)
    m.rod(point,add(point,(.011,.012,.052)),.026,ASH,"wood",8,.008)
    for i in range(18):
        x,y,z=.064,.038,1.124+i*.012
        radius=.042+.004*sin(i*1.7)
        m.rod((x,y,z),(x,y,z+.0125),radius,FLAX if i in (0,1,7,15) else m.varied(MADDER,.19),
              "cloth",9,radius+.002)
    for j,sgn in enumerate((-1,1)):
        line=[]
        for i in range(17):
            t=i/16.
            line.append((.054+sgn*(.024+.072*sin(t*pi)+t*.146),.024-.097*t+.028*sin(8*t),
                         1.304-.37*t-.072*j*t))
        cord(m,line,.024 if j else .018,RUST if j else MADDER,reference=Y,sides=6,profile=.244)
        for i in range(8):
            p=add(line[-1],((i-3.5)*.004,.003*cos(i),0.))
            q=add(p,(.016*sin(.971*i),.009*cos(i),-.06-.022*sin(i)))
            m.rod(p,q,.003,m.varied(RUST,.173),"cloth",4,.001)
    # A low empty cup in the standing stems. A few new fibres lie outside.
    for i in range(29):
        r=.186+.07*sin(i*.563)
        z=.133+.047*cos(i*.39)
        phi=i*.811
        route=[(.31+r*cos(a),.31+.82*r*sin(a),z+.025*sin(3*a+phi)+.016*cos(8*a))
               for a in (phi+tau*j/17 for j in range(17))]
        cord(m,route,.0087,m.rng.choice(GOLD),reference=Z,sides=4,loop=True)
    m.turned(.31,.31,-.098,[(0.,.153),(.105,.174),(.154,.161),
                            (.175,.144),(.181,.087),(.182,.022)],EARTH,"cloth",15)


def timber(m):
    """Free-standing cantilever. Keep the front clear for loading."""
    for side in (-1,1):
        x=side*1.784
        m.post(x,-.764,-.198,2.273,.132,c=OILED,chamfer=.012)
        m.box("rock",x,-.764,.062,.27,.25,.256,ASH,.031)
        m.beam((x,-.794,1.336),(x,.216,1.992),.078,.112,DRIFT,chamfer=.007)
        m.beam((x,-.932,2.278),(x,.686,1.968),.108,.114,OAK,chamfer=.012)
        m.beam((x,-.782,1.453),(x*.684,-.782,2.156),.084,.111,DRIFT,chamfer=.01)
        for z in (.229,1.427,2.062):
            m.box("metal",x,-.764,z,.148,.143,.047,IRON,.006)
            m.rod((x,-.841,z),(x,-.68,z),.0154,BRASS,"metal",8)
        m.rod((x,.54,1.89),(x,.54,2.076),.014,OILED,"wood",8)
    for y,z in ((-.764,2.162),(.466,1.947)):
        m.beam((-1.913,y,z),(1.913,y,z),.098,.088,OILED,chamfer=.012)
    for x in (-1.02,-.31,.31,1.02):
        m.beam((x,-.882,2.278),(x,.58,2.032),.061,.063,DRIFT,chamfer=.006)
    # A separate drying rail beside the stack with individually split
    # mortises and retained pegs. Its ends are off the farm approach.
    for y in (-.166,2.587):
        x=2.752
        m.post(x,y,-.217,1.452,.094,c=OAK,chamfer=.011)
        m.rod((x-.093,y,1.126),(x+.118,y,1.126),.018,ASH,"wood",7)
        m.box("metal",x,y,.121,.11,.105,.041,IRON,.004)
        m.box("metal",x,y,1.298,.105,.106,.054,IRON,.005)
        z=1.41
        m.beam((x,y,z),(x+.099,y+.028,z+.082),.064,.059,DRIFT,chamfer=.005)
        m.beam((x,y,.44),(x,.734*y+.289,1.122),.044,.066,OILED,chamfer=.005)
    for x,h in ((2.676,1.139),(2.81,.248)):
        m.rod((x,-.296,h),(x,2.749,h),.043,OILED,"wood",12,.034)
    for i in range(6):
        y=.148+.422*i
        m.rod((2.51,y,1.147),(2.811,y,1.137),.018,ASH,"wood",7,.012)
        m.rod((2.523,y,1.135),(2.531,y,1.201),.018,OAK,"wood",7,.01)


def fringe(m,left,right,z):
    for x in (left,right):
        sign=1 if x>0 else -1
        for j in range(4):
            q=x-sign*j*.018
            loop=[(q,-.865,2.419),(q,-.654,2.374),(q,.341,2.177),
                  (q,.689,z+.013),(q,.72,z-.043),(q,.71,z-.092)]
            cord(m,loop,.0105,(SLATE,CREAM,MADDER,RUST)[j],reference=X,sides=5)
        for i in range(13):
            p=(x-sign*.019,.7,z-.054)
            d=(sign*m.rng.uniform(-.021,.038),m.rng.uniform(-.017,.02),m.rng.uniform(-.196,-.094))
            m.rod(p,add(p,d),.0042,m.rng.choice((RUST,FLAX,MADDER)),"cloth",5,.0029)


def weave(m,protected):
    """Roof and rainward back. Split reeds overlap down the fall.
    A visitor's narrower panel has a wool edge and wrapped drip corners.
    """
    half=1.822 if protected else 1.916
    rows=61 if protected else 67
    broad=[m.varied(m.rng.choice(GOLD),.123) for i in range(rows)]
    def corner(x,y):
        return (x,y,2.239-.194*y+.027*sin(x*3.1)+.0074*cos(11.6*x+2.35*y))
    # A core under the weave closes the little holes between individual
    # fluted strips. Exposed ends are ragged at the eaves.
    m.beam((0,-.846,2.36),(0,.634,2.078),half*2.,.058,EARTH,"cloth")
    m.box("cloth",0,-.895,1.378,half*1.875,.041,1.914,EARTH,.013)
    for i,base in enumerate(broad):
        x=half*((2*i+1)/rows-1)
        w=half/rows
        y=.675+m.rng.uniform(-.038,.064)
        z=corner(x,y)[2]
        side=.884 if i%2 else .891
        m.beam((x,-side,2.408+.007*cos(i)),(x,y,z),
               w*2.087,.071,base,"cloth",.004)
        m.rod((x,y,z),(x,y+.025,z-.006),w*.713,tint(base,1.303),"cloth",6,w*.631)
        m.rod((x,y+.025,z-.006),(x,y+.027,z-.006),w*.466,tint(base,.47),"cloth",5)
        m.beam((x*.97,-.876,.31+m.rng.random()*.179),(x*.97,-.889,2.406),w*2.038,.056,
               m.varied(mix(base,EARTH,.33),.157),"cloth",.005)
    # The stitching crosses the warp at the rear, roll and eaves.
    for y in (-.638,-.047,.445,.534):
        for j in range(2):
            line=[(half*(i/24.-1),y+.014*j,2.29-.194*y+.003*cos(i*2.45)) for i in range(49)]
            cord(m,line,.0093,mix(SLATE,STRAW,.14) if not j else FLAX,reference=Z,sides=4)
    for z in (.517,.601,1.357,2.086):
        for y in (-.926,-.838):
            m.rod((-half*.971,y,z),(half*.971,y,z+.0039),.0123,SAGE if z>.7 else FLAX,"cloth",7)
    if protected:
        fringe(m,-half+.036,half-.036,2.139)
    # A herringbone binding on the narrow, visible edge. The red
    # lozenges repeat the unfinished pattern on the household loom.
    columns=90
    for i in range(columns):
        x=half*((2*i+1)/columns-1)
        for j in range(7):
            a=abs((i+4)%10-5)+abs(j-3)
            if j in (0,6):
                c=FLAX
            elif protected:
                c=FLAX if a==2 else (SLATE if a<=1 else MADDER)
            else:
                c=SLATE if (i-abs(j-3))%5==1 else SAGE
            p=x-half/columns
            q=x+half/columns
            def pos(u,v):
                return u,.73+.008*sin(u*7.31),2.139-.018*v+.007*sin(u*9.39)
            patch(m,"cloth",[pos(p,j),pos(q,j),pos(q,j+1),pos(p,j+1)],
                  [tint(c,g) for g in (.81,1.04,.97,.86)])
    # Give the edge a dark, solid reverse, including its little droop.
    m.box("cloth",0,.671,2.074,half*2.,.094,.128,EARTH,.005)


def library():
    design=Design("SnipeHarvest",17071)
    jobs=(("Binding",lambda m:handful(m,False)),("Seasoned",lambda m:handful(m,True)),
          ("Stubble",stubble),("Marker",thread),("Frame",timber),
          ("Plain",lambda m:weave(m,False)),("Madder",lambda m:weave(m,True)))
    for i,(name,job) in enumerate(jobs):
        piece=design.mesh("Rush_"+name,collision=(name=="Frame"),movable=True)
        with piece.detail(23471+331*i):
            job(piece)
    return design
