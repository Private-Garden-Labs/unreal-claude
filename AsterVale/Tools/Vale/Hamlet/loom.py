"""An upright household loom, plain treadles and an unfinished wool runner.

Origin is on the wall behind the loom. The weaver sits on the +Y side.
There is just over 1.8 m of blind wall between the door and the nearest
casement at Greenbank. Everything except the spun wool fits in this bay.
"""
from math import cos, sin, tau, pi
from Hamlet.joinery import (OAK, OILED, DRIFT, SMOKED, ASH, BRASS, IRON, CREAM, RED,
                            X, Z, add, mul, cross, colour, tint)
from Hamlet.handwork import cord, patch

MADDER = colour("913e2e")
SLATE = colour("414e58")
SALVIA = colour("758168")
STRAW = colour("c89956")
FLAX = colour("d8cdb5")
WHITE = colour("e2d9bf")


def motif(i,j):
    """Two rows of lozenges between selvedges. The weaver is partway up the second."""
    u,v = i-21,j-14
    if abs(u)>=20:
        return MADDER if abs(u)==20 else SLATE
    if abs(u)>=18:
        return WHITE if abs(u)==18 else STRAW
    if j in (0,1,6,9,20,23,37,40):
        return FLAX
    if j in (2,7,8,21,22,38,39):
        return SLATE
    if 2<j<6:
        return SALVIA if ((u+1)//3+j)%2 else STRAW
    if 10<=j<=19:
        d=abs((u+5)%10-5)+abs(v)
        return (MADDER,STRAW,SLATE,SLATE,MADDER,WHITE)[min(d,5)]
    # A paler centre. Diamond medallions echo the dark bands of the rug.
    d=abs((u+6)%12-6)+abs(j-30)
    if d>5:
        return MADDER
    return (SLATE,WHITE,WHITE,STRAW,SALVIA,FLAX)[d]


def web(m):
    """A continuous face winds over the front roller into the tensioned warp."""
    def selvage(i,j):
        u,v=i/43.,j/42.
        x=(u-.5)*.913
        # The lower end curls around the cloth beam. The source of the
        # tension is visible above the last row of coloured wool.
        if j<=7:
            a=(j/7.-1.)*pi*.782+.42
            y,z=.599+.113*cos(a),.657+.113*sin(a)
        else:
            t=(j-7)/35.
            y=.702181-.239*t-.026*sin(pi*t)
            z=.703074+.552*t
        slack=.0035*sin(25.*u+7.*v)+.00139*sin(46.*u-11.*v)
        return x*(1.-.017*sin(pi*v)),y+slack,z+.0033*cos(6.7*u+v)
    for i in range(43):
        for j in range(42):
            ids=((i,j),(i,j+1),(i+1,j+1),(i+1,j))
            base=m.varied(motif(i,j),.098)
            colours=[tint(base,.827+.103*cos(1.783*v)+.048*sin(2.731*u)) for u,v in ids]
            patch(m,"cloth",[selvage(u,v) for u,v in ids],colours,
                  uv=[(u*.0137,v*.0119) for u,v in ids])
    for u in (0,43):
        cord(m,[selvage(u,v) for v in range(43)],.0037,FLAX,reference=X,sides=5)
    # Each trip to the beam goes through the reed and a different heddle.
    for i in range(44):
        start=selvage(i,42)
        y=.285+(.015 if i%2 else -.014)
        x=start[0]
        shade=SALVIA if i in (0,1,42,43) else m.varied(FLAX,.17)
        m.rod(start,(x,y,1.694),.00261,shade,"cloth",4,caps=False)
        if i%3==1:
            m.rod((x,y,1.698),(x,.215,1.772),.00256,shade,"cloth",4,caps=False)
        if i%4==0:
            end=selvage(i,0)
            m.rod(end,add(end,(.008*cos(i),0.,-.078-.017*sin(i))),
                  .004,shade,"cloth",4,.0018,caps=False)
    # A loose tail trailing toward the shuttle.
    chain=[selvage(41,42),(.497,.49,1.13),(.433,.61,.983),(.321,.734,.968),(.269,.796,1.008)]
    for p,q in zip(chain,chain[1:]):
        m.rod(p,q,.003,MADDER,"cloth",4,caps=False)


def bobbin(m,x,y,z,c):
    m.rod((x-.145,y,z),(x+.145,y,z),.009,OILED,n=6)
    for sign in (-1,1):
        m.rod((x+.107*sign,y,z),(x+.117*sign,y,z),.043,OAK,n=9)
    for i in range(7):
        a,b = x-.105+i*.03,x-.075+i*.03
        m.rod((a,y,z),(b,y,z),.031+.005*sin(pi*i/7),tint(c,.93+.103*sin(2.4*i)),
              "cloth",12,.031+.005*sin(pi*(i+1)/7),caps=False,smooth=True)
    def winding(k):
        a=k*tau/7.
        r=.031+.005*sin(pi*k/91.)
        return x-.104+.208*k/91.,y+r*cos(a),z+r*sin(a)
    cord(m,[winding(k) for k in range(92)],.0021,tint(c,1.237),reference=X,sides=4)


def shuttle(m):
    """Bent boat shuttle. The centre is open around the bobbin."""
    for side in (-1,1):
        m.box("wood",0,side*.046,0,.341,.015,.045,ASH,.006)
        for end in (-1,1):
            m.beam((end*.163,side*.046,0),(end*.241,0,.013),.022,.042,OAK,chamfer=.004)
    bobbin(m,0.,0.,0.,MADDER)


def frame(m):
    for sign in (-1,1):
        x=.608*sign
        m.box("wood",x,.422,.048,.118,.794,.096,OILED,.011)
        m.beam((x,.594,.073),(x,.185,1.937),.093,.099,OAK,chamfer=.008)
        m.beam((x,.149,.063),(x,.453,.734),.066,.061,OILED,chamfer=.006)
        m.beam((x,.736,.066),(x,.575,.786),.082,.071,OAK,chamfer=.004)
        # Through tenons and aged pins on both cheek pieces.
        for y,z in ((.233,1.689),(.533,.458),(.63,.661)):
            m.rod((x-.067,y,z),(x+.067,y,z),.025,SMOKED,n=7)
            m.rod((x+.06*sign,y,z),(x+.082*sign,y,z),.032,BRASS,"metal",9)
        m.beam((x,.208,1.814),(x,.475,1.824),.071,.048,DRIFT,chamfer=.005)
        # Two risers for the beater, operated by the foot pedals.
        sx=sign*.524
        m.beam((sx,.431,1.808),(sx,.475,1.193),.038,.052,ASH,chamfer=.004)
        m.beam((sx,.47,1.801),(sx,.633,.13),.006,.005,FLAX,"cloth")
        m.beam((sx,.633,.13),(sign*.202,.461,.113),.007,.006,FLAX,"cloth")
        m.beam((sign*.202,.191,.155),(sign*.183,.993,.069 if sign>0 else .109),
               .122,.036,OILED,chamfer=.006)
    m.box("wood",0,.215,1.887,1.405,.093,.092,OILED,.008)
    m.box("wood",0,.231,1.889,1.43,.107,.041,DRIFT,.003)
    m.box("wood",0,.245,.164,1.317,.081,.088,OILED,.009)
    m.rod((-.711,.224,1.689),(.713,.224,1.689),.083,DRIFT,n=12)
    m.rod((-.693,.599,.657),(.712,.599,.657),.092,OILED,n=14)
    # Past windings show at the open ends of the cloth beam.
    for side in (-1,1):
        m.rod((.435*side,.599,.657),(.469*side,.599,.657),.104,SALVIA,"cloth",14)
        m.rod((.463*side,.599,.657),(.477*side,.599,.657),.105,MADDER,"cloth",14)
    # Ratchet and locking pin beside the weaver's right hand.
    x=-.697
    m.rod((x-.027,.599,.657),(x+.018,.599,.657),.119,SMOKED,n=15)
    for i in range(15):
        a=i*tau/15.
        m.beam((x,.599+.109*cos(a),.657+.109*sin(a)),
               (x,.599+.141*cos(a+.048),.657+.141*sin(a+.048)),.029,.026,ASH)
    m.rod((x-.05,.599,.657),(x-.021,.599,.657),.037,BRASS,"metal",9)
    m.beam((x,.41,.897),(x,.583,.786),.032,.024,IRON,"metal")
    for h,v in ((1.228,.478),(1.428,.408)):
        m.box("wood",0,v,h,1.12,.044,.042,OAK,.003)
    for i in range(31):
        x=(i-15)*.032
        m.rod((x,.48,1.228),(x,.408,1.421),.0029,DRIFT,n=4,caps=False)
    for side in (-1,1):
        m.beam((side*.586,.509,.98),(side*.586,.839,.937),.049,.054,DRIFT,chamfer=.005)
    m.box("wood",0,.782,.958,1.223,.166,.031,ASH,.006)
    with m.frame((.214,.783,1.009),-2.):
        shuttle(m)
    bobbin(m,-.244,.782,1.014,SALVIA)


def wool(m,p,c,s=1.):
    """Worsted wound in intersecting courses around the core of each ball."""
    x,y,z=p
    ring=[(-.089,.024),(-.052,.074),(.004,.091),(.055,.075),(.091,.022)]
    m.turned(x,y,z,[(a*s,r*s) for a,r in ring],tint(c,.792),"cloth",16)
    for i in range(6):
        axis=1.126*(i//2)+.113*(i%2)
        u=(cos(axis),sin(axis),0.)
        v=(-.291*sin(axis),.291*cos(axis),.956)
        n=cross(u,v)
        def thread(k):
            a=k*tau/16.
            d=add(mul(u,.091*cos(a)),mul(v,.09*sin(a)))
            return add(p,mul(add(d,mul(n,.013*(i%2)-.005)),s))
        cord(m,[thread(k) for k in range(16)],.00463*s,tint(c,.981+.162*(i%2)),
             loop=True,reference=n,sides=4)


def spin(m,x,y,z):
    """Flax tow bound to a distaff with a linen tie. The spindle winds loose fibres below."""
    ring=[(0.,.024),(.481,.024),(.506,.041),(.561,.066),(.623,.083),
          (.675,.092),(.719,.081),(.778,.097),(.826,.089),(.893,.061),(.953,.023)]
    m.turned(x,y,z,ring,tint(FLAX,.683),"cloth",14)
    for i in range(12):
        def tow(j):
            h,r=ring[j]
            a=tau*i/12.+.11*cos(1.321*i+.94*j)
            return x+r*cos(a),y+r*sin(a),z+h
        cord(m,[tow(j) for j in range(3,len(ring))],.0068,m.varied(FLAX,.174),
             reference=(cos(tau*i/12.),sin(tau*i/12.),0.),sides=4)
    for i in range(2):
        def tie(j):
            a=tau*j/20.
            return x+.087*cos(a),y+.087*sin(a),z+.708+.014*i+.005*sin(2.*a)
        cord(m,[tie(j) for j in range(20)],.0052,SALVIA,reference=Z,loop=True,sides=5)
    cord(m,[(x-.028,y+.027,z+.915),(x-.104,y+.088,z+.696),(x-.128,y+.099,z+.492),
            (x-.218,y+.083,z+.437),(x-.458,y+.031,z+.373)],.0021,FLAX,sides=4)


def workshop(m,h,z):
    """Fit the loom to the door's latch side and add yarn to the spinning basket."""
    if h.key!="Farm":
        raise ValueError("This loom requires the wide Farm bay")
    with m.frame((-h.x+.364,-1.815,z),-90.):
        frame(m)
        web(m)
    x,y=-h.x+1.594,-h.y+1.428
    for px,py,pz,c,s in ((.084,-.072,.174,MADDER,1.),(.038,.088,.179,SALVIA,.937),
                          (-.092,-.041,.167,STRAW,.945),(-.073,.052,.281,FLAX,.861)):
        wool(m,(x+px,y+py,z+pz),c,s)
    # A hank over the upright of the spinning wheel.
    post=(-h.x+.837+.458,-h.y+1.147+.133,z+.93)
    for j in range(3):
        col=(MADDER,SALVIA,FLAX)[j]
        def hank(i):
            a=i*tau/24.
            # Broad closed hanks carry their own twist and tarred wrapping.
            return add(post,((.109+.009*j)*cos(a)+.012*sin(a),
                              .035+.026*j+.005*cos(5.*a+j),.138*sin(a)-.048*j))
        cord(m,[hank(i) for i in range(24)],.0117,col,loop=True)
        for k in (3,15):
            for turn in range(3):
                center=hank(k+.265*turn)
                a=(k+.265*turn)*tau/24.
                def knot(i):
                    b=tau*i/7.
                    return add(center,(.013*cos(a)*cos(b),.013*sin(b),.013*sin(a)*cos(b)))
                cord(m,[knot(i) for i in range(7)],.0029,SMOKED,loop=True,
                     reference=(-sin(a),0.,cos(a)),sides=4)
