"""Threshing, trading and milling furniture for a settled valley.

One mesh per assembly, with shared weathered materials and real parts.
Loose blue sacks are flattened empties. Only the regional economy owns
the counted sacks on the two skids.
"""
from math import cos, sin, pi, tau

from Hamlet import commons, millwright, moorings, wares
from Hamlet.joinery import (ASH, OAK, OILED, SMOKED, DRIFT, IRON, BRASS, CREAM, RED,
                            STONE, HAY, add, colour, mix, tint)

LINE, INDIGO, MADDER, DUSK, FLAX, DARK = map(colour,("947a53","42596b","934a33","766f61","c4af88","463825"))
LEATHER, BRONZE, GRAIN, LINEN, HEMP = map(colour,("5c4130","956d45","c49851","b7ae94","766248"))


def line(m,curve,r=.008,c=LINE,n=5):
    moorings.fairlead(m,curve,r,c,mat="cloth",sides=n)


def double(m,pts,c,uv=None):
    m.face("cloth",pts,c,uv)
    m.face("cloth",list(reversed(pts)),tint(c,.73),None if uv is None else list(reversed(uv)))


def empty_sack(m,w=.62,drop=.309,shade=LINEN,stripe=INDIGO):
    """Fold a creased sack over a rail at local Z=0, with its worn end at +Y."""
    def point(u,v):
        fold=min(1.,max(0.,(v-.276)*3.3))
        x=w*(u-.5)+.011*sin(9.*v+13.*u)
        y=-.157+.153*min(1.,v*3.06)+.071*sin(fold*pi*.5)+.011*sin(22.*u+3.*v)
        z=-drop*max(0.,(v-.429)/.571)+.037*cos(fold*pi*.5)
        z+=.018*cos(u*21.05+v*.93)+.004*sin(39.*u)
        y+=.029*v*sin(u*13.+v*2.)
        return x,y,z
    for i in range(22):
        for j in range(11):
            a=[(k/22,h/11) for k,h in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
            c=stripe if (i in (2,18) or j in (8,)) else shade
            c=tint(c,.72 if i in (0,21) or j in (0,10) else .884+.103*sin(i*1.14+j*.16))
            double(m,[point(*p) for p in a],c,a)
    for u in (0.,1.):
        line(m,[point(u,j/11) for j in range(12)],.0043,DUSK)


def cart(m):
    """Two tapered elm wheels with steel tyres, strapped shafts and stacked empties."""
    radius=.546
    m.rod((0,-.911,radius),(0,.911,radius),.045,IRON,"metal",10)
    with m.frame((0.,0.,radius)):
        for side in (-1,1):
            y=.737*side
            millwright.felloe(m,.498,.078,y,.066,DRIFT,n=26)
            millwright.felloe(m,.539,.018,y,.074,IRON,"metal",n=26)
            m.rod((0,y-.139,0),(0,y+.139,0),.099,OILED,n=14)
            m.rod((0,y+.105*side,0),(0,y+.139*side,0),.106,IRON,"metal",14)
            m.rod((0,y+.139*side,0),(0,y+.167*side,0),.071,BRONZE,"metal",6)
            for i in range(12):
                a=tau*i/12+.198
                p=millwright.radial(.071,a,y)
                q=millwright.radial(.501,a,y)
                m.rod(p,q,.029,m.varied(OAK),"wood",7,.021)
                if i%2==0:
                    m.rod(q,add(q,(0.,side*.047,0.)),.015,IRON,"metal",6)
    for side in (-1,1):
        m.beam((-.941,.433*side,.603),(.918,.433*side,.603),.091,.102,
               m.varied(OILED),chamfer=.009)
        # A long leather pulling loop hangs slack over each planed hand grip.
        root=(-.736,.433*side,.596)
        tip=(-2.139,.487*side,.732)
        m.beam(root,tip,.074,.072,DRIFT,chamfer=.013)
        handle=add(tip,(-.278,.012*side,.028))
        m.rod(tip,handle,.037,OAK,n=9,r2=.029)
        for t in (.076,.871):
            p=mix(tip,handle,t)
            m.rod(p,add(p,(-.023,0,.002)),.041,IRON,"metal",9)
        def strap(u):
            x=-1.876-.416*u
            y=(.492+.024*cos(u*pi))*side
            z=.719+.039*u-.386*sin(pi*u)
            return x,y,z
        for i in range(14):
            a,b=strap(i/14),strap((i+1)/14)
            m.beam(a,b,.038,.009,LEATHER,"cloth")
        for u in (0.,1.):
            a=strap(u)
            m.rod(add(a,(0.,-.042,0.)),add(a,(0.,.042,0.)),.014,BRONZE,"metal",7)
        m.post(.811,.44*side,-.083,.637,.067,c=OAK,chamfer=.007)
        m.beam((.808,.44*side,.196),(.509,.44*side,.587),.062,c=OILED)
    for i in range(8):
        m.box("boards",0,(i-3.5)*.136,.688,1.891,.132,.066,m.varied(ASH),.005)
    for side in (-1,1):
        for x in (-.856,.046,.846):
            m.beam((x,.524*side,.58),(x,.626*side,1.257),.068,.064,OILED,chamfer=.007)
            for j in range(3):
                y=side*(.586+j*.023)
                z=.792+.155*j
                m.rod((x,y,z),(x,y+.035*side,z),.012,IRON,"metal",6)
        for j in range(3):
            y=side*(.524+.023*j)
            z=.792+.155*j
            m.box("wood",0,y,z,1.889,.043,.126,m.varied(DRIFT,.25),.004)
            if side==1 or j==0:
                m.box("wood",side*.893,0,z,.041,1.042+.044*j,.126,m.varied(OAK),.005)
        m.box("wood",0,.613*side,1.199,1.923,.083,.061,m.varied(OILED),.007)
    with m.frame((.514,-.012,.721),-7.):
        commons.crate(m,0,0,0,.593,.729,.473)
    with m.frame((.423,.622,1.241),2.):
        empty_sack(m,.557,.339,LINEN,INDIGO)
    with m.frame((-.498,-.638,1.242),179.):
        empty_sack(m,.521,.26,INDIGO,FLAX)
    # Canvas-covered flax bales, distinct from the loose grain on the skids.
    for i in range(3):
        y=(i-1)*.321
        m.rod((-.809,y,.872),(.082,y,.872),.149,m.varied(DUSK),"cloth",16,.156)
        for x in (-.654,-.137):
            m.rod((x,y,.872),(x+.034,y,.872),.161,LINE,"cloth",16,caps=False)
    m.rod((-.713,.048,1.138),(.213,.048,1.138),.128,INDIGO,"cloth",15)
    for x in (-.593,.067):
        m.rod((x,.048,1.138),(x+.073,.048,1.138),.133,LINEN,"cloth",15,caps=False)
    for side in (-1,1):
        points=[(-.54,.588*side,1.217),(-.425,.316*side,1.097),(-.282,.154*side,1.23),
                (-.27,.052*side,1.275),(-.268,0.,1.277)]
        line(m,points,.011,HEMP)


def gate(m):
    """Open leaf measured from the first jamb of crossings.boundary."""
    span=2.394
    for x in (.141,span-.049):
        m.post(x,0.,.176,1.169,.101,.082,m.varied(OILED),chamfer=.009)
    for j in range(5):
        z=.242+.198*j
        m.box("wood",span*.5+.043,0.,z,span-.045,.057,.086,
              m.varied(DRIFT,.24),.006)
    m.beam((.145,.048,.22),(span-.105,.048,1.06),.039,.094,ASH,chamfer=.005)
    m.beam((.139,-.043,.239),(span-.11,-.043,1.051),.037,.083,OAK)
    for z in (.243,1.034):
        m.rod((0,0,z-.103),(0,0,z+.102),.042,IRON,"metal",11)
        m.box("metal",.217,.047,z,.481,.024,.059,IRON,.004)
        for x in (.108,.286,.406,span-.048):
            m.rod((x,-.06,z),(x,.071,z),.014,BRONZE,"metal",7)
        # Bent straps fastened to the existing fixed rail post.
        m.beam((0.,0.,z),(-.047,.113,z),.035,.037,IRON,"metal")
    m.rod((span-.098,-.098,1.026),(span+.122,-.098,1.026),.019,IRON,"metal",8)
    m.box("metal",span-.055,-.065,1.038,.052,.082,.084,IRON,.007)
    line(m,[(span-.048+.055*sin(pi*i/8),-.066,1.072-.313*i/8.) for i in range(9)],.012)


def implements(m):
    """A portable timber rack holding a hickory rake and two bean hurdles."""
    for side in (-1,1):
        x=.689*side
        for edge in (-1,1):
            m.beam((x,.284*edge,-.098),(x,0.,1.286),.063,.093,m.varied(DRIFT),chamfer=.007)
        m.beam((x,-.242,.209),(x,.242,.209),.073,c=OAK)
        m.rod((x,-.086,1.147),(x,.084,1.147),.026,IRON,"metal",7)
    for x in (-.606,.606):
        m.beam((x,0.,.782),(x*.495,0.,1.186),.061,c=OAK)
    m.rod((-.812,0.,1.141),(.812,0.,1.141),.059,OILED,n=10)
    m.beam((-.721,.17,.377),(.721,.17,.377),.075,c=OILED)
    for x in (-.49,-.26,.431):
        m.rod((x+.139,.319,-.032),(x,.012,1.796),.028,ASH,n=9,r2=.021)
        m.rod((x-.027,.02,1.679),(x+.012,.011,1.708),.032,OILED,n=9)
    for x in (-.49,-.26):
        line(m,[(x-.051,.067,1.128),(x,.098,1.167),(x+.041,.055,1.185),
                (x+.08,-.075,1.116)],.011)
    m.beam((.033,.001,1.769),(.829,.001,1.769),.076,.064,OAK,chamfer=.004)
    for i in range(12):
        x=.063+i*.067
        m.rod((x,0.,1.772),(x,.17,1.699),.013,OILED,"wood",6,.009)
    with m.frame((.068,.037,1.193),2.):
        empty_sack(m,.318,.491,INDIGO,FLAX)


def weighhouse(m):
    """A portable grain measure facing -Y. The linen is pegged at the corners."""
    for side in (-1,1):
        for end in (-1,1):
            x,y=1.255*side,.603*end
            top=2.31+.246*end
            m.post(x,y,-.149,top+.087,.09,c=m.varied(DRIFT),chamfer=.009)
            m.box("rock",x,y,.097,.241,.247,.257,m.varied(STONE),.017)
            m.beam((x,y,top-.539),(.868*side,y,top-.122),.059,.063,OAK)
            m.rod((x,y,top+.04),(x,y,top+.109),.061,IRON,"metal",9)
            # Crossed bindings on the four ridge ends.
            for j in range(3):
                u=side*(1.164-.017*j)
                line(m,[(u,y+.074*cos(pi*i/6),top+.074*sin(pi*i/6)) for i in range(13)],
                     .010,LINE,5)
        m.rod((-1.352,.602*side,2.31+.246*side),(1.352,.602*side,2.31+.246*side),
              .058,OILED,n=11)
        m.beam((1.255*side,-.685,2.031),(1.255*side,.687,2.599),.077,.089,OAK)
    def canopy(u,v):
        x=(u-.5)*2.877
        y=-.806+1.551*v
        z=2.078+.573*v-.09*sin(v*pi)-.068*sin(u*pi)
        z+=.018*sin(u*37.*pi+.447*v)+.019*sin(u*17.31+v*1.41)
        return x,y,z
    for i in range(44):
        u=(i+.5)/44.
        tinting=MADDER if i%11 in (3,5) else FLAX
        for j in range(8):
            uv=[(x/44.,y/8.) for x,y in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
            tone=tint(tinting,.703 if j in (0,7) else .879+.093*cos(u*18*pi))
            double(m,[canopy(x,y) for x,y in uv],tone,uv)
        def hem(k):
            x,y,z=canopy(k/44,0.)
            return x,y-.012,z-.092-.102*abs(sin(k*pi/11.))
        double(m,[canopy(i/44,0),canopy((i+1)/44,0),hem(i+1),hem(i)],tinting)
        line(m,[hem(i),hem(i+1)],.009,HEMP)
    # A pegged counter with shelf, brass set weights and sack measures.
    for side in (-1,1):
        x=.849*side
        for j in (-1,1):
            m.beam((x,-.189+.421*j,-.08),(x,-.189+.218*j,.883),.073,c=OILED,chamfer=.006)
        m.beam((x,-.587,.269),(x,.213,.269),.068,c=OAK)
        m.beam((x,-.189,.416),(x*.56,-.189,.832),.059,c=DRIFT)
    m.box("boards",0,-.209,.337,1.825,.517,.072,m.varied(ASH),.004)
    for i in range(5):
        m.box("wood",0,-.581+.179*i,.856,2.133,.176,.066,m.varied(OAK),.009)
    with m.frame((-.443,-.247,.889),90.):
        commons.balance(m,0.,0.,0.)
        # A few brass measures have literally been placed in the pan.
        for off in (-.039,.039):
            m.turned(off,.29,.154,[(.001,.038),(.047,.031),(.058,.041)],BRONZE,"metal",9)
    for i in range(5):
        x=.217+.132*i
        r=.031+.006*i
        m.turned(x,-.499,.891,[(0.,r),(.047+i*.014,r*.946),
                 (.068+i*.014,.017),(.105+i*.014,.023)],m.varied(BRONZE),"metal",12)
    m.box("wood",.48,-.192,.917,.621,.321,.056,OILED,.004)
    m.box("plain",.48,-.192,.951,.515,.257,.012,DUSK,.002)
    for i in range(4):
        for j in range(3):
            m.rod((.289+.102*i+.02*j,-.222,.959),(.309+.102*i+.02*j,-.161,.959),
                  .003,LINEN,"cloth",5)
    with m.frame((.356,-.224,.373),-4.):
        commons.crate(m,0.,0.,0.,.628,.448,.392)
    with m.frame((-.453,-.381,.377),-88.):
        for i in range(3):
            m.rod((-.298,0.,.07+.117*i),(.161,0.,.071+.117*i),.071,
                  (HEMP,FLAX,INDIGO)[i],"cloth",11,.061)
    # A rolled back canvas still hangs from the east post.
    for j in range(7):
        x=1.26+.021*sin(j*1.41)
        m.rod((x,-.452,2.067+.02*j),(x,.54,2.47+.019*j),.051,
              (DUSK,MADDER,FLAX)[j%3],"cloth",9,caps=j%3==0)


def seatwall(m):
    """Flat fieldstone seat with irregular broken sides and dark, buried foot."""
    for j in range(4):
        count=9-j%2
        lengths=[m.rng.uniform(.177,.421) for _ in range(count)]
        start=-1.164
        for length in lengths:
            width=length/sum(lengths)*2.328
            x=start+.5*width
            h=(.292,.144,.142,.118)[j]-.004
            level=(-.113,.104,.246,.375)[j]
            spread=.532-.029*j if j<3 else .561
            with m.frame((x,m.rng.uniform(-.022,.022),level),m.rng.uniform(-3.,3.)):
                edge=min(width*.164,.038)
                d=spread/2+m.rng.uniform(-.011,.019)
                w=width*.499
                profile=[(-w+edge,-d), (w-edge,-d),(w,-d+edge),(w,d-edge),
                         (w-edge,d),(-w+edge,d),(-w,d-edge),(-w,-d+edge)]
                tone=m.varied(tint(STONE,[.57,.79,.957,1.16][j]),.193)
                c=(*tone,(.047,.182,.437,.741)[j])
                m.prism("gneiss",[(a,b,-h*.5) for a,b in profile],(0.,0.,h),c)
            start+=width
    m.box("rock",0,0,.0334,2.261,.392,.697,tint(STONE,.579))
    # Two seat battens with forged pegs. The end block stays free for a pail.
    for y in (-.095,.095):
        m.box("wood",-.186,y,.471,1.915,.179,.077,m.varied(DRIFT,.22),.008)
        for x in (-1.,.685):
            m.rod((x,y,.501),(x,y,.516),.012,IRON,"metal",6)
    commons.pail(m,.927,-.015,.437)


def process(m):
    """A bench of sieves, a millwright's plumb line and a drying pair of sacks."""
    for side in (-1,1):
        x=.672*side
        for end in (-1,1):
            m.post(x,.233*end,-.113,.714,.078,c=m.varied(OAK),chamfer=.009)
        m.beam((x,-.275,.221),(x,.275,.221),.067,c=OILED)
        m.beam((x,-.212,.592),(.379*side,-.212,.688),.053,c=OAK)
    for i in range(5):
        m.box("boards",0,(i-2)*.138,.719,1.552,.133,.067,m.varied(DRIFT),.006)
    m.box("wood",0,0,.281,1.44,.449,.076,OILED)
    with m.frame((-.341,0.,.319),7.):
        commons.crate(m,0.,0.,0.,.398,.358,.291)
    for i in range(3):
        x,y,z=-.359,0.,.753+.117*i
        m.rod((x,y,z),(x,y,z+.013),.226,DUSK,"cloth",22)
        for j in range(22):
            p=lambda k:(x+.215*sin(k*tau/22.),y+.215*cos(k*tau/22.),z+.056)
            m.beam(p(j),p(j+1),.023,.113,m.varied(ASH))
        for band in (.041,.092):
            m.rod((x,y,z+band),(x,y,z+.012+band),.231,IRON,"metal",22,caps=False)
    m.rod((-.359,0.,1.029),(-.359,0.,1.048),.198,GRAIN,"cloth",20)
    for n in range(74):
        a=n*2.39
        p=(-.359+.0197*n**.5*cos(a),.0197*n**.5*sin(a),1.051)
        q=add(p,(.019*sin(a*.9),.012*cos(a*.9),.002))
        m.rod(p,q,.005,m.varied(GRAIN,.24),"cloth",4)
    for x in (-.687,.694):
        m.post(x,-.246,.683,1.785,.073,c=OILED,chamfer=.006)
    m.beam((-.735,-.246,1.749),(.744,-.246,1.749),.067,c=OAK)
    for x,shade in ((-.341,DUSK),(.187,INDIGO)):
        with m.frame((x,-.252,1.784),0.):
            empty_sack(m,.42,.481,shade,FLAX)
    line(m,[(.564,-.245,1.741),(.564,-.244,1.073)],.006)
    m.turned(.564,-.244,.947,[(0.,.003),(.083,.041),(.13,.006)],BRONZE,"metal",11)
    commons.pail(m,.275,.117,.752)


def freight(m):
    """Waiting crates and a small salt cask under ragged drying cloth."""
    with m.frame((.312,-.033,-.006),.58):
        wares.cask(m,s=.981,c=DRIFT)
    with m.frame((-.259,-.044,-.024),-9.):
        commons.crate(m,0.,0.,0.,.461,.518,.429)
        with m.frame((0.,.016,.428),19.):
            commons.crate(m,0.,0.,0.,.392,.441,.288)
            with m.frame((.0,.22,.295)):
                empty_sack(m,.314,.423,INDIGO,LINEN)
