"""Thin overlapping curtains of spray at the plunge pool. Soft intersections, no collision."""
import unreal as u
M=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
def spray(setpiece):
    path='/Game/PostOffice/M_TallowSpray'
    if lib.does_asset_exist(path):
        mat=u.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat=u.AssetToolsHelpers.get_asset_tools().create_asset('M_TallowSpray','/Game/PostOffice',u.Material,u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('two_sided',True)
    def node(k):return M.create_material_expression(mat,getattr(u,'MaterialExpression'+k),0,0)
    mist=node('Custom')
    pins=[]
    for k in ('UV','Clock','Pos'):
        p=u.CustomInput()
        p.set_editor_property('input_name',k)
        pins.append(p)
    mist.set_editor_property('inputs',pins)
    mist.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
    mist.set_editor_property('code',"""
struct Motes {
    float h(float2 p){
        float3 v=frac(p.xyx*float3(.1031,.1030,.0973));
        v+=dot(v,v.yzx+33.33);
        return frac((v.x+v.y)*v.z);
    }
    float cloud(float2 q){
        float2 i=floor(q), f=frac(q);
        f=f*f*(3.-2.*f);
        return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1.),f.x),f.y);
    }
} mist;
float2 p=float2(Pos.x*.0063+Pos.y*.003-Clock*.32, Pos.z*.0066-Clock*.79);
float edge=saturate(1.-dot(UV-.5,UV-.5)*4.);
float w=mist.cloud(p*1.72);
float detail=mist.cloud(p*4.8+w*1.62+Clock*.22);
float dust=mist.cloud(p*17.4+detail);
return edge*edge*(.075+.39*smoothstep(.22,.92,w*.46+detail*.32+dust*.22));""")
    for k,v in [('TextureCoordinate','UV'),('Time','Clock'),('WorldPosition','Pos')]:
        assert M.connect_material_expressions(node(k),'',mist,v)
    fade=node('DepthFade')
    fade.set_editor_property('fade_distance_default',90.)
    assert M.connect_material_expressions(mist,'',fade,'')
    assert M.connect_material_property(fade,'',u.MaterialProperty.MP_OPACITY)
    glow=node('Constant3Vector')
    glow.set_editor_property('constant',u.LinearColor(1.37,1.58,1.66,1))
    assert M.connect_material_property(glow,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
    M.layout_material_expressions(mat)
    assert lib.save_loaded_asset(mat,False)
    plane=u.load_asset('/Engine/BasicShapes/Plane')
    for i,(n,e,z,size,yaw) in enumerate([
        (-234,-249,36,13,91),(-230,-246,35,8,55),(-237,-246,35.6,9,126),
        (-234,-245,35.5,12,80),(-235,-242,34.9,10,117),(-231,-240,35,7,49),
        (-235,-250,40.5,14,100)]):
        c=setpiece(plane,n,e,z,'Mist '+str(i),yaw,(size*.74,size*1.32,1),False)
        c.get_owner().set_actor_rotation(u.Rotator(0,90,yaw),False)
        c.set_material(0,mat)
        c.set_cast_shadow(False)
