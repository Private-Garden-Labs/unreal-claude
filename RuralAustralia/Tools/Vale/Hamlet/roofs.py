"""Slaters' work. Gable cross-section along local X, ridge along local Y."""
from math import ceil, cos, sin, sqrt, tau
from Hamlet.joinery import (X,Y,Z,OAK,OILED,SMOKED,DRIFT,ASH,MOSS,STONE,IRON,INK,BRASS,WHITE,
                             add,sub,mul,cross,unit,length,mix,tint,colour,dot)

BLUE = (.166, .218, .256)
GRAPHITE = (.147, .158, .157)
HEATHER = (.235, .204, .234)
OLIVE = (.26, .293, .21)
RUSSET = (.54, .225, .123)


def slates(m, origin, down, across, slant, width, colour, course=.232, size=.315, lean=0.):
    """Staggered hand-cut slates. Each exposed butt casts its own narrow shadow."""
    normal = cross(down, across)
    rows, cols = max(1,round(slant/course)), max(2,round(width/size))
    course, size = slant/rows, width/cols
    def vertex(d,s,h):
        return add(add(origin,mul(normal,h)), add(mul(down,d),mul(across,s)))

    for i in range(rows):
        offset = .5 if i%2 else 0.
        d0 = i*course - (.019 if i else 0.)
        d1 = (i+1)*course
        # The tail sits slightly proud of the course below it.
        joints = [-width/2] + [(j-offset)*size - width/2 + m.rng.uniform(-.015,.015)
                                for j in range(1,cols+int(bool(offset)))] + [width/2]
        for j,(left,right) in enumerate(zip(joints,joints[1:])):
            start, end = left+.001, right-.001
            distance = d1 + m.rng.uniform(-.007,.007)
            edge = m.rng.uniform(.012,.036)
            rise = m.rng.uniform(.051,.062)
            wave = .009*sin(2.4*left+lean) + .007*sin(.86*left+lean)
            points = [vertex(d0,start,.018+wave),
                      vertex(distance-edge,start,rise-.003+wave),
                      vertex(distance,start+edge,rise+wave),
                      vertex(distance,end-edge,rise+wave),
                      vertex(distance-edge,end,rise-.003+wave),
                      vertex(d0,end,.018+wave)]
            # Broad areas of discolouration cross individual stones.
            age = max(0., .18*(sin(left*1.12+lean)+cos(1.63*d0+left*.54))-.06)
            if colour != RUSSET:
                base = mix(colour,OLIVE,age)
            else:
                base = mix(colour,GRAPHITE,age)
            tile = m.varied(base,.20)
            s, t = m.rng.random(), m.rng.random()
            uvs = [(s+dot(sub(p,origin),across),t+dot(sub(p,origin),down)) for p in points]
            m.face("slate",points,tile,uvs)
            # Tiny bevel along the visible three edges, blackened underside.
            for k in (1,2,3):
                a,b = points[k],points[k+1]
                vec = mul(normal,-.026)
                m.face("slate",[b,a,add(a,vec),add(b,vec)],tint(tile,.56),
                       [(s,t),(s+.2,t),(s+.2,t+.023),(s,t+.023)])
            # Side returns only at the two visible verges.
            for k,show in ((0,j==0),(4,j==len(joints)-2)):
                if not show:
                    continue
                a,b = points[k],points[k+1]
                vec = mul(normal,-.039)
                m.face("slate",[b,a,add(a,vec),add(b,vec)],tint(tile,.7))


def gutter(m, x, y, top, direction, drain):
    """Half-round iron channel, strap hangers and offset downspout."""
    for k in range(7):
        a,b = (k+7)*tau/14,(k+8)*tau/14
        p = [(x+.073*cos(angle),end,top+.073*sin(angle))
             for angle,end in ((a,-y),(b,-y),(b,y),(a,y))]
        m.face("metal",p,IRON)
        m.face("metal",list(reversed(p)),IRON)
    for sign in (-1,1):
        m.rod((x+.073*sign,-y,top),(x+.073*sign,y,top),.008,IRON,"metal",6)
    count = max(3,round(y*1.8))
    for k in range(count):
        v = (k-(count-1)*.5)*(2*y-.25)/(count-1)
        m.beam((x-.19*direction,v,top-.10),(x,v,top-.07),.033,.019,IRON,"metal")
    if drain is None:
        return
    wall, along, bottom = drain
    barrel = m.design.kind=="farm" and direction<0
    if barrel:
        bottom=.815
    pts = [(x,along,top-.025),(x,along,top-.25),(wall,along,top-.54),
           (wall,along,bottom+.20),(wall+.235*direction,along,bottom+.09)]
    for a,b in zip(pts,pts[1:]):
        m.rod(a,b,.052,IRON,"metal",12,caps=False,smooth=True)
    for k in (1,2,3):
        a = pts[k]
        m.rod(add(a,(0,0,-.045)),add(a,(0,0,.045)),.058,IRON,"metal",12)
    for h in (.75,2.1,3.8,5.):
        if bottom+.2 < h < top-.63:
            m.rod((wall,along,h),(wall,along,h+.055),.057,IRON,"metal",12)
            m.box("metal",wall-.07*direction,along,h,.18,.034,.035,IRON)
    if barrel:
        return
    # A stone channel under the elbow catches splash, draining away from the sill.
    trough=wall+.384*direction
    m.box("rock",trough,along,bottom-.139,.652,.312,.144,tint(DRIFT,.597),.01)
    m.box("rock",trough,along,bottom-.065,.588,.199,.008,tint(MOSS,.279))
    for side in (-1,1):
        m.box("rock",trough,along+.132*side,bottom-.044,.64,.053,.074,tint(DRIFT,.588),.011)


def slope(m, high, low, half_length, colour, rafters=True, course=.232, size=.315):
    """A complete roof plane with its underside and two bargeboards."""
    # Three points define the rain shadow even on a collision-free roof.
    # Leave the gap for a monitor, open flue or missing bay unbridged.
    if m.pitches >= 16:
        raise ValueError("Split roof sections after sixteen slopes")
    mark = f"Vale_Eave{m.pitches:02}"
    m.mount(mark+"A", add(high, (0., -half_length, 0.)))
    m.mount(mark+"B", add(low, (0., -half_length, 0.)))
    m.mount(mark+"C", add(high, (0., half_length, 0.)))
    m.pitches += 1
    down = unit(sub(low,high))
    across = mul(Y, 1. if down[0] > 0 else -1.)
    normal = cross(down,across)
    slant = length(sub(low,high))
    midpoint = mul(add(high,low),.5)
    m.block("siding",add(midpoint,mul(normal,-.037)),(down,across,normal),
            (slant,2*half_length,.079),DRIFT)
    slates(m,high,down,across,slant,2*half_length,colour,course,size,lean=high[2])
    if rafters:
        count = max(2,round(half_length*2/.68))
        for i in range(count+1):
            v = (2*half_length-.24)*(i/count-.5)
            shift = add((0,v,0), mul(normal,-.135))
            m.beam(add(high,shift),add(low,shift),.088,.148,m.varied(OILED),chamfer=.006)
    for sign in (-1,1):
        delta = add((0,sign*(half_length+.017),0),mul(normal,-.074))
        m.beam(add(high,delta),add(low,delta),.069,.226,OAK,chamfer=.009)
    side = 1. if down[0]>0 else -1.
    m.box("wood",low[0]-.042*side,low[1],low[2]-.072,.085,half_length*2+.09,.159,DRIFT,.007)


def gable_roof(m, span, run, eave, pitch, colour, verge=.44, soffit=.59,
               gutters=False, drain_bottom=.14, rafters=True):
    """span/run are HALF dimensions measured at the outside faces of walls."""
    top = eave+span*pitch
    end = span+soffit
    hz = eave-soffit*pitch
    half = run+verge
    for direction in (-1,1):
        slope(m, (0,0,top), (end*direction,0,hz), half, colour, rafters=rafters)
        if gutters:
            wall = (span+.18)*direction
            gutter(m,(end+.073)*direction,half-.06,hz-.037,direction,
                   (wall,direction*(run-.22),drain_bottom))
    m.box("wood",0,0,top-.184,.158,2*half+.15,.241,OILED,.009)
    # Continuous bedding and the individually lapped half-round ridge tiles.
    m.rod((0,-half-.064,top),(0,half+.064,top),.117,tint(colour,.64),"slate",12)
    count = max(2,round(half*2/.446))
    for i in range(count):
        v = -half-.072 + (half+.072)*2*i/count
        m.rod((0,v,top+.005),(0,v+(half+.072)*2/count+.011,top+.005),
              .144,m.varied(tint(colour,1.15)),"slate",12,.126)


def chimney(m,x,y,base,top,brick=False,double=True):
    """Two projecting courses keep rain off the shaft. Flues are open at the top."""
    skin = "brick" if brick else "stone"
    width, depth = (.74,.56) if double else (.54,.50)
    m.post(x,y,base,top,width,depth,STONE,skin)
    for z,b,t in ((top-.42,.045,.080),(top-.23,.058,.103),(top-.13,.104,.074)):
        m.box(skin,x,y,z,width+2*b,depth+2*b,t,m.varied(STONE))
    m.box("rock",x,y,top-.022,width+.138,depth+.138,.115,WHITE,.012)
    for side in (-1,1) if double else (0,):
        a = x+side*.176
        h = .46 if side <= 0 else .34
        pot = colour("8a4c34" if brick else "755948")
        m.rod((a,y,top),(a,y,top+h),.153,pot,"plain",14,.119,caps=False)
        m.rod((a,y,top+h-.075),(a,y,top+h),.142,pot,"plain",14)
        m.rod((a,y,top+h),(a,y,top+h+.004),.096,INK,"plain",14)
