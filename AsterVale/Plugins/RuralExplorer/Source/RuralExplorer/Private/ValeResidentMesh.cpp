#include "ValeResidentMesh.h"

#include "Engine/SkeletalMesh.h"
#include "Math/RotationMatrix.h"

namespace ValeJoints
{
// Work in mesh centimetres. Both supplied resident skeletons face +Y and
// use +X for their anatomical left. The elbow pole remains below and
// slightly behind the shoulder, even as the wrists pass one another.
static FQuat Angle(const FVector& Axis,double Degrees)
{
    return FQuat(Axis,FMath::DegreesToRadians(Degrees));
}

static bool Joint(const FVector& Start,const FVector& End,const FVector& Plane,
                  double A,double B,FVector& Bend,FVector& Fitted)
{
    const FVector Offset=End-Start;
    const double Reach=Offset.Size();
    if (Reach<.1 || A<5. || B<5.) return false;
    const FVector Along=Offset/Reach;
    const FVector Pole=(Plane-Along*Plane.Dot(Along)).GetSafeNormal();
    if (Pole.IsNearlyZero()) return false;
    // Keep a small elbow bend at extension. No bone stretch or wrist scaling.
    const double D=FMath::Clamp(Reach,FMath::Abs(A-B)+1.,(A+B)*.991);
    const double Long=(D*D+A*A-B*B)/(2.*D);
    Bend=Start+Long*Along+FMath::Sqrt(FMath::Max(0.,A*A-Long*Long))*Pole;
    Fitted=Start+D*Along;
    return true;
}
}

void UValeResidentMesh::Fit()
{
    const auto* Mesh=GetSkeletalMeshAsset();
    if (!Mesh) return;
    const auto& Ref=Mesh->GetRefSkeleton();
    auto Bind=[&](FPart& Piece,FName Name)
    {
        Piece.Joint=Ref.FindBoneIndex(Name);
        if (Piece.Joint==INDEX_NONE) return;
        Piece.Branch.Add(Piece.Joint);
        for (int32 J=Piece.Joint+1; J<Ref.GetNum(); ++J)
            if (Ref.BoneIsChildOf(J,Piece.Joint)) Piece.Branch.Add(J);
    };
    Bind(Pelvis,TEXT("pelvis"));
    Bind(Spine,TEXT("spine_01"));
    Bind(Chest,Who==1?TEXT("spine_03"):TEXT("spine_05"));
    Bind(Neck,TEXT("neck_01"));
    Bind(Head,TEXT("head"));
    bRig=Pelvis.Joint!=INDEX_NONE && Head.Joint!=INDEX_NONE && Spine.Joint!=INDEX_NONE;
    for (int32 Side=0; Side<2; ++Side)
    {
        const TCHAR* Suffix=Side==0?TEXT("l"):TEXT("r");
        auto Part=[&](FPart& Piece,const TCHAR* Word)
        {
            Bind(Piece,FName(*FString::Printf(TEXT("%s_%s"),Word,Suffix)));
        };
        if (Who==1)
        {
            Bind(EyeCentre[Side],Side==0?TEXT("L_eye"):TEXT("R_eye"));
            Bind(UpperLid[Side],Side==0?TEXT("L_eye_lid_upper_mid"):TEXT("R_eye_lid_upper_mid"));
            Bind(LowerLid[Side],Side==0?TEXT("L_eye_lid_lower_mid"):TEXT("R_eye_lid_lower_mid"));
        }
        FLimb& A=Arm[Side];
        FLimb& L=Leg[Side];
        Part(L.Upper,TEXT("thigh"));
        Part(L.Lower,TEXT("calf"));
        Part(L.Hand,TEXT("foot"));
        Part(A.Upper,TEXT("upperarm"));
        Part(A.Lower,TEXT("lowerarm"));
        Part(A.Hand,TEXT("hand"));
        Part(A.Thumb,TEXT("thumb_01"));
        static constexpr const TCHAR* Digits[]={TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky")};
        for (int32 J=0; J<3; ++J)
        {
            Part(A.Twist[J],*FString::Printf(TEXT("lowerarm_twist_0%d"),J+1));
            for (int32 K=0; K<4; ++K)
                Part(A.Digits[K][J],*FString::Printf(TEXT("%s_0%d"),Digits[K],J+1));
        }
        for (const FPart* Piece : { &L.Upper,&L.Lower,&L.Hand,&A.Upper,&A.Lower,&A.Hand,
                                  &A.Digits[0][0],&A.Digits[1][0],&A.Digits[3][0] })
            bRig&=Piece->Joint!=INDEX_NONE;
    }
}

void UValeResidentMesh::Rotate(TArray<FTransform>& Space,const FPart& Joint,const FQuat& Delta)
{
    if (Joint.Joint==INDEX_NONE || Delta.IsIdentity(1.e-7)) return;
    const FVector Pivot=Space[Joint.Joint].GetTranslation();
    for (int32 Index:Joint.Branch)
    {
        FTransform& Bone=Space[Index];
        Bone.SetTranslation(Pivot+Delta.RotateVector(Bone.GetTranslation()-Pivot));
        Bone.SetRotation((Delta*Bone.GetRotation()).GetNormalized());
    }
}

void UValeResidentMesh::SetGrip(int32 Side,const FVector& Point,double Curl,double Weight,
                                const FVector& Along,const FVector& Thumb)
{
    Pose.Hands[Side]={Point,Along.GetSafeNormal(),Thumb.GetSafeNormal(),
                      float(Curl),float(FMath::Clamp(Weight,0.,1.))};
}


void UValeResidentMesh::WorkHands(TArray<FTransform>& Space,int32 Side)
{
    const FReach& Reach=Pose.Hands[Side];
    const double Mix=Reach.Weight;
    if (Mix<.003) return;
    const FLimb& Limb=Arm[Side];
    auto At=[&](const FPart& Joint){ return Space[Joint.Joint].GetTranslation(); };
    const double Sign=Side==0?1.:-1.;
    const FVector Shoulder=At(Limb.Upper), Elbow=At(Limb.Lower), Wrist=At(Limb.Hand);
    const double ArmLen=(Elbow-Shoulder).Size(), ForeLen=(Wrist-Elbow).Size();
    const double Size=(ArmLen+ForeLen)/50.;
    if (ArmLen<10. || ForeLen<10.) return;
    FVector Axis=Reach.Along;
    FVector Edge=Reach.Across;
    const FVector Pole(Sign*21.,-26.,-47.);
    FVector GoalElbow,GoalWrist,ContactOffset;
    // The target is inside the palm, not the wrist. Solve twice to keep the
    // metacarpals near the forearm direction on a steep descent to the skid.
    for (int32 Pass=0; Pass<2; ++Pass)
    {
        const FVector Normal=Axis.Cross(Edge).GetSafeNormal();
        if (Normal.IsNearlyZero()) return;
        Edge=Normal.Cross(Axis);
        ContactOffset=(6.15*Axis-3.05*Sign*Normal)*Size;
        if (!ValeJoints::Joint(Shoulder,Reach.Contact-ContactOffset,Pole,ArmLen,ForeLen,GoalElbow,GoalWrist))
            return;
        if (!Pass)
        {
            const FVector Aim=(GoalWrist-GoalElbow).GetSafeNormal();
            const double Mismatch=FMath::Clamp((.83-Axis.Dot(Aim))*.71,0.,.77);
            Axis=FMath::Lerp(Axis,Aim,Mismatch).GetSafeNormal();
        }
    }
    auto Delta=[&](const FVector& From,const FVector& To)
    {
        return FQuat::Slerp(FQuat::Identity,FQuat::FindBetweenNormals(From.GetSafeNormal(),To.GetSafeNormal()),Mix);
    };
    Rotate(Space,Limb.Upper,Delta(Elbow-Shoulder,GoalElbow-Shoulder));
    Rotate(Space,Limb.Lower,Delta(At(Limb.Hand)-At(Limb.Lower),GoalWrist-GoalElbow));

    const FVector Knuckle=At(Limb.Digits[1][0])-At(Limb.Hand);
    const FVector Radial=At(Limb.Digits[0][0])-At(Limb.Digits[3][0]);
    if (Knuckle.SizeSquared()<4. || Radial.SizeSquared()<1.) return;
    const FQuat Present=FRotationMatrix::MakeFromXY(Knuckle,Radial).ToQuat();
    const FQuat Desired=FRotationMatrix::MakeFromXY(Axis,Edge).ToQuat();
    const FQuat Adjust=FQuat::Slerp(FQuat::Identity,Desired*Present.Inverse(),Mix);
    // Rotate the forearm twist helpers as well as the hand. Both retargets
    // number the nearest helper at the wrist but have different helper counts.
    const FVector Fore=(At(Limb.Hand)-At(Limb.Lower)).GetSafeNormal();
    const double Roll=FMath::Clamp(Adjust.GetTwistAngle(Fore),-1.42,1.42);
    for (int32 I=0; I<3; ++I)
        Rotate(Space,Limb.Twist[I],FQuat(Fore,Roll*(.79-.245*I)));
    Rotate(Space,Limb.Hand,Adjust);
    if (FMath::Abs(Reach.Curl)>.001)
    {
        const double Bend=Sign*Mix*Reach.Curl;
        for (int32 Finger=0; Finger<4; ++Finger)
            for (int32 Link=0; Link<3; ++Link)
            {
                static constexpr double Degrees[]={36.,46.,26.};
                Rotate(Space,Limb.Digits[Finger][Link],ValeJoints::Angle(Edge,Degrees[Link]*Bend*(.91+.045*Finger)));
            }
        Rotate(Space,Limb.Thumb,ValeJoints::Angle(Edge,-11.*Bend));
    }
    const FVector Actual=At(Limb.Hand)+(Adjust*Present).RotateVector(Desired.UnrotateVector(ContactOffset));
    if (Mix>.975) GripError=FMath::Max(GripError,(Actual-Reach.Contact).Size());
    ++GripCount;
}

void UValeResidentMesh::WorkLegs(TArray<FTransform>& Space)
{
    if (Pose.Squat<.01) return;
    const FVector Down(0,-Pose.Squat*.42+Pose.Lunge,-Pose.Squat);
    for (int32 J:Pelvis.Branch) Space[J].AddToTranslation(Down);
    for (int32 Side=0;Side<2;++Side)
    {
        const FLimb& L=Leg[Side];
        auto At=[&](const FPart& Joint){ return Space[Joint.Joint].GetTranslation(); };
        const FVector Hip=At(L.Upper), Knee=At(L.Lower), Foot=At(L.Hand);
        const FQuat Ground=Space[L.Hand.Joint].GetRotation();
        FVector Bend,End;
        const FVector Pole(Side?-12.:12.,42.,0.);
        // A short weight-bearing step keeps the near foot ahead of the
        // pelvis. The toe stays short of the skid even at the deepest reach.
        const double Step=Side==0?FMath::SmoothStep(0.,1.,FMath::Clamp(Pose.Lunge/19.,0.,1.)):0.;
        const FVector Plant=Foot-Down+FVector(0,17.*Step,3.8*FMath::Sin(UE_DOUBLE_PI*Step));
        if (!ValeJoints::Joint(Hip,Plant,Pole,(Knee-Hip).Size(),(Foot-Knee).Size(),Bend,End)) continue;
        Rotate(Space,L.Upper,FQuat::FindBetweenVectors(Knee-Hip,Bend-Hip));
        Rotate(Space,L.Lower,FQuat::FindBetweenVectors(At(L.Hand)-At(L.Lower),End-Bend));
        Rotate(Space,L.Hand,Ground*Space[L.Hand.Joint].GetRotation().Inverse());
    }
}

void UValeResidentMesh::FinalizeBoneTransform()
{
    // At this point UE has joined the parallel evaluation and filled the
    // component-space write buffer. Apply a local layer once before the
    // flip. The ordinary socket, cloth and hair leader updates follow it.
    if (bNeedsPose && bRig && bNeedToFlipSpaceBaseBuffers && IsInGameThread() &&
        GetSkeletalMeshAsset() && GetNumComponentSpaceTransforms()==GetSkeletalMeshAsset()->GetRefSkeleton().GetNum())
    {
        TArray<FTransform>& Space=GetEditableComponentSpaceTransforms();
        const FVector X=FVector::XAxisVector,Y=FVector::YAxisVector,Z=FVector::ZAxisVector;
        WorkLegs(Space);
        Rotate(Space,Spine,ValeJoints::Angle(Z,Pose.Turn*.62)*ValeJoints::Angle(X,-Pose.Lean*.71));
        Rotate(Space,Chest,ValeJoints::Angle(Y,Pose.Roll)*ValeJoints::Angle(X,-Pose.Lean*.29)*
                           ValeJoints::Angle(Z,Pose.Turn*.38));
        const FQuat Gaze=ValeJoints::Angle(Z,Pose.HeadYaw)*ValeJoints::Angle(X,Pose.HeadPitch);
        Rotate(Space,Neck,FQuat::Slerp(FQuat::Identity,Gaze,.43));
        Rotate(Space,Head,FQuat::Slerp(FQuat::Identity,Gaze,.57));
        GripCount=0;
        GripError=0.;
        WorkHands(Space,0);
        WorkHands(Space,1);
        bGripping=GripCount>0;
        if (SleepWeight>.001)
        {
            if (Who==1) CloseLids(Space);
            for (int32 J:Pelvis.Branch) Space[J]*=Pose.Body;
        }
    }
    else
    {
        bGripping=false;
        GripCount=0;
    }
    Super::FinalizeBoneTransform();
}
