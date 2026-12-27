"""Adaptive reuse on Bell Street and Redgum Yard. Distances are centimetres.

The ironwork, gutters, shades, overhead lines and civic street furniture all
attach to the existing district sections. No additional map actors required.
"""
from town_mesh import *
import service_houses as trade

coal = rgb('273234')
gum = rgb('275145')
slip = rgb('e1d8bb')
ochre = rgb('a0442c')
steel = rgb('688082')
umber = rgb('67432e')
mulch = rgb('38271f')


def parapet(i, h, tile, paint, window):
    """Two-storey shops, borrowed from the post office's palette and scale."""
    # Low pitched tiled roof hidden behind the parapet. The downpipe follows
    # the rear wall, with a second pipe on the gable return.
    for sign in (-1, 1):
        x = sign*524
        crossroof(x,h-8,0,h+88,389,858,warm,tile)
        rod(flat,(x,-34,h-7),(x,822,h-7),8,zinc,12)
        pole(x,784,-4,h+1,5,zinc,n=10)
        for z in range(89,h,150):
            box(flat,x,784,z,15,19,4,coal)
    for y in (22,776):
        panel(brick,[(-505,h),(505,h),(0,h+88)],y-10,23,warm)
    box(brick,0,-12,h+58,1024,27,138,warm)
    # Bonded brick pilasters and sandstone string courses.
    for x in (-488,488):
        box(brick,x,-25,(h+139)/2,61,72,h+139,warm)
        for z in (38,347,h+48,h+135):
            box(stone,x,-24,z,80,89,21,ivory)
        pole(x,-25,h+145,21,26,slip,n=12,r2=14)
    for z,d,t in ((366,87,20),(h-6,64,15),(h+41,97,23),(h+121,83,17)):
        box(stone,0,-30,z,1052,d,t,warm)
    for j in range(-10,11):
        box(stone,j*43,-52,h+16,20,43,23,ivory)
    for x in (-311,0,311):
        if not x and i==trade.DISPATCH:
            continue
        box(stone,x,-23,h*.5+183,145,22,157,warm)
        window(x,-28,h*.5+183,131,152,False,paint)
        for s in (-1,1):
            box(stone,x+s*75,-42,h*.5+182,13,22,166,warm)
        box(stone,x,-48,h*.5+272,185,42,18,ivory)
    if i not in (trade.WORKSHOP,trade.DEPOT):
        # A sunburst on one pair of fronts, restrained recessed bands elsewhere.
        if i in (trade.PRESS,trade.DISPATCH):
            panel(brick,[(-254,h+125),(254,h+125),(0,h+225)],-29,44,warm)
            for s in (-1,1):
                rail(stone,(s*267,-15,h+122),(0,-15,h+228),67,17,ivory)
            trade.ring(0,-37,h+144,40,6,paint,5,16,0,m.pi)
            for j in range(7):
                a=j*m.pi/6
                rail(flat,(0,-39,h+144),(36*m.cos(a),-39,h+144+36*m.sin(a)),4,4,paint)
        for x in (-336,0,336):
            box(stone,x,-29,h+83,211,12,43,ivory)
            box(flat,x,-36,h+83,187,4,27,paint)
        # Cast-iron balcony. Leave space behind the blade sign and clock.
        for s in (-1,1):
            x=s*290
            box(wood,x,-83,384,287,125,14,walnut)
            for dx in (-136,136):
                rail(flat,(x+dx,-17,312),(x+dx,-129,380),8,8,coal)
                rail(flat,(x+dx,-144,462),(x+dx,-22,462),5,7,coal)
                for j in range(7):
                    pole(x+dx,-143+18*j,387,76,1.8,coal,n=6)
            for z in (396,453,463):
                box(flat,x,-143,z,278,6,5,coal)
            for j in range(11):
                pole(x+24*j-120,-143,392,67,1.8,coal,n=6)
                if j<10:trade.ring(x+24*j-108,-143,426,12,2,coal,3,8)
    else:
        # Behind the pulley and cog, a short raised warehouse parapet.
        box(brick,0,-10,h+179,369,46,141,warm)
        box(stone,0,-13,h+257,397,62,18,ivory)
    box(brick,284,585,h+98,81,76,226,honey)
    for z in (193,217):
        box(stone,284,585,h+z,107,99,13,warm)


def retrofit(i, h):
    """Service side of the workshops and a rooftop photovoltaic array."""
    # A galvanised rain tank fed from the shed roof.
    if i in (trade.PRESS,trade.MARKET,trade.WORKSHOP):
        x,y = -238,923
        pole(x,y,-14,31,116,ivory,stone,28)
        pole(x,y,17,217,99,(.56,.64,.59),iron,36)
        for z in (22,224,233):
            pole(x,y,z,4,102,steel,n=36)
        pole(x,y,235,21,103,zinc,iron,32,12)
        pole(x,y,256,7,17,coal,n=14)
        pole(x,y,261,40,5,zinc,n=12)
        rail(flat,(x,y,301),(x,815,326),10,10,zinc)
        pole(x,815,326,h-326,5,zinc,n=12)
        box(flat,x,806,h-6,24,44,21,zinc)
    if i not in (trade.PRESS,trade.MARKET,trade.DISPATCH): return
    for x in (-338,-122,94,310):
        for y in (139,392):
            a=(x,y-52,h+42)
            b=(x,y+52,h+83)
            slope(x,a[1],a[2],b[1],b[2],210,flat,steel)
            slope(x,a[1],a[2]+3,b[1],b[2]+3,204,flat,rgb('233545'))
            for dx in (-68,68):
                for p in (a,b):
                    pole(x+dx,p[1],h,p[2]-h,3,zinc,n=6)
            for j in range(-4,5):
                dx=j*21
                rail(flat,(x+dx,y-51,h+48),(x+dx,y+51,h+88),1.1,.9,zinc)


def entrance(civic):
    # A narrow two-faced enamel nameplate between open riveted trusses.
    colour=rgb('224b58') if civic else rgb('823525')
    for s in (-1,1):
        x=542*s
        box(brick,x,-2500,84,54,67,204,warm)
        for z in (20,181):
            box(stone,x,-2500,z,68,82,21,ivory)
        for dx in (-15,15):
            box(flat,x+dx,-2500,402,9,38,426,colour)
        for j in range(9):
            z=199+j*42
            d=14*(-1)**j
            rail(flat,(x+d,-2500,z),(x-d,-2500,z+42),7,8,coal)
        for z in (201,402,510,618):
            box(flat,x,-2500,z,51,43,16,colour)
        rail(flat,(x,-2500,376),(x-s*145,-2500,521),23,18,colour)
        for z in (514,627):
            box(flat,s*400,-2500,z,358,37,11,colour)
        for j in range(6):
            z=523 if j%2 else 621
            xx=s*(253+49*j)
            rail(flat,(xx,-2500,z),(xx+s*49,-2500,1144-z),13,10,colour)
            rod(flat,(xx,-2517,z),(xx,-2521,z),4,brass,8)
    box(timber,0,-2500,571,512,55,124,walnut)
    for y in (-2530,-2470):
        box(flat,0,y,572,512,9,110,colour)
        for z in (520,623):box(flat,0,y,z,510,12,5,slip)
        for x in (-250,250):box(flat,x,y,572,5,12,106,slip)


def street_beds(civic):
    # Keep centres synchronised with StreetTrees.h. Physical planters take
    # the collisions so the wind-deformed tree canopies remain non-blocking.
    for s in (-1,1):
        for y in ((-1614,940) if civic else (-1614,-355,940)):
            x=s*627
            pole(x,y,0,41,57,warm,stone,16)
            pole(x,y,41,7,62,ivory,stone,16)
            pole(x,y,48,1,53,mulch,n=16)
    if civic:
        # Shaded public seat built around a retained river red gum.
        pole(0,0,3,39,129,warm,stone,32)
        pole(0,0,42,14,115,ivory,stone,32)
        pole(0,0,56,1,102,mulch,n=32)
        for i in range(48):
            def at(r):return (m.cos(i*m.pi/24)*r,m.sin(i*m.pi/24)*r,48)
            rail(wood,at(111),at(163),14,8,honey)
            if not i%4:
                rail(flat,at(154),plus(at(117),(0,0,-29)),6,7,coal)
            if not i%3:
                # Sixteen inset brass telegraph keys, one for each rider
                # who kept the valley connected during the flood.
                x,y,_=at(136)
                pole(x,y,52,1,6.6,coal,n=20)
                pole(x,y,53,1,5.4,brass,n=20)
                rail(flat,plus(at(132),(0,0,6.3)),plus(at(140),(0,0,6.3)),1,.8,umber)


def siding_track():
    """Two retained rails let into the dirt at the old goods yard."""
    for sign in (-1,1):
        x=sign*72
        # Set the crown just proud of the road to avoid a step in the bike lane.
        box(flat,x,-37,-2,13,3676,6,umber)
        box(flat,x,-37,.8,7,3676,1.3,steel)
    for j in range(54):
        y=-1820+j*67
        box(timber,0,y,-4,245,21,9,walnut)
        for s in (-1,1):
            for dx in (-12,12):
                box(flat,72*s+dx,y,.5,10,12,1,umber)
                pole(72*s+dx,y,1,1.2,2.4,coal,n=6)


def flood_bike(x,y):
    """Restored single-speed and telegraph dynamo displayed at the goods shed."""
    # Historic bicycle sits on a plinth with the rear dropout clamped above
    # the generator. Front wheel faces the hoist. Coordinates in the x/z plane.
    tyre=rgb('272523')
    darkred=rgb('782c20')
    copper=rgb('bb6c3e')
    box(timber,x,y,31,232,86,48,walnut)
    box(wood,x,y,57,244,99,5,honey)
    box(flat,x,y-46,31,203,5,37,coal)
    for i in range(16):
        a=x+12*i-90
        rod(flat,(a,y-49,31),(a,y-51,31),4.4,brass,12)
        for dz in (-11,11):
            box(flat,a,y-49,31+dz,10,1,1,slip)
    for side in (-1,1):
        hub=x+side*56
        for r,w,c in ((33,4,tyre),(29,2.5,zinc)):
            trade.ring(hub,y,95,r,w,c,w,44)
        rod(flat,(hub,y-11,95),(hub,y+11,95),3,steel,16)
        for i in range(26):
            t=i*m.tau/26
            rod(flat,(hub,y+3*(-1)**i,95),(hub+29*m.cos(t),y,95+29*m.sin(t)),.21,zinc,4)
        for sign in (-1,1):
            rail(flat,(hub+sign*17,y+sign*15,60),(hub,y+sign*7,95),3,5,coal)
    def tube(a,b,r=1.6,c=darkred):
        rod(flat,(x+a[0],y+a[2],a[1]),(x+b[0],y+b[2],b[1]),r,c,12)
    for s in (-1,1):
        tube((56,95,6*s),(12,90,3*s))
        tube((56,95,6*s),(25,141,1*s))
        tube((-56,95,6*s),(-34,136,3*s))
        tube((12,90,8*s),(18*s+12,90,9*s),1.3,zinc)
        box(flat,x+18*s+12,y+13*s,90,5,11,3,tyre)
    tube((12,90,0),(26,144,0),2.3)
    tube((25,141,0),(-32,141,0),2.2)
    tube((-33,134,0),(12,90,0),2.1)
    tube((-35,132,0),(-30,148,0),2.6)
    tube((-30,148,0),(-31,164,0),1.5,zinc)
    for s in (-1,1):
        tube((-31,164,0),(-28,164,19*s),1.4,zinc)
        tube((-28,164,19*s),(-17,164,25*s),1.9,umber)
    tube((26,144,0),(27,154,0),1.5,zinc)
    rod(flat,(x+16,y,154),(x+34,y,155),3,umber,13,6)
    trade.ring(x+12,y-7,90,10,2,zinc,2,20)
    for s in (-1,1):
        tube((12,90+s*10,-7),(56,95+s*4,-7),.61,coal)
    # Flywheel, belt and copper windings of the generator.
    ax=x+94
    for i in range(10):
        rod(flat,(ax,y-18+i*3,76),(ax,y-15+i*3,76),11 if i%2 else 12,copper,18)
    for dy in (-20,12):
        rod(flat,(ax,y+dy,76),(ax,y+dy+3,76),13,coal,18)
        box(flat,ax,y+dy,61,33,5,4,coal)
    rod(flat,(ax,y-25,76),(ax,y-19,76),4,brass,14)
    for s in (-1,1):
        tube((56+s*3,95+s*5,-11),(94+s*2,76+s*4,-22),1.3,tyre)
        cable=[(94,71,10),(108,73,3),(114,68,-7),(105,62,-21),(85,61,-27)]
        for a,b in zip(cable,cable[1:]):
            tube(plus(a,(0,0,s)),plus(b,(0,0,s)),.7,coal if s<0 else copper)
    # Porcelain insulator and a brass Morse key on a varnished base.
    box(timber,x+66,y-28,62,39,22,5,walnut)
    pole(x+79,y-28,64,10,4,slip,n=12)
    pole(x+64,y-28,64,6,3,brass,n=10)
    tube((49,72,-28),(74,69,-28),1.6,brass)
    pole(x+49,y-28,72,3,4,coal,n=14)


def festoon(a,b,dip):
    def pt(i):
        t=i/24
        return plus(plus(mul(a,1-t),mul(b,t)),(0,0,-4*dip*t*(1-t)))
    for i in range(24):
        rod(flat,pt(i),pt(i+1),.93,coal,5)
        if i%2:
            x,y,z=pt(i)
            pole(x,y,z-12,13,2.4,coal,n=7)
            pole(x,y,z-18,6,5,(.95,.61,.27),lit,n=9,r2=2)
            pole(x,y,z-22,4,2,(.95,.61,.27),lit,n=9,r2=5)


def sail(a,b,c,canvas):
    # The edge cables pull against one another, forming shallow scallops.
    def arc(p,q,r,t):
        edge=plus(mul(p,1-t),mul(q,t))
        return plus(edge,mul(sub(r,edge),.17*t*(1-t)))
    middle=plus(mul(plus(plus(a,b),c),1/3),(0,0,-31))
    for p,q,r in ((a,b,c),(b,c,a),(c,a,b)):
        for i in range(16):
            left,right=arc(p,q,r,i/16),arc(p,q,r,(i+1)/16)
            rod(flat,left,right,2.1,slip,6)
            face(flat,[middle,left,right],canvas)
            face(flat,[middle,right,left],canvas)
    for x,y,z in (a,b,c):
        pole(x,y,z-9,24,6,steel,n=10)


def canopy(civic):
    if civic:
        for y,dy in ((-1690,352),(-721,115),(438,239),(1487,291)):
            festoon((-1020,y,591),(1020,y+dy,553),96)
    else:
        # High tensile shadecloth secured to the old cross-arm poles.
        sail((-687,-1770,638),(687,-1770,534),(687,-600,599),rgb('c5af89'))
        sail((-687,-600,585),(-687,595,643),(687,595,511),rgb('9aa999'))
        sail((687,595,626),(687,1730,539),(-687,1730,637),rgb('d4bb95'))
        for y in (-1770,-600,595,1730):
            festoon((-687,y,488),(687,y,488),65)
