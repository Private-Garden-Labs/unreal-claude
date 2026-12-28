"""An oak and riveted iron grain elevator for the Threadmill machinery bay.

Distances are in metres in the mill's own frame. Turn a mill onto the other
bank by reflecting the whole site. Work coordinates remain on the kit.
"""
from math import cos, sin, tau, sqrt
from Hamlet.joinery import (Design, Z, OAK, OILED, SMOKED, DRIFT, ASH,
                             STONE, IRON, BRASS, INK, CREAM, add, sub, mul, unit,
                             cross, length, tint, colour)

# The resident walks at y=-.83. Leave clear foot space and keep the tray
# below the hem of the lifted sack. The timber bench ends at y=-2.178.
FEED = (.601, -1.632, .986)
BASE = (1.564, -1.849, .644)
HEAD = (BASE[0], BASE[1], 3.437)
RADIUS = .143
HOOD = .267
BOOT = .264
STONE_BASE = (.60, -3.04, 1.497)
RACE = (.833, -2.851, 2.912)
DISCHARGE = (HEAD[0]-.032,HEAD[1]-.304,HEAD[2]+.119)
OUTLET = (.021, -1.694, 1.103)
NOZZLE = (.0038, -1.6769, .967)
GRATE = (-.123,-.049,.049,.123)
MALT = colour("c28538")
STEEL = colour("4c5049")
COPPER = colour("9e572a")


def spout(m, high, low, width, colour, height=.103, cap=False):
    """Slope a straight three-board channel along the fall of the grain."""
    axis = unit(sub(low, high))
    side = unit(cross(Z, axis))
    up = cross(axis, side)
    centre = mul(add(high, low), .5)
    span = length(sub(low, high))
    for sign in (-1, 1):
        p = add(centre, add(mul(side, (width+.021)*.5*sign), mul(up, height*.5)))
        m.block("wood", p, (axis, side, up), (span, .024, height+.021), m.varied(colour), .003)
    m.block("boards", centre, (axis, side, up), (span, width+.044, .025), ASH, .002)
    if cap:
        m.block("wood", add(centre, mul(up, height)), (axis, side, up),
                (span+.018, width+.055, .029), DRIFT, .002)
    for t in (.148, .81):
        p = add(high, mul(sub(low, high), t))
        m.block("metal", add(p, mul(up,-.017)), (axis,side,up),
                (.041, width+.064, .012), IRON, .002)
        for sign in (-1,1):
            q = add(p, add(mul(up, height*.43), mul(side, sign*(width*.5+.028))))
            m.block("metal", q, (axis,side,up), (.042,.011,height+.039), STEEL, .002)
            m.rod(q, add(q, mul(side, sign*.012)), .009, BRASS, "metal", 6)


def funnel(m):
    """A low grist hopper with an iron comb and a taper to the elevator boot."""
    x,y,z = FEED
    # Sides stop 12 mm below the point where the stream enters the funnel.
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    for i, (a,b) in enumerate(corners):
        c,d = corners[(i+1)%4]
        points = [(x+.108+.073*a,y+.067*b,z-.263), (x+.108+.073*c,y+.067*d,z-.263),
                  (x+.231*c,y+.169*d,z-.015), (x+.231*a,y+.169*b,z-.015)]
        m.face("boards", points, m.varied(OILED))
        m.face("wood", list(reversed(points)), m.varied(ASH))
        m.beam(points[2], points[3], .034,.034,OAK,chamfer=.004)
        m.beam(points[0], points[3], .024,.027,DRIFT,chamfer=.003)
        m.rod(points[3], add(points[3], (0.,0.,.019)), .014,IRON,"metal",6)
    m.box("plain",x+.108,y,z-.267,.145,.134,.015,INK)
    for dx in GRATE:
        m.rod((x+dx,y-.145,z-.057),(x+dx,y+.145,z-.057),.004,STEEL,"metal",6)
    for sy in (-1,1):
        m.post(x-.112,y+sy*.119,.320,.93,.056,c=OILED,chamfer=.005)
        m.beam((x-.112,y+sy*.119,.397),(x+.16,y+sy*.119,.837),.035,.04,DRIFT)
    spout(m,(.635,y,.733),(1.453,-1.682,.470),.135,OILED,.109,True)


def tower(m):
    """Narrow inspection openings let the visitor see the loaded cups rise."""
    x,y,lo = BASE
    hi = HEAD[2]
    m.mount("Vale_ElevatorFoot", BASE)
    m.mount("Vale_ElevatorHead", HEAD)
    m.mount("Vale_ElevatorRadius", add(BASE,(0,RADIUS,0)))
    m.mount("Vale_Feed",FEED)
    m.mount("Vale_HeadSpout",RACE)
    m.mount("Vale_Runner", STONE_BASE)
    m.mount("Vale_Meal", OUTLET)
    # Both pulleys are keyed to the same continuous leather belt.
    for sign in (-1,1):
        for side in (-1,1):
            sx, sy = x + .162*sign, y+.264*side
            m.post(sx,sy,.325,hi+.283,.075,.062,OAK,chamfer=.006)
            m.box("metal",sx,sy,.414,.086,.075,.119,IRON,.004)
        for level in (lo,hi):
            m.box("wood",x+.164*sign,y,level,.092,.592,.113,OILED,.009)
            for shift in (-.241,.241):
                m.rod((x+.165*sign,y+shift,level),(x+.23*sign,y+shift,level),.018,
                      IRON,"metal",8)
            m.rod((x+.133*sign,y,level),(x+.224*sign,y,level),.066,STEEL,"metal",12)
            m.rod((x+.207*sign,y,level),(x+.232*sign,y,level),.049,BRASS,"metal",12)
        # Riveted keeper rails and a thin captured seam down the belt.
        for level in (1.069,2.117,3.105):
            m.box("metal",x+.177*sign,y,level,.014,.563,.041,STEEL,.0015)
        m.box("plain",x,y+sign*(RADIUS-.006),(hi+lo)/2,.183,.012,hi-lo,SMOKED)
        m.box("plain",x-.081,y+sign*(RADIUS+.001),(hi+lo)/2,.008,.003,hi-lo,DRIFT)
    for z in (lo-BOOT-.029, hi+HOOD+.029):
        m.box("wood",x,y,z,.431,.627,.058,OILED,.005)
    for side in (-1,1):
        m.box("wood",x,y+side*(HOOD+.018),hi-.019,.343,.036,.577,OILED,.004)
        m.box("boards",x,y+side*(BOOT+.012),lo-.076,.327,.024,.386,ASH,.004)
    # The upper run drops through the stocking spout into the eye of the stone.
    spout(m,DISCHARGE,RACE,.145,DRIFT,.104,True)
    m.post(1.47,-2.16,1.229,3.417,.085,.076,OAK,chamfer=.006)
    m.beam((1.478,-2.164,2.263),(.973,-2.712,3.041),.067,.079,ASH,chamfer=.005)
    m.beam((x-.155,y-.252,hi-.397),(.967,-2.72,3.041),.052,.066,DRIFT)
    # Countershaft into the drive box below the timber bed. The wet axle
    # and pit wheel are on the far side of the stones.
    m.rod((.6,y,lo),(x-.115,y,lo),.042,IRON,"metal",12)
    m.box("wood",.60,-2.293,.67,.49,.935,.638,OILED,.018)
    m.rod((.60,-2.316,.666),(.60,-3.04,.666),.087,OAK,n=12)
    m.rod((.60,-3.04,.377),(.60,-3.04,1.276),.122,OILED,n=14)
    m.rod((.60,-3.04,.612),(.60,-3.04,.711),.312,IRON,"metal",18)
    # Enclose the return shaft between the stone nut and the countershaft.
    m.box("wood",.6,-3.36,.646,.553,.882,.473,SMOKED,.015)
    m.rod((.6,-3.745,.814),(.6,-4.06,.814),.043,STEEL,"metal",10)
    m.box("wood",.6,-4.06,.84,.231,.217,.151,OAK,.01)
    m.rod((.60,-4.06,.32),(.60,-4.06,1.021),.082,OILED,n=14)
    m.rod((.60,-4.06,.32),(.60,-4.06,.438),.146,IRON,"metal",12)
    m.mount("Vale_Nut",(.6,-4.06,.604))
    # Two mortised feet carry the shaft bearings clear of the floor.
    for b in (-1,1):
        m.box("rock",x+b*.151,y,.352,.153,.713,.059,STONE,.004)


def room(m):
    with m.detail(751022):
        funnel(m)
        tower(m)
        spout(m,(.207,-2.395,1.424),OUTLET,.120,DRIFT,.105)
        # Linen chute below the lower stone, well clear of the incoming grain.
        m.rod(OUTLET,NOZZLE,.057,CREAM,"cloth",14,.027)
        m.rod(OUTLET,add(OUTLET,(-.002,.002,-.018)),.062,IRON,"metal",14)
        # The stationary shoe under the lower stone carries the load.
        m.rod((.6,-3.04,1.487),(.6,-3.04,1.5),.718,SMOKED,"metal",32)


def nut(m):
    """Nine replaceable staves between the cheeks of a lantern pinion."""
    for sign in (-1,1):
        m.rod((0,0,.086*sign),(0,0,.117*sign),.227,OILED,"wood",24)
        m.rod((0,0,.117*sign),(0,0,.131*sign),.104,STEEL,"metal",18)
    for i in range(9):
        a = i*tau/9
        x, y = .192*cos(a), .192*sin(a)
        m.rod((x,y,-.132),(x,y,.132),.026,m.varied(ASH),"wood",10)


def runner(m):
    """The upper stone rotates, the stationary bed and central axle do not."""
    m.rod((0,0,.001),(0,0,.211),.762,tint(STONE,1.08),"rock",42)
    m.rod((0,0,.08),(0,0,.128),.77,IRON,"metal",42,caps=False)
    m.rod((0,0,.209),(0,0,.222),.214,IRON,"metal",24)
    for i in range(25):
        a,b = tau*i/25,tau*i/25+.17
        m.beam((.218*cos(a),.218*sin(a),.211),(.747*cos(b),.747*sin(b),.211),
               .012,.008,tint(STONE,.43),"rock")
        if i%2==0:
            m.rod((.759*cos(a),.759*sin(a),.102),(.78*cos(a),.78*sin(a),.102),
                  .019,BRASS,"metal",7)


def pulley(m):
    m.rod((-.113,0,0),(.113,0,0),RADIUS-.012,OILED,"wood",24)
    m.rod((-.24,0,0),(.24,0,0),.029,IRON,"metal",12)
    m.rod((-.09,0,0),(.09,0,0),RADIUS,SMOKED,"plain",24,caps=False)
    for sign in (-1,1):
        m.rod((sign*.097,0,0),(sign*.112,0,0),RADIUS+.007,STEEL,"metal",24)
        for i in range(6):
            a=tau*i/6
            m.beam((sign*.115,0,0),(sign*.115,.13*cos(a),.13*sin(a)),.021,.014,DRIFT)
    m.rod((-.241,0,0),(-.262,0,0),.032,BRASS,"metal",6)
    m.box("metal",-.263,.014,0,.015,.013,.028,STEEL)


def cup(m):
    """Pressed tin bucket, pivot on the moving belt, open end points upwards."""
    steel=tint(STEEL,1.51)
    m.box("metal",0.,.004,0,.167,.008,.123,steel)
    m.box("metal",0.,.052,-.057,.162,.09,.009,steel)
    for sign in (-1,1):
        m.box("metal",sign*.08,.05,-.008,.007,.091,.105,steel)
        m.rod((sign*.046,-.003,.045),(sign*.046,.016,.045),.009,BRASS,"metal",6)
    m.box("metal",0.,.094,-.01,.167,.007,.105,steel)
    m.box("metal",0.,.094,.041,.171,.011,.013,COPPER)


def oats(m):
    """A shallow mound in the moving bucket."""
    m.box("lime",0.,.05,.031,.149,.081,.013,MALT,.003)
    with m.detail(4707):
        for i in range(32):
            a,r=tau*.61803399*i,sqrt((i+.5)/32)
            x,y=.065*r*cos(a),.034*r*sin(a)
            m.rod((x-.004,y+.05,.041-.005*r),(x+.004,y+.046,.044-.006*r),.0035,
                  m.varied(tint(MALT,1.7),.26),"lime",4,.0015)


def kit():
    """Movable members stay outside the colliding shell of the building."""
    from Hamlet import millwright
    d=Design("millworks",81434)
    for name,build in (("Runner",runner),("Nut",nut),("Drum",pulley),("Scoop",cup),
                       ("Charge",oats),("PitWheel",millwright.pitwheel)):
        build(d.mesh(name,False))
    return d
