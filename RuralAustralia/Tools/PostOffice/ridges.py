"""Dry bushland beyond the playable area with lower contrast on successive distant ridges."""
import unreal as u, sys
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
def woodland():
    path='/Game/PostOffice/M_TallowRanges'
    M=u.MaterialEditingLibrary
    lib=u.EditorAssetLibrary
    if lib.does_asset_exist(path):
        mat=u.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat=u.AssetToolsHelpers.get_asset_tools().create_asset('M_TallowRanges','/Game/PostOffice',u.Material,u.MaterialFactoryNew())
    mat.modify()
    def node(k):return M.create_material_expression(mat,getattr(u,'MaterialExpression'+k),0,0)
    tint=node('Custom')
    pins=[]
    for key in ('Ground','Pos'):
        p=u.CustomInput()
        p.set_editor_property('input_name',key)
        pins.append(p)
    tint.set_editor_property('inputs',pins)
    tint.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    tint.set_editor_property('code',"""
struct Bush {
    float h(float2 p){
        float3 v=frac(p.xyx*float3(.1031,.1030,.0973));
        v+=dot(v,v.yzx+33.33);
        return frac((v.x+v.y)*v.z);
    }
    float patchAt(float2 q){
        float2 i=floor(q), f=frac(q);
        f=f*f*(3.-2.*f);
        return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1.),f.x),f.y);
    }
} trees;
float2 p=Pos.xy*.01;
float band=max(abs(p.x),abs(p.y));
float stand=trees.patchAt(p*.031);
float branch=trees.patchAt(p*.21+stand);
float leaf=trees.patchAt(p*.88+.6*branch);
float f=.34*stand+.41*branch+.25*leaf;
float wood=smoothstep(.15,.43,f)*smoothstep(508.,539.,band);
float3 canopy=lerp(float3(.028,.035,.027),float3(.163,.151,.093),smoothstep(.24,.83,f));
float3 color=lerp(Ground*(.69+.66*f),canopy,wood);
return lerp(color,float3(.153,.184,.198),.88*smoothstep(513.,1180.,band));""")
    assert M.connect_material_expressions(node('VertexColor'),'',tint,'Ground')
    assert M.connect_material_expressions(node('WorldPosition'),'',tint,'Pos')
    assert M.connect_material_property(tint,'',u.MaterialProperty.MP_BASE_COLOR)
    for prop,value in [(u.MaterialProperty.MP_SPECULAR,0),(u.MaterialProperty.MP_ROUGHNESS,1)]:
        c=node('Constant')
        c.set_editor_property('r',value)
        assert M.connect_material_property(c,'',prop)
    M.layout_material_expressions(mat)
    assert lib.save_loaded_asset(mat,False)
if __name__=='__main__':
    from river_mesh import ranges
    from district_plan import level
    world=u.EditorLoadingAndSavingUtils.load_map(level)
    land,=u.GameplayStatics.get_all_actors_of_class(world,u.Landscape)
    h=list(u.get_editor_subsystem(u.LandscapeEditorSubsystem).get_heightmap_data(land,''))
    ranges(lambda n,e:h[round(n)+510+(round(e)+510)*1021]/100)
