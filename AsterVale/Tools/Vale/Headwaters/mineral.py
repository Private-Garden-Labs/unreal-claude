"""Triplanar slate detail, granite inclusions and bank stains on a closed stone."""
from common import M,backup,load,new,save
from Hamlet import workshop
from surfaces import Graph,SOURCE
from . import gneiss
import unreal as u


def stone(refresh=False):
    g=Graph(gneiss.STONE,refresh,folder=gneiss.ROOT)
    if not g.edit:
        return g.mat
    g.mat.set_editor_properties(dict(used_with_instanced_static_meshes=True,tangent_space_normal=False))
    workshop.enable_nanite_usage(g.mat)
    p=g.metres()
    pigment=g.node("VertexColor")
    # Use the geometric surface, never the material normal being calculated.
    face=g.node("VertexNormalWS")
    weights=g.code("Stone face projections","""
float3 a=abs(N); a*=a; a*=a;
return a/max(.0001,a.r+a.g+a.b);
""",N=face)
    px=g.code("Undulating bedding", """
float2 folds=float2(dot(P,float3(.042,-.13,.37)),dot(P,float3(-.13,-.04,.21)));
return P+float3(.118*sin(folds.y),.16*sin(folds.x),.096*cos(folds.x+folds.y)+.043*Seam.r);
""",P=p,Seam=pigment)
    axes=[g.code("Face "+label,"return float2(P."+a+",-P."+b+")*.317;",2,P=px)
          for label,a,b in (("X","y","z"),("Y","x","z"),("Z","x","y"))]
    def side(uv,suffix,role):
        return g.sample(SOURCE+"BeachCliff/T_BeachCliff_01_"+suffix,uv,role)
    x,y,z=[side(uv,"BC","COLOR") for uv in axes]
    nx,ny,nz=[side(uv,"N","NORMAL") for uv in axes]
    coat=g.code("Mineral variation","return X*W.x+Y*W.y+Z*W.z;",W=weights,X=x,Y=y,Z=z)
    strata=g.code("Split across the grain","""
return float2(P.x-.635*P.y+.12*P.z, P.z-.13*P.x-.71*P.y)*.154;
""",2,P=px)
    granite=g.sample(SOURCE+"IcelandicQuarryRock/T_IcelandicQuarryRock_01_BC",strata,"COLOR")
    lichens=g.sample(SOURCE+"NordicMoss/T_NordicMoss_01_BC",axes[2],"COLOR")
    source=g.node("VectorParameter",parameter_name="Spring datum",default_value=u.LinearColor(0,0,-500.,0.))
    fall=g.node("VectorParameter",parameter_name="Channel grade",default_value=u.LinearColor(0,0,0,0))
    # Water has found the bedding plane between the cap and the harder
    # face below. Keep the fissure fixed as flow and water level change.
    seam=g.code("Spring outlet fracture","""
float2 offset=P.xy-Origin.xy;
float u=dot(offset,Grade.xy),v=dot(offset,Grade.yx*float2(-1.,1.));
float k=abs(v)/max(.1,Radius);
float edge=P.z-Origin.z-Head+.126+.049*v+.021*sin(21.*v+.26*u)
            +.061*(Flake.r-.35)+.14*(Rock.b-.18);
float dark=1.-smoothstep(.06,.269,max(abs(edge-.257)-.257,0.));
float split=1.-smoothstep(.015,.084,abs(edge));
float stop=(1.-smoothstep(.91,1.52,k))*(1.-smoothstep(.64,1.63,abs(u+.36)));
return saturate(stop*(.87*dark+.34*split));
""",1,P=p,Origin=source,Grade=fall,Radius=(source,"A"),Head=(fall,"A"),Flake=pigment,Rock=granite)
    soak=g.code("Seepage along fractures and the flood line","""
float2 pos=P.xy-Origin.xy;
float along=dot(pos,Grade.xy);
float across=abs(dot(pos,Grade.yx*float2(-1.,1.)));
float mark=Origin.z+Grade.z*max(0.,along)+.61*(Hydro.b-.38);
float relief=P.z-mark+.08*(Colour.r-.5)+.095*(Grain.g-.24);
float lip=1.-smoothstep(-.012,.29,relief);
float wet=1.-smoothstep(.20,1.20+Colour.g*.35,relief);
float veil=(1.-smoothstep(.5,3.8,across))*(1.-smoothstep(.52,3.15,abs(along)));
float shadow=saturate(Grain.b*1.7+.66*Colour.g);
float seep=.52*shadow*smoothstep(.35,.76,Colour.r);
float bank=max(wet,.78*veil*(1.-smoothstep(.48,2.4,relief)));
float moss=saturate((.27+.68*Colour.r+Grain.g*.37)*smoothstep(.05,.81,N.z)
    +smoothstep(.6,.9,shadow)*.56)*(1.-wet);
return float3(saturate(max(lip,bank)*.88+seep+Air.g*.21+Air.r*.27),moss,lip);
""",P=p,Origin=source,Grade=fall,Colour=pigment,Grain=granite,N=face,
       Air=g.climate(),Hydro=g.climate("Watershed"))
    colour=g.code("Quartz, dark mica and damp lichen","""
float3 ground=lerp(Base.rgb,Detail.rgb,.36);
float light=dot(ground,float3(.3,.57,.13));
float variation=.70+.63*Ink.r-.34*Ink.g;
float3 rock=lerp(ground,light.xxx,.66)*float3(.62,.67,.73)*variation;
float lamina=abs(sin(dot(P,float3(1.1,-.82,13.4))+1.68*Ink.r+1.33*Base.b));
float quartz=smoothstep(.963,1.,lamina)*smoothstep(.12,.42,Detail.b);
rock+=float3(.10,.10,.087)*(quartz*.32+smoothstep(.12,.52,Ink.b)*.67);
float growth=smoothstep(.33,.86,Wet.g+1.04*(Moss.g-.137)+.44*(Base.r-.2));
rock=lerp(rock,Moss.rgb*float3(.43,.64,.48),growth*.89);
rock*=1.-Wet.r*.433;
return lerp(clamp(rock,float3(.017,.018,.021),float3(.59,.59,.59)),float3(.002,.003,.004),Seam);
""",P=p,Base=coat,Detail=granite,Ink=pigment,Moss=lichens,Wet=soak,Seam=seam)
    normal=g.code("Fracture relief in world coordinates","""
float3 dx=float3(0.,X.x,-X.y),dy=float3(Y.x,0.,-Y.y),dz=float3(Z.x,-Z.y,0.);
float3 offset=(dx*W.x+dy*W.y+dz*W.z);
return normalize(N+(offset-dot(offset,N)*N)*lerp(.83,.62,Wet.b));
""",X=nx,Y=ny,Z=nz,W=weights,N=face,Wet=soak)
    rough=g.code("Wet cleavages","return lerp(clamp(.77+.21*Ink.g-.47*Wet.r-.095*Wet.b,.153,.94),.28,Seam);",1,
                 Wet=soak,Ink=pigment,Seam=seam)
    spec=g.code("Stone specular","return (.285+.143*Wet.r)*(1.-.86*Seam);",1,Wet=soak,Seam=seam)
    for pin,value in (("BASE_COLOR",colour),("ROUGHNESS",rough),("NORMAL",normal),("SPECULAR",spec)):
        g.out(value,pin)
    return g.finish()


def variant(s,base):
    name=gneiss.ROOT+"MI_Cleft_"+s.name
    assert s.name.isalnum()
    mi,edit=new(name,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew)
    if edit:
        M.set_material_instance_parent(mi,base)
    assert mi.get_editor_property("parent")==base
    targets={"Spring datum":u.LinearColor(*s.origin,s.half_open),"Channel grade":u.LinearColor(*s.axis,s.grade,s.head)}
    for key,value in targets.items():
        prev=M.get_material_instance_vector_parameter_value(mi,key)
        if all(abs(getattr(prev,k)-getattr(value,k))<.0001 for k in "rgba"):
            continue
        if not edit:
            backup(name)
            mi.modify()
            edit=True
        assert M.set_material_instance_vector_parameter_value(mi,key,value)
    if edit:
        M.update_material_instance(mi)
        save(mi)
    return mi


class CragWriter(workshop.Writer):
    """Reuse the settlement kit’s Geometry Script buffer and collision writer."""
    def protect(self):
        for name in gneiss.KEYS:
            backup(gneiss.path(name))

    def preserve(self,path):
        backup(path)

    def path(self,name):
        return gneiss.path(name)

    def save_mesh(self,asset):
        if not asset.get_path_name().startswith(gneiss.ROOT+"SM_Cleft_"):
            raise RuntimeError("Unexpected stone package")
        save(asset)

    def surface(self,key):
        assert key==gneiss.FINISH
        return self.rock


def install(sockets,refresh=False,finish=False):
    from common import LIB
    writer=CragWriter(refresh=refresh)
    writer.rock=stone(finish)
    for name in gneiss.KEYS:
        if refresh or not LIB.does_asset_exist(gneiss.path(name)):
            writer.bake(name,gneiss.block(name))
    return {name:variant(s,writer.rock) for name,s in sockets.items()}


def check(sockets):
    from common import log
    base=load(gneiss.ROOT+gneiss.STONE)
    assert workshop.has_nanite_usage(base)
    assert base.get_editor_property("used_with_instanced_static_meshes")
    assert not base.get_editor_property("tangent_space_normal")
    for s in sockets.values():
        mi=load(gneiss.ROOT+"MI_Cleft_"+s.name)
        assert mi.get_editor_property("parent")==base
        loc=M.get_material_instance_vector_parameter_value(mi,"Spring datum")
        grade=M.get_material_instance_vector_parameter_value(mi,"Channel grade")
        assert all(abs(q-v)<.0001 for q,v in zip(s.origin,(loc.r,loc.g,loc.b)))
        assert all(abs(q-v)<.0001 for q,v in zip((*s.axis,s.grade),(grade.r,grade.g,grade.b)))
        assert abs(loc.a-s.half_open)<.0001 and abs(grade.a-s.head)<.0001
    count=0
    for name,n in zip(gneiss.KEYS,gneiss.RESOLUTION):
        mesh=load(gneiss.path(name))
        body=mesh.get_editor_property("body_setup")
        assert mesh.get_material(0)==base and mesh.get_editor_property("nanite_settings").enabled
        assert body.get_editor_property("collision_trace_flag")==u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        assert mesh.get_num_triangles(0)==12*n*n, name
        count+=12*n*n
    log(f"Inspected {len(gneiss.KEYS)} solid blocks, {count} triangles and {len(sockets)} spring finishes")
    return count
