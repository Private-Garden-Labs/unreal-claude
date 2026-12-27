"""Procedural depth attenuation in the diver's view, waterline spray and swaying leaves."""
import unreal as u
M=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
def new(name):
    global mat
    root='/Game/PostOffice'
    if lib.does_asset_exist(root+'/'+name):
        mat=u.load_asset(root+'/'+name)
        M.delete_all_material_expressions(mat)
    else:mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,root,u.Material,u.MaterialFactoryNew())
    mat.modify()
def node(kind,**props):
    obj=M.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),0,0)
    for k,v in props.items():obj.set_editor_property(k,v)
    return obj
def prop(obj,key,out=''):assert M.connect_material_property(obj,out,getattr(u.MaterialProperty,'MP_'+key)),key
def code(text,dim=3,**terms):
    inputs=[]
    for name in terms:
        p=u.CustomInput()
        p.set_editor_property('input_name',name)
        inputs.append(p)
    obj=node('Custom',inputs=inputs,code=text,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(dim)))
    for k,v in terms.items():assert M.connect_material_expressions(v,'',obj,k),k
    return obj
def save():
    M.layout_material_expressions(mat)
    assert lib.save_loaded_asset(mat,False)
    u.log('RA_WATER Saved '+mat.get_name())

new('M_SaltGrass')
mat.set_editor_property('two_sided',True)
prop(node('VertexColor'),'BASE_COLOR')
prop(node('Constant',r=.84),'ROUGHNESS')
prop(code("""
float2 p=P.xy*.012;
float deep=1.-smoothstep(-230.,-130.,P.z);
float drift=sin(T*1.41+p.y+p.x*.72)+.41*sin(T*2.7+p.x);
return UV.x*UV.x*float3(drift*4.,(2.+drift)*(2.+deep*9.),-1.6*abs(drift));
""",UV=node('TextureCoordinate'),P=node('WorldPosition'),T=node('Time')),'WORLD_POSITION_OFFSET')
save()

new('M_Bream')
mat.set_editor_property('two_sided',True)
color=node('VertexColor')
prop(color,'BASE_COLOR')
prop(node('Constant',r=.29),'ROUGHNESS')
prop(node('Constant',r=.35),'METALLIC')
prop(code('return Tint.rgb*.13;',Tint=color),'EMISSIVE_COLOR')
save()

new('M_Submerged')
mat.set_editor_property('material_domain',u.MaterialDomain.MD_POST_PROCESS)
mat.set_editor_property('blendable_location',u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
scene=node('SceneTexture',scene_texture_id=u.SceneTextureId.PPI_POST_PROCESS_INPUT0)
prop(code("""
float meters=min(60.,max(.01,Depth*.01));
float3 p=Pos*.01;
float sea=smoothstep(150.,340.,Camera.y*.01);
float3 veil=lerp(float3(.159,.257,.185),float3(.091,.278,.312),sea);
float3 loss=lerp(float3(.208,.127,.158),float3(.185,.081,.091),sea);
float3 transmission=exp(-meters*loss);
float2 q=p.xy+float2(.37,.23)*p.z;
float2 flow=float2(.87,.41)*T;
float2 a=sin(q*4.8+flow+1.32*sin(q.yx*2.51-.62*flow));
float2 b=sin(q.yx*7.7-flow+.94*sin(3.1*q+.57*T));
float3 ray=normalize(Pos-Camera);
float caustic=pow(saturate(1.-abs(a.x+a.y+.59*b.x-.61*b.y)),4.);
caustic*=1.-smoothstep(-.25,.04,ray.z);
float beam=.89+.11*sin(.77*q.x+.46*q.y+.53*sin(q.x*.68-T*.4));
float3 lit=Frame.rgb*lerp(float3(.9,.98,.89),float3(.81,.98,.99),sea)*beam*(1.+.33*caustic);
// Sample shadows along the viewing ray, projected back onto the moving
// surface. Shafts have parallax when passing through a patch of swell.
float rays=0.;
float3 spread=ray*min(meters,17.);
for(int i=0;i<7;i++){
    float3 r=Camera*.01+spread*(float(i)+.5)/7.;
    float2 u=r.xy+float2(.37,.23)*r.z;
    float2 w=sin(u*1.52+.47*flow+.58*sin(u.yx*2.7-flow*.26));
    rays+=pow(saturate(1.-abs(w.x+w.y+.46*sin(u.x*4.+u.y-T*.3))),3.)/7.;
}
float sun=smoothstep(-.4,.95,ray.z);
veil*=.86+.25*sun+.27*rays;
float3 ocean=lit*transmission+veil*(1.-transmission);
// View through the rippled underside. Grazing angles reflect the darker bed.
float2 facet=sin(9.*q+flow+1.6*b+.4*sin(q*.83));
float window=smoothstep(.57,.74,ray.z+.045*facet.x+.058*facet.y);
float ripple=dot(facet,float2(.061,.047))+.14*pow(.5+.5*facet.y,6.);
ocean+=float3(.29,.43,.42)*sun*saturate(Frame.g*1.2)*(.14+ripple+window*.41);
ocean+=float3(.061,.21,.23)*rays*smoothstep(.5,6.,meters)*(.54+.79*sun);
return ocean;
""",Frame=scene,Depth=node('SceneDepth'),Pos=node('WorldPosition'),Camera=node('CameraPositionWS'),T=node('Time')),'EMISSIVE_COLOR')
save()

new('M_SwimSpray')
mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property('two_sided',True)
color=node('VertexColor')
prop(color,'EMISSIVE_COLOR')
prop(color,'OPACITY','A')
save()

# A shallow depression, displaced lip and separated tread blocks. Local Z
# points towards the toe, Y across the sole. The wash erodes each print.
new('M_SandPrint')
mat.set_editor_property('material_domain',u.MaterialDomain.MD_DEFERRED_DECAL)
mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
uv=node('TextureCoordinate')
side=node('ScalarParameter',parameter_name='Side',default_value=1.)
wear=node('ScalarParameter',parameter_name='Wear',default_value=.65)
stamp=code("""
float2 p=(UV-.5)*float2(35.,17.);
p.y*=S;
p.y+=.64*cos(.33*p.x);
float grit=frac(52.982*frac(dot(floor(p*4.),float2(.06711056,.00583715))))-.5;
float heel=length((p-float2(-8.1,.24))*float2(.82,1.))-4.18;
float toe=length((p-float2(5.,-.2))*float2(.62,1.))-5.16;
float arch=length((p-float2(-2.,1.24))*float2(.46,1.))-2.79;
float d=min(min(heel,toe),arch)+grit*(1.55-E);
float tread=smoothstep(.35,.91,cos(2.84*p.x+abs(p.y)*1.45))*(1.-smoothstep(-2.,-.8,d));
float h=1.-smoothstep(-.97,.38,d);
float lip=exp(-2.2*(d-.72)*(d-.72));
float shade=.47-.33*h+.36*lip+.13*tread+.058*grit+.08*sign(p.y)*exp(-1.3*(d+.45)*(d+.45));
return float3(shade,saturate(h+.74*lip)*E,.77-.4*h);
""",UV=uv,S=side,E=wear)
prop(code('return Mask.x*float3(.86,.61,.364);',Mask=stamp),'BASE_COLOR')
prop(code('return Mask.y;',1,Mask=stamp),'OPACITY')
prop(code('return Mask.z;',1,Mask=stamp),'ROUGHNESS')
save()
