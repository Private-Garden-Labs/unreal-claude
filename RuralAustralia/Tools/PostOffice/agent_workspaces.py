"""Generate project-local modular HQ and regional routing assets. No level edits."""
import sys
import unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from town_mesh import *

def idle():
    src='/Game/Characters/UEFN_Mannequin/'
    tb='/Game/Characters/Paragon/Heroes/TwinBlast/'
    name='M_Relaxed_Stand_Idle_Loop'
    out='Session_Idle_TwinBlast'
    if not lib.does_asset_exist(root+out):
        batch=u.IKRetargetBatchOperation.duplicate_and_retarget(
            [lib.find_asset_data(src+'Animations/Idle/'+name)],u.load_asset(src+'Meshes/SKM_UEFN_Mannequin'),
            u.load_asset(tb+'Meshes/SKM_TwinBlast_ActionHero'),u.load_asset(tb+'Rigs/RTG_UEFN_to_TwinBlast'),
            name,out,'','','/Game/PostOffice',False,False,False)
        assert len(batch)==1
        anim=batch[0].get_asset()
        u.AnimationLibrary.set_root_motion_enabled(anim,False)
        u.AnimationLibrary.set_is_root_motion_lock_forced(anim,True)
        assert lib.save_loaded_asset(anim,False)
    anim=u.load_asset(root+out)
    p=u.AnimPoseExtensions
    pose=p.get_anim_pose_at_time(anim,0,u.AnimPoseEvaluationOptions())
    bones=[str(b) for b in p.get_bone_names(pose)]
    log((anim.get_name(),anim.get_play_length(),[b for b in bones if any(x in b.lower() for x in ('spine','eye','neck','index_01','middle_01'))]))
    for b in ['hand_r','upperarm_r','lowerarm_r','middle_01_r','index_01_r','ball_r']:
        assert b in bones,b
        log((b,p.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD).translation))

def finish(code):
    for k,faces in data.items():bake(k,faces,'SM_'+code+'_')
    log((code,[names[k] for k in data]))
    data.clear()

def work_floor():
    # A central passage and ten clear 10m-wide bays. Echo the lobby's dressed
    # stone walls, dark wainscot, brass picture rails and green enamel shades.
    stations=range(-2040,2041,1020)
    dividers=range(-1530,1531,1020)
    rng.seed(781)
    box(wood,0,0,-13,5190,1900,26,(.68,.46,.29))
    box(timber,0,0,586,5190,1900,34,walnut)
    box(flat,0,0,.4,5020,302,.65,pine)
    for s in (-1,1):
        for y in (134,144):box(flat,0,s*y,.8,5010,3,.4,brass)
        box(stone,0,s*940,295,5200,32,635,warm)
        box(stone,s*2580,0,295,32,1890,635,warm)
        for z,h in [(59,112),(521,31),(162,17)]:
            box(timber,0,s*910,z,5140,31,h,walnut)
            box(timber,s*2555,0,z,31,1830,h,walnut)
        for z in [111,170,502]:
            box(flat,0,s*893,z,5140,6,5,brass)
            box(flat,s*2537,0,z,6,1810,5,brass)
        # Recessed lift doors and floor indicator.
        box(timber,s*2536,0,187,38,426,376,walnut)
        for i in (-1,1):
            box(flat,s*2514,i*89,164,9,175,320,teal)
            for k in range(6):box(flat,s*2506,i*(17+k*28),158,5,4,283,brass)
            box(flat,s*2506,i*180,175,14,9,350,brass)
        box(flat,s*2509,0,358,21,405,54,pine)
        for z in (331,385):box(flat,s*2497,0,z,7,410,5,brass)
        for d in (-1,1):
            # Equipment cabinets flank the lift.
            for j in range(3):
                y=d*(335+j*185)
                box(timber,2505*s,y,148,100,182,296,walnut)
                for k in range(7):
                    box(flat,2452*s,y,31+k*36,9,163,29,teal)
                    box(flat,2445*s,y,32+k*36,8,47,10,brass)
        for x in stations:
            box(timber,x,s*895,474,800,24,55,walnut)
            box(flat,x,s*878,474,779,13,44,pine)
            for z in [451,497]:box(flat,x,s*869,z,790,6,4,brass)
            for dx in [-434,434]:
                beam(x+dx,s*890,0,561,28,54,walnut)
                for z in [24,436,512]:box(flat,x+dx,s*890,z,37,61,23,brass)
            for dx in [-344,-75,75,344]:
                box(flat,x+dx,s*801,12,24,31,24,brass)
                box(flat,x+dx,s*801,3,43,45,6,shade)
        for x in dividers:
            beam(x,586*s,0,565,38,38,walnut)
            for z in (33,484,524):box(flat,x,586*s,z,54,54,27,teal)
            for j in [-1,1]:
                rail(timber,(x,586*s,449),(x+j*115,586*s,553),25,25,walnut)
            # Writing surface and documents between stations.
            box(wood,x,s*735,92,135,206,11,honey)
            for dx in [-54,54]:
                for dy in [-75,75]:beam(x+dx,s*735+dy,0,91,11,11,walnut)
            for j in range(9):box(flat,x+4*j,s*739,99+3*j,47,76,3,[teal,trim,rust][j%3])
    for x in range(-2480,2481,160):box(timber,x,0,556,18,1844,29,walnut)
    for x in (-2520,*dividers,2520):box(timber,x,0,548,39,1860,51,walnut)
    for x in stations:
        for y in (-555,0,555):
            pole(x,y,456,122,2,black)
            pole(x,y,437,30,46,teal,r2=10)
            pole(x,y,433,5,48,brass)
            pole(x,y,425,8,34,(1,.82,.59),lit)
    finish('ControlFloor')

def network(eu):
    rng.seed(393)
    # A walk-in routing office on the left side of the road, flush with
    # the existing region gate. Leave the existing through road clear.
    primary=rgb('213d54') if eu else rgb('742e25')
    box(wood,-957,-2450,2,810,548,10,honey)
    box(stone,-950,-2450,-20,842,565,34,warm)
    box(stone if eu else wood,-1346,-2450,185,28,535,371,warm)
    for y in (-2710,-2200):
        box(stone if eu else wood,-950,y,88,802,23,176,warm)
        box(timber,-950,y,271,800,19,194,walnut)
        for x in (-565,-945,-1340):beam(x,y,0,410,27,34,walnut)
        for z in (29,179,339):box(flat,-951,y,z,818,36,26,primary)
    for y in [-2695,-2465,-2200]:beam(-568,y,0,377,33,26,walnut)
    box(timber,-567,-2600,150,22,244,300,walnut)
    box(timber,-567,-2450,346,28,548,98,walnut)
    box(flat,-519,-2450,342,54,529,79,primary)
    for z in (304,381):box(flat,-489,-2450,z,9,524,4,brass)
    for s in (-1,1):
        block(iron,(-955,-2450+166*s,446),((1,0,0),(0,.93,-.367*s),(0,.367*s,.93)),(869,362,14),(.61,.57,.45))
    box(timber,-955,-2450,514,890,30,26,walnut)
    # Close both triangular gables and finish the eaves against the gateway post.
    for x in (-1343,-564):
        for j in range(11):
            box(timber,x,-2450,376+j*13,23,max(32,553-j*49),14,walnut)
        for side in (-1,1):
            rail(timber,(x+16,-2450,505),(x+16,-2450+side*318,382),15,18,walnut)
    for y in (-2671,-2229):
        box(flat,-487,y,342,8,6,76,brass)
    pole(-992,-2408,312,87,2,black)
    pole(-992,-2408,290,24,29,teal,r2=8)
    box(flat,-1315,-2450,185,28,477,311,pine)
    for z in (34,332):box(flat,-1296,-2450,z,9,485,6,brass)
    box(timber,-910,-2644,84,446,90,168,walnut)
    box(wood,-910,-2644,170,482,100,10,honey)
    for j in range(6):
        box(flat,-1090+j*71,-2595,100,57,9,72,teal)
        box(flat,-1090+j*71,-2588,128,24,7,9,brass)
    # Suspended service signs read in order from the approach. Also readable in reverse.
    for j,(y,color) in enumerate([(-2500,primary),(-1785,rgb('285265')),(-622,rgb('794124')),(622,pine)]):
        z=415 if j==0 else 493
        w=719 if j==0 else 524
        box(timber,0,y,z,w,38,86,walnut)
        for d in (-1,1):
            box(flat,0,y+d*22,z,w-15,9,75,color)
            for k in (-1,1):box(flat,0,y+d*28,z+35*k,w-13,5,4,brass)
        if j==0:
            for d in (-1,1):beam(d*286,y,z+38,521,18,19,walnut)
            continue
        for d in (-1,1):
            x=592*d
            beam(x,y,-14,589,21,24,walnut)
            for t in (32,380,548):box(flat,x,y,t,28,32,28,color)
            rail(timber,(x,y,410),(x-d*153,y,563),17,18,walnut)
            beam(d*193,y,z+38,557,13,16,walnut)
        box(timber,0,y,572,1301,32,24,walnut)
        box(flat,0,y,589,1315,38,9,brass)
    finish('RoutingEU' if eu else 'RoutingUS')

work_floor()
if not u.SystemLibrary.parse_param(u.SystemLibrary.get_command_line(),'FloorOnly'):
    idle()
    network(True)
    network(False)
