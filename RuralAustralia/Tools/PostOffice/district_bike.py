"""Bake a trail e-bike in cm. Local x is across the frame, y is forward.
The runtime places each section on its own mechanical pivot."""
import sys
import unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from town_mesh import *
rng.seed(37)
rubber=rgb("181a1c")
tread=rgb("29292a")
paint=rgb("00857e")
light=rgb("64c7b1")
dark=rgb("0b413f")
copper=rgb("ed8a38")
alloy=rgb("bfcbca")
rim=rgb("373a3d")
suede=rgb("282529")
hide=rgb("774129")
tan=rgb("ac6640")
R=36.5
front=63.0  # DistrictBikes.cpp, front axle relative to the frame origin

def save(tag,origin=(0,0,0)):
    for k,faces in data.items():
        local=[([sub(v,origin) for v in ps],no,c,uv) for ps,no,c,uv in faces]
        bake(k,local,'SM_Trail'+tag+'_')
    data.clear()
def tube(a,b,r,c=paint,n=16,r2=None):
    rod(flat,a,b,r,c,n,r2)
def bend(points,r,c,n=10):
    for a,b in zip(points,points[1:]):tube(a,b,r,c,n)
def band(profile,c,start=0,end=m.tau,n=80):
    for i in range(n):
        def p(j,k):
            x,r=profile[k]
            t=start+j*(end-start)/n
            return (x,r*m.cos(t),r*m.sin(t))
        for k in range(len(profile)-1):
            face(flat,[p(i,k),p(i+1,k),p(i+1,k+1),p(i,k+1)],c)
def hub(r,w,c,x=0):
    tube((x-w/2,0,0),(x+w/2,0,0),r,c,36)
def torus(x,r,w,c,n=72):
    band([(x+w*m.sin(a*m.tau/8),r+w*m.cos(a*m.tau/8)) for a in range(9)],c,n=n)

# Twin-wall rims, sidewall pinstripes, spoke nipples, disc brakes and lugs.
band([(-2.2,31),(-2.92,32),(-3.04,33.7),(-2.6,34.8),(-1.7,35.6),(0,36),(1.7,35.6),(2.6,34.8),(3.04,33.7),(2.92,32),(2.2,31)],rubber)
band([(-2.2,31.2),(-1.75,29),(-1,28.4),(1,28.4),(1.75,29),(2.2,31.2),(-2.2,31.2)],rim)
for s in (-1,1):
    torus(2.14*s,31,.13,alloy)
    torus(3*s,32.96,.14,rgb('947351'))
    for i in range(8):
        a=m.tau*i/8
        band([(s*3.08,32.2),(s*3.08,33.55)][::s],copper if i%2 else trim,a,a+.075,3)
for i in range(64):
    a=i*m.tau/64
    v=(0,m.cos(a),m.sin(a))
    for j in [-1,0,1]:
        t=a+.038*(j!=0)
        x=j*2.15 if j else .27*(-1)**i
        r=35.1 if j else 36
        block(flat,(x,r*m.cos(t),r*m.sin(t)),((1,0,0),(0,m.cos(t),m.sin(t)),(0,-m.sin(t),m.cos(t))),
              (1.32 if j else 1.94,.97,1.54 if j else 1.93),tread)
    if i%2:continue
    s=(-1)**(i//2)
    tube((s*3,2*m.cos(a+.46*s),2*m.sin(a+.46*s)),(0,28.8*m.cos(a),28.8*m.sin(a)),.105,alloy,5)
    if not i%32:tube((0,21*m.cos(a),21*m.sin(a)),(0,26*m.cos(a),26*m.sin(a)),.64,copper)
hub(2.27,11,rim)
hub(1.05,15,alloy)
band([(-4.9,8.75),(-4.56,8.75),(-4.56,7.3),(-4.9,7.3),(-4.9,8.75)],alloy, n=48)
for j in range(6):
    t=j*m.tau/6
    rail(flat,(-4.74,2*m.cos(t),2*m.sin(t)),(-4.74,7.65*m.cos(t+.36),7.65*m.sin(t+.36)),1.15,.42,alloy)
save("Wheel")
# Hydroformed main triangle, integrated battery pack, tapered rear stays.
bb=(0,-11,32)
head=(0,38,86)
tube((0,-11,32),(0,-24,77),2.65,paint,24,2.1)
tube((0,-23,73),(0,38,86),2.13,paint,26,3.04)
# The underside of the down tube and battery must clear the full tyre sweep.
tube(bb,(0,40.5,78.5),4.5,paint,32,3.5)
tube((0,-8,30.5),(0,33,68.5),3.72,dark,28,2.94)
tube((0,-4,33.5),(0,30,65),3.02,rim,28,2.58)
for i in range(3):
    a=(0,18+3*i,81.75+.64*i)
    tube(a,plus(a,(0,1.37,.29)),2.88+.045*i,[light,trim,copper][i],24)
for s in (-1,1):
    x=6.9*s
    tube((x,-59,R),(x,-41,39),1.25,paint,16,1.58)
    tube((x,-41,39),(s*3,-11,32),1.58,paint,16,2)
    tube((x,-59,R),(s*5.2,-28,68),1.12,paint,16,1.55)
    tube((s*5.2,-28,68),(0,-22,73),1.55)
    tube((s*5.6,-35,60.9),(s*5.38,-31,65),1.53,copper)
    tube((s*6.9,-59,R),(s*8.15,-59,R),2.26,rim)
    tube((s*8.15,-59,R),(s*8.5,-59,R),1.02,alloy,6)
    tube((s*2.6,-6,38),(s*2.7,6,47),.46,copper)
tube((0,41.25,76),(0,36,93),3.65,paint,28,2.82)
tube((0,36,93),(0,35.6,94.5),3.24,rubber)
tube((0,-23.9,76),(0,-24.6,78.4),2.53,rubber)
tube((-6,-11,32),(6,-11,32),8.35,rim,32)
tube((-6.15,-11,32),(6.1,-11,32),6.34,rubber,32)
for j in range(6):
    a=j*m.tau/6
    tube((-6.28,-11+7*m.cos(a),32+7*m.sin(a)),(-6.07,-11+7*m.cos(a),32+7*m.sin(a)),.36,alloy,6)
tube((-9,-11,32),(9,-11,32),2.5,rim)
for sign in (-1,1):tube((7.44,-59,36.5+4.4*sign),(7.44,-11,32+9*sign),.4,rubber,9)
tube((6,-59,R),(8.1,-59,R),4.5,rim,28)
tube((8.1,-59,R),(8.4,-59,R),3.84,alloy,28)
box(flat,-5.7,-54,44,3.2,5,4,rim)
save("Frame")

# Slim, padded saddle with a flared rear, central pressure channel and
# rounded nose. Cross sections describe the perimeter, piping and lower shell.
tube((0,-23.8,76),(0,-26.4,84.6),1.73,rim,24)
tube((-3,-26.4,84.6),(3,-26.4,84.6),1.51,rubber)
for s in (-1,1):
    bend([(s*5,-34,86.9),(s*3.05,-31,84.5),(s*3.05,-21,84.5),(s*1.35,-15,86.75)],.39,alloy)
    tube((s*3.03,-26.4,84.6),(s*3.6,-26.4,84.6),.82,zinc,6)
keys=[(-37,.12,88.9,.26),(-36,4.7,89.3,1.65),(-34,7.36,89.7,2.13),(-31,8.22,89.45,2.4),(-28,7.83,89.1,2.45),(-25,6.43,88.67,2.31),(-21,4.14,88.38,1.98),(-17,2.76,88.36,1.73),(-12,2.33,88.32,1.6),(-10,1.94,88.19,1.41),(-9,.12,88.1,.19)]
def contour(row,j):
    y,w,z,h=row
    a=m.tau*j/36
    x=w*m.sin(a)
    up=m.cos(a)
    groove=.87*m.exp(-x*x/2)*max(0,up)*min(1,w/5.)
    return (x,y,z+h*up-groove)
for i,(a,b) in enumerate(zip(keys,keys[1:])):
    for j in range(36):
        c=tan if j in (6,29) else hide if j in (7,8,9,26,27,28) else rubber if 10<=j<=25 else suede
        face(flat,[contour(a,j),contour(a,j+1),contour(b,j+1),contour(b,j)],c)
for row,sign in [(keys[0],1),(keys[-1],-1)]:face(flat,[contour(row,i) for i in range(36)][::sign],suede)
box(flat,0,-34.9,86.68,6.45,1.08,1.27,rim)
box(lit,0,-35.54,86.69,5.94,.4,.79,(1,.024,.002))
save("Saddle")

# Steering assembly pivots at the headset. Grip centres match BikeRider.cpp.
for s in (-1,1):
    x=s*6.78
    tube((x,front,R),(x,51.25,60.1),2.09,rim,24)
    tube((x,52.4,57.8),(x,51.2,60.2),2.18,rubber)
    tube((x,51.2,60.2),(x,43,76.4),1.63,brass,24)
    tube((x,43,76.4),(0,41.4,75.2),2.4,rim)
    tube((x,60.7,41.1),(x,56.9,48.8),2.15,copper)
    tube((x,61,40.5),(x,60.4,41.7),2.2,trim)
    tube((x,front,R),(x*1.21,front,R),1.72,rubber)
    tube((x*1.21,front,R),(x*1.27,front,R),1.16,alloy,8)
    # Form a high arch over the tread instead of a brace through the tyre.
    bend([(x,51.6,59.4),(x,53,70),(s*5.6,53.7,75.3),(s*3.1,54,76.9),(0,54,77.1)],1.26,rim,16)
box(flat,-5.59,front-5,44,3,4,4,rim)
tube((0,36,93),(0,34,99.9),1.74,rim)
tube((0,34,99.9),(0,43,103),2.12,rubber)
tube((-13,43,103),(13,43,103),1.76,rim)
for s in (-1,1):
    def bar(x,y,z):return (s*x,y,z)
    tube(bar(12.4,43,103),bar(22.5,39.6,106),1.54,rim)
    tube(bar(22.5,39.6,106),bar(37,36.4,106),1.84,rubber,22)
    for k in range(18):
        x=24+k*.69
        tube(bar(x,39.6-(x-22.5)*.22,106),bar(x+.21,39.6-(x-22.29)*.22,106),1.945,tread)
    for x in (23.0,36.8):
        tube(bar(x,39.6-(x-22.5)*.22,106),bar(x+.64,39.6-(x-21.86)*.22,106),2.02,copper)
    tube(bar(20,41,105),bar(22,46,104),1.35,rubber)
    bend([bar(22,46,104),bar(27,46,103),bar(32,44.5,102.7)],.61,alloy)
    tube(bar(21,46,104),bar(22,46,104),1.07,rim)
    tube(bar(10,43,103),bar(11,43,103),1.82,copper)
    for offset in (0,1.6):
        def cable(t):
            return bar(21-(25+offset*2)*t,44+offset+15*m.sin(m.pi*t),104-28*t+(offset-4)*m.sin(m.pi*t))
        bend([cable(j/19) for j in range(20)],.34,rubber,8)
tube((0,40,90),(0,48,90),4.24,rim,28)
tube((0,48,90),(0,49,90),4.12,alloy,28)
rod(lit,(0,49,90),(0,49.55,90),3.55,(1,.82,.59),24)
# Angled bar-mounted display with recessed battery gauge and clamp bolts.
for s in (-1,1):
    tube((s*2,43,103),(s*3,41,105),2.67,rubber)
    for x in (1,3):pole(x*s,40,105.6,.6,.54,alloy,n=6)
def screen(x,y,z,w,d,h,c,mat=flat):
    block(mat,(x,40+y*.67+z*.74,107-z*.67+y*.74),((1,0,0),(0,.67,.74),(0,-.74,.67)),(w,d,h),c)
screen(0,0,0,10.2,8.7,2.2,rubber)
screen(0,0,-1.2,9.3,7.9,.31,rim)
screen(0,0,-1.42,8.74,7.35,.24,rgb('0a1c20'))
for i in range(5):screen(-2.85+i*1.4,1.23,-1.59,1.02,1.43,.2,(.22,.84,.64),lit)
screen(-1.44,-1.2,-1.57,3.88,.41,.19,alloy)
screen(2.2,-1.2,-1.57,1.7,.41,.19,copper)
save("Fork",head)

# Bottom bracket and cranks rotate as a unit. Platforms stay level independently.
torus(7.46,8.65,.78,rubber)
torus(7.41,7.8,.47,alloy)
hub(3.42,1.1,rim,7.4)
for j in range(5):
    a=j*m.tau/5
    rail(flat,(7.46,0,0),(7.46,8*m.cos(a),8*m.sin(a)),2,1.1,rim)
for s in (-1,1):
    tube((s*9,0,0),(s*9,s*16.5,0),1.82,rubber,16,1.2)
    tube((s*9,s*16.5,0),(s*15,s*16.5,0),.91,alloy)
    tube((s*8.7,0,0),(s*10.67,0,0),1.35,alloy,8)
save("Cranks")
for x in (-4.2,0,4.2):box(flat,x,0,0,1.24,9,1.62,rim)
for y in (-4.3,4.3):
    box(flat,0,y,0,9.63,1.23,1.8,rubber)
    box(flat,0,1.11*y,0,6.74,.53,.9,copper)
save("Pedal")
tube((-4,-18,31),(-21,-24,.9),.91,rim)
tube((-21,-26,.9),(-21,-22,.9),1.1,rubber)
save("Stand")
