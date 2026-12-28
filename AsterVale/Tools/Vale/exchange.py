"""Freight and crossing furniture shared by the mill, grain store and market.

The board and boom origins face +X and extend along +X respectively. Only the
arms and removable sack groups move. Their posts and stone pads stay fixed.
"""
from Hamlet import wares
from Hamlet.joinery import Design,colour,ASH,DRIFT,IRON,OAK,OILED,BRASS,MOSS
import basin

OCHRE=colour("993827")
CREAM=colour("ded1aa")
SLATE=colour("252d2b")
BLUE=colour("366079")


def barrier(kit):
    m=kit.mesh("FloodPosts")
    for x in (0.,3.46):
        m.post(x,-.139,-.62,1.14,.176,c=OILED,chamfer=.017)
        m.box("rock",x,-.139,.008,.342,.34,.476,ASH,.024)
        m.box("metal",x,-.139,1.137,.21,.214,.038,IRON,.01)
        m.beam((x,-.134,.88),(x,-.52,.092),.088,c=OAK)
        for h in (.28,.84,1.072):
            m.rod((x,-.248,h),(x,-.046,h),.028,IRON,"metal",10)
    m.rod((0.,-.27,1.),(0.,.11,1.),.058,IRON,"metal",16)
    m.box("metal",3.46,-.064,.899,.182,.29,.032,IRON,.01)
    m.rod((3.46,.064,.911),(3.46,.064,1.01),.019,IRON,"metal",8)
    arm=kit.mesh("FloodArm")
    arm.box("wood",1.56,0,0,4.07,.083,.162,OAK,.009)
    # Faded distemper alternating with lime for visibility in mist.
    for i in range(10):
        for side in (-1,1):
            arm.box("joinery",.28+i*.339,side*.043,0,.323,.012,.157,
                    arm.varied(OCHRE if i%2 else CREAM,.16),.003)
    for x in (-.299,-.204,-.109,3.407):
        arm.box("metal",x,0,0,.084,.122,.186,IRON,.006)
    for y in (-.066,.066):
        arm.box("metal",1.744,y,-.021,.39,.032,.311,IRON,.012)
        for start,end in ((1.623,1.865),(1.865,1.623)):
            arm.beam((start,1.4*y,-.121),(end,1.4*y,.083),.027,.023,CREAM,"plain")


def ledger(kit):
    m=kit.mesh("Ledger")
    for y in (-.982,.982):
        m.post(0,y,-.54,2.184,.132,c=OILED,chamfer=.012)
        m.box("rock",0,y,.031,.24,.21,.344,ASH,.019)
        m.beam((0,y,1.778),(.292,y,2.124),.072,c=DRIFT)
    m.box("plain",0,0,1.386,.112,1.93,1.18,SLATE,.012)
    for z in (.797,1.968):
        m.box("wood",.034,0,z,.149,2.11,.102,DRIFT,.01)
    m.box("wood",.151,0,.842,.178,1.892,.046,OAK,.006)
    m.box("wood",.031,0,2.126,.661,2.37,.077,OILED,.011)
    for i in range(8):
        m.beam((-.307,i*.291-1.026,2.242),(.38,i*.291-1.026,2.132),.295,.017,IRON,"metal")
    for y in (-.91,.91):
        for z in (.92,1.854):
            m.rod((.057,y,z),(.076,y,z),.015,BRASS,"metal",12)
    m.rod((.174,-.14,.882),(.144,-.016,.882),.016,CREAM,"plain",9)
    m.box("cloth",.147,.68,.886,.104,.225,.04,MOSS,.01)


def freight(kit):
    m=kit.mesh("LoadingSkid")
    for y in (-1.47,0,1.47):
        for x in (-.413,.414):
            m.post(x,y,-.437,.182,.137,c=OILED,chamfer=.011)
        m.box("wood",0,y,.124,.976,.11,.105,OAK,.01)
    for i in range(8):
        m.box("wood",(i-3.5)*.133,0,.217,.126,3.236,.091,m.varied(DRIFT,.18),.006)
    for label,stitch in (("Barley",OCHRE),("Seed",BLUE)):
        part=kit.mesh("Sack"+label,False)
        wares.sack(part,0,0,0,.93,shade=CREAM,stitch=stitch)


def build(t,refresh=False):
    import unreal as u
    from Hamlet import workshop
    from common import static_mesh,log
    kit=Design("ExchangeFurniture",617)
    barrier(kit)
    ledger(kit)
    freight(kit)
    writer=workshop.Writer(refresh=refresh)
    writer.bake_all(kit)
    def prop(name,p,yaw,key,tags=(),movable=False,solid=True,distance=144.):
        a=static_mesh(writer.assets[name],p,key,yaw=yaw,folder="Stores",tags=tags,
                      movable=movable,solid=solid,visible=distance)
        return a
    for side,x,y,yaw in (("East",-28.73,3.8,0.),("West",-25.27,-11.8,180.)):
        # Set the pivots at the ends of the crossing before the road turns.
        z=basin.DECK["Ford"]
        prop("FloodPosts",(x,y,z),yaw,side+" ford posts")
        prop("FloodArm",(x,y,z+1.),yaw,side+" warning arm",["Vale.Boom"],True)
    market=next(site for site in basin.SITES if site["kind"]=="market")
    x,y=market["x"]-5,market["y"]+4.6
    prop("Ledger",(x,y,t.ground(x,y)),194.,"Warden's slate",["Vale.Signal.Tally"])
    # The six closest sacks are on view in each yard. Surplus is held indoors.
    for key,kind,x,y,yaw in (("Mill","Barley",49.52,16.,0.),("Farm","Seed",-13.1,-40.65,-90.)):
        z=t.ground(x,y)
        prop("LoadingSkid",(x,y,z),yaw,key+" skid")
        for i in range(6):
            offset=(i-2.5)*.51
            p=(x-.025,y+offset,z+.262) if yaw==0 else (x+offset,y+.018,z+.262)
            # The first delivered load carries Iona's blue stitching into
            # the mill. Leave room between the displaced shoulders.
            colour="Seed" if key=="Mill" and i==2 else kind
            load=prop("Sack"+colour,p,(16,117,-53,71,189,-24)[i],key+" load "+str(i),
                      ["Vale.Stock."+key+"."+str(i)],True,False,86.)
            load.set_actor_scale3d(u.Vector(1.,(.97,1.,.98,.96,1.,.94)[i],(.93,1.04,1.,.91,1.05,.94)[i]))
    log("Tagged two crossing arms, a market slate and 12 replaceable loads")
