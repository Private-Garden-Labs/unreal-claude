"""Layer damp silt, wave-sorted quartz and shell fragments over the original landscape."""
import unreal as u
M=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
def copy(src,dest):
    path='/Game/PostOffice/'+dest
    if lib.does_asset_exist(path):return u.load_asset(path)
    return lib.duplicate_asset('/Game/RuralAustralia/Landscape/'+src,path)

def apply(land):
    mat=copy('M_Landscape','M_Catchment')
    mi=copy('MI_Landscape_Example_01','MI_Catchment')
    mat.modify()
    tex=lib.load_asset('/Game/PostOffice/T_WattleSoil')
    if not tex:return # The initial bed is built before the final height survey.
    mask="""
float3 p=Pos*.01;
float3 soil=Texture2DSample(Moisture,MoistureSampler,saturate(Pos.xy/102400.+.50048828125)).rgb;
float d=sin(.2*p.x+.087*p.y)+.62*cos(.26*p.y-.14*p.x)+.21*cos(.94*p.x-.72*p.y);
float tide=smoothstep(278.,307.,p.y)*(1.-smoothstep(-.4,1.52,p.z+.22*d));
float high=smoothstep(9.,44.,p.z+1.6*d);
float island=smoothstep(357.,366.,p.y)*smoothstep(-.4,1.05,p.z+.22*d);
float marine=smoothstep(285.,318.,p.y);
float stage=lerp(soil.g*4.-2.,p.z+1.85,marine);
float bank=soil.b*(1.-smoothstep(.42,1.48,stage+.19*d));
float sand=max(tide,bank);
float phase=p.y*.465+p.x*.045+1.65*T+.81*sin(.084*p.x+T*.26)+.27*sin(p.x*.329+p.y*.42-T*.55);
float swell=.17*sin(phase)+.032*sin(2.*phase-.8)+.06*sin(.81*p.y-.33*p.x+2.14*T)+.09*sin(.22*p.x+.31*p.y+T);
float water=lerp(.022*sin(2.7*p.y-3.1*T),swell,marine);
float wash=1.-smoothstep(.01,.13,stage-water);
float wet=1.-smoothstep(.05,.46+.26*marine,stage+.057*d+.026*sin(p.x*3.7+p.y*.31));
float2 q=lerp(p.yx,p.xy,marine);
float ridge=q.y*29.+q.x*5.7+1.58*sin(q.x*3.14+q.y*2.7)+.62*sin(q.y*7.-q.x*6.2);
float grainFade=1.-smoothstep(.15,.83,fwidth(ridge)*.23);
float ripples=cos(ridge+.36*sin(ridge))*(.45+.32*cos(q.x*2.+q.y))*grainFade;
float2 k=floor(Pos.xy*2.8);
float3 v=frac(k.xyx*float3(.1031,.1030,.0973));
v+=dot(v,v.yzx+33.33);
float grit=(frac((v.x+v.y)*v.z)-.5)*(1.-smoothstep(.32,1.6,fwidth(Pos.x)+fwidth(Pos.y)));
"""
    def modify(prop,dim,desc,code,y):
        key=getattr(u.MaterialProperty,'MP_'+prop)
        prior=M.get_material_property_input_node(mat,key)
        port=M.get_material_property_input_node_output_name(mat,key)
        if isinstance(prior,u.MaterialExpressionCustom) and prior.get_editor_property('description')==desc:
            expr=prior
            pins=list(expr.get_editor_property('inputs'))
        else:
            assert prior,prop
            expr=M.create_material_expression(mat,u.MaterialExpressionCustom,660,y)
            expr.set_editor_property('description',desc)
            expr.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(dim)))
            pins=[]
        expr.modify()
        expr.set_editor_property('code',mask+code)
        if len(pins)==4:return
        old=len(pins)
        for name in ('Original','Pos','Moisture','T')[old:]:
            pin=u.CustomInput()
            pin.set_editor_property('input_name',name)
            pins.append(pin)
        expr.set_editor_property('inputs',pins)
        if not old:
            pos=M.create_material_expression(mat,u.MaterialExpressionWorldPosition,400,y+160)
            assert M.connect_material_expressions(prior,port,expr,'Original')
            assert M.connect_material_expressions(pos,'',expr,'Pos')
            assert M.connect_material_property(expr,'',key)
        soil=M.create_material_expression(mat,u.MaterialExpressionTextureObject,400,y+300)
        soil.set_editor_property('texture',tex)
        soil.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        assert M.connect_material_expressions(soil,'',expr,'Moisture')
        assert M.connect_material_expressions(M.create_material_expression(mat,u.MaterialExpressionTime,400,y+490),'',expr,'T')
    modify('BASE_COLOR',3,'Tidal wrack and weathered stone',"""
float grain=saturate(dot(Original,float3(.84,.9,.5)));
float2 s=p.xy*float2(13.,19.);
float2 j=frac(s)-.5;
float2 id=floor(s);
float seed=frac(52.982*frac(dot(id,float2(.06711056,.00583715))));
float shell=smoothstep(.87,.98,seed)*(1.-smoothstep(.049,.176,length(j+.18*sin(id.yx*3.))))*grainFade;
float3 beach=lerp(float3(.306,.207,.113),float3(.66,.485,.29),marine);
beach*=.76+.46*grain+.047*d+.108*ripples+.32*grit;
beach=lerp(beach,float3(.74,.67,.52),shell);
beach*=lerp(1.,.51,wet)*lerp(1.,.85,wash);
float3 outcrop=lerp(float3(.24,.149,.106),float3(.145,.116,.103),
                     smoothstep(-1.,1.,d+.54*sin(3.*p.z+.28*p.x)))*(.4+grain*1.25);
float3 topsoil=lerp(float3(.038,.076,.016),float3(.163,.192,.043),saturate(grain+.27*d));
float3 base=lerp(lerp(Original,outcrop,.91*high),topsoil,max(soil.r*.91,island));
return lerp(base,beach,sand);""",0)
    modify('ROUGHNESS',1,'Wet sand',"""
return lerp(Original,lerp(.83-.39*wet+.063*ripples,.157,wash),sand);""",690)
    modify('NORMAL',3,'Wave-sorted sand',"""
float2 slope=lerp(float2(1.,.18),float2(.18,1.),marine)*sin(ridge)*(.096+.067*wet)*grainFade;
slope+=float2(.27,-.24)*grit;
return normalize(lerp(Original,float3(slope,1.),sand));""",1380)
    assert lib.save_loaded_asset(mat,False)
    mi.modify()
    M.set_material_instance_parent(mi,mat)
    assert lib.save_loaded_asset(mi,False)
    land.modify()
    land.set_editor_property('landscape_material',mi)
    u.log('RA_WATER Applied '+mi.get_path_name())

if __name__=='__main__':
    world=u.EditorLoadingAndSavingUtils.load_map('/Game/RuralAustralia/Maps/RuralAustralia_Example_01')
    land,=u.GameplayStatics.get_all_actors_of_class(world,u.Landscape)
    apply(land)
    assert u.EditorLoadingAndSavingUtils.save_packages([world.get_outer()],False)
