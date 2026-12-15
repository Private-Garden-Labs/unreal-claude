"""Import color, tangent-space normal and roughness maps. Keep the sample assets read-only."""
from pathlib import Path
import unreal as u
root='/Game/PostOffice'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
src=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'PostOffice'/'Source'
def log(s): u.log('RA_POST '+str(s))
def save(a): assert lib.save_loaded_asset(a,False),a
lib.make_directory(root)
if not lib.does_asset_exist(root+'/PO_Idle'):
    clip=lib.find_asset_data('/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Relaxed_Stand_Idle_Loop')
    meshes=[u.load_asset('/Game/Characters/'+path) for path in ('UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin','Echo/Meshes/SKM_Echo','Echo/Rigs/RTG_UEFN_to_Echo')]
    ret=u.IKRetargetBatchOperation.duplicate_and_retarget([clip],*meshes,'M_Relaxed_Stand_Idle_Loop','PO_Idle','','',root,False,False,False)
    for a in ret:
        log(a.get_asset().get_path_name())
        save(a.get_asset())
log('Idle ready')
maps={}
villages_only='-VillageMaterials' in u.SystemLibrary.get_command_line()
for jpg in sorted(src.glob('*_2k.jpg')):
    base,kind=jpg.stem[:-3].rsplit('_',1)
    if kind=='dx': base=base[:-4]
    if villages_only and base not in ('cobblestone_square','clay_roof_tiles','white_rough_plaster'):continue
    name='T_'+base+'_'+kind
    if not lib.does_asset_exist(root+'/'+name):
        task=u.AssetImportTask()
        task.filename=str(jpg)
        task.destination_path=root
        task.destination_name=name
        task.automated=True
        task.save=True
        tools.import_asset_tasks([task])
    tex=u.load_asset(root+'/'+name)
    assert tex, name
    tex.modify()
    if kind!='diff':
        tex.set_editor_property('srgb',False)
        tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if kind=='dx' else u.TextureCompressionSettings.TC_MASKS)
    save(tex)
    maps.setdefault(base,{})[kind]=tex
log(maps.keys())
M=u.MaterialEditingLibrary
def newmat(name):
    if lib.does_asset_exist(root+'/'+name):
        mat=u.load_asset(root+'/'+name)
        M.delete_all_material_expressions(mat)
    else: mat=tools.create_asset(name,root,u.Material,u.MaterialFactoryNew())
    mat.modify()
    return mat
def node(expr,x,y,**attrs):
    result=M.create_material_expression(mat,getattr(u,'MaterialExpression'+expr),x,y)
    for k,v in attrs.items():result.set_editor_property(k,v)
    return result
def wire(a,b,pin='',out=''):
    assert M.connect_material_expressions(a,out,b,pin),(a,b,pin)
def prop(n,prop,out=''):
    assert M.connect_material_property(n,out,getattr(u.MaterialProperty,'MP_'+prop)),prop
def finish():
    M.layout_material_expressions(mat)
    # The cook performs shader compilation. This script also runs under NullRHI.
    save(mat)
for base,textures in list(maps.items())+([] if villages_only else [('flat',{}),('lit',{}),('glass',{})]):
    mat=newmat('M_PO_'+base)
    color=node('VertexColor',-700,0)
    if textures:
        diffuse=node('TextureSample',-700,-200,texture=textures['diff'],sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        tint=node('Multiply',-380,0)
        wire(color,tint,'A');wire(diffuse,tint,'B')
        prop(tint,'BASE_COLOR')
        prop(node('TextureSample',-400,220,texture=textures['dx'],sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL),'NORMAL')
        prop(node('TextureSample',-400,450,texture=textures['rough'],sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS),'ROUGHNESS','R')
        if base=='corrugated_iron':prop(node('Constant',-280,550,r=0.46),'METALLIC')
    else:
        prop(color,'BASE_COLOR')
        if base=='lit':
            glow=node('Multiply',-360,0,const_b=2.8)
            wire(color,glow,'A');prop(glow,'EMISSIVE_COLOR')
        if base=='glass':
            mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
            mat.set_editor_property('two_sided',True)
            prop(node('Constant',-300,125,r=0.15),'OPACITY')
            prop(color,'EMISSIVE_COLOR')
        else:prop(node('Constant',-300,125,r=0.46),'ROUGHNESS')
    finish()
    log('Ready: '+base)
