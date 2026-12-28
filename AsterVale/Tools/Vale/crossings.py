"""Regional crossings, landings and rural boundaries using the settlement's joinery kit."""
from math import atan2, cos, degrees, hypot, pi, sin, sqrt
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from Hamlet.joinery import (Design, DRIFT, OAK, OILED, STONE, MOSS, ASH, COAL, IRON, BRASS,
                           colour, tint, rotate, add, mix)
import basin


def arch(design, span=18.2, width=3.82, rise=.46):
    """Segmental masonry span. Y runs along the footway. Datum is the end paving."""
    import stonecraft
    if span<8. or width<2.8:
        raise ValueError("A segmental arch needs larger abutments")
    m=design.mesh("Crossing_Bell")
    half=span*.5
    rim=width*.5
    n=48
    def top(y):
        return rise*(1.-(y/half)**2)
    def roof(y):
        return rise-.65-3.1*(1.-sqrt(max(0.,1.-(y/(half*.83))**2)))
    def face(x,y,z):
        return (x,y,z)
    for i in range(n):
        a,b = half*(2*i/n-1),half*(2*(i+1)/n-1)
        p,q=top(a),top(b)
        g,h=roof(a),roof(b)
        m.face("paving",[(-rim,a,p),(rim,a,p),(rim,b,q),(-rim,b,q)],ASH)
        m.face("rock",[(-rim,a,g),(-rim,b,h),(rim,b,h),(rim,a,g)],DRIFT)
        for side in (-1,1):
            x=side*rim
            panel=[(x,a,g),(x,b,h),(x,b,q),(x,a,p)]
            m.face("gneiss",panel if side>0 else panel[::-1],(.295,.29,.26))
            edge=(rim-.16)*side
            stone=tint(STONE,m.rng.uniform(.72,.99))
            m.beam((edge,a,p+.247),(edge,b,q+.247),.335,.531,stone,"rock")
            m.beam((edge,a+.002,p+.546),(edge,b-.002,q+.546),.421,.115,
                   m.varied((.74,.76,.68)), "rock",.014)
            m.beam((x,a,p-.095),(x,b,q-.095),.072,.106,DRIFT,"rock",.011)
            if i%4==0:
                m.post(edge,a,p+.56,p+.94,.079,c=IRON,mat="metal",chamfer=.008)
            m.beam((edge,a,p+.926),(edge,b,q+.926),.105,.075,OILED,"wood",.013)
    # Individual radial voussoirs, with darker lower jambs and a projecting key.
    count=41
    for side in (-1,1):
        for i in range(count):
            corners=[]
            for outer,step in [(0,i),(1,i),(1,i+1),(0,i+1)]:
                t=pi*(step+(.011 if step==i else -.011))/count
                radius=(half*.83+.42*outer)
                y=radius*cos(t)
                z=rise-.65-3.1+(3.1+.36*outer)*sin(t)
                corners.append((side*(rim-.024),y,z))
            key=i==count//2
            m.prism("gneiss",corners,(side*(.205 if key else .13),0,0),
                    m.varied(mix(stonecraft.CINDER,stonecraft.LIME,.34+.61*sin(pi*i/count)),.19))
        for s in (-1,1):
            y=(half-.48)*s
            m.box("rock",0,y,-2.14,width+.12,1.,4.29,DRIFT)
            m.post(side*(rim-.13),y,-1.34,.86,.54,.56,c=STONE,mat="rock",chamfer=.026)
            m.box("rock",side*(rim-.13),y,.9,.61,.65,.14,DRIFT,.02)
            x=side*(rim-.13)
            m.turned(x,y,.962,[(0,.155),(.11,.132),(.18,.065),(.26,.066),(.32,.021)],IRON,"metal",10)
            # Forebay buttress toes below the usual waterline.
            m.box("rock",side*(rim-.18),s*(half-1.42),-2.27,.83,.94,2.52,DRIFT,.034)
    with m.detail(1424):
        stonecraft.span(m,half,rim,rise,top)
    return m


def causeway(design,span=16.,width=2.92):
    """Low floodable road with shallow scuppers between stone supports."""
    m=design.mesh("Crossing_Ford")
    rows=19
    for i in range(rows):
        y=span*((i+.5)/rows-.5)
        for j in range(3):
            x=(j-1)*width/3.
            m.box("rock",x,y,-.101+(.004 if j==1 else 0.),width/3.-.005,span/rows-.004,
                  .201,m.varied((.57,.61,.55),.18),.017)
        if i%2==0:
            m.box("rock",0,y,-.81,width-.12,.53,1.26,m.varied(MOSS))
            if i%6==0:
                for side in (-1,1):
                    m.rod((side*(width*.5-.09),y,-.18),(side*(width*.5-.09),y,.32),
                          .098,DRIFT,"rock",9,.079)
    return m


def timber(design,name,span,width,rail=True,piers=True):
    """Timber jetty or small river span. Y is longitudinal, walking surface at zero."""
    m=design.mesh("Crossing_"+name)
    step=span/round(span/.23)
    # A tarred layer below the boards closes the joints. Keep the top edges
    # square so neither a boot nor a wheel finds a 45 degree chamfer to climb.
    m.box("wood",0,0,-.061,width-.038,span,.1,(.044,.039,.03))
    for i in range(round(span/step)):
        y=step*(i+.5)-span*.5
        m.box("boards",0,y,-.041,width+m.rng.uniform(-.026,.018),step-.008,.082,
              m.varied(ASH))
        for side in (-1,1):
            m.rod((side*(width*.5-.18),y,-.013),(side*(width*.5-.18),y,.003),
                  .012,IRON,"metal",6)
    n=round(span/2.)
    for sign in (-1,1):
        x=sign*(width*.5-.16)
        m.box("wood",x,0,-.185,.21,span,.214,DRIFT,.017)
        for i in range(n+1):
            y=(i/n-.5)*(span-.3)
            z1=.97 if rail else .23
            if piers or i in (0,n):
                m.rod((x,y,-5.7),(x,y,z1),.124,DRIFT,"wood",9,.098)
            elif rail:
                m.post(x,y,-.32,z1,.12,c=DRIFT,chamfer=.014)
            if not rail:
                m.rod((x,y,z1-.07),(x,y,z1),.101,IRON,"metal",9)
            if i>0 and rail:
                last=y-(span-.3)/n
                m.beam((x,last,.931),(x,y,.931),.138,.102,OAK,"wood",.012)
                m.beam((x,last,.42),(x,y,.42),.086,.072,OILED)
                if i%2:
                    m.beam((x,last,.05),(x,y,.42),.068,.068,DRIFT)
    return m


def boundary(design,name,ground,parcel, *, gate=True):
    """Follow a cultivated contour, deliberately leave a livestock entrance."""
    x,y,a,b,yaw=parcel
    datum=ground(x,y)
    m=design.mesh("FarmRails_"+name)
    def vertex(u,v):
        off=rotate((u,v,0.),yaw)
        return off[0],off[1],ground(x+off[0],y+off[1])-datum
    corners=[(-a,b),(a,b),(a,-b),(-a,-b),(-a,b)]
    for edge,(s,t) in enumerate(zip(corners,corners[1:])):
        n=2*max(2,round(hypot(t[0]-s[0],t[1]-s[1])/4.95))
        for i in range(n):
            p=vertex(*mix(s,t,i/n))
            q=vertex(*mix(s,t,(i+1)/n))
            m.post(p[0],p[1],p[2]-.34,p[2]+m.rng.uniform(1.,1.16),.116,
                   c=m.varied(DRIFT,.25),chamfer=.009)
            if edge==0 and gate and i==n//2:
                continue
            for k,level in enumerate((.39,.83)):
                if edge==3 and i==n-2 and k:
                    level=.64
                d=(0.,0.,level)
                m.beam(add(p,d),add(q,d),.061,.12,m.varied(OAK,.28))
            if i%5==1:
                m.beam(add(p,(0,0,.33)),add(q,(0,0,.89)),.057,.069,DRIFT)
    return m


def layout(terrain):
    kit=Design("Crossings",3375)
    arch(kit)
    causeway(kit)
    timber(kit,"Footway",12.10,1.91)
    timber(kit,"Jetty",13.4,2.27,False)
    placements=[
        ("Crossing_Bell",(38.,-.6,9.58),0.),
        ("Crossing_Ford",(-27.,-4.,6.98),0.),
        ("Crossing_Footway",(-80.,-68.25,8.33),82.875),
        ("Crossing_Jetty",(-171.,-49.1,5.51),-2.)]
    for i,plot in enumerate(basin.FIELDS):
        name="Field"+str(i)
        boundary(kit,name,terrain.ground,plot)
        placements.append(("FarmRails_"+name,(*plot[:2],terrain.ground(*plot[:2])),0.))
    return kit,placements


def build(terrain,*,refresh=False):
    from Hamlet import workshop
    from common import static_mesh, log
    kit,placements=layout(terrain)
    writer=workshop.Writer()
    # Do not recreate any shared finishes when just refreshing geometry.
    for geometry in kit.meshes.values():
        for key in geometry.sections:
            writer.surface(key)
    writer.refresh=refresh
    writer.bake_all(kit)
    actors=[]
    for name,p,yaw in placements:
        actors.append(static_mesh(writer.assets[name],p,name.replace("_"," "),yaw=yaw,folder="Crossings",
                    tags=["Vale.Crossing."+name],visible=265. if name.startswith("FarmRails") else 840.))
    log(f"{len(actors)} crossings and parcels")
    return actors


if __name__=="__main__":
    from landform import Terrain, OUT
    from Water.field import HydroField
    from common import MAPS
    MAPS.new_blank_map(False)
    build(Terrain(HydroField.load(OUT.parent/"ValeWater"/"Aster.json")),refresh=True)
