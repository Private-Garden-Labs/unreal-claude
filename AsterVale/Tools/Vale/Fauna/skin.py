"""Small skinned-mesh writer. Coordinates and distance units match USkeletalMesh.

Local axes are +X nose, +Y right and +Z up. The profile builder separates
UV seams, keeps vertex normals smooth and assigns up to three influences at
a point. Segment endpoints and all transforms are in the bind pose.
"""
from math import sin,cos,pi,tau,sqrt,isfinite
from organic import loft
from Hamlet.joinery import (X,Y,Z,ORIGIN,add,sub,mul,dot,cross,length,unit,mix,
                             colour,tint)


class Rig:
    def __init__(self):
        self.bones={}
        self.parents=[]
        self.points=[]
        self.bone("root",None,ORIGIN)

    def bone(self,name,parent,p):
        assert name not in self.bones
        self.parents.append(self.bones[parent] if parent else -1)
        self.bones[name]=len(self.points)
        self.points.append(p)
        return p

    def weights(self,influences):
        if isinstance(influences,str):
            return (self.bones[influences],0,0),(1.,0.,0.)
        rows=sorted(((v,self.bones[b]) for b,v in influences if v>.00001),reverse=True)
        assert 1<=len(rows)<=3 and len(set(k for _,k in rows))==len(rows)
        total=sum(v for v,k in rows)
        values,ids=zip(*(rows+[(0.,0)]*(3-len(rows))))
        return ids,tuple(w/total for w in values)


class Skin:
    def __init__(self,rig,lod):
        self.rig,self.lod=rig,lod
        self.points=[]
        self.normals=[]
        self.uv=[]
        self.colours=[]
        self.ids=[]
        self.weights=[]
        self.faces=[]

    def vertex(self,p,n,uv,c,joints):
        ids,weights=self.rig.weights(joints)
        i=len(self.points)
        self.points.append(p)
        self.normals.append(n)
        self.uv.append(uv)
        self.colours.append(c)
        self.ids.append(ids)
        self.weights.append(weights)
        return i

    def tube(self,centres,widths,n,binding,pigment,*,across=Y,fixed=None,sculpt=None,
             offset=(0.,0.),repeat=21.,phase=0.,caps=True):
        rings=list(loft(centres,widths,n,across,fixed,sculpt,phase))
        rows=[]
        # The maximum circumference sets the repeat. This reduces stretching
        # along tapered body sections without splitting the silhouette.
        width=max(.25,max((w+h)/2 for w,h in widths))*tau
        travel=0.
        for i,(ring,normals) in enumerate(rings):
            if i:
                travel+=length(sub(centres[i],centres[i-1]))
            row=[]
            for j in range(n+1):
                k=j%n
                pt=ring[k]
                uv=(offset[0]+width*j/n/repeat,offset[1]+travel/repeat)
                col=pigment(i,k,pt,normals[k]) if callable(pigment) else pigment
                bones=binding(i,k,pt) if callable(binding) else binding
                row.append(self.vertex(pt,normals[k],uv,col,bones))
                if i and j:
                    back=rows[-1]
                    self.faces.append((back[j-1],row[j],back[j]))
                    self.faces.append((back[j-1],row[j-1],row[j]))
            rows.append(row)
        if caps:
            for i,sign in ((0,-1),(-1,1)):
                row=rows[i]
                p=centres[i]
                w,h=widths[i]
                normal=fixed or unit(sub(centres[i],centres[i-1]) if i else sub(centres[1],p))
                normal=mul(normal,sign)
                cap=[]
                for j in range(n):
                    t=phase+j*tau/n
                    k=row[j]
                    cap.append(self.vertex(self.points[k],normal,
                        (w*cos(t)/repeat,h*sin(t)/repeat),self.colours[k],
                        binding(i%len(rows),j,self.points[k]) if callable(binding) else binding))
                for j in range(2,n):
                    self.faces.append((cap[0],cap[j],cap[j-1]) if sign>0 else (cap[0],cap[j-1],cap[j]))
        return rows

    def ellipse(self,centre,radii,joint,shade,n=9,rings=6,axis=X,across=Y):
        a,b,c=radii
        span=[(i/rings-.5)*(pi-.14) for i in range(rings+1)]
        return self.tube([add(centre,mul(axis,a*sin(t))) for t in span],
                         [(b*cos(t),c*cos(t)) for t in span],n,joint,shade,
                         fixed=axis,across=across)

    def validate(self):
        for p,n,uv,c,ids,weights in zip(self.points,self.normals,self.uv,self.colours,self.ids,self.weights):
            assert all(isfinite(x) for x in (*p,*n,*uv,*c,*weights))
            assert abs(length(n)-1.)<.00001
            assert len(c)==4 and min(c)>=0 and max(c)<=1.
            assert abs(sum(weights)-1.)<1e-6 and min(ids)>=0 and max(ids)<len(self.rig.points)
        for ia,ib,ic in self.faces:
            a,b,c=self.points[ia],self.points[ib],self.points[ic]
            assert length(cross(sub(c,a),sub(b,a)))>1e-7,(ia,ib,ic,a,b,c)
        assert len(self.faces)==len(set(self.faces))
        return {"points":len(self.points),"triangles":len(self.faces),
                "weighted":sum(w[1]>.0001 for w in self.weights),
                "min":[round(min(x),3) for x in zip(*self.points)],
                "max":[round(max(x),3) for x in zip(*self.points)]}
