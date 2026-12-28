"""A tileable relief field for close wool curls and fine cover hair.

Every cell owns a cluster of tilted, broken concentric arcs. RG stores the
surface gradient, B the diffuse fibre variation and A the longer guard hairs.
The same field works on hair and feathers at different repeat distances.
"""
from math import sin,cos,tau,hypot,atan2
from random import Random


def fleece(n=512, span=14):
    from survey_maps import write
    rng=Random(81374)
    sites=[(rng.uniform(.14,.86),rng.uniform(.14,.86),rng.uniform(.6,1.4),rng.uniform(0.,tau))
           for _ in range(span*span)]
    relief=[]
    detail=[]
    for j in range(n):
        v=j*span/n
        for i in range(n):
            u=i*span/n
            q=u+.079*sin(tau*(u*2+v*5)/span)+.026*sin(tau*(u*22.-v*11.)/span)
            t=v+.136*cos(tau*(u*5-v*2)/span)+.035*cos(tau*(u*17+v*7)/span)
            best=16.
            for y in range(int(v)-1,int(v)+2):
                for x in range(int(u)-1,int(u)+2):
                    a,b,scale,twist=sites[(x%span)+(y%span)*span]
                    dx,dy=q-a-x,t-b-y
                    r=(dx*dx+dy*dy)/scale
                    if r<best:
                        angle=atan2(dy,dx)
                        best,spin,density=r,twist,scale
            r=best**.5
            edge=1.-min(r,1.)
            whorl=sin(27.*r+angle+spin+1.6*sin(3.*angle+spin))
            fuzz=sin(86.*r+4.*angle+spin+whorl*2.7)
            guard=sin(tau*(u*121.+v*29.)/span+2.*whorl+sin(7.*angle))
            streak=sin(tau*(u*67.+v*11.)/span+.5*whorl+sin(7.*angle)+3.*sin(v*3.*tau/span))
            value=.18+.141*edge+.028*density+.061*whorl+.025*fuzz+.037*guard+.033*streak
            relief.append(value+rng.uniform(-.023,.023))
            detail.append(.5+.18*guard+.14*fuzz+.08*rng.uniform(-1.,1.))
    out=bytearray(n*n*4)
    def byte(a):
        return max(0,min(255,round(a*255.)))
    for i,v in enumerate(relief):
        x,y=i%n,i//n
        a=relief[y*n+(x-1)%n]-relief[y*n+(x+1)%n]
        b=relief[((y-1)%n)*n+x]-relief[((y+1)%n)*n+x]
        out[i*4:i*4+4]=bytes((byte(.5+1.11*(v-.304)),byte(.5+1.72*b),byte(.5+1.72*a),byte(detail[i])))
    return write("T_FibreTwist",n,4,out)
