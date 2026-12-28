"""Layered landscape material, relief texture import and shared UE material graph helpers."""
from pathlib import Path
import sys
import json
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import LIB, M, SAVED, TOOLS, backup, load, log, new, save
from climate import collection

ROOT = "/Game/Vale/Materials/"
SOURCE = "/Game/Megascans/Surfaces/"


def import_grid(info, folder=ROOT, *, atlas=False, cpu=False):
    name = info['name']
    path = folder+name
    if LIB.does_asset_exist(path):
        value = load(path)
        if str(LIB.get_metadata_tag(value,"ValeSHA256")) == info["sha256"]:
            return value
        backup(path)
    task = u.AssetImportTask()
    task.set_editor_properties(dict(filename=info["file"],destination_path=folder.rstrip('/'),
                                 destination_name=name,automated=True,replace_existing=True,save=False))
    TOOLS.import_asset_tasks([task])
    tex = load(path)
    tex.modify()
    tex.set_editor_properties(dict(srgb=atlas,never_stream=True,virtual_texture_streaming=False,
        compression_no_alpha=atlas,
        compression_settings=(u.TextureCompressionSettings.TC_EDITOR_ICON if atlas
                              else u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP),
        address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP))
    if cpu:
        # UE's CPU-only texture path is available in cooked builds. This
        # avoids reading back the landscape material from the video driver.
        tex.set_editor_property("availability",u.TextureAvailability.CPU)
    if atlas or cpu:
        tex.set_editor_property("mip_gen_settings",u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    LIB.set_metadata_tag(tex,"ValeSHA256",info["sha256"])
    return save(tex)


class Graph:
    def __init__(self,name,refresh=False,*,folder=ROOT):
        self.mat,self.edit = new(folder+name,u.Material,u.MaterialFactoryNew,refresh=refresh)
        if self.edit:
            M.delete_all_material_expressions(self.mat)

    def node(self,kind,**props):
        expr=M.create_material_expression(self.mat,getattr(u,"MaterialExpression"+kind),-500,50)
        if props:
            expr.set_editor_properties(props)
        return expr

    def link(self,value,target,name=""):
        expr,src = value if isinstance(value,tuple) else (value,"")
        if not M.connect_material_expressions(expr,src,target,name):
            raise RuntimeError(f"Cannot connect {expr.get_name()}[{src}] to {target.get_name()}[{name}]")

    def out(self,value,key):
        expr,src = value if isinstance(value,tuple) else (value,"")
        assert M.connect_material_property(expr,src,getattr(u.MaterialProperty,"MP_"+key)),key

    def code(self,description,body,size=3,**terms):
        pins = []
        for label in terms:
            pin=u.CustomInput()
            pin.set_editor_property("input_name",label)
            pins.append(pin)
        n=self.node("Custom",description=description,inputs=pins,code=body.strip(),
                    output_type=getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(size)))
        for key,value in terms.items():
            self.link(value,n,key)
        return n

    def scalar(self,name,value,group="Surface"):
        return self.node("ScalarParameter",parameter_name=name,default_value=float(value),group=group)

    def sample(self,source,uv,role,name=None):
        tex = load(source) if isinstance(source,str) else source
        if tex.get_editor_property("virtual_texture_streaming"):
            role = "VIRTUAL_"+role
        sampler = getattr(u.MaterialSamplerType,"SAMPLERTYPE_"+role)
        if name:
            expr=self.node("TextureSampleParameter2D",texture=tex,sampler_type=sampler,
                           parameter_name=name,group="Scans")
        else:
            expr=self.node("TextureSample",texture=tex,sampler_type=sampler)
        self.link(uv,expr,"UVs")
        return expr

    def metres(self):
        scale=self.node("Multiply",const_b=.01)
        self.link(self.node("WorldPosition"),scale,"A")
        # Custom inputs in the shader use standard float vectors. Convert to
        # world metres in the material graph before taking gradients.
        return scale

    def climate(self,key="Weather"):
        return self.node("CollectionParameter",collection=collection(),parameter_name=key)

    def finish(self):
        M.layout_material_expressions(self.mat)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            M.recompile_material(self.mat)
        save(self.mat)
        return self.mat


def surface(g,where,key,name,uv):
    coords=g.code(key+" metric projection",uv,2,P=where)
    return [g.sample(SOURCE+name+"/T_"+name+"_01_"+suffix,coords,role,key+" "+suffix)
            for suffix,role in (("BC","COLOR"),("N","NORMAL"),("AoRDp","MASKS"))]


def earth(mask,wear,*,refresh=False):
    g=Graph("M_Watershed",refresh)
    if g.edit:
        pos=g.metres()
        bound=g.scalar("Survey side metres",1024.,"Survey")
        uv=g.code("Survey coordinates","return (P.xy+.5)/Span+.5;",2,P=pos,Span=bound)
        tex=g.sample(mask,uv,"LINEAR_COLOR","Regional ground")
        blades=g.sample(mask,uv,"LINEAR_COLOR","Turf")
        lane=g.code("Village coordinates","return (P.xy+.0625)/256.+.5;",2,P=pos)
        road=g.sample(wear,lane,"LINEAR_COLOR","Wheel marks")
        # Four virtual surface stacks. Split the rotations, scales and
        # projection axes so two different lithologies do not repeat together.
        warped=g.code("Soil shear and bedding", """
// Slowly varying projection directions break up scan repeats. The derivative
// stays well below one, so tracks and strata never fold back on themselves.
float2 a = float2(.22,-.13)*P.x + float2(.17,.30)*P.y;
float2 b = float2(.062,.12)*P.x + float2(-.16,.093)*P.y;
return P+float3(.37*sin(a)+.54*cos(b),.47*sin(.35*P.x-.25*P.y));
""",P=pos)
        grass=surface(g,warped,"Pasture","MossyGrass",
             "return float2(P.x*.309-P.y*.072, P.x*.072+P.y*.309);")
        litter=surface(g,warped,"Litter","JungleGround",
             "return float2(P.x*.242+P.y*.146, -P.x*.146+P.y*.242);")
        stone=surface(g,warped,"Stone","MossyRockyGround",
             "return float2(P.x+P.z*.35, P.y-P.z*.51)*.198;")
        shelf=g.code("Greywacke veins", """
float2 bend=sin(float2(P.x*.047+P.y*.036,P.y*.054-P.x*.058)+P.z*.012);
return (float2(P.x-P.z*.7+P.y*.31,P.y+P.z*.92-P.x*.14)+bend*7.7)*.0351;
""",2,P=warped)
        veins=g.sample(SOURCE+"IcelandicQuarryRock/T_IcelandicQuarryRock_01_BC",shelf,"COLOR","Upland shale")
        plane=g.sample(SOURCE+"RockCliff/T_RockCliff_01_N",shelf,"NORMAL","Layered stone")
        # A second bedding plane at a much larger scale. The dominant cliff
        # faces at the edge of the catchment run along X. Use height as one
        # axis so that steep walls carry relief all the way to their foot.
        joint=g.code("Oblique joints", """
float2 bend=float2(sin(P.y*.13+P.x*.06),cos(P.z*.094-.12*P.x));
return (float2(P.x-.37*P.y+.21*P.z, P.z-.072*P.x+.35*P.y)+bend*1.72)*.0607;
""",2,P=warped)
        slate=g.sample(SOURCE+"BeachCliff/T_BeachCliff_01_BC",joint,"COLOR","Folded slate")
        seam=g.sample(SOURCE+"BeachCliff/T_BeachCliff_01_N",joint,"NORMAL","Fault relief")
        dirt=surface(g,warped,"Track","DriedGrassOnDampSoil",
             "return float2(P.x*.419+P.y*.053, -P.x*.053+P.y*.419);")
        wet=g.climate()
        stage=g.climate("Watershed")
        pattern=g.code("Long wave ground colour", """
float2 p=P.xy;
float2 detail=(float2(.71,.32)*p.x + float2(-.47,.74)*p.y);
float low=sin(dot(p,float2(.090,.039))+1.71*sin(p.y*.091)+1.08*cos(.044*P.z));
return .105*sin(detail.x+.61*cos(detail.y))+.18*cos(dot(p,float2(-.076,.204))+1.5*low)
      +.22*low+.24*clamp((Fault.g-.23)*3.,-1.,1.);
""",1,P=pos,Fault=slate)
        factors=g.code("Height-blended surfaces", """
float3 edge=float3(Track.b-.37, Leaves.b-.50, Stone.b-.45);
float3 bias = edge*.56 + (Pasture.b-.48)*.22 + Cloud*.16;
float3 local=Survey.rgb;
local.r=max(local.r-.065, Haul.b*.9);
local.b=max(local.b, Haul.g*.86+Haul.b*.24);
float3 f=smoothstep(float3(.065,.12,.19),float3(.98,.9,.89),local+bias);
f.r=saturate(max(f.r,Haul.r*.96));
return f;
""",Survey=tex,Track=dirt[2],Leaves=litter[2],Stone=stone[2],Pasture=grass[2],Cloud=pattern,Haul=road)
        moisture=g.code("Tide line, rainfall and drainage", """
float coverage=saturate(Shore+(Gauge.b-.38)*.33*saturate(Shore*10));
float soak=saturate(coverage*1.04+Air.g*.47+Air.r*.24);
float depression = .408 - Stone.b*.12 - Track.b*.251 + Patch*.185 + .187*Haul.r + .022*Haul.g;
float puddle= smoothstep(.178,.255,depression)*smoothstep(.56,.87,Air.g+.24*Air.r)
              *smoothstep(.22,.74,W.r)*(1-W.b);
return float2(soak,puddle);
""",2,Shore=(tex,"A"),Gauge=stage,Air=wet,Stone=stone[2],Track=dirt[2],Patch=pattern,W=factors,Haul=road)
        seasonal=g.climate("Harvest")
        # A low-frequency extension of the *actual* grass silhouettes. Its
        # premultiplied short regrowth and root variation survive mip filtering.
        turf=g.code("Living ground and pressed roots", """
float cover=saturate(Turf.r+.64*Turf.g)*Strength;
cover*=(1.-smoothstep(.06,.68,W.r))*(1.-W.b)*(1.-.78*W.g)*(1.-saturate(Haul.r+Haul.b));
return float2(cover,cover*Turf.b);
""",2,Turf=blades,W=factors,Haul=road,Strength=g.scalar("Turf strength",0.))
        colour=g.code("Forest, alluvium and wheel tracks", """
float3 dry=lerp(Pasture.rgb*float3(.49,.68,.58),Litter.rgb*float3(.55,.73,.75),W.g);
dry*=lerp(float3(.82,.92,.89),float3(1.13,1.04,.89),saturate(.51+.88*Patch));
dry*=lerp(float3(1.,1.,1.),float3(.65,.77,.56),Sward.r)*(1.-.078*Sward.g);
dry*=lerp(float3(1.,1.,1.),float3(1.37,.82,.59),Season.g*saturate(.81+.67*Patch));
float3 chert=lerp(Stone.rgb,dot(Stone.rgb,float3(.3,.57,.13)).xxx,.73);
float3 soil=lerp(Track.rgb,dot(Track.rgb,float3(.3,.57,.13)).xxx,.58);
float3 ash=lerp(Veins.rgb,dot(Veins.rgb,float3(.3,.57,.13)).xxx,.67);
float upland=smoothstep(12.,69.,P.z);
float bed=sin(P.z*.58+P.x*.082+P.y*.061+Patch*3.1+4.*Veins.r);
float3 joint=lerp(Fault.rgb,dot(Fault.rgb,float3(.26,.64,.10)).xxx,.71);
float broken=smoothstep(.22,.89,.54+Patch*.46+.23*bed+.71*(Veins.g-.35));
float3 bedrock=lerp(ash*float3(.34,.394,.43),joint*float3(.356,.417,.44),.17+.63*broken);
chert=lerp(chert*float3(.35,.434,.485),bedrock,upland*.85);
chert*=(.9+.105*bed+.125*sin(.029*P.z+P.y*.086+P.x*.043+Patch*2.));
// Sparse, uneven lichen on the weathered flanks. Moisture and local
// substrate roughness break up both the ground texture and the geometry.
float cover=smoothstep(.11,.68,Patch*.72+Pasture.g*.7+Stone.g*.37-ash.r*.44);
float3 moss=lerp(float3(.063,.082,.046),float3(.136,.129,.072),saturate(.32+Patch));
chert=lerp(chert,moss*(.57+Pasture.g),cover*(1.-smoothstep(153.,238.,P.z))*(.29+.48*upland));
dry=lerp(dry,chert,W.b);
soil=lerp(soil*float3(.63,.67,.67),chert*1.3,Haul.g*.71);
soil*=1.-.40*Haul.r-.14*Haul.b;
soil*=1.-.5*Field;
dry=lerp(dry,soil,W.r);
float hoar=Season.b*saturate(.55+.92*Patch+.28*W.b+.0016*P.z)*(1.-W.r*.68);
dry=lerp(dry,float3(.57,.61,.66),hoar);
return saturate(dry*Tint*(1.0+Patch*.32)*(1.-Wet.r*Darken)*(1.-Wet.g*.28));
""",Pasture=grass[0],Litter=litter[0],Stone=stone[0],Track=dirt[0],Patch=pattern,
            Season=seasonal,P=pos,Veins=veins,Haul=road,Field=(road,"A"),Fault=slate,Sward=turf,
            W=factors,Wet=moisture,Tint=g.scalar("Albedo",.95),Darken=g.scalar("Rain darkening",.33))
        normal=g.code("Embedded rock and shallow pools", """
float3 cracked=normalize(Stone+float3(Ledge.xy*.60+Fault.xy*(.84+.51*Patch),0.)*smoothstep(11.,52.,P.z));
float3 n=lerp(lerp(lerp(Pasture,Litter,W.g),cracked,W.b),lerp(Track,Stone,Haul.g*.63),W.r);
float2 ripples=0.;
// Two independently phased layers of expanding capillary waves in wheel
// impressions. Derivative attenuation limits shimmer far up the track.
float impact=Air.r*Wet.g*saturate(1.-22.*length(fwidth(P.xy)));
[branch] if (impact>.001)
{
    [unroll] for (int j=0;j<2;j++)
    {
        float2 loc=P.xy*(1.9+1.79*j)+float2(.21,.57)*j;
        float2 cell=floor(loc);
        float3 r=frac(cell.xyx*float3(.1031,.103,.0973));
        r+=dot(r,r.yzx+33.33);
        r=frac((r.xxy+r.yzz)*r.zyx);
        float2 offset=frac(loc)-(.26+.48*r.xy);
        float age=frac(Clock*(1.54+.62*r.x)+r.z);
        float phase=length(offset)-age*.307;
        float envelope=saturate(1.-15.*abs(phase));
        ripples+=offset*rsqrt(max(.0001,dot(offset,offset)))*envelope*(1.-age)*sin(phase*63.);
    }
}
float2 surface=n.xy*Depth*(1.-Wet.g*.975)*(1.-.28*Haul.r)+ripples*impact*.22;
return normalize(float3(surface,max(.04,n.z)));
""",Pasture=grass[1],Litter=litter[1],Stone=stone[1],Track=dirt[1],W=factors,Wet=moisture,
            Depth=g.scalar("Micro relief",.9),Haul=road,Ledge=plane,P=pos,Fault=seam,Patch=pattern,
            Air=wet,Clock=g.node("Time"))
        rough=g.code("Packed roughness and standing water", """
float r=lerp(lerp(lerp(Pasture.g,Litter.g,W.g),Stone.g,W.b),Track.g,W.r);
float grain=clamp(.58*r+.37-Wet.r*.34-Haul.r*.085,.16,.95);
return lerp(lerp(grain,.825,.66*Sward.r*(1.-Wet.r)),.095,Wet.g);
""",1,Pasture=grass[2],Litter=litter[2],Stone=stone[2],Track=dirt[2],W=factors,Wet=moisture,Haul=road,Sward=turf)
        g.out(colour,"BASE_COLOR")
        g.out(normal,"NORMAL")
        g.out(rough,"ROUGHNESS")
        g.out(g.code("Standing water reflectance","return lerp(lerp(Dry,.145,Sward.r*(1.-Wet.r)),.48,Wet.g);",1,
                     Dry=g.scalar("Specular",.245),Wet=moisture,Sward=turf),"SPECULAR")
        g.finish()
    instance,edit=new(ROOT+"MI_AsterGround",u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew,
                      refresh=refresh)
    if edit:
        M.set_material_instance_parent(instance,g.mat)
        assert M.set_material_instance_texture_parameter_value(instance,"Regional ground",mask)
        assert M.set_material_instance_texture_parameter_value(instance,"Wheel marks",wear)
        M.update_material_instance(instance)
        save(instance)
    return instance


def footing(info):
    import shutil
    src=Path(info["file"])
    clone=src.with_name("T_AsterFooting.tga")
    shutil.copyfile(src,clone)
    return import_grid(dict(info,file=str(clone),name=clone.stem),"/Game/Vale/Sound/",cpu=True)


def prepare(inputs,refresh=False):
    floor=import_grid(inputs["texture"])
    footing(inputs["texture"])
    atlas=import_grid(inputs["survey"],"/Game/Vale/Travel/",atlas=True)
    master=earth(floor,import_grid(inputs["wear"]),refresh=refresh)
    log(f"Prepared {master.get_name()} and {atlas.get_name()}")
    return master


if __name__=="__main__":
    prepare(json.loads((SAVED/"Inputs"/"maps.json").read_text()),True)
