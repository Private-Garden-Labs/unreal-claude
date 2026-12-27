"""Resident-only headwear and cloth instances made from the supplied costume UVs."""
import unreal as u
from Hamlet import workshop, headwear
from Hamlet.joinery import colour
from Hamlet.workshop import M, LIB, load, save, backup, log

ROOT = workshop.ROOT+"/Wardrobe"
ECHO = "/Game/Characters/Echo/Textures/Costume/T_echo_Costume"
MILL = "/Game/Characters/Paragon/Heroes/TwinBlast/Textures/T_"
# Reflectance, original diffuse, folds, amount of retained value, normal strength.
FINISHES = {
    "Flax":("bba579",ECHO+"2_D",ECHO+"2_N",.87,.93),
    "Madder":("813d2e",ECHO+"1_D",ECHO+"1_N",.82,.91),
    "Sage":("758066",ECHO+"1_D",ECHO+"1_N",.93,.91),
    "Indigo":("354e5c",ECHO+"2_D",ECHO+"2_N",.82,.93),
    "Twill":("514837",ECHO+"3_D",ECHO+"3_N",.93,.89),
    "Fustian":("504536",ECHO+"2_D",MILL+"Twinblast_ActionMovie_Jacket_N",0.,.97),
    "Suede":("483526",MILL+"TwinBlast_Arms_RGB",MILL+"TwinBlast_Arms_N",.624,.446)
}
# Wear controls chalky rubbed folds and hem dirt. Check is a tonal mill cloth.
WEAR = {
    "Flax":(.621,0.),"Madder":(.308,0.),"Sage":(.389,0.),"Indigo":(.716,0.),
    "Twill":(.871,0.),"Fustian":(.915,1.),"Suede":(.775,0.)
}
LOOKS = {
    "FieldHat":{"MI_Echo_Shirt":"Flax","MI_Echo_Scarf":"Madder","MI_Echo_Pants":"Twill"},
    "KeeperBonnet":{"MI_Echo_Shirt":"Indigo","MI_Echo_Scarf":"Sage","MI_Echo_Pants":"Twill"},
    "MillCap":{"M_TwinBlast_ActionMovie_Coat":"Fustian","M_TwinBlast_ActionMovie_Arms":"Suede"}
}


def asset(label,refresh,instance=False):
    path = ROOT+"/"+label
    if LIB.does_asset_exist(path):
        material=load(path)
        if not refresh:
            return material,False
        backup(path)
        material.modify()
        if not instance:
            M.delete_all_material_expressions(material)
        return material,True
    cls,factory = (u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew) if instance else (u.Material,u.MaterialFactoryNew)
    result=u.AssetToolsHelpers.get_asset_tools().create_asset(label,ROOT,cls,factory())
    if not result:
        raise RuntimeError(f"Unable to create {path}")
    return result,True


def worsted(refresh):
    material,edit = asset("M_WF_Worsted",refresh)
    if not edit:
        return material
    material.set_editor_property("two_sided",True)
    material.set_editor_property("used_with_skeletal_mesh",True)
    material.set_editor_property("used_with_morph_targets",True)
    if hasattr(u.MaterialUsage,"MATUSAGE_CLOTHING"):
        material.set_editor_property("used_with_clothing",True)

    def node(expr,**props):
        out=M.create_material_expression(material,getattr(u,"MaterialExpression"+expr),-400,0)
        out.set_editor_properties(props)
        return out

    def wire(value,dest,key):
        if not M.connect_material_expressions(value,"",dest,key):
            raise RuntimeError(f"Failed cloth link {key}")
        return dest

    def finish(value,label):
        if not M.connect_material_property(value,"",getattr(u.MaterialProperty,"MP_"+label)):
            raise RuntimeError(f"Failed cloth output {label}")

    tex = node("TextureSampleParameter2D",parameter_name="Cloth",texture=load(ECHO+"2_D"),
               sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    folds = node("TextureSampleParameter2D",parameter_name="Folds",texture=load(ECHO+"2_N"),
                 sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    args = dict(Cloth=tex,
                Dye=node("VectorParameter",parameter_name="Dye",default_value=u.LinearColor(.21,.15,.1,1.)),
                Value=node("ScalarParameter",parameter_name="Value",default_value=.82),
                Wear=node("ScalarParameter",parameter_name="Wear",default_value=.5),
                Plaid=node("ScalarParameter",parameter_name="Plaid",default_value=0.),
                FabricNormal=folds,
                GarmentCentre=node("ObjectPositionWS"),
                SamplePoint=node("WorldPosition"),
                Air=node("CollectionParameter",collection=load(workshop.MPC),parameter_name="Weather"),
                UV=node("TextureCoordinate"))
    inputs=[]
    for name in args:
        pin=u.CustomInput()
        pin.set_editor_property("input_name",name)
        inputs.append(pin)
    weave=node("Custom",inputs=inputs,description="Wool twill and rain",code="""
float gray = saturate(dot(Cloth.rgb,float3(.26,.65,.09)));
float shade = lerp(.92,.31+1.35*pow(max(gray,.0001),.47),Value);
float2 phase = (UV*float2(2.2,2.1)+UV.yx)*1710.;
float2 woven = sin(phase) * saturate(1.-fwidth(phase)*.24);
float slub = .984+.046*(woven.x+woven.y)+.018*sin(UV.y*132.+sin(UV.x*46.));

// Worn highlights follow the garment normal map through every pose.
// Warp and weft bands use the costume UVs. Neither moves with the camera.
float ridge = saturate(dot(FabricNormal.xy,FabricNormal.xy)*2.65);
float2 wide = UV*float2(211.,167.);
float2 warpBands = cos(wide) * saturate(1.-fwidth(wide)*.35);
float2 edge = smoothstep(.72,.93,warpBands);
float sett = 1.+Plaid*(dot(warpBands,float2(.064,.036))-.186*edge.x-.137*edge.y);
float grit = .41*sin(UV.x*81.3+sin(UV.y*24.))+.34*sin(UV.y*57.4+UV.x*39.1)+.25*sin(UV.x*23.4-UV.y*45.9);
float3 clothColour = Dye.rgb * shade * slub * sett * (.984 + Wear*(.119*grit+.146*ridge));
clothColour += float3(.115,.092,.057) * Wear * ridge * (.49+.37*grit);

// Broad height envelope from this component's bounds. Irregular patches
// stay on the fabric. The lowest hems collect wet silt from the paths.
float low = saturate((GarmentCentre.z-SamplePoint.z-31.)*.0184+.147*grit);
float dirt = Wear * low * low * (.73+.183*grit);
float3 stain = lerp(float3(.083,.052,.025),float3(.029,.020,.013),saturate(Air.g));
return lerp(clothColour,stain,dirt)*(1.-.25*Air.g);
""",output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    for name,value in args.items():
        wire(value,weave,name)
    finish(weave,"BASE_COLOR")
    finish(node("Constant",r=.781),"ROUGHNESS")
    flat=node("Constant3Vector",constant=u.LinearColor(0,0,1,1))
    strength=node("ScalarParameter",parameter_name="Relief",default_value=.79)
    normals=wire(strength,wire(folds,wire(flat,node("LinearInterpolate"),"A"),"B"),"Alpha")
    finish(wire(normals,node("Normalize"),""),"NORMAL")
    M.layout_material_expressions(material)
    if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
        M.recompile_material(material)
    return save(material)


def make_cloth(refresh):
    parent=worsted(refresh)
    for name,(tone,cloth,folds,value,relief) in FINISHES.items():
        instance,edit=asset("MI_WF_"+name,refresh,True)
        if not edit:
            continue
        M.set_material_instance_parent(instance,parent)
        for key,path in (("Cloth",cloth),("Folds",folds)):
            if not M.set_material_instance_texture_parameter_value(instance,key,load(path)):
                raise RuntimeError(f"Missing fabric sample {key} for {name}")
        assert M.set_material_instance_vector_parameter_value(instance,"Dye",u.LinearColor(*colour(tone),1.))
        assert M.set_material_instance_scalar_parameter_value(instance,"Value",value)
        assert M.set_material_instance_scalar_parameter_value(instance,"Relief",relief)
        for key,amount in zip(("Wear","Plaid"),WEAR[name]):
            if not M.set_material_instance_scalar_parameter_value(instance,key,amount):
                raise RuntimeError(f"Unable to set {key} for {name}")
        save(instance)
        log("Authored MI_WF_"+name)


def reference(mesh):
    modifier=u.SkeletonModifier()
    if not modifier.set_skeletal_mesh(mesh):
        raise RuntimeError(f"Could not inspect rig {mesh}")
    return modifier.get_bone_transform("head",True)


def fit(mesh,transform):
    # The character-space dimensions are offsets from the pivot, so translation
    # cancels and only the inverse reference rotation remains.
    def local(value):
        p=transform.inverse_transform_direction(u.Vector(*value))
        return p.x,p.y,p.z
    for s in mesh.sections.values():
        s.positions=[local(p) for p in s.positions]
        s.normals=[local(p) for p in s.normals]


def build(twin,echo,refresh=False):
    if refresh:
        workshop.protect_kit()
    make_cloth(refresh)
    hats=headwear.collection()
    writer=workshop.Writer(refresh,folder="Wardrobe")
    for key,mesh in hats.meshes.items():
        fit(mesh,reference(load(twin if key=="MillCap" else echo)))
        writer.bake(key,mesh)
    log("Outfits PASS")
