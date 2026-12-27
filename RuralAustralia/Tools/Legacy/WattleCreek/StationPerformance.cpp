#include "StationPerformance.h"
#include "AgentHeadquarters.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"

// Pivot one shoe at a time. Stop making small adjustments once the neck can
// comfortably track the visitor. The centre of mass follows both feet.
void FStationPerformance::Pivot(float Target,float Dt)
{
    if(Stepping==INDEX_NONE)
    {
        const float Error=FMath::UnwindDegrees(Target-Facing);
        const float Span=Feet[0]-Feet[1];
        if(FMath::Abs(Span)<.1f && FMath::Abs(Error)<22.f)return;
        if(FMath::Abs(Span)>.1f)
        {
            // Bring the trailing foot alongside before changing direction.
            Stepping=Feet[0]==StepTo?1:0;
            StepTo=Feet[1-Stepping];
        }
        else
        {
            Stepping=Error>0?1:0;
            StepTo=Facing+FMath::Clamp(Error,-53.f,53.f);
        }
        StepFrom=Feet[Stepping];
        Stride=0;
    }
    Stride=FMath::Min(1.f,Stride+Dt/.202f);
    Feet[Stepping]=FMath::Lerp(StepFrom,StepTo,FMath::SmoothStep(0.f,1.f,Stride));
    if(Stride>=1.f)
    {
        Feet[Stepping]=StepTo;
        Stepping=INDEX_NONE;
    }
    Facing=(Feet[0]+Feet[1])*.5f;
}

bool FStationPerformance::Update(const FAgentSession& Session,float Dt,float Time,bool Reading,
    bool InSight,FVector Visitor,float Look,float Lift)
{
    const bool Busy=Session.Bridge.Busy();
    const float Habit=FMath::Frac(.618034f*Session.Id);
    Motion=Time*(.93f+.13f*Habit)+17.f*Habit;
    if(WasBusy && !Busy)Reaction=2.2f;
    WasBusy=Busy;
    Reaction=FMath::Max(0.f,Reaction-Dt);
    Welcome=FMath::Max(0.f,Welcome-Dt);
    // A passing obstruction must not cause another greeting or a second visit.
    Absent=InSight?0.f:Absent+Dt;
    if(Absent>.45f)Present=0;
    if(Absent>5.f)Met=false;
    if(InSight)Present+=Dt;
    const bool Arrival=!Met && Present>.16f+.15f*Habit;
    if(Arrival)
    {
        Met=true;
        Welcome=Session.Encounters?2.45f:3.2f;
        NodTime=0.f;
    }

    // Attend to the speaker, the screen they are reading, or the latest
    // reported tool. Keep a little eye contact during longer conversations.
    const bool Talking=Met && Absent<.45f && !Reading && (!Busy || Welcome>1.3f);
    const float Direction=FMath::UnwindDegrees(float(Visitor.Rotation().Yaw)-180.f);
    const float Goal=Talking?Direction:0.f;
    Pivot(Goal,Dt);
    const float Side=FMath::Clamp(FMath::UnwindDegrees(Goal-Facing),-75.f,75.f);
    const float Front=1.f-FMath::SmoothStep(20.f,70.f,FMath::Abs(Side));
    const float Break=FMath::Fmod(Motion,9.f);
    const float Aside=FMath::SmoothStep(5.8f,6.2f,Break)*(1.f-FMath::SmoothStep(7.4f,8.1f,Break));
    const float Cycle=FMath::Fmod(Motion,Busy?5.f:13.f);
    const float Study=FMath::SmoothStep(.1f,.7f,Cycle)*(1.f-FMath::SmoothStep(2.6f,3.3f,Cycle));
    const float Consult=Talking || Reading || Reaction>0 ? 0.f:Study*(1.f-Look)*Front;
    const float Tool=Lift*(Talking || Reading?0.f:Front);
    const float Palm=FMath::Max(Consult,Tool);
    Hold=FMath::FInterpTo(Hold,Palm,Dt,7.f);
    Reach=FMath::FInterpTo(Reach,Tool,Dt,10.f);
    Tap=FMath::FInterpTo(Tap,Consult,Dt,9.f);

    const bool Success=Session.Bridge.State()==TEXT("Done");
    const float After=FMath::Sin((2.2f-Reaction)*9.f)*Reaction*.45f;
    // Wait until the visitor can actually see the nod, even on a half turn.
    if(Talking && Front>.8f)NodTime=FMath::Min(1.f,NodTime+Dt/.58f);
    const float Nod=Welcome>0?FMath::Square(FMath::Sin(NodTime*PI))*10.f:0.f;
    const float Breath=FMath::Sin(Motion*1.52f);
    const float ViewYaw=FMath::Lerp(-33.f,39.f,Look);
    const float Screen=Busy || Reading || Look>.01f ? ViewYaw:FMath::Lerp(-26.f,23.f,Aside);
    float TargetYaw=Talking?Side+Aside*10.f:Side+Front*FMath::Lerp(Screen,-5.f,Consult);
    if(!Success)TargetYaw+=After*10.f;
    TargetYaw=FMath::Clamp(TargetYaw,-78.f,78.f);
    // In the source rigs forward is +Y. Positive roll tips the face down.
    const float Elevation=FMath::Clamp(-float(Visitor.Rotation().Pitch),-20.f,21.f);
    const float TargetPitch=Talking?Elevation+Nod:FMath::Lerp(-6.f-4.f*Look,36.f,Consult);
    Eyes=FMath::FInterpTo(Eyes,TargetYaw,Dt,19.f);
    Gaze=FMath::FInterpTo(Gaze,TargetYaw,Dt,6.8f);
    Pitch=FMath::FInterpTo(Pitch,TargetPitch+(Success?After*10.f:0.f),Dt,9.f);
    Lean=FMath::FInterpTo(Lean,Hold*5.f+(Busy?2.f:0.f)+Breath*.7f,Dt,4.f);
    Tilt=FMath::FInterpTo(Tilt,(Talking?4.f:1.f)*FMath::Sin(Motion*.73f)+(Success?0.f:Reaction*3.f),Dt,4.f);
    return Arrival;
}

namespace
{
    // Fit to the bones in this frame of the underlying motion capture, so
    // changes of scale, shoulder motion and the original hand twist survive.
    struct FStationRig
    {
        UPoseableMeshComponent& Body;
        const FReferenceSkeleton& Ref;
        TArray<FTransform>& Bones;
        explicit FStationRig(UPoseableMeshComponent& In)
            : Body(In),Ref(In.GetSkinnedAsset()->GetRefSkeleton()),Bones(In.BoneSpaceTransforms) {}
        FTransform Space(int32 I) const
        {
            FTransform T=FTransform::Identity;
            for(;I!=INDEX_NONE;I=Ref.GetParentIndex(I))T*=Bones[I];
            return T;
        }
        void Rotate(int32 I,FQuat Rotation)
        {
            if(I==INDEX_NONE)return;
            const FQuat Parent=Space(Ref.GetParentIndex(I)).GetRotation();
            Bones[I].SetRotation((Parent.Inverse()*Rotation*Parent*Bones[I].GetRotation()).GetNormalized());
        }
        void Tilt(FName Joint,float Yaw,float Down,float Side=0)
        {
            Rotate(Body.GetBoneIndex(Joint),FRotator(Side,Yaw,Down).Quaternion());
        }
        void Limb(int32 Upper,int32 Lower,int32 Tip,FVector Target,FVector Pole,FQuat Rotation,float Weight)
        {
            if(Upper<0 || Lower<0 || Tip<0 || Weight<=0.f)return;
            const FVector Root=Space(Upper).GetLocation();
            const FVector Mid=Space(Lower).GetLocation();
            const FVector A=Mid-Root,B=Space(Tip).GetLocation()-Mid;
            const FVector D=Target-Root;
            const FVector Dir=D.GetSafeNormal();
            const double Width=FMath::Clamp(D.Size(),FMath::Abs(A.Size()-B.Size())+.05,A.Size()+B.Size()-.05);
            const double Along=(A.SizeSquared()-B.SizeSquared()+Width*Width)/(2.*Width);
            const FVector Bend=FVector::VectorPlaneProject(Pole,Dir).GetSafeNormal();
            const FVector Elbow=Dir*Along+Bend*FMath::Sqrt(FMath::Max(0.,A.SizeSquared()-Along*Along));
            const FQuat U= Bones[Upper].GetRotation(),L=Bones[Lower].GetRotation(),T=Bones[Tip].GetRotation();
            const FQuat Arc=FQuat::FindBetweenNormals(A.GetSafeNormal(),Elbow.GetSafeNormal());
            Rotate(Upper,Arc);
            Rotate(Lower,FQuat::FindBetweenNormals(Arc.RotateVector(B.GetSafeNormal()),(Dir*Width-Elbow).GetSafeNormal()));
            Rotate(Tip,Rotation*Space(Tip).GetRotation().Inverse());
            Bones[Upper].SetRotation(FQuat::Slerp(U,Bones[Upper].GetRotation(),Weight));
            Bones[Lower].SetRotation(FQuat::Slerp(L,Bones[Lower].GetRotation(),Weight));
            Bones[Tip].SetRotation(FQuat::Slerp(T,Bones[Tip].GetRotation(),Weight));
        }
        void Shoe(bool Left,float Angle,float Lift)
        {
            const int32 Foot=Body.GetBoneIndex(Left?TEXT("foot_l"):TEXT("foot_r"));
            if(Foot<0)return;
            const FTransform ShoePose=Space(Foot);
            const FQuat Counter=FRotator(0,Angle,0).Quaternion();
            Limb(Body.GetBoneIndex(Left?TEXT("thigh_l"):TEXT("thigh_r")),
                Body.GetBoneIndex(Left?TEXT("calf_l"):TEXT("calf_r")),Foot,
                Counter.RotateVector(ShoePose.GetLocation())+FVector(0,0,Lift),
                FVector(Left?.16:-.16,1,.1),Counter*ShoePose.GetRotation(),1.f);
        }
        void Hand(bool Left,FVector Target,FVector Forward,FVector Across,float Weight)
        {
            if(Weight<.0001f)return;
            const int32 HandBone=Body.GetBoneIndex(Left?TEXT("hand_l"):TEXT("hand_r"));
            const int32 Middle=Body.GetBoneIndex(Left?TEXT("middle_01_l"):TEXT("middle_01_r"));
            const int32 Index=Body.GetBoneIndex(Left?TEXT("index_01_l"):TEXT("index_01_r"));
            const int32 Pinky=Body.GetBoneIndex(Left?TEXT("pinky_01_l"):TEXT("pinky_01_r"));
            if(HandBone<0 || Middle<0 || Index<0 || Pinky<0)return;
            const FTransform Wrist=Space(HandBone);
            const FVector Axis=Space(Middle).GetLocation()-Wrist.GetLocation();
            const FVector Span=Space(Index).GetLocation()-Space(Pinky).GetLocation();
            const FQuat Delta=FRotationMatrix::MakeFromXY(Forward,Across).ToQuat()*
                FRotationMatrix::MakeFromXY(Axis,Span).ToQuat().Inverse();
            Limb(Body.GetBoneIndex(Left?TEXT("upperarm_l"):TEXT("upperarm_r")),
                Body.GetBoneIndex(Left?TEXT("lowerarm_l"):TEXT("lowerarm_r")),HandBone,
                Target-Delta.RotateVector(Axis),FVector(Left?.75:-.75,-.33,-1),Delta*Wrist.GetRotation(),Weight);
            static const FName Fingers[][2]={
                {"index_01_l","index_01_r"},{"index_02_l","index_02_r"},{"index_03_l","index_03_r"},
                {"middle_01_l","middle_01_r"},{"middle_02_l","middle_02_r"},{"middle_03_l","middle_03_r"},
                {"ring_01_l","ring_01_r"},{"ring_02_l","ring_02_r"},{"ring_03_l","ring_03_r"},
                {"pinky_01_l","pinky_01_r"},{"pinky_02_l","pinky_02_r"},{"pinky_03_l","pinky_03_r"}
            };
            for(int32 J=0;J<UE_ARRAY_COUNT(Fingers);++J)
            {
                const int32 I=Body.GetBoneIndex(Fingers[J][Left?0:1]);
                if(I<0)continue;
                const float Relax=Left?.92f:J<3?1.f:.35f;
                Bones[I].SetRotation(FQuat::Slerp(Bones[I].GetRotation(),Ref.GetRefBonePose()[I].GetRotation(),Weight*Relax));
            }
        }
    };
}

void FStationPerformance::Pose(UPoseableMeshComponent& Body,USceneComponent& Pad,bool Tall) const
{
    FStationRig Rig(Body);
    if(Rig.Bones.Num()!=Rig.Ref.GetNum())return;
    if(Stepping!=INDEX_NONE || Feet[0]!=Feet[1])
    {
        const float Lift=FMath::Sin(Stride*PI)*5.5f;
        for(int32 I=0;I<2;++I)Rig.Shoe(I==0,Feet[I]-Facing,I==Stepping?Lift:0.f);
    }
    const float Read=FMath::Sin(Motion*2.7f);
    Rig.Tilt(TEXT("spine_02"),Gaze*.13f,Lean*.48f);
    Rig.Tilt(Tall?TEXT("spine_03"):TEXT("spine_04"),Gaze*.19f,Lean*.52f);
    Rig.Tilt(TEXT("neck_01"),Gaze*.23f,(Pitch-Lean)*.31f);
    Rig.Tilt(TEXT("head"),Gaze*.35f+Read,(Pitch-Lean)*.49f,Tilt);
    const float Scan=FMath::Clamp(Eyes-Gaze,-9.f,9.f)+Gaze*.1f+Read;
    Rig.Tilt(Tall?TEXT("eyeball_l"):TEXT("FACIAL_L_Eye"),Scan,(Pitch-Lean)*.2f);
    Rig.Tilt(Tall?TEXT("eyeball_r"):TEXT("FACIAL_R_Eye"),Scan,(Pitch-Lean)*.2f);

    // A compact work slate rests on the open left palm. Both hands solve in
    // the same moving frame, including the downstroke of the tapping finger.
    const FQuat Frame=FRotator(0,-90.f+.24f*Gaze,0).Quaternion();
    const FQuat Slant=Frame*FRotator(64.f-20.f*Hold,0,0).Quaternion();
    const FVector Normal=Slant.GetAxisX(),Left=Slant.GetAxisY(),Up=Slant.GetAxisZ();
    const FVector Centre=Frame.RotateVector(FVector(-30.f-Hold*8.f,10.f-6.f*Hold,
        (Tall?116.f:104.f)+Hold*18.f+Read*.4f));
    Rig.Hand(true,Centre+Left*6.-Normal*2.8-Up*2.,Up-Left*.55,Left,1.f);
    Pad.SetRelativeLocationAndRotation(Centre,Slant);
    const float Touch=3.6f*FMath::Square(FMath::Sin(Motion*7.1f));
    const FVector Contact=Centre+Left*(-5.f+Read*2.f)+Normal*(6.f+Touch)-Up*3.f;
    const FVector Aim=FVector(-36.,35.,Tall?160.:145.);
    const float Point=Reach/FMath::Max(.001f,Tap+Reach);
    Rig.Hand(false,FMath::Lerp(Contact,Aim,Point),
        FMath::Lerp(Up+Left*.65-Normal*.78,FVector(-.5,.4,1.),Point),
        FMath::Lerp(Left-Up*.65,FVector(.6,.7,0.),Point),FMath::Min(1.f,Tap+Reach));
}
