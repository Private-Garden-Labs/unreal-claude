"""Wall schedules and roof silhouettes for the buildings on the Aster."""
from dataclasses import dataclass
from Hamlet.joinery import (Design, OAK, OILED, SMOKED, DRIFT, ASH, HAY, STONE, MOSS, LIME, PINE, RUST,
                            INDIGO, IRON, BRASS, INK, PARCHMENT, RED, CREAM, GLAZE, WHITE, tint)
from Hamlet import frames, roofs, millwright, wares, hearth, patina, commons
from Hamlet.frames import FLOOR, DEPTH


@dataclass(frozen=True)
class House:
    key: str
    x: float
    y: float
    eave: float
    pitch: float
    ridge_x: bool
    slates: tuple
    style: str
    skin: str
    tone: tuple
    front_windows: tuple
    side_windows: tuple
    porch: str
    seed: int
    framed: bool = False
    boards: bool = False

    @property
    def ridge(self):
        return self.eave+self.pitch*(self.y if self.ridge_x else self.x)


HOMES = {
    # Two distinct floor plans use the same roof and opening rules.
    "mill":House("Mill",4.,5.4,6.037,.814,False,roofs.GRAPHITE,"Umber","stone",STONE,
                 (-3.217,3.217),(-2.086,2.086),"stoop",5131,True),
    "farm":House("Farm",3.8,5.2,3.708,.858,False,roofs.BLUE,"Green","lime",LIME,
                 (-3.262,3.262),(-1.986,1.986),"gable",8159,True),
    "cottage":House("Cottage",3.2,4.2,3.317,.825,True,roofs.HEATHER,"Oxide","lime",(.964,.849,.618),
                    (-2.544,2.544),(-1.534,1.534),"stoop",4337),
    "keeper":House("Keeper",3.4,3.8,3.677,.992,False,roofs.BLUE,"Blue","siding",(.75,.921,.88),
                   (-2.317,2.317),(-1.694,1.694),"deck",1097),
    "cabin":House("Cabin",3.2,4.2,3.386,.711,True,roofs.OLIVE,"Umber","siding",(.792,.692,.567),
                  (-2.217,2.217),(-1.526,1.526),"deck",7219,False,True),
    "upland":House("Shepherd",3.2,4.2,3.245,.993,False,roofs.GRAPHITE,"Bare","stone",(.88,.897,.815),
                   (-2.464,2.464),(-1.642,1.642),"gable",6277)
}


def foundation(m,h):
    lower = -1.8 if h.key=="Mill" else -1.
    m.box("stone",0,0,(lower+.219)*.5,h.x*2-.019,h.y*2-.019,.219-lower,STONE)
    m.box("wood",0,0,.266,2*h.x-.018,2*h.y-.018,.093,SMOKED)
    # A true floor spans the doorway, with small gaps between worn planks.
    n = round(h.y*2/.214)
    width = h.y*2/n
    for i in range(n):
        y = (i+.5)*width-h.y
        gain = .91 if abs(y)<.68 else .83
        # Shorter boards meet over joists. Worn nail heads catch the light.
        x0 = -h.x
        joints = [.5*j for j in range(-4+(i%3),6,4) if .5*j<h.x-.66]
        for x1 in joints+[h.x]:
            tone = tint(m.rng.choice((ASH,DRIFT,ASH,OAK)),gain)
            m.box("wood",(x0+x1)*.5,y,.307,x1-x0-.003,width-.003,.032,m.varied(tone,.093))
            for a in (x0+.055,x1-.055):
                if abs(a)<h.x-.22 and m.rng.random()<.66:
                    m.rod((a,y-.04,.322),(a,y-.04,.324),.007,IRON,"metal",6)
            x0=x1


def porch(m,roof,h):
    with m.frame((-h.x,0,0),90):
        if h.porch=="deck":
            width = 2*h.y-.79
            frames.deck(m,width,1.398,True)
            m.box("wood",0,1.266,2.742,width,.183,.192,OILED,.011)
            high = 3.535 if h.key=="Keeper" else 3.492
            for sign in (-1,1):
                m.post(sign*(width*.5-.133),1.266,2.708,2.915,.146,c=OAK)
            with roof.frame((-h.x,0,0),180.):
                roofs.slope(roof,(-.171,0,high),(1.793,0,2.919),width/2+.116,h.slates)
        elif h.porch=="gable":
            frames.deck(m,3.002,1.256,True,False)
            m.box("wood",0,1.12,2.721,3.073,.176,.175,OILED,.009)
            with roof.frame(m.at((0,.521,0)),m.yaw):
                roofs.gable_roof(roof,1.396,.828,2.782,.695,h.slates,.199,.206,rafters=False)
            for sign in (-1,1):
                m.beam((sign*1.436,1.137,2.718),(0,1.137,3.602),.115,c=OAK,chamfer=.008)
            m.post(0,1.137,2.736,3.596,.118,c=OILED)
        else:
            frames.deck(m,2.245,.623,False,False)
            if h.key=="Cottage":
                # A shallow hood shelters the door while leaving the gable exposed.
                with roof.frame((-h.x,0,0),180.):
                    roofs.slope(roof,(-.14,0,3.274),(1.027,0,2.916),1.467,h.slates,rafters=False)
                for side in (-1,1):
                    m.beam((side*1.066,.015,2.342),(side*1.066,.733,2.898),.105,c=OAK)


def interior_truss(m,h,span,run):
    # Repeated transverse ties and principal rafters above head height.
    n = max(2,round(run*.65))
    for k in range(n+1):
        v = (k/n-.5)*(2*run-.815)
        m.box("wood",0,v,h.eave-.228,2*span-.416,.149,.206,OILED,.009)
        m.post(0,v,h.eave-.143,h.ridge-.199,.14,c=OAK)
        for side in (-1,1):
            m.beam((side*span*.759,v,h.eave-.201),(side*.168,v,h.ridge-.439),.136,.139,m.varied(OAK))
            m.beam((0,v,h.eave-.157),(side*span*.425,v,h.eave+span*h.pitch*.443),.116,.132,OILED)


def house(kind):
    h = HOMES[kind]
    d = Design(kind,h.seed)
    shell = d.mesh(h.key+"_Walls")
    roof = d.mesh(h.key+"_Roof",False)
    pane = d.mesh(h.key+"_Glass",False)
    room = d.mesh(h.key+"_Interior")
    x,y = h.x,h.y
    foundation(shell,h)
    walls = [
        ((-x,0,0),90,2*y,h.front_windows,True),
        ((x,0,0),-90,2*y,h.front_windows,False),
        ((0,-y,0),180,2*(x-DEPTH),h.side_windows,False),
        ((0,y,0),0,2*(x-DEPTH),h.side_windows,False),
    ]
    for anchor,yaw,width,windows,front in walls:
        frames.wall(shell,pane,anchor,yaw,width,h.eave,windows,h.style,h.skin,h.tone,front=front,
                    upper=kind=="mill",timbered=h.framed,siding=h.boards)
    span,run,angle = (y,x,90.) if h.ridge_x else (x,y,0.)
    with shell.frame((0,0,0),angle):
        for sign in (-1,1):
            with shell.frame((0,sign*run,0),0 if sign>0 else 180):
                blind = kind in ("mill","keeper","cabin")
                frames.gable_end(shell,span,h.eave,h.pitch,DRIFT if blind else h.tone,blind,
                                 hay=kind in ("mill","farm") and sign==1)
    with roof.frame((0,0,0),angle):
        roofs.gable_roof(roof,span,run,h.eave,h.pitch,h.slates,gutters=kind!="upland")
        interior_truss(roof,h,span,run)
    porch(shell,roof,h)
    chimney_x = x+.169 if kind=="mill" else x-.596
    stack_base = -1. if kind=="mill" else 3.038
    top = h.eave+2.31 if kind=="mill" else h.ridge+1.017
    if not h.ridge_x and kind!="mill":
        # A masonry flue drafts toward the ridge above the timber tie.
        join = h.ridge-1.42
        shell.beam((chimney_x+.112,0,2.921),(.883,0,join+.22),.571,.617,LIME,"lime")
        chimney_x = .941
        stack_base = join-.25
    roofs.chimney(shell,chimney_x,0.,stack_base,top,
                  brick=kind in ("mill","farm","keeper"),double=kind!="cabin")
    if kind in ("farm","keeper","upland"):
        shell.place("SmokeStack",(chimney_x-.176,0.,top+.458))
    # Keep a bright pane over the table without a hard point in the entrance.
    shell.lamp((-x+1.073,h.front_windows[1]-.086,2.011),356.,4.09)
    if kind=="mill":
        with shell.frame((-x,0,0),90):
            millwright.hoist(shell,roof)
        millwright.loft(room)
        millwright.works(room)
        shell.lamp((-x+1.29,-3.09,4.811),421.,4.23)
        wheel=d.mesh("Wheel",False,millwright.axle(-.61),True)
        millwright.wheel(wheel)
        patina.timber(wheel,wheel=True)
        pier=d.mesh("Bearings",True,millwright.axle(-.61))
        millwright.bearings(pier)
        patina.masonry(pier)
    if kind in ("farm","cottage","keeper","cabin","upland"):
        hearth.furnish(room,h)
        shell.place("BilletStack",(.563,y+.425,.047))
    if kind in ("cottage","farm","keeper","cabin"):
        with shell.frame((-x,0.,0.),90.):
            if kind in ("cottage","farm"):
                shell.place("FlowerBox",(h.front_windows[1],0.,0.))
                shell.place("HerbBox",(h.front_windows[0],0.,0.))
            elif kind=="keeper":
                shell.place("DryingNet",(0.,0.,0.))
            else:
                shell.place("HerbBox",(h.front_windows[0],0.,0.))
    if kind in ("farm","cottage","upland"):
        shell.place("Measures",(0.,-y+.291,.324))
    if kind=="farm":
        shell.place("Laundry",(x+1.111,0.,.004))
        # Run the handles along the sill, leaving the lane and entry clear.
        with shell.frame((-x-1.02,1.915,.003),-101.):
            commons.barrow(shell)
        with shell.frame((-x-.428,-y+.22,.013)):
            wares.rain_butt(shell)
    if kind=="cottage":
        with shell.frame((-x-.734,-2.58,.009),90.):
            wares.settle(shell,burial=.129)
    if kind in ("farm","cottage"):
        shell.lamp((x-1.719,-.338,1.237),235.,3.02)
    return d
