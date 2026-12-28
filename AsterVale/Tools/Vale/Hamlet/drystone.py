"""Field walls built with a battered face, throughs, hearting and edge-set coping.

One straight bay fits between survey pins at (-1.2,0) and (1.2,0).
Left and right seams overlap a little so a pair can follow a rising bank.
The two faces share their tying stones. No mortar strip fills the joints.
"""
from math import cos, sin, tau, pi
from Hamlet.joinery import (Design, colour, mix, tint, unit, sub, add, cross,
                            OILED, DRIFT, OAK, IRON, Y, Z)
from Hamlet.handwork import cord, patch

SPAN=2.4
GATE=2.56
SLATE=(.58,.642,.67)
VEIN=(.793,.776,.716)
PEAT=(.596,.533,.46)
LICHEN=(.537,.558,.323)
ZINC=colour("6a6759")


def triangle(m,points,cols,phase):
    """Project quarry grain in one random frame for each distinct piece."""
    n=unit(cross(sub(points[1],points[0]),sub(points[2],points[0])))
    u,v=((1,2),(0,2),(0,1))[max(range(3),key=lambda j:abs(n[j]))]
    patch(m,"gneiss",points,cols,
          uv=[(p[u]*1.18+phase,p[v]*-1.18-phase*.37) for p in points])


def fieldstone(m,x,y,z,w,d,h,*,weather=0.,drift=0.,cap=False):
    """A clipped stone with split ends, shoulder and slightly pitched bedding."""
    rng=m.rng
    pigment=m.varied(rng.choice((SLATE,SLATE,VEIN,PEAT,VEIN)),.183)
    clean=rng.uniform(.814,1.)-.22*weather
    lichens=rng.uniform(.015,.23)+.26*weather
    scab=rng.choice((-1,1))
    phase=rng.random()*5.
    shoulder=rng.uniform(.28,.65)
    shear=rng.uniform(-.041,.041)*w
    lean=rng.uniform(-.047,.047)*d
    angle=rng.uniform(-.066,.066)
    a,b=w*.5,d*.5
    k,j,e,g=[rng.uniform(.114,.466) for _ in range(4)]
    ring=((-a+a*k,-b),(a-j*a,-b),(a,-b+j*b),(a,b-e*b),
          (a-a*e,b),(-a+g*a,b),(-a,b-b*g),(-a,-b+b*k))
    def point(dx,dy,l):
        return (x+dx+shear*(l-.5)+drift*l,y+dy+lean*(l-.5),
                z+l*h+angle*dx+dy*.018)
    def shade(p,c):
        damp=min(.69,max(0.,(.341-p[2])*.926))
        shade=c*(.765+.235*min(1.,max(0.,p[2]+.32)))
        green=lichens*max(0.,.29+(.49 if cap else .24)*cos(8.8*p[0]+phase)+scab*p[1])
        return (*tint(mix(pigment,LICHEN,min(.76,green)),shade),max(.051,clean-damp-green*.31))
    levels=[]
    for row,h0 in enumerate((0.,shoulder,1.)):
        verts=[]
        for i,(dx,dy) in enumerate(ring):
            edge=rng.uniform(.745,.953) if row!=1 else rng.uniform(.98,1.036)
            l=h0+rng.uniform(-.07,.065)
            p=point(dx*edge,dy*edge,l)
            verts.append((p,shade(p,(.706,1.,1.054)[row])))
        levels.append(verts)

    def tri(a,b,c):
        pts,cols=zip(a,b,c)
        triangle(m,pts,cols,phase)
    foot=point(0.,0.,-.015)
    peak=point(0.,0.,1.019)
    for i in range(8):
        j=(i+1)%8
        tri((foot,shade(foot,.658)),levels[0][j],levels[0][i])
        tri((peak,shade(peak,1.092)),levels[2][i],levels[2][j])
        for low,high in zip(levels,levels[1:]):
            tri(low[i],low[j],high[j])
            tri(low[i],high[j],high[i])


def divisions(rng,start,end,target):
    n=max(1,round((end-start)/target+rng.uniform(-.42,.42)))
    parts=[rng.uniform(.62,1.41) for _ in range(n)]
    unit=(end-start)/sum(parts)
    for p in parts:
        w=unit*p
        yield start+.5*w,w
        start+=w


def wall(m,*,loss=None,creep=False):
    """Leave a lintelled lamb opening through both faces on one bay."""
    rng=m.rng
    weather=.91 if loss else .14
    twist=rng.uniform(.03,tau)
    def level(x,z):
        # The same wavering bed is followed by both neighbouring courses.
        return z+.028*sin(2.4*x+twist)+.014*cos(4.21*x+.63*twist)
    def crown(x):
        if loss=="breach":
            return .169+.615*(abs(x-.24)/1.44)**1.39
        if loss=="heel":
            return .902-.75*(x/SPAN+.5)
        if loss=="tumble":
            return .288+.116*cos(3.43*x+twist)
        return 2.
    # Footings cover the full width and project below the lowest bank edge.
    # Intermediate courses are two leaves, stepped back toward the top.
    bands=((-.328,.137,.647,.424,True),(.107,.311,.574,.294,False),
           (.285,.472,.522,.361,False),(.449,.61,.536,.428,True),
           (.586,.748,.449,.267,False),(.724,.846,.438,.364,True))
    for j,(lo,hi,depth,pitch,through) in enumerate(bands):
        if creep and j<4:
            spans=[(-1.27,-.223),(.223,1.27)]
        elif creep and j==4:
            fieldstone(m,0.,0.,level(0.,.585),.857,.513,.198,weather=weather)
            spans=[(-1.27,-.417),(.417,1.27)]
        else:
            spans=[(-1.27,1.27)]
        for side in ((0,) if through else (-1,1)):
            for a,b in spans:
                for x,w in divisions(rng,a,b,pitch):
                    if lo+.071>crown(x)+rng.uniform(-.036,.036):
                        continue
                    d=(depth if through else depth*.532)*rng.uniform(.941,1.08)
                    y=depth*.247*side+rng.uniform(-.016,.016)
                    fieldstone(m,x,y,level(x,lo),w+.021,d,hi-lo+.009,weather=weather)
    if not loss:
        # Tall slates and smaller locking wedges alternate on the parapet.
        drift=rng.uniform(-.047,.047)
        for i,(x,w) in enumerate(divisions(rng,-1.23,1.23,.154)):
            rise=(.263 if i%2==0 else .19)*rng.uniform(.86,1.16)
            fieldstone(m,x,rng.uniform(-.024,.024),level(x,.808),w+.025,
                       rng.uniform(.367,.449),rise,weather=weather,drift=drift,cap=True)
    else:
        # A buried fan of fallen stones, some pitched up on the old bed.
        for i in range(10):
            x=rng.uniform(-1.141,1.133)
            y=rng.choice((1,-1))*rng.uniform(.298,.557)
            with m.frame((x,y,-.177),rng.uniform(-31.,31.)):
                fieldstone(m,0.,0.,0.,rng.uniform(.194,.41),rng.uniform(.173,.297),
                           rng.uniform(.213,.339),weather=1.,drift=rng.uniform(-.052,.049))


def stave(m,a,b,*,r=.082,base=DRIFT,scar=.038):
    """An uneven split post with a sloping cut and a small bark edge."""
    u=m.rng.uniform(-.027,.023)
    v=m.rng.uniform(-.022,.03)
    anchors=(a,add(mix(a,b,.42),(u,v,0.)),b)
    q=((-1.,-.7),(-.58,-.94),(.74,-.84),(.97,-.39),
       (.91,.79),(.47,.956),(-.713,.841),(-.953,.523))
    t=m.rng.random()
    levels=[]
    for i,o in enumerate(anchors):
        angle=i*.091+t
        w=r*(1.-i*.061)
        levels.append([add(o,(w*(x*cos(angle)-y*sin(angle)),w*(x*sin(angle)+y*cos(angle)),
                              scar*(x-.35*y) if i==2 else 0.)) for x,y in q])
    for n in range(8):
        k=(n+1)%8
        c=tint(base,.491 if n==1 else m.rng.uniform(.807,1.12))
        for low,high in zip(levels,levels[1:]):
            pts=[low[n],low[k],high[k],high[n]]
            cols=[(*c,min(1.,max(.14,p[2]+.287))) for p in pts]
            patch(m,"millwood",pts,cols,
                  uv=[(p[2]/1.96,t+(j in (1,2))*r*.93) for j,p in enumerate(pts)])
    m.face("millwood",levels[-1],(*OAK,.68))
    m.face("millwood",list(reversed(levels[0])),(*OILED,.19))


def gate(m,broken=False):
    """Cleft oak gate with drop bar and loop, held open against the wall."""
    old=(.422,.431,.39)
    for j,x in enumerate((0.,GATE)):
        top=(.741 if j==0 else .354) if broken else (1.374 if j==0 else 1.262)
        stave(m,(x,0.,-.46),(x+(-.092 if broken else .012),.016,top),
              base=old if broken else OAK,r=.121 if j==0 else .103,scar=.081 if broken else .035)
        for side in (-1,1):
            fieldstone(m,x,.162*side,-.203,.251,.19,.281,weather=.8)
        if broken:
            for i in range(3):
                y=(i-1)*.034
                m.rod((x-.095,y,top-.076),(x-.107,y+.011,top+m.rng.uniform(.038,.174)),
                      .017,old,"wood",5,.002)
    if broken:
        m.rod((-.067,.062,.27),(-.052,.219,.29),.032,IRON,"metal",9)
        m.rod((-.052,.219,.265),(-.052,.215,.388),.025,IRON,"metal",8)
        return
    for z in (.243,.988):
        m.rod((.05,.27,z-.087),(.05,.27,z+.121),.029,IRON,"metal",10)
        m.beam((.016,.0,z-.075),(.05,.292,z-.075),.039,.042,IRON,"metal")
    with m.frame((.05,.27,0.),159.):
        end=GATE-.186
        for x in (.094,end-.061):
            m.beam((x,0.,.152),(x,0.,1.158),.081,.109,DRIFT,chamfer=.012)
        for i in range(5):
            z=.234+i*.191
            c=m.varied((.624,.519,.366),.21)
            points=[(x*end/4.,.027*sin(.95*x+i),z+.018*sin(.65*x+i)-x*.009) for x in range(5)]
            for a,b in zip(points,points[1:]):
                m.beam((a[0]-.007,*a[1:]),(b[0]+.007,*b[1:]),.041,
                       m.rng.uniform(.063,.092),c,chamfer=.006)
            for x in (.094,end-.061):
                m.rod((x,-.06,z-x*.015),(x,.055,z-x*.015),.013,IRON,"metal",7)
        m.beam((.064,.057,.225),(end-.061,.057,.948),.042,.079,OILED,chamfer=.007)
        for z in (.234,.998):
            m.box("metal",.268,-.056,z,.587,.019,.053,IRON,.003)
            for x in (.12,.45):
                m.rod((x,-.084,z),(x,-.057,z),.014,ZINC,"metal",8)
        # A loop over the free end fits over the latch post when closed.
        loop=[(end-.044+.14*cos(t),.086*sin(t),1.113-.043*sin(t))
              for t in (tau*i/23 for i in range(23))]
        cord(m,loop,.013,colour("947449"),reference=Z,loop=True)
        cord(m,[(end-.071,-.059,1.121),(end-.114,-.143,1.04),(end-.096,-.116,.93),
                (end-.063,-.108,.831)],.012,colour("957f5a"),reference=Y)
    m.rod((GATE-.14,0.,.936),(GATE+.035,0.,.938),.021,IRON,"metal",9)
    m.rod((GATE-.14,0.,.922),(GATE-.139,0.,.998),.017,IRON,"metal",8)


def trough(m,broken=False):
    """Hewn spring trough, its shallow basin darkened below the fill line."""
    rng=m.rng
    for x in (-.663,.651):
        fieldstone(m,x,0.,-.317,.397,.794,.423,weather=.72)
    n=36
    marks=[]
    for i in range(n):
        co,si=cos(tau*i/n),sin(tau*i/n)
        marks.append((co*abs(co)**-.57 if abs(co)>1.e-6 else 0.,
                      si*abs(si)**-.57 if abs(si)>1.e-6 else 0.,
                      rng.uniform(-.008,.012),rng.uniform(-.013,.018)))
    def lip(x):
        return -.216*max(0.,1.-(x+.376)**2*4.6) if broken else 0.
    levels=[]
    for w,d,z,c in ((.94,.294,.063,.22),(.998,.356,.173,.343),(.985,.378,.543,.72),
                    (.954,.354,.572,.811),(.843,.261,.558,.736),(.829,.237,.488,.54),
                    (.802,.219,.235,.181),(.759,.173,.188,.107)):
        points=[]
        for x,y,j,k in marks:
            dropped=lip(x) if y<0. else 0.
            p=(x*(w+j),y*(d+k),z+j+(dropped if z>.341 else 0.))
            points.append((p,(*tint(VEIN,1.+k*3.),c)))
        levels.append(points)
    for a,b in zip(levels,levels[1:]):
        for i in range(n):
            j=(i+1)%n
            for tri in ((a[i],a[j],b[j]),(a[i],b[j],b[i])):
                p,c=zip(*tri)
                triangle(m,p,c,.381)
    for row,sign in ((levels[0],-1),(levels[-1],1)):
        origin=(0.,0.,row[0][0][2])
        for i in range(n):
            p,c=zip(row[i],row[(i+sign)%n],(origin,(*PEAT,.183)))
            triangle(m,p,c,.381)
    if broken:
        for i in range(5):
            fieldstone(m,-.352+i*.166,-.53,-.147,.253,.298,.272,weather=1.)
        return
    # Slightly rippled reflective basin. Each ring eases into a still edge.
    pool=colour("435a56")
    def water(scale,i):
        x,y,_,_=marks[i%n]
        z=.455+.004*sin(18.9*scale+2.7*x)*cos(y*3.-scale)
        return (.838*x*scale,.256*y*scale,z)
    for i in range(n):
        a,b=water(.23,i),water(.23,i+1)
        m.face("metal",[(0.,0.,.454),a,b],pool)
        for s in (.432,.614,.788,1.):
            c,d=water(s,i),water(s,i+1)
            m.face("metal",[a,c,d,b],pool)
            a,b=c,d
    # A slipped wooden plug, secured to its iron eye.
    m.rod((.594,-.401,.238),(.594,-.341,.238),.041,IRON,"metal",11)
    m.rod((.594,-.454,.238),(.594,-.378,.238),.031,OILED,n=12,r2=.024)
    m.rod((.594,-.412,.381),(.594,-.334,.381),.011,ZINC,"metal",8)
    cord(m,[(.593,-.401,.381),(.55,-.422,.34),(.529,-.435,.189),(.56,-.446,.161),
            (.616,-.43,.234)],.0073,colour("8e835d"),reference=Y)
    for x,y in ((-.45,-.08),(-.283,-.132),(.394,.135)):
        with m.frame((x,y,.462),rng.uniform(-46.,53.)):
            c=colour(rng.choice(("968447","755631","976039")))
            m.face("plain",[(-.068,0.,0.),(.009,-.017,.003),(.057,0.,0.)],c)
            m.face("plain",[(-.068,0.,0.),(.057,0.,0.),(.009,.014,.003)],tint(c,.87))


# Horizontal socket separation, full collision on all eleven assemblies.
CATALOG={
    "Fold_Rake":(wall,2687,{}),
    "Fold_Throughs":(wall,7616,{}),
    "Fold_Ridge":(wall,1933,{}),
    "Fold_Creep":(wall,2357,dict(creep=True)),
    "Fold_Heel":(wall,7197,dict(loss="heel")),
    "Fold_Breach":(wall,1576,dict(loss="breach")),
    "Fold_Tumble":(wall,8657,dict(loss="tumble")),
    "Fold_Gate":(gate,6671,{}),
    "Fold_Posts":(gate,9891,dict(broken=True)),
    "Fold_StoneBasin":(trough,6987,{}),
    "Fold_DryBasin":(trough,1381,dict(broken=True)),
}


def recipe(keys=None):
    stock=Design("Folds",876)
    for name in sorted(CATALOG if keys is None else set(keys)):
        make,seed,kwargs=CATALOG[name]
        stock.rng.seed(seed)
        make(stock.mesh(name),**kwargs)
    return stock
