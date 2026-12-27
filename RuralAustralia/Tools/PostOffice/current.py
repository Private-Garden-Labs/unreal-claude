"""Build the Single Layer Water shader shared by the headwaters, falls and Pacific shelf."""
import unreal as u
M=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
root='/Game/PostOffice'
name='M_WattleWater'
if lib.does_asset_exist(root+'/'+name):
    mat=u.load_asset(root+'/'+name)
    M.delete_all_material_expressions(mat)
else:
    mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,root,u.Material,u.MaterialFactoryNew())
mat.modify()
mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
mat.set_editor_property('two_sided',True)
def node(kind,**params):
    e=M.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),0,0)
    for k,v in params.items():e.set_editor_property(k,v)
    return e
def wire(a,b,k):
    assert M.connect_material_expressions(a,'',b,k),k
def prop(a,k):
    assert M.connect_material_property(a,'',getattr(u.MaterialProperty,'MP_'+k)),k
def fn(desc,code,dim=3,**terms):
    inputs=[]
    for k in terms:
        pin=u.CustomInput()
        pin.set_editor_property('input_name',k)
        inputs.append(pin)
    n=node('Custom',description=desc,inputs=inputs,code=code,
           output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(dim)))
    for k,a in terms.items():wire(a,n,k)
    return n

uv=node('TextureCoordinate')
time=node('Time')
mask=node('VertexColor')
wake=node('TextureObjectParameter',parameter_name='WakeMap',texture=u.load_asset('/Game/PostOffice/T_WattleSoil'),
          sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
frame=node('VectorParameter',parameter_name='WakeFrame',default_value=u.LinearColor(0,0,0,0))
world=node('WorldPosition',world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
field=dict(Wake=wake,Origin=frame,World=world)
ripples=node('TextureObject',texture=u.load_asset('/Game/RuralAustralia/Water/T_Water_01_N'),
             sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
# Transverse position and downstream travel time are integrated into UV0 on the river.
# At sea, UVs are in metres. Swell travels inland against the last of the outgoing current.
waves="""
float tide = C.g * smoothstep(285.,318.,P.y);
float phase = P.y*.465 + P.x*.045 + 1.65*T + 0.81*sin(.084*P.x+T*.26)+.27*sin(P.x*.329+P.y*.42-T*.55);
float crosswave = P.y*.81 - P.x*.33 + 2.14*T;
float2 local=(World.xy-Origin.xy)*Origin.z;
float2 edge=abs(local-.5);
float weight=1.-smoothstep(.405,.495,max(edge.x,edge.y));
float4 trail=(Texture2DSampleLevel(Wake,WakeSampler,saturate(local),0)-float4(128.,128.,0.,128.)/255.)*weight;
float run=P.y*2.7-3.1*T+.48*sin(P.x*1.72+T);
"""
prop(fn('Shelf swell in centimetres',waves+"""
float height=sin(phase)*17.+sin(2.*phase-.8)*3.2+sin(crosswave)*6.+sin(.22*P.x+.31*P.y+T)*9.;
float tumble=sin(2.3*P.x+P.y*3.-3.2*T)+.49*sin(P.x*5.-3.8*P.y+T*4.2);
float riffle=(1.-C.g)*(1.8*sin(run)+1.2*sin(4.5*P.x+1.5*P.y-2.2*T));
return float3(0,tumble*7*C.r,height*tide*(1.-C.b*.36)+tumble*5*C.r+riffle+trail.a*28.);
""",P=uv,C=mask,T=time,**field),'WORLD_POSITION_OFFSET')
flow="""
float2 A=P*float2(.37,.33)+float2(.024,lerp(-.34,.14,tide))*T;
float2 B=P*float2(.165,.143)+float2(-.033,lerp(-.19,.084,tide))*T;
float2 small=Texture2DSample(Rip, RipSampler, A).rg*2.-1.;
float2 large=Texture2DSample(Rip, RipSampler, B).rg*2.-1.;
"""
prop(fn('Capillary waves and rock eddies',waves+flow+"""
float2 swell=float2(.032*cos(crosswave),-.115*cos(phase)-.06*cos(crosswave));
float2 n=(small*.16+large*.27)*(.52+1.29*C.r+.64*tide)+swell*tide;
n.y-=.039*cos(run)*(1.-C.g);
float3 w=normalize(float3(trail.rg*1.24,1.));
return normalize(float3(n,0.)+mul(Parameters.TangentToWorld,w));""",P=uv,C=mask,T=time,Rip=ripples,**field),'NORMAL')
foam=fn('Aeration and broken surf',waves+flow+"""
struct Field {
    float hash(float2 p){
        float3 v=frac(p.xyx*float3(.1031,.1030,.0973));
        v+=dot(v,v.yzx+33.33);
        return frac((v.x+v.y)*v.z);
    }
    float sampleAt(float2 q){
        float2 i=floor(q), f=frac(q);
        f=f*f*(3.-2.*f);
        return lerp(lerp(hash(i),hash(i+float2(1,0)),f.x),lerp(hash(i+float2(0,1)),hash(i+1.),f.x),f.y);
    }
} field;
float2 drift=float2(P.x*.39,P.y*.31+T*lerp(-.48,.46,tide));
float2 st=drift+large*.17+small*.062;
float lump=field.sampleAt(st);
float cell=field.sampleAt(st*3.18+small*.25+lump*.7+.09*T);
float mist=field.sampleAt(st*12.7+cell*1.6);
float f=.42*lump+.35*cell+.23*mist;
float bore=smoothstep(.22,1.,sin(phase+.54+2.6*(lump-.5)+.73*large.x));
float lace=smoothstep(.38,.76,f+.32*bore-.17);
float seaFoam=C.b*(.13+.77*bore)*lace;
float ribbons=field.sampleAt(float2(P.x*2.35+large.x*.33,P.y*.77-1.6*T));
float white=C.r*(.13+.75*smoothstep(.23,.82,f*.56+ribbons*.44))+.23*C.b*cell;
// The instantaneous water column ends at terrain, rocks, a piling or a wading leg.
float gap=max(0.,Bed-Depth)*max(.23,abs(Eye.z));
float fringe=1.-smoothstep(1.5,lerp(16.,44.,tide)*(1.+.42*bore),gap+7.*(mist-.5));
float churn=fringe*(.14+.7*smoothstep(.33,.64,f+.12*bore))*(.48+.38*tide+.37*C.r);
float bubbles=trail.b*(.25+.75*smoothstep(.27,.65,mist*.75+cell*.25));
return saturate(lerp(white,seaFoam,tide)+churn+bubbles);""",1,P=uv,C=mask,T=time,Rip=ripples,
        Bed=node('SceneDepthWithoutWater'),Depth=node('PixelDepth'),Eye=node('CameraVectorWS'),**field)
prop(fn('Foam colour','return float3(.65,.68,.61)*F;',F=foam),'BASE_COLOR')
prop(fn('Surface coverage','return .012+.84*F;',1,F=foam),'OPACITY')
prop(fn('Roughness','return .105+.085*C.g+.37*F;',1,C=mask,F=foam),'ROUGHNESS')
prop(node('Constant',r=.26),'SPECULAR')
out=node('SingleLayerWaterMaterialOutput')
wire(fn('Suspended silt','return lerp(float3(.00132,.00191,.00127),float3(.00063,.00148,.0019),C.g);',C=mask),out,'ScatteringCoefficients')
wire(fn('Water column','return lerp(float3(.0058,.0038,.0051),float3(.009,.003,.0025),C.g);',C=mask),out,'AbsorptionCoefficients')
wire(node('Constant',r=.18),out,'PhaseG')
wire(node('Constant3Vector',constant=u.LinearColor(.95,.97,.94,1)),out,'ColorScaleBehindWater')
M.layout_material_expressions(mat)
assert lib.save_loaded_asset(mat,False)
u.log('RA_WATER Saved '+mat.get_path_name())
