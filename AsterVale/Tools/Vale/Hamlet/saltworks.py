"""Reed Landing building kit. The kiln and loft have their own load paths.

Placeholders for the catch are never merged into the architecture. A queued
sale uses the same hanging rods and serving board through all three states.
"""
from math import cos, sin, pi
from types import SimpleNamespace
from Hamlet import commons, dwellings, frames, hearth, lakefish, roofs, wares
from Hamlet.handwork import cord
from Hamlet.joinery import (Design, X,Y,Z,OAK,OILED,SMOKED,ASH,DRIFT,STONE,
                            LIME,PINE,IRON,BRASS,INK,CREAM,RED,GLAZE,COAL,
                            add,colour,mix,mul,tint,unit)
from Hamlet.landing import FLOOR, KILN, LOFT

BARK=(.31,.256,.208)
MOSS=(.29,.35,.27)
VERDIGRIS=(.133,.267,.228)
SOOT=(.127,.106,.091)
PEAR=colour("bc9951")
TRESTALE=(.63,.526,.367)


def threshold(m,site,stone):
    """Sawn steps at the loft and paired split slabs on rubble at the kiln."""
    run,rise=site.run,site.rise
    for i in range(site.count):
        top=FLOOR-(site.count-i)*rise
        x=site.foot+(i+.5)*run
        if stone:
            joint=m.rng.uniform(-.33,.33)
            for a,b in ((-1.071,joint),(joint,1.071)):
                m.box("gneiss",x,(a+b)*.5,top-.051,run+.009,b-a-.003,.102,
                      m.varied((.78,.74,.675)),.013)
            m.box("rock",x+.025,0.,top-.392,run,2.053,.578,m.varied(STONE))
        else:
            for j in range(2):
                k=x+(j-.5)*run*.5
                m.box("wood",k,0.,top-.036,run*.5-.004,2.172,.072,m.varied(DRIFT),.006)
                for side in (-1,1):
                    m.rod((k,.892*side,top-.008),(k,.892*side,top+.001),.012,IRON,"metal",7)
            m.box("wood",x-run*.5+.047,0.,top-rise*.5-.047,.044,2.068,rise-.023,BARK,.002)
            for y in (-.88,0.,.88):
                m.box("wood",x,y,top-.118,run*.93,.12,.099,BARK)
    if stone:
        return
    a=site.half[0]
    for side in (-1,1):
        for i in (0,3,6):
            x=site.foot+i*run
            z=FLOOR-(site.count-i)*rise
            bottom=min(-.274,z-.474)
            m.post(x,side*1.066,bottom,z+.947,.116,c=OILED,chamfer=.009)
            m.box("metal",x,side*1.066,z+.823,.128,.127,.057,IRON,.003)
            m.box("wood",x,side*1.066,z+.947,.158,.158,.053,ASH,.012)
        for z,r in ((-.188,.164),(.461,.054),(.86,.074)):
            y=side*1.066
            m.beam((site.foot-.09,y,FLOOR+z-site.count*rise-.035),(-a+.09,y,FLOOR+z+.036),
                   .083,r,DRIFT if z>0. else OILED,chamfer=.007)


def marker(m,x,y,h):
    """The drowned toll's two pear leaves on a split tally. No printed signage."""
    with m.frame((x,y,h)):
        m.box("wood",0.,0.,0.,.451,.052,.517,SOOT,.019)
        for k in (-1,1):
            m.rod((.153*k,.026,.186),(.153*k,.034,.186),.013,BRASS,"metal",7)
        for s in (-1,1):
            m.rod((0.,.033,.013),(.148*s,.033,.103),.006,PEAR,"plain",6)
            a,b,c,d=(.052*s,.037,.045),(.10*s,.037,.12),(.168*s,.037,.119),(.135*s,.037,.069)
            m.face("plain",[a,b,c,d][::s],PEAR)
        m.rod((0.,.034,-.144),(0.,.034,.046),.006,PEAR,"plain",6)
        for z,r in ((-.109,.089),(-.057,.069),(-.015,.043)):
            m.rod((0.,.027,z),(0.,.04,z),r,PEAR,"plain",14)


def smokehouse(site=KILN):
    """A slatted drying monitor over a short, wide limewashed coppice kiln."""
    d=Design("Mere kiln",15137)
    m=d.mesh("Fish_Kiln")
    roof=d.mesh("Fish_KilnRoof",False)
    pane=d.mesh("Fish_Glass",False)
    a,b=site.half
    dwellings.foundation(m,SimpleNamespace(x=a,y=b,key="Kiln"))
    threshold(m,site,True)
    level=3.184
    for anchor,yaw,width,windows,front in (
            ((-a,0.,0.),90.,2*b,(-2.01,2.01),True),
            ((a,0.,0.),-90.,2*b,(),False),
            ((0.,-b,0.),180.,2*(a-frames.DEPTH),(0.,),False),
            ((0.,b,0.),0.,2*(a-frames.DEPTH),(0.,),False)):
        tone=(.89,.865,.758) if front else (.808,.781,.687)
        frames.wall(m,pane,anchor,yaw,width,level,windows,"Green","lime",tone,front=front)
        if abs(yaw)==90:
            continue
        with m.frame(anchor,yaw):
            frames.gable_end(m,a-.042,level,.514,VERDIGRIS,blind=True)
            m.box("wood",0.,.025,4.52,1.115,.091,.582,SMOKED)
            for sign in (-1,1):
                m.post(sign*.542,.057,4.196,4.786,.076,c=OILED,chamfer=.006)
            for j in range(4):
                m.box("wood",0.,.092,4.314+j*.125,1.025,.092,.084,m.varied(VERDIGRIS),.004)
            m.prism("siding",[(-.568,.061,4.75),(.568,.061,4.75),(0.,.061,4.996)],
                    (0.,-.145,0.),PINE)
    with m.frame((-a,0.,0.),90.):
        marker(m,-1.194,.045,2.134)
        for y in (-2.97,2.97):
            m.post(y,.061,.783,2.968,.107,.099,VERDIGRIS,chamfer=.006)
    for side in (-1,1):
        roofs.slope(roof,(.475*side,0.,4.255),(2.965*side,0.,3.016),3.62,roofs.BLUE)
        roofs.gutter(roof,3.031*side,3.553,2.976,side,((a+.18)*side,side*(b-.24),.135))
        roof.box("wood",.492*side,0.,4.187,.125,7.263,.188,SOOT,.006)
        for j in range(7):
            roof.post(.521*side,(j-3)*1.12,4.186,4.764,.093,c=m.varied(OILED),chamfer=.006)
        # Pitch each louvre out and down. An air gap remains along its full length.
        for j in range(4):
            n=unit((.472*side,0.,1.))
            dx=unit((1.,0.,-.472*side))
            roof.block("wood",(.53*side,0.,4.291+j*.119),(dx,Y,n),(.174,6.972,.043),
                       m.varied(VERDIGRIS),.004)
        for y in (-2.31,-.68,.74,2.32):
            roof.beam((1.986*side,y,3.195),(.441*side,y,4.098),.142,.179,OILED,chamfer=.008)
    for y in (-2.31,-.68,.74,2.32):
        roof.box("wood",0.,y,3.171,4.427,.161,.217,m.varied(OILED),.008)
    roofs.gable_roof(roof,.565,3.411,4.77,.432,roofs.OLIVE,verge=.25,soffit=.248,rafters=False)
    m.place("SmokeStack",(.44,.843,4.743))
    m.place("Lantern",(-.54,-2.62,2.435))
    m.place("Barrel",(1.594,-2.279,FLOOR))
    m.place("Barrel",(1.627,2.312,FLOOR))
    # The low rack of alder sits under the blind end of the hearth.
    m.place("BilletStack",(a+.479,.458,.128),-90.)
    furnace(d)
    saltbench(d)
    return d


def furnace(d):
    """Ash pit, springing stones, radial arch, battered breast and iron rails."""
    m=d.meshes["Fish_Kiln"]
    detail=d.mesh("Fish_Larder",False)
    fire=d.mesh("Fish_Coals",False,movable=True)
    smoked=d.mesh("Fish_Cure",False,movable=True)
    x=1.169
    m.box("rock",1.513,0.,.419,1.036,2.573,.198,BARK,.017)
    m.box("brick",1.877,0.,1.519,.402,2.361,2.02,SOOT)
    m.box("rock",1.362,0.,.55,.796,2.624,.081,DRIFT,.014)
    for side in (-1,1):
        m.post(1.447,1.011*side,.586,2.335,.854,.393,SOOT,"brick")
        with m.frame((1.015,1.011*side,0.),90.):
            frames.rough_stones(m,-.203,.203,.582,1.793,6,width=.39)
        m.box("rock",1.381,1.013*side,1.785,.882,.468,.096,DRIFT,.008)
    for j in range(13):
        # Mortar joints open gently towards the rim. A lower keystone
        # and a dark jamb preserve a continuous silhouette in side light.
        start,end=pi*(j+.008)/13,pi*(j+.992)/13
        def arch(angle,outer):
            u,v=(1.212,.797) if outer else (.837,.533 if j!=6 else .484)
            return .95-.022*(j==6),u*cos(angle),1.811+v*sin(angle)
        m.prism("gneiss",[arch(start,False),arch(end,False),arch(end,True),arch(start,True)],
                (.761,0.,0.),m.varied((.46,.415,.345)))
    m.box("brick",1.536,0.,2.723,1.066,2.471,.311,SOOT,.003)
    m.box("rock",1.428,0.,2.628,1.126,2.533,.139,DRIFT,.009)
    # The smoke hood pitches up to the open ridge instead of crossing it.
    for y in (-1.112,1.112):
        m.beam((1.017,y,2.835),(.462,y,3.911),.08,.087,IRON,"metal")
    m.beam((1.032,0.,2.838),(.529,0.,3.821),2.209,.057,SOOT,"metal")
    for y in (-1.102,1.102):
        m.prism("metal",[(.529,y,3.821),(1.032,y,2.838),(2.024,y,2.838)],
                (0.,.019,0.),IRON)
    for j in range(11):
        y=(j-5)*.136
        detail.rod((1.042,y,.678),(1.695,y,.746),.012,IRON,"metal",6)
    for x0 in (1.121,1.573):
        detail.rod((x0,-.898,.665),(x0,.898,.665),.025,IRON,"metal",7)
    for j in range(9):
        x0=1.136+.184*(j%3)
        y=.372*(j//3-1)
        radius=m.rng.uniform(.058,.087)
        detail.rod((x0,y-.197,.739),(x0-.044,y+.164,.77),radius,SOOT,n=8)
        fire.rod((x0-.03,y-.184,.758),(x0-.061,y+.172,.774),radius*.79,(.93,.334,.061),"ember",8)
    for j in range(25):
        x0=m.rng.uniform(1.041,1.55)
        y=m.rng.uniform(-.661,.661)
        detail.rod((x0,y,.561),(x0+.025,y,.617),.046,m.varied(COAL),"rock",6)
        fire.rod((x0,y,.581),(x0+.033,y,.623),.026,(.98,.342,.102),"ember",5,r2=.043)
    for high,x0,count,spacing in ((1.461,x+ .092,9,.166),(1.939,x+.264,8,.183)):
        detail.rod((x0,-.915,high),(x0,.915,high),.02,IRON,"metal",9)
        lakefish.irons(detail,x0,high,count,spacing)
        lakefish.line(smoked,x0,high,count,spacing)


def saltbench(d):
    m=d.meshes["Fish_Kiln"]
    detail=d.meshes["Fish_Larder"]
    catch=d.mesh("Fish_Tray",False,movable=True)
    # Salted fillets and a worn gutting board on the south bench.
    top=hearth.table(m,-.182,-2.324,FLOOR,w=2.267,d=.886,c=DRIFT)
    detail.box("wood",-.235,-2.223,top+.018,.912,.523,.036,TRESTALE,.012)
    with detail.frame((.297,-2.111,top),-11.):
        detail.box("wood",0.,0.,.019,.043,.202,.038,SMOKED,.009)
        detail.box("metal",0.,-.19,.011,.061,.227,.005,GLAZE)
        for t in (.026,.057):
            detail.rod((0.,t,.035),(0.,t,.041),.004,BRASS,"metal",7)
    for j in range(3):
        with catch.frame((-.231,(j-1)*.142-2.244,top+.068),(-11.,7.,-4.)[j]):
            lakefish.bream(catch,(0.,0.,0.),.946-.062*j,hanging=False)
    for i,col in enumerate((GLAZE,RED,CREAM)):
        hearth.jar(detail,-1.041+.249*i,-2.578,top,1.+.117*(i%2),col)
    detail.turned(.643,-2.176,top,[(0.,.108),(.098,.164),(.121,.174)],RED)
    detail.rod((.643,-2.176,top+.119),(.643,-2.176,top+.146),.151,CREAM,"plain",18,.089)
    wares.cask(m,-1.689,-2.078,FLOOR,.84,VERDIGRIS,True)
    with m.frame((0.,2.278,FLOOR),-3.):
        commons.crate(m,-.07,0.,0.,1.083,.755,.543)
        commons.crate(m,.688,-.025,0.,.446,.614,.493)
    wares.basket(detail,-.033,2.193,FLOOR+.077,1.31,TRESTALE)
    hearth.stool(m,-.916,2.136,FLOOR,BARK)
    commons.pail(detail,-1.616,2.223,FLOOR)
    lakefish.coil(detail,.656,2.345,FLOOR+.08,.186)
    # A shallow pot run, visible even after Iona clears the table.
    detail.box("wood",-.075,2.749,2.036,2.5,.244,.078,TRESTALE,.009)
    for j in range(-4,5):
        hearth.jar(detail,j*.272,2.726,2.075,.869+.14*(j%3),(GLAZE,CREAM,RED)[j%3])
    for y in (-1,1):
        detail.beam((y*.966,2.585,2.013),(y*.966,2.865,1.711),.041,.055,IRON,"metal")
