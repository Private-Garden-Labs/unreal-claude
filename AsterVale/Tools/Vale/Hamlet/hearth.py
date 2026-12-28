"""Furnished interiors. All working surfaces keep a clear lane down the middle."""
from math import sin, cos, tau, pi
from Hamlet.joinery import (OAK, OILED, SMOKED, DRIFT, ASH, HAY, STONE, MOSS, LIME, PINE, RUST,
                            INDIGO, IRON, BRASS, INK, PARCHMENT, RED, CREAM, GLAZE, WHITE, tint,
                            add, mul, colour)
from Hamlet import wares, loom, supper, tollhouse, bedside

BLUE = colour("5e757c")
LINEN = colour("ddd6bf")
WOOL = colour("916748")
PLUM = colour("704544")


def jar(m,x,y,z,s=1.,c=GLAZE):
    shapes = (
        [(0,.061),(.013,.066),(.078,.093),(.164,.099),(.206,.071),(.242,.032),(.283,.031),(.291,.039)],
        [(0,.074),(.015,.081),(.067,.119),(.138,.114),(.166,.075),(.203,.072),(.209,.077)],
        [(0,.067),(.012,.068),(.105,.078),(.134,.084),(.142,.088)],
        [(0,.066),(.011,.074),(.102,.102),(.161,.105),(.205,.083),(.219,.086),(.224,.088)])
    form = m.rng.randrange(len(shapes))
    profile = shapes[form]
    m.turned(x,y,z,[(a*s,b*s) for a,b in profile],c,n=18)
    h,r = profile[-1]
    m.rod((x,y,z+h*s),(x,y,z+(h+.002)*s),(r-.009)*s,INK,"plain",16)
    if form in (0,2):
        angle = m.rng.uniform(-50.,50.)
        with m.frame((x,y,z),angle):
            a = .052 if form==0 else .024
            for i in range(9):
                def point(k):
                    return ((a+.081*sin(pi*k/9))*s,0.,h*(.62+.23*cos(pi*k/9))*s)
                m.rod(point(i),point(i+1),.012*s,c,"plain",7)


def candle(m,x,y,z):
    m.rod((x,y,z),(x,y,z+.028),.078,BRASS,"metal",10)
    m.rod((x,y,z+.025),(x,y,z+.132),.026,BRASS,"metal",10)
    m.rod((x,y,z+.119),(x,y,z+.155),.046,BRASS,"metal",10)
    m.rod((x,y,z+.155),(x,y,z+.297),.029,LINEN,"plain",10)
    m.rod((x,y,z+.292),(x+.008,y,z+.353),.012,colour("ffb64b"),"lamp",7,.002)


def open_book(m,x,y,z):
    m.box("plain",x,y,z+.012,.411,.304,.024,PLUM,.005)
    for sign in (-1,1):
        m.box("plain",x+.1*sign,y,z+.036,.193,.275,.032,PARCHMENT,.003)
        for k in range(7):
            m.box("plain",x+.1*sign,y+(k-3)*.03,z+.053,m.rng.uniform(.09,.154),.005,.002,WOOL)


def stool(m,x,y,z,c=OAK):
    m.rod((x,y,z+.409),(x,y,z+.458),.199,c,n=14)
    for k in range(3):
        a,b = cos(tau*k/3),sin(tau*k/3)
        m.rod((x+a*.171,y+b*.171,z),(x+a*.104,y+b*.104,z+.42),.023,OILED,n=7,r2=.033)


def table(m,x,y,z,w=1.88,d=.891,c=OAK):
    for sign in (-1,1):
        for end in (-1,1):
            m.post(x+sign*(w/2-.133),y+end*(d/2-.1),z,z+.759,.081,c=OILED,chamfer=.006)
        m.box("wood",x,y+sign*(d/2-.092),z+.683,w-.183,.061,.118,OAK)
        m.box("wood",x+sign*(w/2-.133),y,z+.259,.071,d-.159,.07,OAK)
    for i in range(4):
        m.box("wood",x,y+(i-1.5)*d/4,z+.785,w,d/4-.002,.063,m.varied(c),.005)
    return z+.817


def hearth(m,h):
    """Smoke shelf and chimney breast at the back wall."""
    with m.frame((h.x-.302,0,.323),90.):
        m.box("rock",0,.381,.066,2.29,1.267,.133,STONE,.023)
        m.box("plain",0,.117,.752,1.38,.14,1.278,INK)
        for sign in (-1,1):
            m.box("stone",sign*.798,.33,.768,.33,.645,1.28,STONE)
            m.box("rock",sign*.798,.343,1.362,.416,.727,.13,ASH,.019)
            m.box("metal",sign*.385,.437,.248,.041,.393,.211,IRON)
        m.box("wood",0,.315,1.5,2.164,.778,.182,SMOKED,.013)
        m.box("wood",0,.362,1.609,2.256,.873,.065,OAK,.009)
        # Taper the whitewashed breast to the shaft behind the roof.
        m.prism("lime",[(-.90,0,1.625),(.90,0,1.625),(.324,0,2.74),(-.324,0,2.74)],
                (0,.629,0),LIME)
        m.box("metal",0,.431,.365,1.175,.468,.052,IRON)
        # A low bed of ash and embers lies inside the grate rather than
        # along its front edge. The emissive shader moves beneath split bark.
        m.box("plain",0,.43,.393,1.016,.402,.022,colour("39322b"))
        for k in range(9):
            x=(k-4)*.123
            m.rod((x,.249,.411),(x,.637,.411),.017,IRON,"metal",7)
            m.rod((x,.631,.391),(x,.657,.511),.012,IRON,"metal",7)
        for k in range(42):
            x=m.rng.uniform(-.476,.456)
            y=m.rng.uniform(.277,.616)
            z=m.rng.uniform(.397,.417)
            size=m.rng.uniform(.021,.055)
            c=m.rng.choice(("ca3614","741705","d04a18","412615","422a1b","ed7732"))
            m.rod((x,y,z),(x+.014,y-.013,z+size*.722),size,colour(c),"ember",6,size*.614)
        for k in range(4):
            y=.314+.139*(k%2)
            z=.475+k*.065
            a=(-.474+.047*k,y,z)
            b=(.429-.029*k,y+.079*cos(k*1.72),z+.036*sin(k*1.339))
            m.rod(a,b,.073,tint(SMOKED,.341),n=10,r2=.065)
            for i in range(3):
                start=m.rng.uniform(-.394,.167)
                end=start+m.rng.uniform(.063,.186)
                lift=m.rng.uniform(-.035,.035)
                def point(x):
                    t=(x-a[0])/(b[0]-a[0])
                    return x,y+(b[1]-y)*t+.069-.006*t,z+(b[2]-z)*t+lift
                m.rod(point(start),point(end),.0042,colour("cc3a0c"),"ember",5,.0021)
        m.rod((-.72,.368,1.226),(.72,.368,1.226),.017,IRON,"metal",7)
        m.rod((.227,.368,.974),(.227,.368,1.235),.012,IRON,"metal",6)
        m.turned(.227,.368,.731,[(0,.119),(.068,.176),(.19,.155),(.233,.108)],IRON,"metal",10)
        candle(m,-.84,.546,1.642)
        jar(m,.729,.473,1.642,.91,RED)
        jar(m,.421,.608,1.642,.58,CREAM)


def cupboard(m,x,y,z,yaw):
    with m.frame((x,y,z),yaw):
        m.box("siding",0,0,.955,1.47,.097,1.91,OAK)
        for side in (-1,1):
            m.post(side*.724,.18,0,1.934,.081,.423,OILED,chamfer=.007)
        m.box("wood",0,.244,1.952,1.657,.535,.081,DRIFT,.007)
        for h in (.151,.761,1.171,1.553):
            m.box("wood",0,.198,h,1.454,.409,.052,OAK)
        for side in (-1,1):
            m.box("boards",side*.342,.41,.437,.652,.044,.53,ASH)
            m.rod((side*.095,.421,.553),(side*.095,.483,.553),.023,BRASS,"metal",9)
        for i in range(5):
            jar(m,-.517+.261*i,.239,.79,m.rng.uniform(.72,1.12),m.rng.choice((RED,CREAM,GLAZE,LINEN)))
        for j in range(3):
            m.rod((-.438+j*.435,.241,1.197),(-.438+j*.435,.241,1.302),.119,LINEN,"plain",12,.171)
        for j in range(8):
            m.box("plain",-.517+j*.075,.218,1.708,.069,.183,m.rng.uniform(.232,.28),m.rng.choice((RED,GLAZE,WOOL,PLUM)))
        jar(m,.297,.264,1.58,.65)
        jar(m,.51,.264,1.58,.82,RED)


def settle(m,x,y,z,c):
    """Narrow box bed, folded patchwork blanket, linen pillow."""
    with m.frame((x,y,z),0):
        m.box("wood",0,0,.384,2.136,1.131,.202,OILED,.014)
        for sign in (-1,1):
            for side in (-1,1):
                m.post(sign*1.03,side*.56,.001,1.078 if sign>0 else .7,.103,c=OAK,chamfer=.008)
            m.box("siding",sign*1.036,0,.578,.085,1.116,.818 if sign>0 else .296,ASH)
        m.box("cloth",0,0,.532,2.01,1.098,.214,LINEN,.063)
        m.box("cloth",.669,0,.69,.416,.819,.142,CREAM,.054)
        m.box("cloth",-.28,0,.659,1.431,1.161,.098,c,.026)
        for side in (-1,1):
            m.box("cloth",-.28,.599*side,.555,1.419,.066,.288,c,.024)
        for i in range(5):
            m.box("cloth",-.85+i*.28,0,.713,.049,1.135,.018,tint(LINEN,.7))
        m.box("cloth",.353,0,.728,.173,1.164,.041,CREAM,.012)


def rug(m,x,y,z,c):
    m.box("cloth",x,y,z+.011,2.567,1.588,.021,c)
    for side in (-1,1):
        for i in range(3):
            m.box("cloth",x+side*(1.145-.042*i),y,z+.022,.026,1.582,.004,CREAM)
            m.box("cloth",x,y+side*(.706-.044*i),z+.022,2.16,.024,.004,CREAM)


def rack(m,x,y,z):
    """Farm rake, short-handled hoe and an ash broom leaning against the wall."""
    for i in range(3):
        xx = x+i*.367
        m.rod((xx,y+.284,z+.046),(xx+.146,y,z+1.79-.09*i),.024,OAK,n=9)
        if i==0:
            m.box("wood",xx,y+.284,z+.146,.485,.057,.063,DRIFT)
            for k in range(9):
                m.rod((xx+(k-4)*.053,y+.336,z),(xx+(k-4)*.053,y+.282,z+.152),.011,OAK,n=6)
        elif i==1:
            m.box("metal",xx+.009,y+.319,z+.083,.152,.093,.139,IRON,.016)
        else:
            m.rod((xx,y+.291,z+.015),(xx+.035,y+.229,z+.38),.162,HAY,n=12,r2=.049)
            m.rod((xx+.025,y+.255,z+.219),(xx+.028,y+.246,z+.248),.105,OILED,n=12)


def spindle(m,x,y,z):
    """A treadle spinning wheel with a bundle of natural wool."""
    m.box("wood",x,y,z+.346,.876,.318,.074,OAK,.012)
    for side in (-1,1):
        m.beam((x+side*.385,y-.184,z),(x+side*.303,y,z+.345),.062,c=OILED)
        m.beam((x+side*.385,y+.184,z),(x+side*.303,y,z+.345),.062,c=OILED)
    for i in range(16):
        a,b = tau*i/16,tau*(i+1)/16
        p = (x+.347*cos(a),y,z+.752+.347*sin(a))
        q = (x+.347*cos(b),y,z+.752+.347*sin(b))
        m.beam(p,q,.049,c=OILED)
        if i%2==0:
            m.rod((x,y,z+.752),p,.013,DRIFT,n=6)
    m.rod((x,y-.151,z+.752),(x,y+.151,z+.752),.059,OAK,n=8)
    m.post(x,y+.096,z+.342,z+.863,.052,c=OILED)
    with m.detail(1424):
        loom.spin(m,x+.458,y+.133,z+.379)


def furnish(m,h):
    hearth(m,h)
    x,y = h.x,h.y
    z = .324
    blanket = {"Farm":BLUE,"Cottage":PLUM,"Keeper":WOOL,"Cabin":BLUE,"Shepherd":RED}[h.key]
    settle(m,x-1.64,-y+1.066,z,blanket)
    with m.frame((x-1.64,-y+1.066,z)):
        bedside.install(m,h.key)
    cupboard(m,x-.445,1.446,z,90)
    w = 1.746 if h.key!="Farm" else 2.409
    table_y = y-1.695
    t = table(m,-.617,table_y,z,w,.918,DRIFT)
    rug(m,-.617,table_y,z,blanket)
    stool(m,-.201,table_y-.786,z)
    stool(m,-1.126,table_y+.791,z)
    if h.key in ("Farm","Cottage"):
        farm=h.key=="Farm"
        with m.frame((-.617,table_y,t)), m.detail(1349 if farm else 989,legacy_draws=12 if farm else 14):
            supper.table(m,farm)
        spindle(m,-x+.837,-y+1.147,z)
        wares.basket(m,-x+1.594,-y+1.428,z)
    else:
        if h.key=="Keeper":
            with m.detail(1781):
                with m.frame((-.617,table_y,t)):
                    tollhouse.desk(m)
                with m.frame((0.,-y+.291,z)):
                    tollhouse.rack(m)
        else:
            open_book(m,-.628,table_y,t)
            jar(m,-.109,table_y+.177,t,.951,BLUE)
            candle(m,-1.174,table_y-.203,t)
        m.place("Barrel",(-x+.926,-y+1.051,z))
        m.place("Barrel",(-x+1.531,-y+.94,z))
    if h.key=="Farm":
        with m.detail(3323):
            loom.workshop(m,h,z)
        for i in range(3):
            wares.sack(m,.7+i*.504,y-.816,z,.967+i*.093,stitch=BLUE,compact=True)
        with m.frame((-x,0,0),90):
            rack(m,-4.432,.263,.015)
    if h.key=="Keeper":
        with m.frame((-x,0,0),90):
            with m.frame((-2.079,.674,.324)):
                wares.settle(m)
            wares.basket(m,2.172,.597,.324,.91)
