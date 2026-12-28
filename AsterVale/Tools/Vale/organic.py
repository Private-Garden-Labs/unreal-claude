"""Oriented lofts for both posed wildlife and weathered trees.

Profiles are in local space. The caller supplies one half-axis on the first
ring. Parallel transport keeps it continuous through an almost vertical bend.
Winding is mathematical until the mesh writer exports a triangle to Unreal.
"""
from math import cos, sin, tau
from Hamlet.joinery import add, sub, mul, dot, cross, unit, length, mix, X, Y, Z


def side(axis, seed):
    if abs(dot(axis, seed)) > .998:
        seed = min((X,Y,Z),key=lambda q: abs(dot(axis,q)))
    return unit(sub(seed, mul(axis,dot(seed,axis))))


def path_frames(centres, across=Y, fixed=None):
    """The section normal can also be fixed for a length-wise body profile."""
    axes=[unit(sub(q,p)) for p,q in zip(centres,centres[1:])]
    for i,c in enumerate(centres):
        tangent=fixed or (axes[0] if not i else axes[-1] if i==len(axes)
                          else unit(add(axes[i-1],axes[i])))
        across=side(tangent,across)
        yield c,tangent,across,cross(tangent,across)


def loft(centres, widths, n, across=Y, fixed=None, sculpt=None, phase=0.):
    """List of smooth rings. Derive normals from the final sculpted surface."""
    assert n>=3 and len(centres)==len(widths)>=2
    rings=[]
    for i,(c,t,u,v) in enumerate(path_frames(centres,across,fixed)):
        w,h=widths[i]
        assert w>0 and h>0
        ring=[]
        for j in range(n):
            angle=phase+tau*j/n
            a,b,z=w*cos(angle),h*sin(angle),0.
            if sculpt:
                a,b,z=sculpt(i,j,angle,a,b)
            ring.append(add(add(c,mul(t,z)),add(mul(u,a),mul(v,b))))
        rings.append(ring)
    for i,ring in enumerate(rings):
        prev,fol=rings[max(i-1,0)],rings[min(i+1,len(rings)-1)]
        normals=[]
        for j,p in enumerate(ring):
            around=sub(ring[(j+1)%n],ring[j-1])
            upwards=sub(fol[j],prev[j])
            normals.append(unit(cross(around,upwards)))
        yield ring,normals


def branch(m, material, path, radii, n, tone, endtone, phase, ragged=.1, flutes=.12):
    """Tapered strand with shallow flutes, continuous grain and split ends."""
    assert len(path)==len(radii)
    def sculpt(i,j,t,a,b):
        gain=1.+flutes*(.61*sin(t*3+i*.19)+.39*sin(t*5-i*.43+phase))
        fringe=ragged*(.5+.25*sin(5*t)+.25*sin(7*t+2.))
        return gain*a,gain*b,radii[-1]*fringe if i==len(path)-1 else 0.
    strips=list(loft(path,[(r,r*.933) for r in radii],n,sculpt=sculpt,phase=phase))
    depth=phase*.22
    span=max(.12,radii[0]*tau*.91)
    for i,((lower,lp),(upper,up)) in enumerate(zip(strips,strips[1:])):
        height=length(sub(path[i+1],path[i]))
        for j in range(n):
            s,l=span*j/n,span*(j+1)/n
            col=m.varied(mix(tone,endtone,max(0.,.16*(1.-radii[i]/radii[0]))),.12)
            m.face(material,[lower[j-1],lower[j],upper[j],upper[j-1]],col,
                   uv=[(s,depth),(l,depth),(l,depth+height),(s,depth+height)],
                   smooth=[lp[j-1],lp[j],up[j],up[j-1]])
        depth+=height
    m.face(material,list(reversed(strips[0][0])),tone)
    m.face(material,strips[-1][0],endtone)
