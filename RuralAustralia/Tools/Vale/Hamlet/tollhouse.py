"""Nell's flood survey and the sounding tools she brought home.

The survey is an old hand trace of the Aster at its normal stage. Keep it
independent of transient water exports so a new flood or terrain survey
doesn't redraw the chart. The points are x, y and channel half-width in m.
"""
from math import cos, sin, tau, pi
from Hamlet.joinery import (X, OAK, OILED, DRIFT, SMOKED, ASH, BRASS, IRON, INK, PARCHMENT,
                            CREAM, RED, add, sub, mul, unit, colour, tint)
from Hamlet import supper
from Hamlet.handwork import cord, patch

ASTER = ((91.8,-10.4,4.7),(82.7,-3.5,6.5),(71.6,.4,7.3),(66.,1.1,7.4),
         (55.4,0.,6.7),(39.,-.6,6.2),(28.,-.7,7.4),(16.7,-4.4,8.2),(5.3,-7.8,8.),
         (-.3,-8.6,7.5),(-11.9,-6.9,6.8),(-22.8,-4.1,5.7),(-27.9,-4.,5.2),
         (-38.4,-6.7,6.7),(-48.7,-13.,6.9),(-59.8,-16.5,7.4),(-65.4,-16.5,7.8),
         (-75.5,-11.5,6.6),(-82.8,-2.4,6.1),(-89.7,6.6,7.))
BELL = (38.,-.6)
FORD = (-27.,-4.)
LINE = colour("715043")
BLUE = colour("405767")
WATER = colour("769996")
CARMINE = colour("9c3930")
WAX = colour("812122")


def page(p,z=.0086):
    """The long edge of the survey points north at a scale of 1 in 220."""
    return p[0]/220.,-p[1]/220.,z


def stroke(m,p,q,w,c):
    x,y,z=unit(sub(q,p))
    d=mul((-y,x,0.),w/2.)
    m.face("plain",[sub(p,d),sub(q,d),add(q,d),add(p,d)],c)


# Nell's short labels use a few pen strokes at the scale of the survey.
# The reader sits on the -Y side. On that side of a UE table, right is -X.
INK_STROKES={
    "A":"00 38 60/13 53", "B":"00 08 48 67 65 44 04/44 63 61 40 00",
    "D":"00 08 38 66 62 30 00", "E":"68 08 00 60/04 44", "F":"68 08 00/04 44",
    "L":"08 00 60", "N":"00 08 60 68", "O":"10 01 07 18 58 67 61 50 10",
    "R":"00 08 58 67 65 54 04/34 60", "S":"67 48 18 07 05 54 63 61 50 10 01",
    "T":"08 68/38 30",
}


def letters(m,caption,x,y,h,c=LINE,z=.0127):
    for i,letter in enumerate(caption):
        def p(code):
            a,b=int(code[0]),int(code[1])
            return x-h*(1.027*i+.119*a+.005*b),y+h*(b*.125+.033*sin(i*1.94)),z+.00006*i
        for line in INK_STROKES[letter].split("/"):
            pts=[p(code) for code in line.split()]
            for a,b in zip(pts,pts[1:]):
                stroke(m,a,b,h*.084,c)


def sheet(m):
    # Worn edges, a shallow fold and irregular patches of linen rag paper.
    m.box("plain",0.,0.,.0086,.901,.604,.0012,LINE)
    xs=(-.45,-.432,-.401,-.278,-.126,-.009,0.,.012,.116,.274,.397,.431,.45)
    ys=(-.301,-.278,-.209,-.064,.028,.098,.177,.275,.301)
    def p(i,j):
        x,y=xs[i],ys[j]
        return x,y,.00987+.00032*sin(2.71*i+3.1*j)+(.00042 if x==0. else 0.)
    def pigment(i,j):
        edge=min(i,j,len(xs)-1-i,len(ys)-1-j)
        wear=.584 if edge==0 else .827 if edge==1 else 1.
        wear*=.794 if not xs[i] else 1.
        return tint(PARCHMENT,wear*(1.011+.123*sin(i*.735+j*1.417)))
    for i in range(len(xs)-1):
        for j in range(len(ys)-1):
            ids=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
            patch(m,"lime",[p(*v) for v in ids],[pigment(*v) for v in ids],
                  uv=[(xs[u]+.5,ys[v]+.5) for u,v in ids])


def chart(m,reach=ASTER):
    # A leather drawing board faced with two rag papers.
    m.box("wood",0.,0.,.004,.943,.641,.008,OILED,.003)
    sheet(m)
    letters(m,"ASTER",.115,.186,.035)
    stroke(m,(.13,.174,.0118),(-.072,.174,.0118),.002,LINE)
    letters(m,"BELL",.304,.058,.022)
    letters(m,"FORD",-.159,.08,.022)
    letters(m,"NR",.31,-.23,.032,BLUE)
    for sign in (-1,1):
        m.box("plain",.429*sign,0.,.0105,.003,.559,.0008,LINE)
        m.box("plain",0.,.279*sign,.0105,.86,.003,.0008,LINE)
        for k in range(-10,11):
            a=.429*k/11.
            stroke(m,(a,.279*sign,.011),(a,(.269 if k%2 else .259)*sign,.011),.0014,LINE)
    for (x,y,w),(u,v,t) in zip(reach,reach[1:]):
        p,q=page((x,y),.011),page((u,v),.011)
        m.face("plain",[add(p,(0,w/220.,0)),add(q,(0,t/220.,0)),
                        sub(q,(0,t/220.,0)),sub(p,(0,w/220.,0))],m.varied(WATER,.047))
        for sign in (-1,1):
            stroke(m,page((x,y+sign*w),.0114),page((u,v+sign*t),.0114),.0025,BLUE)
            stroke(m,page((x,y+sign*(w+2.6)),.0114),page((u,v+sign*(t+2.6)),.0114),.0011,LINE)
    for route in ([(-17,-48),(-17,-34),(11,-34),(26,-34),(38,-17),BELL,(38,22),(42,30)],
                  [(-17,-34),(-27,-32),FORD,(-27,5),(-13,10),(12,8),(28,10),(48,12.5)]):
        for p,q in zip(route,route[1:]):
            stroke(m,page(p,.0119),page(q,.0119),.0043,CARMINE)
    for x,y in ((55.,12.45),(65.,27.),(28.,25.),(47.,31.),(-17.,-48.),(-30.,-48.),(58.,39.)):
        p=page((x,y),.0123)
        m.box("plain",*p,.021,.027,.0009,LINE)
    for x,y in (BELL,FORD):
        for sign in (-1,1):
            stroke(m,page((x+1.6*sign,y-8.6),.0122),page((x+1.6*sign,y+8.6),.0122),.003,INK)
    # A wind rose and a chequered survey scale, both still legible from a seat.
    cx,cy=.321,.173
    for i in range(16):
        a,b=i*tau/16.,(i+1)*tau/16.
        def point(r,t):
            return cx+r*cos(t),cy+r*sin(t),.0111
        stroke(m,point(.061,a),point(.061,b),.0018,LINE)
        if i%2==0:
            end=point(.081 if i%4==0 else .053,a)
            m.face("plain",[(cx,cy,.0114),end,point(.017,b)],INK)
            m.face("plain",[(cx,cy,.0114),point(.017,2*a-b),end],CARMINE)
    for i in range(10):
        m.box("plain",-.371+i*.021,-.231,.011,.021,.009,.001,LINE if i%2 else PARCHMENT)
    # Short rows of hachures follow the slope down toward the river.
    for j in range(3):
        for i in range(15):
            x=-.394+i*.015
            y=.189+.028*j+.029*sin(x*17.)
            stroke(m,(x,y,.0115),(x+.01,y-.019+.005*cos(35*x),.0115),.0021,LINE)


def dividers(m):
    """The two sharpened feet measure the distance between the ford and Bell Bridge."""
    pivot=(.047,-.166,.037)
    for p in (BELL,FORD):
        tip=page(p,.013)
        axis=sub(tip,pivot)
        ferrule=add(pivot,mul(axis,.76))
        m.beam(pivot,ferrule,.014,.012,BRASS,"metal",.002)
        m.rod(ferrule,tip,.008,IRON,"metal",7,.001)
        m.rod(add(pivot,mul(axis,.726)),ferrule,.011,BRASS,"metal",8)
    m.rod((pivot[0],pivot[1],.011),(pivot[0],pivot[1],.056),.022,BRASS,"metal",16)
    m.rod((pivot[0],pivot[1],.055),(pivot[0],pivot[1],.06),.012,IRON,"metal",10)
    m.box("metal",pivot[0],pivot[1],.06,.02,.004,.002,BRASS)


def ink(m):
    supper.pot(m,[(0.,.044),(.014,.059),(.07,.053),(.084,.023),(.11,.022),
                  (.114,.026),(.123,.025),(.122,.017),(.03,.017)],
               [BLUE,BLUE,BLUE,BLUE,BRASS,BRASS,BRASS,INK],14)
    # Loose feather with several nicks along the outer vane.
    a,b=(-.012,0.,.076),(.124,.075,.435)
    m.rod(a,b,.0048,CREAM,"plain",6,.0012)
    for sign in (-1,1):
        for i in range(16):
            if (i,sign) in ((3,-1),(7,1),(10,1)):
                continue
            def vane(k):
                t=k/16.
                start=add(a,mul(sub(b,a),.406+t*.533))
                w=.034*sin(.11+pi*t*.896)**.65
                end=add(start,(w*sign*.844+.009,-w*sign*.767+.006,.021-.008*sign))
                return start,end
            p,q=vane(i)
            r,s=vane(i+1)
            for path in ([p,q,s],[p,s,r],[s,q,p],[r,s,p]):
                m.face("lime",path,tint(CREAM,.913 if sign==1 else .668))


def letter(m):
    m.box("lime",0.,0.,.007,.214,.164,.014,CREAM,.003)
    m.face("lime",[(-.104,.081,.015),(0.,-.015,.017),(.104,.081,.015)],supper.CHALK)
    for side in (-1,1):
        stroke(m,(.105*side,-.08,.0152),(0.,.018,.0152),.0014,LINE)
    for i in range(3):
        m.rod((0.,0.,.015),(.003*cos(i*2.08),.004*sin(i*2.08),.021+i*.0008),
              .024,tint(WAX,1.+.092*i),"plain",9,.021)
    m.rod((0.,0.,.022),(0.,0.,.024),.017,tint(WAX,.682),"plain",9)
    for i in range(3):
        a=i*tau/3.
        stroke(m,(0.,0.,.0248),(.014*cos(a),.014*sin(a),.0248),.004,CARMINE)


def desk(m):
    with m.frame((-.014,.01,0.),-4.1):
        chart(m)
        dividers(m)
    with m.frame((-.682,.126,0.)):
        supper.candle(m)
    with m.frame((-.669,-.186,0.),18.7):
        letter(m)
    with m.frame((.596,-.238,0.)):
        ink(m)
    # A just-unrolled chart weighted down by a compass case and the next survey.
    with m.frame((.639,.147,0.),-11.):
        m.rod((0.,-.238,.054),(0.,.231,.054),.054,CREAM,"lime",24,smooth=True)
        m.rod((0.,-.238,.054),(0.,-.24,.054),.039,LINE,"plain",14)
        m.rod((0.,-.24,.054),(0.,-.242,.054),.035,PARCHMENT,"plain",14)
        m.rod((0.,-.242,.054),(0.,-.243,.054),.021,INK,"plain",14)
        for sign in (-1,1):
            y=sign*.131
            m.rod((0.,y-.013,.054),(0.,y+.013,.054),.055,RED,"cloth",14)
            m.rod((0.,y,.104),(.054,y+.016,.114),.004,RED,"cloth",5)
    # A pocket compass with its red point facing north on the actual plan.
    center=(-.362,.221,.011)
    with m.frame(center):
        m.rod((0.,0.,0.),(0.,0.,.036),.068,BRASS,"metal",26,smooth=True)
        m.rod((0.,0.,.036),(0.,0.,.038),.058,BLUE,"plain",24)
        for i in range(24):
            a=tau*i/24.
            r=.043 if i%3==0 else .048
            stroke(m,(r*cos(a),r*sin(a),.039),(.055*cos(a),.055*sin(a),.039),.0025,CREAM)
        for sign in (-1,1):
            # Undo the local map's small turn relative to the table.
            with m.frame((0.,0.,.04),-4.1):
                m.face("lime",[(0.,-.009*sign,0.),(.043*sign,0.,.003),(0.,.009*sign,0.)],
                       CARMINE if sign>0 else supper.CHALK)
        m.rod((0.,0.,.04),(0.,0.,.046),.009,BRASS,"metal",9)


def rack(m):
    """Sounding line, spindle, lead and a spare painted staff hung clear to dry."""
    for x in (-.747,.747):
        m.post(x,.055,.381,1.932,.08,.063,OILED,chamfer=.005)
    for i,h in enumerate((.516,1.674,1.841)):
        m.box("wood",0.,.06,h,1.714,.053,.143,DRIFT if i else OILED,.006)
        for x in (-.747,.747):
            m.rod((x,.081,h),(x,.111,h),.013,IRON,"metal",8)
    for x in (-.59,-.342,.038,.388,.614):
        m.rod((x,.051,1.721),(x,.221,1.754),.015,OAK,n=8,r2=.021)
    # Painted decimetres and subdivisions. The eye locates over the left peg.
    x=-.59
    m.box("wood",x,.132,.949,.141,.064,1.728,ASH,.006)
    for i in range(16):
        z=.121+i*.096
        m.box("plain",x,.166,z+.047,.121,.005,.094,RED if i%2 else supper.CHALK)
        for k in range(5):
            wide=.062 if k==0 else .036
            m.box("plain",x-.06+wide/2.,.169,z+.0192*k+.003,wide,.001,.005,
                  supper.CHALK if i%2 else INK)
        if i%5==4:
            m.box("metal",x+.032,.17,z+.048,.023,.005,.023,BRASS)
    m.box("metal",x,.134,.119,.149,.076,.073,BRASS,.004)
    # Heavy lead weight suspended from a coil over two pegs.
    for k in range(8):
        def loop(i):
            a=i*tau/26.
            r=.216+.011*sin(k)+.007*cos(a*3.1+k*.59)
            return (-.151+r*cos(a)+.01*sin(k),
                    .114+.013*k+.007*sin(a*5.+k*.416),
                    1.359+(.403+.026*cos(k))*sin(a)+.066*cos(a)**2)
        cord(m,[loop(i) for i in range(26)],.0067,
             m.varied(colour("9c794f"),.269),sides=5,loop=True)
    for k in range(5):
        def lashing(i):
            a=i*tau/14.
            return -.151+.0115*(k-2),.159+.064*cos(a),.958+.048*sin(a)
        cord(m,[lashing(i) for i in range(14)],.0059,tint(RED,.58),
             reference=X,sides=4,loop=True)
    m.rod((-.15,.201,.949),(-.222,.144,1.123),.005,OILED,"cloth",6)
    m.rod((-.222,.144,1.123),(-.221,.177,.801),.005,OAK,"cloth",6)
    m.turned(-.221,.177,.545,[(0.,.044),(.114,.042),(.21,.027),(.242,.013),(.26,.021)],IRON,"metal",10)
    for i in range(3):
        z=.63+.062*i
        m.rod((-.221,.177,z),(-.221,.177,z+.013),.045-i*.006,BRASS,"metal",10)
    # A hand reel, with a folded length of tarred line along the spindle.
    for x in (.384,.624):
        m.post(x,.157,.92,1.776,.044,.052,OAK,chamfer=.005)
    for z in (.977,1.362,1.697):
        m.rod((.322,.157,z),(.68,.157,z),.023,OILED,n=8)
    m.rod((.421,.157,1.362),(.585,.157,1.362),.091,tint(OAK,.61),"cloth",14)
    for k in range(14):
        x=.425+.0116*k
        m.rod((x,.157,1.362),(x+.007,.157,1.362),.096,m.varied(SMOKED,.2),"cloth",14,caps=False)
    for x in (.42,.586):
        m.rod((x-.013,.157,1.362),(x+.013,.157,1.362),.123,ASH,n=12)
        m.rod((x,.157,1.362),(x,.168,.833),.004,tint(OILED,.73),"cloth",6)
        m.turned(x,.168,.737,[(0.,.019),(.046,.032),(.084,.019),(.118,.008)],RED,"plain",9)
