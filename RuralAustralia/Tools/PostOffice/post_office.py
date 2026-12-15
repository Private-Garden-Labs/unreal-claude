"""Wattle Creek post office. Geometry is authored in centimetres, +x right, +y inward.
Build once in the editor. Only the baked assets are used by the standalone game.
"""
import sys
import unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from town_mesh import *
rng.seed(714)

# Verandah and shallow, full-width steps. Top of the floor is z=0.
box(slab,0,655,-50,1860,1340,90,warm)
box(wood,0,655,-2.5,1810,1310,5,(.63,.45,.32))
box(slab,0,-169,-37,1930,328,74,warm)
for j in range(3):
    box(slab,0,-358-42*j,-41-6*j,520+(2*j)*32,55,58-24*j,warm)
for s in (-1,1):
    for j in range(3):box(slab,s*(991+39*j),-167,-42-6*j,46,200,60-24*j,warm)
# Supporting walls with real openings and deep reveals
def wall(axis,at,start,end,holes):
    def seg(l,r,b,t):
        if r<=l:return
        x,y,w,d=((l+r)*.5,at,r-l,32) if axis=='x' else (at,(l+r)*.5,32,r-l)
        box(stone,x,y,(b+t)*.5,w,d,t-b,honey)
        if b==0:box(brick,x,y,23,w+2,d+2,46,warm)
    prev=start
    for p,w,b,t in holes:
        seg(prev,p-w/2,0,505)
        if b:seg(p-w/2,p+w/2,0,b)
        seg(p-w/2,p+w/2,t,505)
        prev=p+w/2
        if not b:continue
        def win(mat,dx,dy,z,ww,dd,h,c):
            if axis=='x':box(mat,p+dx,at+dy,z,ww,dd,h,c)
            else:box(mat,at+dy,p+dx,z,dd,ww,h,c)
        for sign in (-1,1):
            win(flat,sign*(w/2-5),0,(t+b)/2,11,22,t-b,teal)
            win(flat,sign*(w/2+4),-17,(t+b)/2,9,7,t-b+10,trim)
        win(slab,0,0,b,w+38,58,12,warm)
        win(brick,0,0,t+13,w+28,40,26,white)
        win(flat,0,0,t-4,w,18,8,teal)
        win(glass,0,3,(t+b)/2,w-12,1,t-b-10,(.055,.084,.085))
        for dx in (-.25,0,.25):win(flat,dx*w,0,(t+b)/2,5 if dx else 9,10,t-b,teal)
        for f in (0,.34,.68):win(flat,0,0,b+(t-b)*f,w,11,6,teal)
    seg(prev,end,0,505)
wall('x',10,-920,920,[(-638,221,92,299),(-314,154,92,299),(0,246,0,308),(320,152,92,299),(642,218,92,299)])
wall('x',1300,-920,920,[(-640,196,95,320),(-375,136,95,320),(13,185,95,320),(280,155,95,320),(673,198,95,320)])
for s in (-1,1):
    wall('y',905*s,26,1284,[(234,224,87,312),(693,204,89,320),(1040,186,89,320)])
    box(timber,s*904,652,492,41,1315,25,walnut)
    for x in (s*880,):
        for z in range(64,490,48):box(slab,x,2,z,85 if z%96==16 else 65,34,44,warm)
for y in (22,1290):
    box(flat,0,y,461,1900,62,15,trim)
    box(timber,0,y,490,1970,92,30,walnut)
    box(flat,0,y,477,1915,66,8,pine)
    box(timber,0,y,525,1840,25,48,walnut)
    box(flat,0,y-76 if y<100 else y+76,506,2008,12,22,trim)
# Open double doors with raised panels, brass hardware and a divided transom.
for s in (-1,1):
    x=s*118
    box(timber,x,16,152,18,45,304,walnut)
    box(flat,x,-10,152,26,11,307,teal)
    box(timber,x,77,122,9,117,244,green)
    for z in (55,164):
        box(timber,x,77,z,11,88,77 if z<80 else 115,(.13,.25,.20))
        for k in (-1,1):
            box(flat,x,77+k*46,z,12,4,80 if z<80 else 120,teal)
            box(flat,x,77,z+k*(40 if z<80 else 60),12,92,4,teal)
    pole(s*109,122,88,30,2,brass)
    for z in (89,117):rod(flat,(s*109,122,z),(x,122,z),2,brass)
for z in (246,304):box(flat,0,8,z,245,30,11,teal)
for x in range(-90,96,30):box(flat,x,8,275,4,11,52,teal)
box(glass,0,8,276,237,2,53,(.04,.05,.05))

# Main pitched roof, rafters, gable walls, chimney and gutters.
for start,end in [((-80,515),(650,736)),((650,736),(1380,515))]:
    slope(0,*start,*end,2010,c=(.56,.60,.59))
    for x in range(-990,991,110):
        rail(timber,(x,start[0],start[1]-13),(x,end[0],end[1]-13),13,20,walnut)
    for x in (-1002,1002):
        rail(flat,(x,*start),(x,*end),8,24,trim)
rod(flat,(-1010,650,736),(1010,650,736),10,zinc)
for s in (-1,1):
    x=s*905
    for k in range(13):
        box(siding,x,650,511+16*k,33,1300-96*k,16.4,ivory)
    for y in (0,1300):
        rail(timber,(x,y,520),(x,650,722),33,37,walnut)
    for k in range(5):box(flat,x+s*20,650,572+k*13,5,106,7,pine)
for x in (-700,710):
    box(brick,x,835,705,88,74,236,warm)
    box(timber,x,835,578,99,88,18,walnut)
    pole(x,835,120,452,11,black,n=20)
    for z in (136,252,385,490,560):pole(x,835,z,7,13,shade,n=20)
    box(slab,x,835,4,113,116,8,(.43,.41,.38))
    for dx in (-20,20):
        for dy in (-18,18):pole(x+dx,835+dy,8,19,4,black,n=10,r2=6)
    for z,h,r,r2,c in [(24,8,39,39,shade),(32,34,32,41,black),(66,41,41,29,pine),(107,6,36,36,black),(113,10,30,18,shade)]:
        pole(x,835,z,h,r,c,n=32,r2=r2)
    for z in (36,66,103,112):pole(x,835,z,3,42 if z==66 else 35,shade,n=32)
    box(flat,x,796,67,43,9,38,shade)
    box(flat,x,790,67,35,5,29,black)
    for dx in range(-12,13,6):box(flat,x+dx,786,68,2,4,26,zinc)
    rod(flat,(x+18,782,67),(x+31,782,67),2,brass)
    for z,w in ((790,96),(817,109),(834,98)):box(brick,x,835,z,w,w-11,13,white)
    for dx in (-21,21):pole(x+dx,835,838,26,14,rust)
for y in (40,434,878,1260):
    box(timber,0,y,489,1810,20,26,walnut)
    for x in range(-740,900,175):rail(timber,(x,y,486),(x+120,y,494),8,9,walnut)
# Painted timber arcade, cast iron brackets and scalloped fretwork
slope(0,-376,323,8,427,2000,iron,warm)
for x in range(-966,980,92):
    rail(timber,(x,-375,313),(x,5,416),9,15,walnut)
for z,w,h,c in [(310,30,17,teal),(325,21,10,trim),(296,17,9,trim),(286,11,7,pine)]:
    box(flat,0,-353,z,1998,w,h,c)
rod(flat,(-1004,-382,320),(1004,-382,320),7,zinc)
for x in (-928,-472,-213,213,472,928):
    box(flat,x,-307,146,17,17,293,teal)
    for z,r,h,c in ((12,18,24,slab),(40,15,42,flat),(64,17,8,flat),(77,13,12,flat),(249,12,8,flat),(267,14,14,flat),(283,18,18,flat),(301,21,18,flat)):
        box(c,x,-307,z,r*2,r*2,h,warm if c==slab else trim if z in (64,249,283) else teal)
    for s in (-1,1):
        if abs(x+s*100)>980:continue
        rail(flat,(x,-310,218),(x+s*90,-310,300),9,10,teal)
        for n in range(1,6):
            dx=13*n
            box(flat,x+dx*s,-309,257+dx*.42,4,6,77-dx*.88,trim)
        rod(flat,(x+s*35,-316,272),(x+s*35,-303,272),9,teal)
    if abs(x)==928:
        pole(x,-326,0,321,5,zinc)
        rod(flat,(x,-326,319),(x,-380,319),5,zinc)
# Centre pediment and fascia, a raised dispatch clock visible above the canopy
panel(stone,[(-250,324),(250,324),(0,500)],-372,105,warm)
for s in (-1,1):
    crossroof(0 if s==1 else -264,510 if s==1 else 328,264 if s==1 else 0,328 if s==1 else 510,-193,414)
    rail(flat,(0,-400,509),(264*s,-400,326),14,21,teal)
    rail(flat,(0,-410,500),(264*s,-410,317),5,7,trim)
box(flat,0,-380,365,376,17,68,trim)
for z in (330,400):box(flat,0,-390,z,387,17,6,rust)
for x in (-188,188):box(flat,x,-391,365,5,9,66,rust)
# Clock tower with cornices, pyramidal iron cap and spire
box(stone,0,230,670,308,300,352,honey)
for z,w,h,mat,color in [(584,336,18,brick,warm),(604,330,12,slab,warm),(828,330,19,brick,white),(845,363,14,flat,trim),(858,385,15,timber,walnut)]:
    box(mat,0,230,z,w,w,h,color)
for s in (-1,1):
    for y in (87,373):box(slab,s*146,y,718,24,34,211,warm)
quad=[(-202,28,866),(202,28,866),(202,432,866),(-202,432,866)]
for j,p in enumerate(quad):
    face(iron,[p,quad[(j+1)%4],(0,230,1048)],warm,[(0,1),(2,1),(1,0)])
    rail(flat,p,(0,230,1048),8,7,zinc)
pole(0,230,1043,87,6,shade,r2=1)
pole(0,230,1050,19,14,brass,r2=8)
for front in (True,False):
    def dial(x,y,z):return (x,80-y,717+z) if front else (-154-y,230-x,717+z)
    for d,r,c in ((5,101,black),(9,96,brass),(12,91,pine),(14,84,trim)):
        rod(flat,dial(0,d-5,0),dial(0,d,0),r,c,64)
    for i in range(60):
        a,b=m.sin(i*m.pi/30),m.cos(i*m.pi/30)
        t=60 if i%5==0 else 76
        rail(flat,dial(t*a,16,t*b),dial(81*a,16,81*b),5 if i%5==0 else 2,3,pine)
    for x,z,w in ((-40,26,8),(51,40,5)):rail(flat,dial(-x*.16,20,-z*.16),dial(x,20,z),w,w,black)
    rod(flat,dial(0,18,0),dial(0,25,0),8,brass)
# Rainwater tank, tap and timber cradle
tx,ty=1160,91
for dx in (-84,0,84):
    for dy in (-84,84):beam(tx+dx,ty+dy,-60,40,22,22,walnut)
    box(timber,tx+dx,ty,43,22,259,13,walnut)
pole(tx,ty,49,234,121,(.84,.85,.85),iron,52)
for z in range(50,284,14):pole(tx,ty,z,4,123,zinc,n=44)
pole(tx,ty,280,30,125,zinc,n=40,r2=19)
pole(tx,ty,306,9,23,shade)
rod(flat,(tx,ty-120,76),(tx,ty-150,76),4,brass)
pole(tx,ty-148,68,16,4,brass)
# Classic enamel street posting box
x,y=-365,-448
for b,h,r,color,r2 in [(-52,22,43,black,43),(-30,18,40,red,34),(-12,135,34,red,34),(113,6,40,rust,40),(121,7,44,red,44),(128,13,44,red,21),(141,5,21,rust,6)]:
    pole(x,y,b,h,r,color,n=32,r2=r2)
box(flat,x,y-33,84,47,5,23,rust)
box(flat,x,y-37,84,39,4,12,black)
box(flat,x,y-40,94,50,12,4,red)
box(flat,x,y-34,40,31,3,41,trim)
for i in range(6):box(flat,x,y-36,53-4*i,20 if i else 24,1,1.3,black)
# Front bench, porch shutters and wall fixtures
for x in (696,-696):
    for dx in (-79,79):
        for dy in (-149,-93):beam(x+dx,dy,0,48,8,7,walnut)
        rail(flat,(x+dx,-94,40),(x+dx,-86,117),6,7,pine)
    for i in range(5):box(wood,x,-149+13*i,48,189,12,6,warm)
    for i in range(4):box(timber,x,-90+1.5*i,66+i*13,189,5,11,warm)
for x in (-789,-487,487,789):
    box(timber,x,-18,195,66,8,209,green)
    for i in range(17):box(flat,x,-24,102+i*11,55,6,7,teal)
    for z in (109,277):box(flat,x,-28,z,48,4,5,pine)
# Extra work on the building's public face
for x in (-161,161):
    box(flat,x,-18,224,15,12,37,pine)
    box(flat,x,-37,237,6,49,6,black)
    pole(x,-51,196,37,11,(1,.68,.31),lit,8,14)
    pole(x,-51,232,13,19,pine,n=8,r2=6)
    for z in (194,230):pole(x,-51,z,5,15,black,n=8)
    for dx in (-9,9):pole(x+dx,-61,195,37,1,black)
# The telegraph line ends at glazed insulators on the side of the post office.
for x in (-1330,1430):
    pole(x,-667,-68,750,14,walnut,timber,14,9)
    for z in (570,632):
        box(timber,x,-667,z,195,14,14,walnut)
        for s in (-1,1):
            rail(flat,(x,-677,z-63),(x+69*s,-677,z),5,4,zinc)
            for dx in (40,83):
                pole(x+dx*s,-665,z+5,23,2,shade)
                for off in (15,23):pole(x+dx*s,-665,z+off,7,6,teal,r2=4)
    for dx,z in ((-83,662),(83,662),(40,600)):
        def wirepoint(i):
            t=i/20
            return (x+dx,-667+2370*t,z-295*t*(1-t))
        for j in range(20):rod(flat,wirepoint(j),wirepoint(j+1),.7,black,5)
        pole(x+dx,1703,z-16,16,6,teal)
    pole(x,1703,-70,745,14,walnut,timber,14,10)
    for z in (576,640):box(timber,x,1703,z,202,15,16,walnut)
# Fence panels for the isolated workshop level. The district has its own roadside fences.
fence_first=len(data[timber])
for s in (-1,1):
    for j in range(10):
        x,y=s*1920,-2470+j*390
        beam(x,y,-65,88,17,17,walnut)
        if j:
            for z in (16,63):
                rail(timber,(x+s*8,y-390,z),(x+s*8,y,z+1),9,15,warm)
    for j in range(7):
        x,y=s*(1081+277*j),-889
        beam(x,y,-63,80,17,17,walnut)
        if j:
            for z in (7,55):
                rail(timber,(x-s*277,y,z),(x,y,z),9,15,warm)
fence_last=len(data[timber])
# Lobby with a public sorting counter at left and a dedicated glass-panel workroom.
for y,d in ((670,500),(1232,104)):box(siding,-310,y,236,23,d,472,warm)
box(siding,-310,1050,380,23,260,184,warm)
for y in (920,1180):beam(-310,y,0,290,38,19,walnut)
box(timber,-310,1050,293,39,267,22,walnut)
for x in (-865,-310,875):
    for y in (415,853,1240):
        beam(x,y,0,496,25,25,walnut)
        box(flat,x,y,27,34,34,54,pine)
        box(timber,x,y,448,48,46,22,walnut)
for x,w in ((-606,577),(-202,222),(769,240)):
    box(siding,x,426,228,w,23,456,warm)
    for z in (12,96,113):box(timber,x,426,z,w,33,12,walnut)
for x in (-88,646):
    beam(x,426,0,443,25,36,walnut)
    for s in (-1,1):rail(timber,(x,426,316),(x+s*108,426,413),14,17,walnut)
box(timber,272,426,437,1210,34,98,walnut)
box(flat,268,403,432,440,14,54,teal)
for z in (404,460):box(flat,268,394,z,448,8,4,brass)
# Counter and brass fittings
box(timber,-615,315,53,517,72,106,walnut)
for x in range(-830,-365,90):
    box(timber,x,276,53,78,8,81,white)
    box(flat,x,270,53,66,6,70,teal)
for z in (8,101):box(flat,-615,269,z,525,12,9,pine)
box(wood,-615,313,110,555,97,11,warm)
box(flat,-615,263,112,555,3,3,brass)
pole(-470,301,116,3,12,black)
pole(-470,301,119,8,10,brass,r2=5)
pole(-470,301,127,4,2,black)
# Pigeonholes with individual envelopes
def cubbies(cx,y,z,cols,rows,scale=1):
    w,h=cols*32*scale,rows*23*scale
    box(flat,cx,y,z+h/2,w,6,h,black)
    for j in range(rows+1):
        box(timber,cx,y-16,z+j*23*scale,w+8,37,3,walnut)
    for i in range(cols+1):
        x=cx-w*.5+i*32*scale
        box(timber,x,y-17,z+h/2,4,36,h+3,warm)
        if i==cols:continue
        for j in range(rows):
            zz=z+j*23*scale
            box(flat,x+16*scale,y-36,zz,13,2,3.8,brass)
            if rng.random()<.54:
                for k in range(rng.randint(1,4)):
                    box(flat,x+16*scale+rng.uniform(-1,1),y-23+rng.uniform(-3,1),zz+3+2.1*k,rng.uniform(17,23),20,1.9,rng.choice([trim,rgb('b89269'),rgb('fff1da')]))
cubbies(-605,410,127,14,6,1.13)
box(flat,-603,397,337,345,12,43,rust)
# Interior map ledge, sorting table and outgoing parcels
def parcel(x,y,z,w,d,h):
    box(flat,x,y,z+h*.5,w,d,h,rng.choice([rgb('bd864c'),rgb('b59169'),rgb('d2aa78')]))
    box(flat,x,y,z+h*.5,1.1,d+1,h+1,trim)
    box(flat,x,y,z+h*.5,w+1,d+1,1.5,trim)
    box(flat,x+w*.24,y-d/2-.6,z+h*.7,w*.26,.7,h*.24,ivory)
    box(flat,x+w*.24,y-d/2-1,z+h*.7,w*.16,.5,1,black)
for x,y in [(-720,295),(-775,308),(-165,564),(-150,624),(-741,327)]:
    parcel(x,y,116 if y<400 else 94,47,38,28)
for x,y,w,d in ((-185,643,121,300),(773,616,110,251),(-600,648,392,119)):
    box(wood,x,y,89,w,d,10,warm)
    for i in (-1,1):
        for j in (-1,1):beam(x+i*(w*.5-10),y+j*(d*.5-10),0,87,10,10,walnut)
    for i in range(11):
        xx=x-15+i*.36+rng.uniform(-1,1)
        yy=y+32+i*.38+rng.uniform(-1,1)
        box(flat,xx,yy,94+i*.34,23,29,.45,trim)
for yy in (578,646,721):
    parcel(771,yy,94,56,46,32)
for i in range(3):parcel(-197,872,40*i+1,78,57,38)
# Sorting room access via doorway through the rear partition
# (wall above is divided before mesh generation)
cubbies(-594,1278,104,11,6,1.08)
# Office beams and drop lamps
for x in (-570,282,710):
    for y in (149,663,1210):
        if (x==710 and y==149) or (x==282 and y==1210):continue
        pole(x,y,421,161 if y==149 else 146 if y==1210 else 313,1.4,black,n=8)
        pole(x,y,391,31,34,teal,r2=7,n=22)
        pole(x,y,389,3,30,(1,.76,.44),lit,24)
        pole(x,y,379,11,9,(1,.69,.34),lit,16,12)
# Twin steel feet of the primary pane. Second pane is projected.
for x in (-82,239):
    box(flat,x,1080,4,46,38,8,shade)
    box(flat,x,1080,18,30,10,27,zinc)
    box(flat,x,1073,22,30,3,9,pine)
# A back wall rail with industrial fixtures behind the screens
for x in (-269,865):
    pole(x,1240,0,462,5,zinc)
for z in (44,359):box(timber,285,1260,z,1166,12,12,walnut)

# Roller blinds soften the light behind the reading station. Striped cloth and
# the bottom rails leave a view of the gum trees through the lower sash.
for x,w,h in ((13,179,128),(280,153,86),(673,195,149),(-640,196,154),(-375,136,135)):
    box(timber,x,1250,328,w+21,28,21,walnut)
    box(flat,x,1248,315-h*.5,w+3,3,h,rgb('c0ab82'))
    for dx in (-w*.5+7,w*.5-7):
        box(flat,x+dx,1246,315-h*.5,3,2,h,pine)
    box(flat,x,1247,314-h,w+4,7,5,teal)
    pole(x,1244,280-h,34,.5,brass,n=6)
    pole(x,1244,274-h,6,2,walnut,n=10,r2=1)
# Roll-top pigeonhole desk against the south wall of the office.
def desk(x,y):
    for dx in (-93,93):
        box(timber,x+dx,y,40,58,87,80,walnut)
        for i in range(4):
            z=13+18*i
            box(timber,x+dx,y-44,z,51,5,16,honey)
            box(flat,x+dx,y-47,z,16,2,6,brass)
            box(flat,x+dx,y-49,z,11,2,3,trim)
            rod(flat,(x+dx-7,y-50,z-5),(x+dx+7,y-50,z-5),1.2,brass)
    box(wood,x,y,83,261,98,8,honey)
    box(flat,x,y-50,84,260,3,2,brass)
    box(flat,x,y-12,88,103,54,1.6,pine)
    for j in range(5):box(flat,x+12+j,y-12+j*.5,89+j*.35,26,34,.31,trim)
    rod(flat,(x-27,y-30,90),(x-22,y+1,90),1,black)
    for dx in (-118,-54,0,54,118):beam(x+dx,y+37,87,129,4,30,walnut)
    for dz in (106,130):box(timber,x,y+37,dz,242,30,4,walnut)
    for dx in (-75,37,77,-25):
        for i in range(4):box(flat,x+dx,y+33,89+2.7*i,31,22,2.4,trim)
    pole(x-92,y-10,87,6,16,brass,n=32,r2=12)
    pole(x-92,y-10,93,42,2,brass)
    pole(x-92,y-10,123,3,6,brass)
    rod(flat,(x-113,y-10,134),(x-71,y-10,134),1.5,brass)
    rod(flat,(x-109,y-10,134),(x-75,y-10,134),10,teal,40)
    # Telegraph key, contact, finger knob, binding posts and paper roll.
    box(timber,x+55,y-27,90,54,30,6,walnut)
    for dx in (35,68,75):
        pole(x+dx,y-32,93,6,2,brass)
    for dy in (-29,-35):
        box(flat,x+53,y+dy,98,4,3,10,brass)
    rail(flat,(x+32,y-32,102),(x+69,y-32,100),2,2,zinc)
    pole(x+33,y-32,102,4,5,black,n=20)
    rod(flat,(x+58,y-22,100),(x+73,y-22,100),6,trim,22)
    box(flat,x+50,y-22,95,24,7,2,brass)
    box(lit,x-92,y-10,125,32,12,3,trim)
    for dx in (66,83,100):
        pole(x+dx,y-16,87,13,6,pine,r2=5)
        pole(x+dx,y-16,100,6,3,brass)
    # Slatted chair, slightly pulled back from the desk.
    for i in (-1,1):
        for j in (-1,1):
            rail(timber,(x+i*25,y-88+j*25,0),(x+i*20,y-88+j*20,48),5,5,walnut)
        rail(timber,(x+i*20,y-108,41),(x+i*20,y-117,108),5,5,walnut)
    box(timber,x,y-88,47,51,49,6,walnut)
    box(flat,x,y-88,52,47,44,5,teal)
    for i in range(-2,3):
        rail(timber,(x+i*7,y-108,48),(x+i*7,y-117,104),3,3,honey)
    box(timber,x,y-117,103,48,6,13,walnut)
desk(491,280)
# Tall ledgers next to the window and a low run of timber storage.
def ledgers(x,y,rows):
    box(timber,x,y+20,rows*23+10,189,6,rows*46+20,walnut)
    for dx in (-95,95):beam(x+dx,y,0,rows*46+20,7,48,walnut)
    for j in range(rows+1):
        box(timber,x,y,j*46+10,200,48,7,honey)
        if j==rows:break
        x0=x-87
        while x0<x+75:
            w,h=rng.uniform(6,14),rng.uniform(27,39)
            z=14+j*46
            y0=y+rng.uniform(-4,1)
            c=rng.choice([teal,rust,pine,rgb('5f472d'),rgb('534636'),rgb('884635')])
            box(flat,x0+w*.5,y0,z+h*.5,w-.7,34,h,c)
            for dz in (6,h-6,h-9):box(flat,x0+w*.5,y0-17,z+dz,w-.9,1,1,brass)
            box(flat,x0+w*.5,y0-17,z+h*.53,w*.67,1,7,trim)
            x0+=w
ledgers(776,393,6)
ledgers(-190,1225,4)
for x,y in ((-839,155),(816,984),(-132,341)):
    pole(x,y,0,5,29,pine)
    pole(x,y,4,63,26,rust,timber,24,39)
    pole(x,y,61,10,40,teal,n=24)
    pole(x,y,70,2,35,shade,n=22)
for x in (-585,607):
    box(timber,x,-404,-24,298,121,25,(.13,.14,.12))
    for dx in (-151,151):
        beam(x+dx,-471,-55,0,14,15,walnut)
    for z in (-27,-10):
        box(timber,x,-471,z,318,9,16,warm)
        for dx in (-154,154):box(timber,x+dx,-406,z,10,126,16,warm)
# Town bulletin beside the counter.
def bulletin(x,y):
    box(timber,x,y,202,155,8,149,walnut)
    box(flat,x,y-5,202,141,3,135,rgb('5e4330'))
    for i in range(3):
        for j in range(2):
            xx=x+(i-1)*43+rng.uniform(-2,2)
            zz=201+(j-.5)*60+rng.uniform(-4,4)
            box(flat,xx,y-7,zz,37,1,51,rng.choice([trim,ivory,rgb('b9c9b0')]))
            box(flat,xx,y-8,zz+15,21,1,3,rust)
            for k in range(6):box(flat,xx,y-8,zz+6-k*4,rng.uniform(16,30),1,.75,shade)
            rod(flat,(xx,y-7,zz+22),(xx,y-10,zz+22),1,brass,n=6)
bulletin(-200,400)
# Rebuild the base scene, then run villages.py to populate the surrounding regions.
def build():
    assets={names[k]:bake(k,faces) for k,faces in data.items()}
    w=maps.load_map('/Game/RuralAustralia/Maps/RuralAustralia_Example_03')
    assert w
    start,=u.GameplayStatics.get_all_actors_of_class(w,u.PlayerStart)
    start.modify()
    start.set_actor_location_and_rotation(pos(-10,540,103),u.Rotator(0,-2,175.5),False,True)
    for k,asset in assets.items():
        a=place(asset,origin,k)
        if k in ('lit','glass'):
            a.static_mesh_component.set_cast_shadow(False)
        if k=='lit':a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    for i,(x,y,z,lum,radius) in enumerate([(-570,149,348,3350,701),(282,150,345,3400,780),(-547,734,355,3150,820),(280,650,362,4100,860),(713,709,332,2000,605),(-575,1170,335,2400,615),(288,1170,348,3200,810),(-162,-64,214,220,217),(162,-64,214,220,217)]):
        a=spawn(u.PointLight,pos(x,y,z),'Bulb '+str(i))
        c=a.point_light_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_editor_property('intensity_units',u.LightUnits.LUMENS)
        c.set_intensity(lum*(.095 if i in (3,6) else .16 if y>0 else .30))
        c.set_attenuation_radius(radius)
        c.set_light_color(u.LinearColor(.61,.85,1) if i==6 else u.LinearColor(1,.80,.59))
        c.set_source_radius(19)
        c.set_cast_shadows(i in (0,1,3))
    # Reuse the game's native eucalyptus silhouettes and grass trees.
    sources={}
    for a in u.GameplayStatics.get_all_actors_of_class(w,u.StaticMeshActor):
        asset=a.static_mesh_component.static_mesh
        if asset:sources[asset.get_name()]=asset
    def plant(name,x,y,scale,idx,z=-44):
        if name not in sources:
            log('no '+name)
            return
        a=place(sources[name],pos(x,y,z),'Plant '+str(idx))
        a.set_actor_rotation(u.Rotator(0,0,rng.uniform(0,360)),False)
        a.set_actor_scale3d(V(scale,scale,scale))
    for j,(x,y,size) in enumerate([(-1457,-484,.98),(1620,-558,.85),(-1820,1094,1.05),(1789,888,.97),(-1045,-1452,.79),(1369,-1593,1.03)]):
        plant('SM_Tree_M_0'+str(1+j%4),x,y,size,j)
    for j in range(28):
        x=rng.choice((-1,1))*rng.uniform(1140,2260)
        plant('SM_GrassTree_0'+str(1+j%4),x,rng.uniform(-1700,1230),rng.uniform(.24,.62),10+j)
    for i,(x,y) in enumerate(((-839,155),(816,984),(-132,341))):
        plant('SM_GrassTree_03',x,y,.61,60+i,70)
    for j in range(59):
        x=rng.choice([-1,1])*rng.uniform(2280,5750)
        y=rng.uniform(-3610,1700)
        plant('SM_Tree_M_0'+str(j%4+1),x,y,rng.uniform(.36,1.2),100+j)
    for j in range(18):
        plant('SM_GrassTree_03',(-585 if j<9 else 607)+29*(j%9-4),rng.uniform(-433,-369),rng.uniform(.37,.69),170+j,-13)
    for j in range(39):
        plant('SM_Tree_M_0'+str(1+j%4),rng.uniform(-4150,4150),rng.uniform(-6830,-3210),rng.uniform(.50,1.04),200+j)
    foliage=defaultdict(list)
    def tuft(x,y,z,scale,letters='ABCDGHJ'):
        s=scale*rng.uniform(.53,1.1)
        foliage[rng.choice(letters)].append(u.Transform(pos(x,y,z),u.Rotator(0,0,rng.uniform(-180,180)),V(s,s,s)))
    for i in range(140):
        tuft(rng.choice([-1,1])*rng.uniform(463,726),rng.uniform(-454,-366),-14,.82)
    for i in range(170):
        x=rng.choice([-1,1])*rng.uniform(1190,3580)
        y=rng.uniform(-2570,1440)
        for j in range(22):tuft(x+rng.gauss(0,82),y+rng.gauss(0,99),-42,1.35)
    for i in range(35):
        x=rng.choice([-1,1])*rng.uniform(726,1220)
        y=rng.uniform(-2270,-553)
        for j in range(20):tuft(x+rng.gauss(0,46),y+rng.gauss(0,55),-42,.94)
    for tag,group in foliage.items():
        ft=u.load_asset('/Game/RuralAustralia/Scatter/FoliageTypes/FT_Scatter_01_'+tag)
        u.InstancedFoliageActor.add_instances(w,ft,group)
    log('Grass clumps '+str(sum(map(len,foliage.values()))))
    # Marker separates the authored building transform from the runtime performance.
    anchor=spawn(u.TargetPoint,origin,'Station origin')
    anchor.set_editor_property('tags',['WattleCreek'])
    assert maps.save_map(w,target)
    log('Saved '+target)
if __name__=='__main__':build()
