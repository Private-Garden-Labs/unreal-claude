"""Stand structure outside the playable survey, fitted to the actual cirque faces.

The nearest collar uses the real PVE spruce. Beyond the near ridge, a tapered
branch envelope represents a tree of only a few tens of screen pixels. Meshes
are solid, respond to the same atmosphere and stay put as the viewer turns.
"""
from collections import defaultdict, Counter
from math import hypot, sin, cos, tau
from random import Random
import json

from landform import ramp, Noise, OUT, mix
from ridge import radius, N
from Hamlet.joinery import Design, colour, tint, unit

TREE="/Game/Vale/Uplands/SM_FellSpruce"
PROXIES=("West","Snow","Basin")


def patchy(seed,x,y,z,slope):
    """Tree-line eligibility and cover vary with exposure and drainage."""
    shape=seed(.0064*x+.0018*y,.007*y)
    p=seed(.015*y,.023*x)
    hummock=seed(.086*x,.072*y)
    line=258.+48.*shape+32.*p-14.*hummock
    # Hold the main outlet, steep rock and summit avalanche paths open.
    clear=ramp(5.5,13.,z)*ramp(line+28.,line-46.,z)*ramp(1.48,.57,slope)
    clear*=ramp(1.,16.,hypot((x+539.)/3.,y-36.))
    density=ramp(-.46,.57,.86*shape+.55*p+.39*hummock+.08)
    return clear*density


def fit(rows,seed):
    """Use the exact indexed triangle containing the trunk, including seams."""
    rng=Random(seed+11539)
    noise=Noise(seed+835)
    groups=defaultdict(list)
    for j in range(2,len(rows)):
        a,b=radius(j-2),radius(j-1)
        if a>1530.:
            break
        # The complete spruce is too expensive to use as an entire horizon.
        # Near the playable edge it provides a continuous, high-detail fringe.
        spacing=mix(7.,10.4,ramp(590.,960.,a))
        expected=(b*b-a*a)/(spacing*spacing*N)
        for k in range(4*N):
            m=(k+1)%(4*N)
            p0,p1,p2,p3=rows[j-1][k],rows[j-1][m],rows[j][k],rows[j][m]
            if min(p0[2],p1[2],p2[2],p3[2])>352.:
                continue
            for _ in range(int(expected+rng.random())):
                u,v=rng.random(),rng.random()
                if ((m%N or N)+j) & 1:
                    if u>=v:
                        p,q,r,wu,wv=p0,p1,p3,u-v,v
                    else:
                        p,q,r,wu,wv=p0,p3,p2,u,v-u
                elif u+v<=1.:
                    p,q,r,wu,wv=p0,p1,p2,u,v
                else:
                    p,q,r,wu,wv=p3,p2,p1,1.-u,1.-v
                x,y,z=(c+(d-c)*wu+(e-c)*wv for c,d,e in zip(p,q,r))
                dx,dy,dz=(d-c for c,d in zip(p,q))
                ex,ey,ez=(d-c for c,d in zip(p,r))
                grade=hypot(dy*ez-ey*dz,dz*ex-dx*ez)/abs(dx*ey-dy*ex)
                survival=patchy(noise,x,y,z,grade)
                depth=max(abs(x),abs(y))-504.
                if (depth<4.2 or rng.random()>survival*ramp(1090.,425.,depth)):
                    continue
                height=(12.7+3.1*noise(y*.01,x*.011)+rng.uniform(-5.,6.))
                height*=1.-.56*ramp(135.,305.,z)
                height*=1.-.23*ramp(.69,1.31,grade)
                full=depth<137.+rng.uniform(-32.,62.)
                key="Crown" if full else rng.choice(PROXIES)
                growth=height/(22.78 if full else 15.)
                girth=growth*rng.uniform(.91,1.28)
                # The tree's keel extends into the interpolated slope and
                # covers the vertex movement of reduced distance geometry.
                base=z-(.32 if full else .83)-grade*.64
                row=(round(x,3),round(y,3),round(base,3),round(rng.random()*360.,2),
                     round(girth,4),round(growth,4),int(k//N))
                groups[key].append(row)
    return dict(groups)


def silhouette(index):
    """Irregular whorls. Uphill trees retain more of a bare lower bole."""
    mesh=Design("FellShoulder",33896+17*index).mesh("Needles",False)
    rng=mesh.rng
    spring=colour(("506241","4b604b","425744")[index])
    layers=(9,11,8)[index]
    lean=rng.uniform(-.041,.023)
    skirt=(1.74,2.1,3.35)[index]
    trunk=colour("443428")
    mesh.rod((0,0,-.38),(lean*5.2,.0,5.2),.15,trunk,"wood",6,r2=.098)
    for layer in range(layers):
        h=layer/layers
        z=mix(skirt,13.43,h)+rng.uniform(-.21,.16)
        breadth=(1.92,1.67,2.07)[index]*(1.-.73*h)
        stretch=min(15.-z,2.25+1.26*rng.random())
        n=6 if layer<layers-2 else 4
        phase=layer*1.467+rng.random()*.32
        base=tint(spring,.53+.44*h+.18*rng.random())
        rim=[]
        for i in range(2*n):
            t=phase+i*tau/(2*n)
            length=(rng.uniform(.76,1.28) if not i%2 else rng.uniform(.26,.64))*breadth
            dip=(-.36 if i%2==0 else .19)*length+rng.uniform(-.41,.2)
            rim.append((z*lean+cos(t)*length,sin(t)*length,z+dip))
        for i,q in enumerate(rim):
            p=rim[i-1]
            cap=((z+stretch)*lean,0.,z+stretch)
            norms=[unit((w[0]-z*lean,w[1],breadth*.63)) for w in (p,q)]
            crown=unit((norms[0][0]+norms[1][0],norms[0][1]+norms[1][1],1.74))
            mesh.face("wood",[p,q,cap],tint(base,rng.uniform(.92,1.19)),smooth=[*norms,crown])
            mesh.face("wood",[q,p,(z*lean,0.,z-.42*breadth)],tint(base,.54))
    return mesh.sections["wood"]

def material(refresh):
    from surfaces import Graph
    from common import backup,save
    g=Graph("M_ShelterBelt",refresh)
    if g.edit:
        g.mat.set_editor_property("used_with_instanced_static_meshes",True)
        g.out(g.code("Evergreen and snow", """
float snow=Season.b*smoothstep(.57,.98,N.z)*.74;
return lerp(Leaf.rgb*(1.-.19*Air.g),float3(.49,.54,.59),snow);
""",Leaf=g.node("VertexColor"),Air=g.climate(),N=g.node("PixelNormalWS"),
                     Season=g.climate("Harvest")),"BASE_COLOR")
        g.out(g.scalar("Dry roughness",.85),"ROUGHNESS")
        g.out(g.scalar("Specular",.17),"SPECULAR")
        return g.finish()
    if not g.mat.get_editor_property("used_with_instanced_static_meshes"):
        backup(g.mat.get_path_name())
        g.mat.modify()
        g.mat.set_editor_property("used_with_instanced_static_meshes",True)
        save(g.mat)
    return g.mat


def install(world,rows,seed,refresh=False):
    import unreal as u
    import ridge
    from common import log,load,metres
    groups=fit(rows,seed)
    assert all(groups.get(label) for label in ("Crown",*PROXIES))
    assets={"Crown":load(TREE)}
    needles=material(refresh)
    for index,key in enumerate(PROXIES):
        mesh=silhouette(index)
        assets[key]=ridge.tile((mesh.positions,mesh.normals,mesh.triangles,mesh.uv),needles,
                               "Fringe"+key,colours=mesh.colours,dense=False)
    counts={}
    for key,all_rows in groups.items():
        for face in range(4):
            poses=[u.Transform(metres((x,y,z)),u.Rotator(0.,0.,yaw),u.Vector(w,w,s))
                   for x,y,z,yaw,w,s,f in all_rows if f==face]
            if not poses:
                continue
            group=u.ValeEditorTasks.make_group(world,assets[key],poses,206000,False)
            assert group and group.get_instance_count()==len(poses)
            group.set_cast_shadow(False)
            group.set_editor_properties(dict(affect_distance_field_lighting=False,visible_in_ray_tracing=False,
                                             receives_decals=False))
            a=group.get_owner()
            name=f"{key}_{face}"
            a.set_actor_label("Hillside_"+name)
            a.set_folder_path("Vale/Horizon")
            a.set_editor_property("tags",["Vale.Generated.Horizon","Vale.Stand."+name])
            counts[name]=len(poses)
    (OUT/"Timberline.json").write_text(json.dumps(counts,sort_keys=True,indent=2))
    log(f"Outer shelter belt {sum(counts.values())} crowns in {len(counts)} stands")
    return counts


def inspect(items):
    import unreal as u
    counts={}
    for actor in items:
        for tag in actor.tags:
            if not str(tag).startswith("Vale.Stand."):
                continue
            key=str(tag)[11:]
            group,=actor.get_components_by_class(u.InstancedStaticMeshComponent)
            assert key not in counts and group.get_instance_count() and group.static_mesh
            assert not group.get_editor_property("cast_shadow")
            counts[key]=group.get_instance_count()
    return counts


if __name__=="__main__":
    from landform import Terrain
    from Water.field import HydroField
    from ridge import geometry
    import basin
    world=Terrain(HydroField.load(OUT/"Aster.json"))
    groups=fit(geometry(world),basin.SEED)
    for n,key in enumerate(PROXIES):
        src=silhouette(n)
        assert len(src.colours)==len(src.positions)==len(src.normals)
        assert all(abs(sum(v*v for v in x)-1.)<1.e-6 for x in src.normals)
        print(key,len(src.triangles),"triangles")
    for key,rows in groups.items():
        print(key,len(rows),Counter(row[-1] for row in rows))
        assert all(508.1<=max(abs(x),abs(y))<1600 and z>0. and 0.<s<2.
                   for x,y,z,_,_,s,_ in rows)
