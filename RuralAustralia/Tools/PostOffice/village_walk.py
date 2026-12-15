"""Retarget the stock walk cycle without modifying the sample animations."""
import unreal as u
src='/Game/Characters/UEFN_Mannequin/'
lib=u.EditorAssetLibrary
dest='/Game/PostOffice'
walk='M_Relaxed_Walk_Loop_F'
clip=lib.find_asset_data(src+'Animations/Walk/'+walk)
base=u.load_asset(src+'Meshes/SKM_UEFN_Mannequin')
for avatar,path,mesh in [('Echo','Echo','Echo'),('TwinBlast','Paragon/Heroes/TwinBlast','TwinBlast_ActionHero')]:
    folder='/Game/Characters/'+path+'/'
    out='Courier_'+avatar+('_Loop' if avatar=='TwinBlast' else '')
    rig=u.load_asset(folder+'Rigs/RTG_UEFN_to_'+avatar)
    if not lib.does_asset_exist(dest+'/'+out):
        # The sample's live IK blends the unscaled source feet back onto
        # the taller TwinBlast rig. When baked this accumulates 76 cm of drift.
        # Disable that blend and the stateful speed plant only while baking.
        ctrl=u.IKRetargeterController.get_controller(rig)
        disabled=[]
        if avatar=='TwinBlast':
            for i in range(ctrl.get_num_retarget_ops()):
                if str(ctrl.get_op_name(i)) in ('Blend to Source','Speed Plant IK Goals') and ctrl.get_retarget_op_enabled(i):
                    ctrl.set_retarget_op_enabled(i,False)
                    disabled.append(i)
        try:
            batch=u.IKRetargetBatchOperation.duplicate_and_retarget([clip],base,u.load_asset(folder+'Meshes/SKM_'+mesh),rig,walk,out,'','',dest,False,False,False)
        finally:
            for i in disabled:ctrl.set_retarget_op_enabled(i,True)
        for a in batch:
            assert lib.save_loaded_asset(a.get_asset(),False)
    anim=u.load_asset(dest+'/'+out)
    assert anim
    end=anim.get_play_length()
    u.log('RA_POST '+str((avatar,end,u.AnimationLibrary.extract_root_track_transform(anim,end))))
    if u.AnimationLibrary.is_root_motion_enabled(anim) or not u.AnimationLibrary.is_root_motion_lock_forced(anim):
        u.AnimationLibrary.set_root_motion_enabled(anim,False)
        u.AnimationLibrary.set_is_root_motion_lock_forced(anim,True)
        assert lib.save_loaded_asset(anim,False)
    poses=u.AnimPoseExtensions
    def sample(t):
        pose=poses.get_anim_pose_at_time(anim,t,u.AnimPoseEvaluationOptions())
        def position(bone):
            return poses.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD).translation
        return [position(b)-position('root') for b in ('foot_l','foot_r','ball_l','ball_r')]
    seam=max((a-b).length() for a,b in zip(sample(0),sample(end)))
    assert seam<1, (avatar,seam)
    # Estimate cm per second from forward motion during the middle of
    # each planted step. The raw root track overstates TwinBlast's stride.
    rates=[]
    for i in range(8):
        t=round(i*123/8)/30
        b=2+i%2
        rates.append((sample(t+.1)[b].y-sample(t+13/30)[b].y)*3)
    import statistics
    u.log('RA_POST '+str((avatar,'loop seam cm',seam,'planted speed',statistics.median(rates))))
