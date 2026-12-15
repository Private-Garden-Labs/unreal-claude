"""Two connected regional villages. Centimetres. Run after the post-office level exists."""
import sys
import unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from town_mesh import *
import service_houses as trade

cobble,tile,plaster=10,11,12
names.extend(['cobblestone_square','clay_roof_tiles','white_rough_plaster'])
tiles.extend([160,256,268])
street=19300
mid=-4781
distance=6800
oak=(.54,.34,.19)
ebony=(.22,.13,.075)
gold=rgb('efb451')
ink=rgb('26262b')
slate=rgb('365266')
bone=rgb('fff1d2')
navy=rgb('1e3b61')
wine=rgb('832e33')
sage=rgb('477865')
blue=rgb('1859a8')
def orient(start,x,y,side):
    # Rotate a finished shop so its outward face addresses the street.
    if not side and not x and not y:return
    def rotate(p):
        a,b,c=p
        return (side*b,-side*a,c) if side else p
    for key,faces in data.items():
        for k in range(start.get(key,0),len(faces)):
            ps,no,c,uv=faces[k]
            faces[k]=([plus(rotate(p),(x,y,0)) for p in ps],rotate(no),c,uv)
def mark():return {k:len(v) for k,v in data.items()}
def lintel(x,y,z,w,color):
    box(timber,x,y,z,w+28,18,19,ebony)
    box(flat,x,y-10,z-1,w+33,7,5,color)
def window(x,y,z,w,h,eu,paint,flowers=False,opening=False):
    # Window reveal, painted sash, interior curtains, opening shutters.
    if not opening:box(flat,x,y,z,w,14,h,ink)
    box(glass,x,y-9,z,w-6,1,h-6,(.07,.11,.14))
    for k in (-1,1):
        box(flat,x+k*(w/2-3),y-13,z,9,10,h+10,bone)
        box(flat,x,y-13,z+k*(h/2-3),w,11,10,bone)
        if eu:
            box(timber,x+k*(w/2+21),y-11,z,32,8,h+4,warm)
            for i in range(10):box(flat,x+k*(w/2+21),y-16,z+h*(i-4.5)/10,34,4,h*.09,paint)
            for dz in (-h*.34,h*.34):box(flat,x+k*(w/2+21),y-21,z+dz,34,6,6,ebony)
    for dx in ((-.23,0,.23) if w>185 else (0,)):
        box(flat,x+dx*w,y-16,z,4,8,h,bone)
    for dz in (-.17,.17):box(flat,x,y-15,z+dz*h,w,7,4,bone)
    box(stone if eu else timber,x,y-8,z-h*.5-6,w+34,48,13,warm)
    lintel(x,y,z+h*.5+7,w,paint)
    if flowers:
        zz=z-h*.5-5
        box(timber,x,y-44,zz,w+20,29,25,oak)
        for j in (-1,1):box(flat,x,y-60,zz+9*j,w+22,4,4,paint)
        for i in range(14):
            xx=x+rng.uniform(-w*.5,w*.5)
            b=zz+rng.uniform(24,44)
            leaf=rng.choice([sage,pine,teal])
            rail(flat,(xx,y-45,zz+12),(xx,y-50,b),2,3,leaf)
            for dx in (-10,10):
                rail(flat,(xx,y-49,b-9),(xx+dx,y-56,b-4),9,3,leaf)
            petals=rng.choice([bone,rgb('db5039'),rgb('d8a536'),rgb('b72134')])
            for j in range(5):
                a=j*2*m.pi/5
                rod(flat,(xx,y-50,b),(xx+5*m.cos(a),y-54,b+5*m.sin(a)),1.6,petals,5,3.8)
def transom(x,y,z,w,h):
    box(glass,x,y,z,w,1,h,(.06,.12,.13))
    for k in (-1,1):box(flat,x,y,z+k*h*.5,w+14,16,8,teal)
    for k in range(-2,3):box(flat,x+k*w*.2,y,z,4,10,h,brass)
def surround(y,d=0):
    for x in (-123,123):
        beam(x,y,0,295,19,32,oak)
        for z in (22,246,287):box(timber,x,y,z,28,47,19,ebony)
    lintel(0,y,247,237,trim)
    transom(0,y,269,225,38)
    # Both leaves are fixed open. Brass pulls sit outside the walking lane.
    for s in (-1,1):
        box(timber,s*115,y+70,124,10,110,239,walnut)
        for z in (66,175):
            box(flat,s*110,y+70,z,5,85,91,teal)
            for k in (-1,1):box(flat,s*107,y+70,z+k*42,5,90,6,brass)
        pole(101*s,y+109,90,28,2,brass,n=7)
def lantern(x,y,z,style):
    box(flat,x,y,z+22,9,62,7,ink)
    pole(x,y-25,z-15,37,11,(1,.69,.32),lit,8,15)
    pole(x,y-25,z+22,15,20,style,n=8,r2=4)
    for k in (-1,1):pole(x+k*10,y-35,z-15,37,1.3,ink,n=5)
    pole(x,y-25,z-20,6,14,ink,n=8)
def clockface(y,z,r):
    for d,rad,col in ((0,r,ebony),(7,r*.95,brass),(11,r*.86,bone)):
        rod(flat,(0,y-d+4,z),(0,y-d,z),rad,col,40)
    for i in range(12):
        a=m.pi*i/6
        rail(flat,(r*.68*m.sin(a),y-14,z+r*.68*m.cos(a)),(r*.8*m.sin(a),y-14,z+r*.8*m.cos(a)),5,5,ink)
    for dx,dz in ((-.52,.25),(.44,.55)):
        rail(flat,(0,y-18,z),(r*dx,y-18,z+r*dz),7,8,ink)
    rod(flat,(0,y-21,z),(0,y-26,z),7,gold,10)
def packing_case(x,y,z,w=78,d=62,h=64):
    box(timber,x,y,z+h/2,w,d,h,honey)
    for k in (-1,1):
        box(timber,x+k*(w*.5-4),y,z+h*.5,9,d+5,h,walnut)
        box(timber,x,y,z+h/2+k*(h/2-5),w+3,d+4,9,walnut)
    rail(timber,(x-w*.4,y-d*.5-3,z+10),(x+w*.4,y-d*.5-3,z+h-9),4,7,oak)
    box(flat,x+w*.22,y-d*.5-6,z+h*.33,w*.23,2,12,bone)
def interior(i,eu):
    # Distinct workplaces. The back wall is reserved for the live service panel.
    for side in (-1,1):
        for y in (35,361,726):
            beam(side*471,y,5,362,22,22,ebony)
        for z in (22,106,354):
            box(timber,side*471,384,z,18,758,16,walnut)
    trade.interior(i,eu,packing_case)
    box(timber,0,754,168,553,22,326,walnut)
    box(flat,0,738,171,518,12,283,pine)
    for z in (39,304):box(flat,0,730,z,522,6,5,brass)
    for y in (111,417,693):
        box(timber,0,y,338,974,24,24,ebony)
    if i!=trade.LIBRARY:
        pole(0,395,308,47,2,ink,n=8)
        pole(0,395,283,26,34,teal,n=18,r2=7)
        pole(0,395,281,3,29,(1,.74,.39),lit,16)
def house(eu,i,side,along):
    first=mark()
    library=i==trade.LIBRARY
    paint=([navy,rust,sage,slate,wine,teal,rgb('9b5729')] if eu else
           [wine,teal,rgb('995133'),navy,rgb('5c6e69'),rust,rgb('48646b')])[i]
    tint=([(1,.82,.59),(1,.95,.81),(.81,.8,.65),(.93,.68,.42),(1,.8,.66),(.86,.95,.97),(1,.92,.78)] if eu else
          [(.96,.72,.44),(.37,.68,.62),(.96,.46,.23),(.62,.75,.91),(.86,.77,.57),(.78,.28,.16),(.74,.87,.94)])[i]
    wall=brick if library or i==trade.WORKSHOP else plaster if eu else siding
    if wall==brick:tint=warm if library else honey
    h=710 if library else ([0,609,690,666,615,690,642] if eu else [0,392,576,404,492,625,367])[i]
    # Floor at 7 cm above terrain. Through doors and solid surrounding walls.
    box(stone,0,395,-14,1034,808,35,warm)
    box(wood,0,398,4,1006,794,6,oak)
    box(wall,0,785,h*.5,1020,28,h,tint)
    for s in (-1,1):
        box(wall,493*s,390,h*.5,31,780,h,tint)
        width=175 if eu else 235
        for a,b in ((125,319-width/2),(319+width/2,508)):
            box(wall,s*(a+b)/2,0,h*.5,b-a,32,h,tint)
        box(wall,319*s,0,49,width,32,98,tint)
        box(wall,319*s,0,(h+247)*.5,width,32,h-247,tint)
        box(stone if eu else brick,319*s,-2,34,388,36,62,warm)
        for y in (0,388,782):
            beam(s*507,y,0,h+14,26,31,ebony if eu else walnut)
        for z in (40,341,h-24):box(timber,s*505,388,z,21,798,17,walnut)
        for y in (205,569):
            q=mark()
            window(0,0,186,159,153,eu,paint)
            orient(q,511*s,y,s)
    box(wall,0,0,(h+293)/2,258,32,h-293,tint)
    box(wood,0,387,360,987,770,14,oak)
    surround(0)
    for s in (-1,1):
        window(s*319,-18,172,175 if eu else 235,152,eu,paint,eu,True)
        lantern(s*151,-31,215,paint)
    for z in (66,h-12):box(timber,0 if z>80 else 313,-20,z,1052 if z>80 else 367,24,18,walnut)
    box(timber,-313,-20,66,367,24,18,walnut)
    # Shared enamel sign backing and raised trim.
    mount=-38 if eu else -253
    box(timber,0,mount,330,614,36,89,ebony)
    box(flat,0,mount-21,330,596,10,76,paint)
    for z in (297,363):box(flat,0,mount-28,z,586,3,4,gold)
    for x in (-288,288):box(flat,x,mount-29,330,4,4,64,gold)
    interior(i,eu)
    if library:
        trade.library(eu,h,tile)
    elif eu:
        peak=h+([425,369,402,363,430,389,357][i])
        # Plastered half timbering with diagonal bracing and a projecting gable.
        for z in (368,h-10):box(timber,0,-26,z,1060,36,26,ebony)
        for x in (-491,-176,176,491):beam(x,-36,365,h,19,22,ebony)
        for s in (-1,1):
            rail(timber,(s*185,-38,379),(s*465,-38,h-24),17,18,walnut)
            rail(timber,(s*462,-42,379),(s*200,-42,h-24),17,18,walnut)
        for x in (-333,0,333):window(x,-55,h*.5+177,108,151,True,paint,True)
        for y in (-37,770):panel(plaster,[(-506,h),(506,h),(0,peak)],y,29,tint)
        for x in (-362,-208,0,208,362):beam(x,-48,h,peak-abs(x)*(peak-h)/510,17,19,ebony)
        for z in (h+16,h+143):
            box(timber,0,-52,z,(peak-z)*1026/(peak-h),21,20,ebony)
        for k in (-1,1):
            # Clay tiles follow each pitch with a ridge cap and bargeboards.
            ridge=peak+26
            low=h-20
            if k<0:crossroof(-565,low,0,ridge,371,1005,warm,tile)
            else:crossroof(0,ridge,565,low,371,1005,warm,tile)
            rail(timber,(k*564,-132,low),(0,-132,ridge),28,32,ebony)
            rail(timber,(k*564,875,low),(0,875,ridge),25,27,ebony)
            rod(flat,(k*555,-129,low),(k*555,866,low),8,zinc,10)
            pole(k*527,-18,0,h-4,6,zinc,n=10)
        rod(flat,(0,-145,ridge),(0,890,ridge),13,rust,12)
        if i not in (trade.DEPOT,trade.WORKSHOP):window(0,-62,h+122,83,116,False,paint)
        box(brick,297,511,h+228,84,86,422,honey)
        for z in (414,445):box(stone,297,511,h+z,107,108,19,warm)
    else:
        # Frontier commercial false fronts, wooden boardwalk, painted cornices.
        box(iron,0,384,h+2,1070,874,12,(.63,.65,.66))
        cap=h+66+(i%3)*22
        box(siding,0,0,(h+cap)*.5,1024,27,cap-h,tint)
        for s in (-1,1):
            box(flat,s*486,-22,(cap+5)*.5,32,17,cap,paint)
            box(timber,s*502,390,h+21,27,836,64,ebony)
            box(flat,s*502,390,h+55,35,838,8,paint)
            box(flat,s*486,-34,cap-26,49,38,81,trim)
            pole(s*486,-32,cap+12,35,13,paint,n=10,r2=5)
        for z,w,d,c in [(cap,1090,48,paint),(cap+16,1120,64,trim),(cap-34,1046,37,trim),(cap-53,1049,23,paint)]:
            box(flat,0,-26,z,w,d,15,c)
        for j in range(-8,9):box(timber,j*54,-44,cap-16,16,54,30,walnut)
        box(brick,(-1 if i%2 else 1)*293,604,h+83,82,74,182,warm)
        for z in (157,179):box(stone,(-1 if i%2 else 1)*293,604,h+z,102,97,11,honey)
        if h>480:
            for x in (-316,0,316):window(x,-19,(cap+317)*.5,146,min(149,cap-449),False,paint)
        if i%2:
            panel(siding,[(-413,cap+21),(413,cap+21),(0,cap+177)],-48,62,warm)
            for s in (-1,1):rail(flat,(s*419,-58,cap+19),(0,-58,cap+173),21,24,paint)
            for j in range(5):box(flat,0,-40,cap+40+13*j,139-j*13,12,7,paint)
        box(wood,0,-126,3,1105,255,8,oak)
        slope(0,-257,276,4,311,1100,iron,(.62,.65,.65))
        for x in (-485,-202,202,485):
            beam(x,-208,4,282,19,19,walnut)
            for z in (42,253,272):box(flat,x,-208,z,31,29,16,paint)
            for k in (-1,1):
                if abs(x+76*k)<540:rail(timber,(x,-207,211),(x+k*76,-207,274),12,14,walnut)
        for z,c in ((270,paint),(280,trim)):box(flat,0,-261,z,1098,19,12,c)
        for k in (-1,1):
            rail(timber,(k*257,-235,356),(k*257,-86,302),9,9,oak)
            for j in range(4):box(flat,k*(69+j*57),-272,271,31,6,6,gold)
    if not library:trade.storefront(i,side,eu,h,paint,clockface,packing_case)
    if not side:orient(first,0,2170,0)
    else:orient(first,side*1030,along,side)
def flag(eu,x,y,z):
    pole(x,y,z,489,6,shade,n=12,r2=3)
    pole(x,y,z+482,14,9,brass,n=10,r2=4)
    def p(i,k):
        return (x+5+283*i,y+24*m.sin(7*i)+8*k*i,z+458-153*k-32*m.sin(2*i))
    for j in range(16):
        for k in range(1 if eu else 13):
            v=1 if eu else 13
            a,b=j/16,(j+1)/16
            c=blue if eu else navy if k<7 and j<7 else bone if k%2 else red
            quad=[p(a,k/v),p(b,k/v),p(b,(k+1)/v),p(a,(k+1)/v)]
            face(flat,quad,c)
            face(flat,quad[::-1],c)
    def star(i,k,r,c):
        cx,cy,cz=p(i,k)
        for side in (-1,1):
            def v(n):
                t=n*m.pi/5
                radius=r if n%2==0 else .42*r
                dx=radius*m.sin(t)
                return (cx+dx,p(i+dx/283,k)[1]+side*2,cz+radius*m.cos(t))
            for n in range(10):face(flat,[(cx,cy+side*2,cz),v(n),v(n+side)],c)
    if eu:
        for i in range(12):
            a=m.pi*i/6
            star(.5+.18*m.sin(a),.5+.32*m.cos(a),8,gold)
    else:
        for k in range(9):
            for j in range(6-k%2):star(.035+.073*(j+.5*(k%2)),.04+.057*k,3.85,ivory)
def spire(x,y):
    # Bell lantern with a weathered copper roof and visible bell.
    start=mark()
    box(stone,0,0,604,468,483,1250,honey)
    for z in (1125,1215,1244,1530,1550):box(timber,0,0,z,521,524,22,ebony)
    for s in (-1,1):
        for t in (-1,1):
            beam(s*205,t*207,1233,1540,31,34,walnut)
            rail(timber,(s*203,t*207,1401),(s*67,t*207,1531),18,22,walnut)
    pole(0,0,1293,35,135,brass,n=24,r2=96)
    pole(0,0,1328,116,96,brass,n=24,r2=62)
    pole(0,0,1444,94,15,ebony,n=10)
    pole(0,0,1263,33,23,ebony,n=10)
    cap=[(-290,-290,1561),(290,-290,1561),(290,290,1561),(-290,290,1561)]
    for i,pt in enumerate(cap):
        apex=(0,0,1990)
        face(timber,[pt,cap[(i+1)%4],apex],(.24,.57,.45))
        rail(flat,pt,apex,12,10,teal)
    pole(0,0,1975,101,6,brass,r2=2)
    pole(0,0,2002,27,17,brass,n=12)
    orient(start,x,y,0)
def tower(x,y):
    # Western water tank above the depot.
    start=mark()
    for s in (-1,1):
        for j in (-1,1):
            rail(timber,(s*251,j*251,0),(s*169,j*169,977),33,33,walnut)
            for i in range(3):
                a,b=250-i*28,222-i*28
                rail(timber,(a*s,j*a,i*312),(b*s,-j*b,(i+1)*312),19,17,oak)
                rail(timber,(a*j,s*a,i*312),(-j*b,s*b,(i+1)*312),19,17,oak)
    for z in (302,611,933):
        for s in (-1,1):
            a=252-.085*z
            box(timber,s*a,0,z,26,2*a+18,21,ebony)
            box(timber,0,s*a,z,2*a+18,26,21,ebony)
    box(wood,0,0,970,702,702,33,warm)
    pole(0,0,983,463,303,honey,timber,48)
    for z in range(1000,1450,75):pole(0,0,z,11,306,ink,n=48)
    pole(0,0,1440,160,358,(.57,.61,.59),iron,48,13)
    for s in (-1,1):
        for j in range(-3,4):
            pole(s*340,110*j,986,98,4,ink,n=8)
            pole(110*j,s*340,986,98,4,ink,n=8)
        for z in (1032,1082):
            box(flat,0,s*340,z,690,7,8,ink)
            box(flat,s*340,0,z,7,690,8,ink)
    for xx in (224,283):pole(xx,-354,0,1081,4,ink,n=8)
    for j in range(33):box(flat,253,-354,19+32*j,67,8,4,ink)
    box(timber,0,-304,1217,522,24,106,ebony)
    box(flat,0,-318,1217,499,9,92,wine)
    for z in (1178,1256):box(flat,0,-324,z,485,3,5,brass)
    orient(start,x,y,0)
def wagon(x,y):
    start=mark()
    for z in range(81,151,21):
        for s in (-1,1):
            box(timber,s*55,0,z,9,245,20,warm)
            box(timber,0,s*117,z,104,10,20,warm)
    box(wood,0,0,74,116,237,14,oak)
    for dy in (-82,82):
        rod(flat,(-83,dy,49),(83,dy,49),7,ink,12)
        for dx in (-73,73):
            box(timber,dx*.68,dy,97,10,12,105,walnut)
            def rim(j):
                a=j*2*m.pi/24
                return (dx,dy+44*m.sin(a),49+44*m.cos(a))
            for j in range(24):
                rail(timber,rim(j),rim(j+1),8,9,walnut)
                if j%2==0:rail(timber,(dx,dy,49),rim(j),4,4,honey)
    for s in (-1,1):rail(timber,(s*42,-111,76),(s*42,-263,104),9,7,walnut)
    for j in range(3):packing_case(0,-57+j*64,82,91,58,87)
    packing_case(0,51,169,74,58,59)
    orient(start,x,y,0)
def pouch():
    # Worn on the back of each moving request. The envelope faces out.
    box(flat,0,0,0,34,13,30,rgb('724024'))
    for s in (-1,1):
        box(flat,s*13,-7,0,4,3,31,shade)
        box(flat,s*13,-10,-6,5,2,6,brass)
        box(flat,s*10,3,14,4,7,14,shade)
    box(flat,0,-8,4,20,2,14,bone)
    for s in (-1,1):rail(flat,(0,-9.6,3),(s*10,-9.6,10),.9,1,walnut)
    rod(flat,(0,-9,3),(0,-11,3),2,red,9)
    bake(flat,data[flat],'SM_Courier_')
    data.clear()
def scenery(eu):
    trade.routing()
    if eu:
        spire(-893,2628)
        box(timber,0,2120,644,527,35,72,ebony)
        box(flat,0,2099,644,512,9,60,navy)
        box(cobble,0,-203,1,2110,4802,8,(.94,.83,.68))
        for s in (-1,1):
            box(stone,936*s,-105,0,202,4140,14,warm)
            for k in range(47):box(stone,s*829,k*90-2150,3,21,87,11,honey)
        # Stone well at the heart of the square.
        for z,r,h in [(3,168,15),(18,146,11),(29,132,49),(78,145,13)]:
            pole(0,0,z,h,r,warm,stone,16)
        pole(0,0,91,2,122,slate,n=28)
        for s in (-1,1):beam(119*s,0,28,345,20,20,oak)
        rod(timber,(-155,0,217),(147,0,217),15,oak,14)
        pole(22,-12,91,128,2,shade,n=8)
        for a,b in [((-211,282),(0,432)),((0,432),(211,282))]:
            crossroof(*a,*b,0,276,warm,tile)
            for y in (-139,139):rail(timber,(a[0],y,a[1]),(b[0],y,b[1]),14,18,walnut)
        for y in (-126,126):box(timber,0,y,306,363,18,17,ebony)
        for x in (-97,107):
            box(timber,x,0,288,16,254,21,walnut)
    else:
        tower(-1027,2645)
        wagon(-668,-606)
        for s in (-1,1):
            box(wood,s*916,-10,2,300,3820,9,warm)
            for z in (6,):box(timber,s*764,-10,z,14,3834,12,oak)
            for y in (-1770,-600,595,1730):
                pole(687*s,y,-27,788,12,walnut,timber,12,9)
                box(timber,687*s,y,687,196,16,14,honey)
                for n in (-1,1):
                    pole(687*s+75*n,y,692,22,7,teal,n=8)
                if y==1730:continue
                for n in (-1,1):
                    def pt(j):return (s*687+75*n,y+(1170 if y==-1770 else 1195 if y==-600 else 1135)*j,712-255*j*(1-j))
                    for j in range(10):rod(flat,pt(j/10),pt((j+1)/10),1.1,ink,5)
    # Lamps, benches and planters at the edges of the street.
    for s in (-1,1):
        for y in (-1790,-622,622,1780):
            x=s*(723 if eu else 788)
            pole(x,y,5,34,21,ink,n=12,r2=14)
            pole(x,y,34,287,8,ink,n=12,r2=5)
            for z in (53,96,300,318):pole(x,y,z,6,11,brass,n=10)
            pole(x,y,321,58,18,(1,.8,.41),lit,8,26)
            pole(x,y,376,24,32,ink,n=8,r2=6)
            for a in range(4):
                t=a*m.pi/2
                rail(flat,(x+18*m.sin(t),y+18*m.cos(t),322),(x+26*m.sin(t),y+26*m.cos(t),380),3,3,ink)
            pole(x,y,395,22,4,brass,r2=1)
            if abs(y)<800:
                for dy in (-82,82):
                    box(flat,s*901,y+dy,30,55,10,54,teal)
                    box(flat,s*934,y+dy,68,8,10,103,teal)
                for j in range(4):
                    box(wood,s*(872+j*15),y,57,14,194,5,honey)
                    box(timber,s*932,y,74+j*16,6,194,13,warm)
        for y in (-2150,1934):
            for n in range(2):
                x=s*(812+n*117)
                pole(x,y,3,89,43,honey,timber,18,51)
                for z in (14,52,84):pole(x,y,z,6,45+z*.09,ink,n=18)
    # Region sign and entrance flag.
    for s in (-1,1):
        for x in (529,555):
            beam(x*s,-2500,-16,609,26,28,oak)
        for z in (54,457,575):box(flat,542*s,-2500,z,74,47,19,teal if eu else wine)
        rail(timber,(s*544,-2501,359),(s*362,-2501,546),24,24,walnut)
    box(timber,0,-2500,571,1219,55,124,walnut)
    for y in (-2530,-2470):
        box(flat,0,y,572,1194,9,106,navy if eu else wine)
        for z in (524,621):box(flat,0,y,z,1189,12,6,brass)
    flag(eu,548,-2496,560)
    flag(eu,523,1951,0)
    # Bundled bunting above the market or grain sacks by the freight depot.
    if eu:
        for y in (-615,625):
            def cord(j):return (-1020+j*85,y,639-140*m.sin(j*m.pi/24))
            for j in range(24):
                a,b=cord(j),cord(j+1)
                rod(flat,a,b,1.4,ink,5)
                tip=plus(mul(plus(a,b),.5),(0,0,-68))
                c=[gold,teal,bone,wine][j%4]
                face(flat,[a,b,tip],c)
                face(flat,[b,a,tip],c)
    else:
        for s in (-1,1):
            for j in range(4):packing_case(s*(688+92*(j%2)),2070,64*(j//2))
    for s in (-1,1):
        for i in range(11):
            a=4010+i*293
            x=s*2510
            beam(x,a-6790,-15,122,15,15,oak)
            for z in (41,98):box(timber,x,a-6640,z,12,308,13,walnut)
# Convert each section to a map asset. Prefer distinct sections per region to
# keep their collision and render bounds local. Regeneration is idempotent.
def bake_group(w,code,base,yaw):
    for k,faces in data.items():
        mesh=bake(k,faces,'SM_'+code+'_')
        a=place(mesh,base,code+' '+names[k])
        a.set_actor_rotation(u.Rotator(0,0,yaw),False)
        if k in (glass,lit):a.static_mesh_component.set_cast_shadow(False)
        if k==lit:a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    data.clear()
def marker(tag,base,yaw):
    a=spawn(u.TargetPoint,base,tag+' centre')
    a.set_actor_rotation(u.Rotator(0,0,yaw),False)
    a.set_editor_property('tags',['Village'+tag])
def assembly(eu):
    rng.seed(1867 if eu else 1865)
    house(eu,trade.LIBRARY,0,0)
    for j,y in enumerate((-1240,0,1240)):
        for s in (-1,1):house(eu,2*j+(2 if s>0 else 1),s,y)
    scenery(eu)

def refresh_services():
    # Both maps reference the same combined meshes. Rebuild them in place
    # without respawning any actors or moving couriers, trees or lights.
    for eu,code in [(False,'US'),(True,'EU')]:
        assembly(eu)
        prefix='SM_'+code+'_'
        before={names[k] for k in range(len(names)) if lib.does_asset_exist(root+prefix+names[k])}
        assert {names[k] for k in data}==before
        for k,faces in data.items():bake(k,faces,prefix)
        log((code,'service buildings',len(data),'sections',sum(len(f) for f in data.values()),'faces'))
        data.clear()

def main():
    w=maps.load_map(target)
    assert w
    pouch()
    sources={}
    for a in u.GameplayStatics.get_all_actors_of_class(w,u.Actor):
        label=a.get_actor_label()
        if label.startswith(('WC EU ','WC US ','WC Link ')):
            assert editor.destroy_actor(a)
            continue
        if not isinstance(a,u.StaticMeshActor):continue
        mesh=a.static_mesh_component.static_mesh
        if mesh:sources[mesh.get_name()]=mesh
        # Keep the new road clear of trees from the outer ring of the post office.
        if label=='SM_Tree_L_17' and abs(a.get_actor_location().x-19564)<5:
            a.set_actor_location(V(21910,-12977,-1),False,True)
        if label.startswith('WC Plant '):
            p=a.get_actor_location()
            offset=abs(p.y-mid)
            if (abs(p.x-street)<585 and offset<4460) or (offset>=4250 and abs(p.x-street)<2240) or (18200<p.x<19900 and offset<555):
                a.set_actor_location(V(p.x+5375,p.y,p.z),False,True)
    for region in (-1,1):
        eu=region==1
        code='EU' if eu else 'US'
        rng.seed(1866+region)
        base=V(street,mid+region*distance,0)
        def at(x,y,z):return base+V(-region*x,region*y,z)
        marker(code,base,-90*region)
        assembly(eu)
        log((code,len(data),sum(len(f) for f in data.values())))
        bake_group(w,code,base,-90*region)
        for i,(x,y) in enumerate([(0,2540)]+[(s*1390,y) for y in (-1240,0,1240) for s in (-1,1)]):
            a=spawn(u.PointLight,at(x,y,270),code+' Lamp '+str(i))
            c=a.point_light_component
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_editor_property('intensity_units',u.LightUnits.LUMENS)
            c.set_intensity(470)
            c.set_attenuation_radius(524)
            c.set_light_color(u.LinearColor(1,.82,.59))
            c.set_source_radius(26)
            c.set_cast_shadows(False)
        for j in range(94):
            s=rng.choice((-1,1))
            x=s*rng.uniform(2380,6130)
            y=rng.uniform(-4410,4510)
            if j<18:x,y=rng.uniform(-2800,2800),rng.uniform(3610,6200)
            if 18<=j<24:x,y=s*rng.uniform(1200,2260),rng.uniform(-3920,-2850)
            mesh=sources['SM_Tree_M_0'+str(j%4+1)]
            a=place(mesh,at(x,y,-7),code+' Gum '+str(j))
            size=rng.uniform(.49,1.13)
            a.set_actor_scale3d(V(size,size,size))
            a.set_actor_rotation(u.Rotator(0,0,rng.uniform(0,360)),False)
        for j in range(46):
            s=(-1,1)[j%2]
            x,y=s*rng.uniform(879,1900),rng.uniform(-2790,-2000)
            z=-3
            if j<24:x,y,z=s*902,(j//2%3-1)*1240+rng.choice([-320,320]),50 if eu else 2
            if j<24 and not eu:x=s*721
            size=rng.uniform(.31,.60)
            a=place(sources['SM_GrassTree_03'],at(x,y,z),code+' Grass '+str(j))
            a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            a.set_actor_scale3d(V(size,size,size))
    # Direction boards at the road junction and outside the station.
    for y in (-962,-3145):
        x=-508 if y==-962 else -363
        beam(x,y,-68,348,18,18,oak)
        for z,c in ((284,wine),(214,navy),(144,teal)):
            box(timber,x,y,z,489,32,64,ebony)
            box(flat,x,y+18,z,474,6,52,c)
            box(flat,x,y-18,z,474,6,52,c)
    bake_group(w,'Link',origin,0)
    assert maps.save_map(w,target)
    log('US and EU saved')
if u.SystemLibrary.parse_param(u.SystemLibrary.get_command_line(),'ServicesOnly'):
    refresh_services()
else:
    main()
