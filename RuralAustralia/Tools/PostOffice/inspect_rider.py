import unreal as u
for path in ('/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero','/Game/Characters/Echo/Meshes/SKM_Echo','/Game/MetaHumans/Kellan/Male/Medium/NormalWeight/Body/m_med_nrw_body'):
    m=u.load_asset(path)
    mod=u.SkeletonModifier()
    assert mod.set_skeletal_mesh(m)
    bones=[str(b) for b in mod.get_all_bone_names()]
    def xyz(b):
        v=mod.get_bone_transform(b,True).translation
        return tuple(round(x,1) for x in (v.x,v.y,v.z))
    u.log('RA_POST '+str(m.get_name()))
    for group in ('pelvis spine_01 spine_02 spine_03 spine_04 spine_05 neck_01 neck_02 head','thigh_l calf_l foot_l ball_l thigh_r foot_r','clavicle_l upperarm_l lowerarm_l hand_l index_01_l index_02_l middle_01_l middle_02_l pinky_01_l thumb_01_l','clavicle_r upperarm_r lowerarm_r hand_r index_01_r middle_01_r pinky_01_r thumb_01_r'):
        u.log('RA_POST '+str({b:xyz(b) for b in group.split() if b in bones}))
    u.log("RA_POST "+str([b for b in bones if any(x in b.lower() for x in ('coat','skirt','cloth','jacket','tail','back_','duster'))][:40]))
