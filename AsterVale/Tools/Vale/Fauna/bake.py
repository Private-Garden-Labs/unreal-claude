"""Bake and reopen three-LOD animal skins using UE's native mesh description."""
from pathlib import Path
import sys
import json
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import unreal as u
from common import LIB, log, backup, load, save, SAVED
from surfaces import Graph,import_grid
from Fauna import fibres,heft,swift

ROOT="/Game/Vale/Fauna/"
args=u.SystemLibrary.get_command_line().lower().split()
check="-readfauna" in args
refresh="-refreshfauna" in args
species=next((term[9:] for term in args if term.startswith("-species=")),"all")
if species not in ("all","ewe","swift"):
    raise ValueError(f"Unknown fauna set {species}")


def relief():
    if check or (LIB.does_asset_exist(ROOT+"T_FibreTwist") and not refresh):
        return load(ROOT+"T_FibreTwist")
    tex=import_grid(fibres.fleece(),ROOT)
    tex.modify()
    tex.set_editor_properties(dict(address_x=u.TextureAddress.TA_WRAP,address_y=u.TextureAddress.TA_WRAP,
                                    never_stream=False))
    return save(tex)


def cloth(texture):
    if check:
        return load(ROOT+"M_HillCoat")
    g=Graph("M_HillCoat",refresh,folder=ROOT)
    if g.edit:
        g.mat.set_editor_property("used_with_skeletal_mesh",True)
        v=g.node("VertexColor")
        uv=g.node("TextureCoordinate")
        fibre=g.sample(texture,uv,"LINEAR_COLOR")
        curl=g.sample(texture,g.code("Stretched locks","return float2(.51*UV.x+.22*UV.y,.31*UV.y-.091*UV.x);",2,UV=uv),"LINEAR_COLOR")
        fuzz=g.node("Fresnel",exponent=3.1,base_reflect_fraction=.0)
        coat=g.scalar("Fleece",1.14,"Animal")
        face=g.scalar("Face",1.0,"Animal")
        weather=g.climate()
        g.out(g.code("Coat, face and wet guard hairs", """
float wool = smoothstep(.71,.95,Mask);
float hair = smoothstep(.28,.62,Mask);
float dye = lerp(1.,lerp(FaceDye,BodyDye,wool),hair);
float dry = 1.-.42*Sky.g*hair;
float clumps = 1.+((Noise.b-.51)*.46+(Curls.b-.51)*.40+(Noise.r-.5)*.51)*lerp(.78,1.14,wool)*hair;
float sheen = wool*.065*Fuzz*sqrt(dye);
return dry*(Colour.rgb*dye*clumps+sheen*float3(1.,.944,.852));
""",Colour=v,Mask=(v,"A"),Noise=fibre,Curls=curl,Fuzz=fuzz,BodyDye=coat,FaceDye=face,Sky=weather),"BASE_COLOR")
        g.out(g.code("Curl relief", """
float strength = lerp(.395,1.15,smoothstep(.71,.95,Mask))*smoothstep(.21,.57,Mask);
return normalize(float3(((Field.rg*2.-1.)*.69+(Curls.rg*2.-1.)*.46)*strength,1.));
""", Field=fibre,Curls=curl,Mask=(v,"A")),"NORMAL")
        g.out(g.code("Wet cornea, skin, hair and fleece",
                    "return lerp(.10,lerp(.51,.91,smoothstep(.15,.83,Mask)),smoothstep(.055,.20,Mask))-.15*Mask*Sky.g;",
                    1,Mask=(v,"A"),Sky=weather),"ROUGHNESS")
        g.out(g.code("Wool specular","return lerp(.51,.17,Mask);",1,Mask=(v,"A")),"SPECULAR")
        return g.finish()
    return g.mat


def plumage():
    if check:
        return load(ROOT+"M_Quill")
    g=Graph("M_Quill",refresh,folder=ROOT)
    if not g.edit:
        return g.mat
    g.mat.set_editor_property("used_with_skeletal_mesh",True)
    pigment=g.node("VertexColor")
    uv=g.node("TextureCoordinate")
    weather=g.climate()
    edge=g.node("Fresnel",exponent=4.2,base_reflect_fraction=.0)
    g.out(g.code("Flight feathers and down", """
float crown=smoothstep(.78,.89,Mask);
float covert=smoothstep(.906,.965,Mask);
float hair=smoothstep(.44,.62,Mask);
float2 local=UV*float2(5.24,3.54);
local.x+=.5*fmod(floor(local.y),2.);
float2 scallop=frac(local)-.5;
float body=1.-.171*smoothstep(.26,.51,length(scallop*float2(.71,1.)))*saturate(1.-length(fwidth(UV))*15.);
float barb=72.*(UV.y+.30*abs(UV.x-.47));
float visible=saturate(1.-fwidth(barb)*.32);
float stalk=1.-smoothstep(.006,.036+fwidth(UV.x)*.42,abs(UV.x-.5));
float shaft=covert*stalk*saturate(1.-fwidth(UV.x)*11.);
float wet=lerp(1.,.77,Sky.g*hair);
float3 down=Colour.rgb*wet*lerp(1.,lerp(body,1.,crown)+cos(barb)*.141*visible,hair);
float3 gloss=Rim*crown*float3(.013,.016,.024);
return down*(1.+.298*shaft)+gloss;
""",UV=uv,Colour=pigment,Mask=(pigment,"A"),Sky=weather,Rim=edge),"BASE_COLOR")
    g.out(g.code("Directional barbs", """
float t=UV.x-.47;
float a=72.*(UV.y+.30*abs(t));
float fade=saturate(1.-fwidth(a)*.32)*smoothstep(.43,.64,Mask);
float b=.134*sin(a)+.056*sin(a*1.371+.21*UV.y);
return normalize(float3(fade*float2(b*sign(t),-.5*b),1.));
""",UV=uv,Mask=(pigment,"A")),"NORMAL")
    g.out(g.code("Quill sheen","""
float dry=lerp(.82,.584,smoothstep(.69,.86,Mask));
return lerp(.12,dry-Sky.g*.15,smoothstep(.04,.3,Mask));""",1,Mask=(pigment,"A"),Sky=weather),"ROUGHNESS")
    return g.finish()


def level(s,threshold):
    print(s.validate())
    skin=u.ValeAnimalSkin()
    vec=u.Vector
    idx=u.IntVector
    skin.set_editor_properties(dict(points=[vec(*p) for p in s.points],normals=[vec(*p) for p in s.normals],
        coordinates=[u.Vector2D(*p) for p in s.uv],colours=[u.LinearColor(r=r,g=g,b=b,a=a) for r,g,b,a in s.colours],
        bones=[idx(x=x,y=y,z=z) for x,y,z in s.ids],weights=[vec(*p) for p in s.weights],
        faces=[idx(x=x,y=y,z=z) for x,y,z in s.faces],screen_size=threshold))
    return skin


def bake(name,module,thresholds,mat):
    path=ROOT+"SK_"+name
    rigpath=ROOT+"SKEL_"+name
    rig=module.skeleton()
    table=[module.design(i) for i in range(len(thresholds))]
    source=[s.validate() for s in table]
    if check or (LIB.does_asset_exist(path) and not refresh):
        mesh=load(path)
    else:
        for p in (path,rigpath):
            backup(p)
        levels=[level(s,t) for s,t in zip(table,thresholds)]
        mesh=u.ValeFaunaBaker.bake_animal(name,mat,list(rig.bones),rig.parents,
                                        [u.Vector(*p) for p in rig.points],levels)
        if not mesh:
            raise RuntimeError(f"No valid mesh for {name}")
        save(mesh.get_editor_property("skeleton"))
        save(mesh)
    skeleton=mesh.get_editor_property("skeleton")
    assert skeleton and skeleton.get_path_name().split(".")[0]==rigpath
    assert mat.get_editor_property("used_with_skeletal_mesh")
    assert mesh.get_editor_property("materials")[0].get_editor_property("material_interface")==mat
    report=list(u.ValeFaunaBaker.inspect_animal(mesh))
    log(f"{name} Unreal readback {report}")
    assert report[:4]==[len(rig.bones),len(rig.bones),1,1]
    assert len(report)==4+len(table)*3
    for i,s in enumerate(table):
        verts,tris,bones=report[4+i*3:7+i*3]
        assert verts>0 and tris>=len(s.faces)*.97 and bones>=len(rig.bones)-2,(i,verts,tris,bones)
    return dict(asset=path,rig=rigpath,names=list(rig.bones),levels=source,compiled=report,
                readback=check)


report=[]
if species in ("all","ewe"):
    texture=relief()
    assert texture.get_editor_property("address_x")==u.TextureAddress.TA_WRAP
    report.append(bake("FellEwe",heft,[1.,.123,.041],cloth(texture)))
if species in ("all","swift"):
    report.append(bake("Swift",swift,[1.,.069,.0165],plumage()))
if species=="all" or "-animalvoices" in args:
    from Fauna import voices
    voices.author(check=check,refresh="-refreshvoices" in args)
filename="Fauna"+(species.capitalize() if species!="all" else "")+("Check.json" if check else "Build.json")
(SAVED/filename).write_text(json.dumps(report,indent=2),encoding="utf-8")
log(f"Fauna {'readback' if check else 'bake'} PASS")
