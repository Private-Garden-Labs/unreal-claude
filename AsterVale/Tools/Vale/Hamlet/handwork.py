"""Small curved details for the working rooms.

Surface normals follow the length of the piece, including transverse joints.
A separate reference axis keeps the broad side of a strap facing the maker.
"""
from math import cos,sin,tau
from Hamlet.joinery import Y,add,sub,mul,cross,unit,length,tint


def patch(m,mat,points,cols,normals=None,uv=None):
    """Vertex washes interpolate across the existing material and its relief."""
    if len(cols)!=len(points):
        raise ValueError("Each corner needs a colour")
    m.face(mat,points,cols[0],uv=uv,smooth=normals)
    m.sections[mat].colours[-len(cols):]=cols


def cord(m,route,radius,c,*,reference=Y,profile=1.,sides=6,loop=False,mat="cloth"):
    """Sweep a solid strand or flat strap. Socket the ends of an open curve."""
    count=len(route)
    if count<3 or sides<3 or radius<=0. or profile<=0.:
        raise ValueError("A strand needs a smooth centreline and positive radii")
    def at(i):
        return route[i%count if loop else min(count-1,max(0,i))]
    def section(i):
        axis=unit(sub(at(i+1),at(i-1)))
        lateral=unit(cross(axis,reference))
        transverse=cross(axis,lateral)
        def pair(k):
            a=tau*k/sides
            u,v=mul(lateral,cos(a)),mul(transverse,sin(a))
            pos=add(at(i),mul(add(u,mul(v,profile)),radius))
            return pos,unit(add(u,mul(v,1./profile)))
        return [pair(k) for k in range(sides)]
    rings=[section(i) for i in range(count)]
    travelled=0.
    for i in range(count if loop else count-1):
        next_distance=travelled+length(sub(at(i),at(i+1)))
        for k in range(sides):
            ids=((i,k),(i,k+1),(i+1,k+1),(i+1,k))
            points,normals=zip(*(rings[j%count][a%sides] for j,a in ids))
            uv=[((next_distance if j>i else travelled)*1.75, a*radius*tau/sides) for j,a in ids]
            washed=[tint(c,.937+.082*cos(tau*(j%count)*3./count+.487*a)) for j,a in ids]
            patch(m,mat,points,washed,normals,uv)
        travelled=next_distance
