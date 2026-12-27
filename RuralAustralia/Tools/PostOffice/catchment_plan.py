"""Water levels and banks in metres north/east of the survey datum. One station per metre."""
from math import sin, cos, exp, hypot
from bisect import bisect_right

def clamp(x): return max(0.,min(x,1.))
def smooth(a,b,x):
    t=clamp((x-a)/(b-a))
    return t*t*(3-2*t)
def mix(a,b,x): return a+(b-a)*x
def bell(x,w): return exp(-(x/w)**2)
def hermite(points,x):
    # Shape-preserving Hermite, with a horizontal tangent at every extremum.
    k=bisect_right(points,(x,1e9))-1
    if k<0:return points[0][1]
    if k>=len(points)-1:return points[-1][1]
    def grad(i):
        if i<0 or i>=len(points)-1:return 0.
        return (points[i+1][1]-points[i][1])/(points[i+1][0]-points[i][0])
    def tangent(a,b):return 2*a*b/(a+b) if a*b>0 else 0
    a,b=points[k]
    c,d=points[k+1]
    t=(x-a)/(c-a)
    return mix(b,d,t*t*(3-2*t))+(c-a)*t*(1-t)*((1-t)*tangent(grad(k-1),grad(k))-t*tangent(grad(k),grad(k+1)))

sea=-1.85
source=-348
join=285
# The final station opens into the eastern shelf, with no overlapping water planes.
path=[(-348,-220),(-327,-213),(-304,-225),(-280,-214),(-260,-233),(-248,-234),
      (-213,-248),(-185,-237),(-147,-277),(-110,-263),(-78,-309),(-55,-316),(-25,-304),
      (14,-304),(42,-284),(68,-252),(87,-248),(125,-287),(147,-296),
      (181,-255),(210,-241),(234,-249),(275,-206),(302,-203),(347,-162),(384,-164)]
profile=[(-348,73),(-324,72.7),(-316,71),(-308,70.4),(-302,66.1),(-278,63.4),(-263,62),
         (-257,61.65),(-255,59),(-251,36),(-249,34.3),(-230,34.05),(-217,31.7),(-205,30),
         (-200,25.6),(-189,24.9),(-179,20.8),(-151,15.2),(-140,10.8),(-123,9.7),
         (-105,5.3),(-74,3.8),(-55,2.1),(-28,.57),(-6,.29),(44,-.03),(120,-.69),
         (195,-1.23),(235,-1.51),(285,sea)]
breadth=[(-348,0),(-339,7),(-332,6.4),(-318,3.2),(-301,4.7),(-282,3.2),(-257,5.5),
         (-252,5.9),(-241,13),(-233,11),(-215,4.8),(-193,7),(-170,5),(-149,7),(-126,4.2),
         (-103,6.3),(-80,10),(-61,8),(-30,6.4),(-13,6.1),(8,6.1),(37,10),
         (78,8),(107,12.5),(133,9),(153,14),(196,10),(235,16),(261,21),(293,15),(325,27),(370,52)]

def station(e):
    mid=hermite(path,e)
    w=hermite(breadth,e)
    z=hermite(profile,e)
    rise=smooth(-46,-200,e)
    shake=smooth(-346,-330,e)*(1-bell(e+5,18))
    mid+=shake*(.68*sin(.27*e)+.21*cos(e*.71))
    w*=1+shake*(.064*sin(.42*e)+.044*cos(.17*e))
    return mid,w,z,rise
rows={e:station(e) for e in range(-510,511)}
def shore(n):
    return 345+18*sin(n*.025)+9*sin(n*.055)+3*sin(.118*n)+1.4*cos(.196*n)-20*bell(n+170,86)
def massif(n,e):
    # Folded spurs on either side of the upper gorge.
    dx=n+238
    dy=e+322
    r=hypot(dx*.95,dy*.96)
    a=smooth(236,44,r)
    if a==0:return 0
    rib=sin(n*.093+e*.047+1.6*sin(.049*e))+cos(n*.054-e*.12)
    return a*(63+49*bell(n+269,53)*bell(e+372,58)+31*bell(n+166,32)*bell(e+296,57)
              +17*bell(n+306,48)*bell(e+231,67)
              +5*abs(rib)+3*sin(.16*n+.21*e)+1.3*sin(n*.48-e*.27)+.6*cos(n*.77+e*.68))
def grade(n,e,z):
    mid,w,level,rise=rows[e]
    r=abs(n-mid)
    d=r-w
    # The bathymetry layer in swimming.py deepens this base shelf and the river.
    k=e-shore(n)
    sand=0.
    if k>-42:
        bar=sin(.108*n+.24*e)+.42*cos(.29*n-.12*e)
        coast=sea+max(-1.22,-k*.078)+(.13*bar+.035*sin(e*.75+n*.88))*smooth(-2,16,abs(k))
        coast+=smooth(-8,-27,k)*(.52+.54*sin(.099*n-.15*e))
        coast-=smooth(454,490,e)*6
        z=mix(z,coast,smooth(-42,-17,k))
        sand=smooth(-28,-11,k)
    rock=0
    if n<-5 and e<-77:
        m=massif(n,e)
        if m>0:
            z+=m
            rock=smooth(6,58,m)*(.73+.24*sin(.2*e+n*.08))
    blend=smooth(16+rise*50,4,d)*smooth(-366,-347,e)*smooth(383,345,e)
    if blend:
        # Keep the whole bed below the water line, with a steep cut bank opposite a shallow bar.
        pinch=sin(e*.064)*(.5 if n>mid else -.5)
        rough=sin(n*.85-e*.31)+.64*cos(n*.42+e*.69)
        dep=.78+.15*sin(.127*e)+.11*rough
        if d<0:
            cut=-dep*smooth(0, min(w,.48*w+1.5),-d)**.58
        else:
            cut=min(1.6+.24*rough,d*(.29+pinch*.17+.06*rough))*(1-smooth(259,344,e)*.66)
            cut+=rise*max(0,d-3)*(.32+.15*sin(n*.14+e*.08)+.15*cos(n*.29-e*.11))
        bed=level+cut
        if e>=join:bed=min(bed,z) if k>-14 else bed
        z=mix(z,bed,blend)
        rock=max(rock,smooth(7,1,d)*blend*(1-smooth(178,282,e)))
        sand=max(sand,smooth(13,1,d)*blend*smooth(175,281,e))
    # The Drovers Bridge deck sits at 2.45 m. Match both abutments to its planks.
    if abs(e+4)<10 and abs(n+304)<30:
        j=abs(n+304)
        a=smooth(6.6,10.4,j)*smooth(30,11,j)*smooth(10,3.8,abs(e+4))
        z=mix(z,2.45,a)
    return z,rock,sand

# index, location and target of view. The sixth arrival is on the bridge.
stops={
 4:(-204,-332,-230,-350,9),
 5:(-231,-220,-236,-253,11),
 6:(-300,-4,-311,-30,3),
 7:(-179,294,-194,330,-6),
 8:(102,round(shore(102))-6,77,411,-3)}
