#include "BikeRider.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AttributesRuntime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace
{
    double Ease(double From,double To,double Time)
    {
        return FMath::SmoothStep(From,To,Time);
    }

    // Keys are angles in degrees: rearward sweep from vertical, lateral
    // swing toward the free side, and knee flexion. A nearly straight leg
    // clears the seat. Both endpoints come from the actual ground and crank.
    FVector SwingAngles(double U,FVector Start,FVector End)
    {
        const FVector P[]={Start,{31,-28,65},{84,-29,32},{102,-4,16},
            {79,32,34},{35,24,76},End};
        const int32 I=FMath::Clamp(FMath::FloorToInt(U),0,5);
        const FVector A=I==0?FVector::ZeroVector:(P[I+1]-P[I-1])*.5;
        const FVector B=I==5?FVector::ZeroVector:(P[I+2]-P[I])*.5;
        return FMath::CubicInterp(P[I],A,P[I+1],B,U-I);
    }

    // Only the copied local pose is read on the animation thread.
    struct FBikePoseProxy final : FAnimInstanceProxy
    {
        explicit FBikePoseProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
        TArray<FTransform> Local;
        virtual bool Evaluate(FPoseContext& Output) override
        {
            Output.ResetToRefPose();
            const auto& Bones=Output.Pose.GetBoneContainer();
            for(FCompactPoseBoneIndex I:Output.Pose.ForEachBoneIndex())
            {
                const int32 Index=Bones.MakeMeshPoseIndex(I).GetInt();
                if(Local.IsValidIndex(Index))Output.Pose[I]=Local[Index];
            }
            return true;
        }
    };

    // Rotate a joint with its original twist intact. Pole defines the plane of
    // the elbow/knee. Clamp the span to what the actual avatar can reach.
    struct FFit
    {
        const FReferenceSkeleton& Ref;
        TArray<FTransform>& Local;
        TArray<FTransform> Rest;
        TArray<FTransform> Space;
        const FTransform Basis;
        FFit(const FReferenceSkeleton& Skeleton,TArray<FTransform>& Bones,double Scale)
            :Ref(Skeleton),Local(Bones),Basis(UBikeRider::MeshBasis(),FVector::ZeroVector,FVector(Scale))
        {
            Local=Ref.GetRefBonePose();
            Space.SetNum(Local.Num());
            for(int32 I=0;I<Local.Num();++I)Refresh(I);
            Rest=Space;
        }
        int32 Index(const TCHAR* Name) const {return Ref.FindBoneIndex(FName(Name));}
        void Refresh(int32 I)
        {
            const int32 Parent=Ref.GetParentIndex(I);
            Space[I]=Local[I]*(Parent<0?Basis:Space[Parent]);
        }
        void Place(int32 I,FQuat Rotation,FVector Position)
        {
            Space[I].SetRotation(Rotation.GetNormalized());
            Space[I].SetTranslation(Position);
            const int32 Parent=Ref.GetParentIndex(I);
            Local[I]=Space[I].GetRelativeTransform(Parent<0?Basis:Space[Parent]);
        }
        void Twist(int32 I,FQuat Turn)
        {
            Refresh(I);
            Place(I,Turn*Rest[I].GetRotation(),Space[I].GetLocation());
        }
        void Limb(int32 Upper,int32 Lower,int32 End,FVector Target,FVector Pole,FQuat Rotation)
        {
            Refresh(Upper);
            const FVector Root=Space[Upper].GetLocation();
            const FVector A=Rest[Lower].GetLocation()-Rest[Upper].GetLocation();
            const FVector B=Rest[End].GetLocation()-Rest[Lower].GetLocation();
            const FVector Dir=(Target-Root).GetSafeNormal();
            const double D=FMath::Clamp((Target-Root).Size(),FMath::Abs(A.Size()-B.Size())+.05,A.Size()+B.Size()-.1);
            const double X=(A.SizeSquared()-B.SizeSquared()+D*D)/(2*D);
            const FVector Bend=(Pole-Dir*Pole.Dot(Dir)).GetSafeNormal();
            const FVector Mid=Root+Dir*X+Bend*FMath::Sqrt(FMath::Max(0.,A.SizeSquared()-X*X));
            const FVector Tip=Root+Dir*D;
            Place(Upper,FQuat::FindBetweenNormals(A.GetSafeNormal(),(Mid-Root).GetSafeNormal())*Rest[Upper].GetRotation(),Root);
            Place(Lower,FQuat::FindBetweenNormals(B.GetSafeNormal(),(Tip-Mid).GetSafeNormal())*Rest[Lower].GetRotation(),Mid);
            Place(End,Rotation,Tip);
        }
        void Hold(int32 Side,double Angle)
        {
            const TCHAR* Suffix=Side<0?TEXT("_l"):TEXT("_r");
            auto Bone=[&](const TCHAR* Name){return Index(*(FString(Name)+Suffix));};
            int32 Shoulder=Bone(TEXT("upperarm")),Elbow=Bone(TEXT("lowerarm")),Hand=Bone(TEXT("hand"));
            int32 Middle=Bone(TEXT("middle_01")),IndexFinger=Bone(TEXT("index_01")),Little=Bone(TEXT("pinky_01"));
            if(FMath::Min3(Shoulder,Elbow,Hand)<0 || FMath::Min3(Middle,IndexFinger,Little)<0)return;
            Refresh(Bone(TEXT("clavicle")));
            const FVector Grip=UBikeRider::Grip(Side,Angle);
            const FQuat Bar=FRotator(0,Angle+Side*12.4,0).Quaternion();
            auto V=[&](double X,double Y,double Z){return Bar.RotateVector({X,Y,Z});};
            const FVector Reach=Rest[Middle].GetLocation()-Rest[Hand].GetLocation();
            const FVector Across=Rest[IndexFinger].GetLocation()-Rest[Little].GetLocation();
            const FQuat From=FRotationMatrix::MakeFromXY(Reach,Across).ToQuat();
            const FQuat To=FRotationMatrix::MakeFromXY(V(1,0,-.26),V(0,-Side,0)).ToQuat();
            const FQuat Turn=To*From.Inverse();
            const FVector Wrist=Grip+V(1.6,0,3.05)-Turn.RotateVector(Reach);
            Limb(Shoulder,Elbow,Hand,Wrist,FVector(-.58,.87*Side,-.85),Turn*Rest[Hand].GetRotation());
            // Curl each finger around the moving rubber grip, thumb underneath.
            for(const TCHAR* Digit:{TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky"),TEXT("thumb")})
            {
                const bool Thumb=Digit[0]=='t';
                int32 Joints[3];
                for(int32 J=0;J<3;++J)
                    Joints[J]=Bone(*FString::Printf(TEXT("%s_0%d"),Digit,J+1));
                if(FMath::Min3(Joints[0],Joints[1],Joints[2])<0)continue;
                int32 Parent=Ref.GetParentIndex(Joints[0]);
                if(Parent!=Hand && Parent>=0)Refresh(Parent);
                const FVector Direction[]={Thumb?V(.55,-Side,-1):V(.42,0,-1),
                    Thumb?V(1,0,-.2):V(-.7,0,-1),Thumb?V(1,Side,.3):V(-1,0,.18)};
                for(int32 J=0;J<3;++J)
                {
                    const int32 A=Joints[FMath::Min(J,1)],B=Joints[FMath::Min(J+1,2)];
                    const FVector Orig=Rest[B].GetLocation()-Rest[A].GetLocation();
                    Twist(Joints[J],FQuat::FindBetweenNormals(Turn.RotateVector(Orig).GetSafeNormal(),Direction[J].GetSafeNormal())*Turn);
                }
            }
        }
        // Hide detached cosmetic meshes which otherwise remain at their
        // reference positions when the normal character animation is suspended.
        void StowAccessories()
        {
            for(const TCHAR* Name:{TEXT("weapon_l"),TEXT("weapon_r"),TEXT("ult_root"),
                TEXT("ult_weapon_l"),TEXT("ult_weapon_r"),TEXT("grenade")})
            {
                const int32 I=Index(Name);
                if(I>=0)Local[I].SetScale3D(FVector::ZeroVector);
            }
        }

        // Calculate a reachable hip height from this preset's real leg lengths.
        // Return the ground target once so the pelvis and foot use the same pose.
        double Support(const FBikeFooting& Footing,FVector HipAtRest,FVector& Ankle,FQuat& Turn) const
        {
            const bool Left=Footing.Side<0;
            const int32 Hip=Index(Left?TEXT("thigh_l"):TEXT("thigh_r"));
            const int32 Knee=Index(Left?TEXT("calf_l"):TEXT("calf_r"));
            const int32 Foot=Index(Left?TEXT("foot_l"):TEXT("foot_r"));
            const int32 Ball=Index(Left?TEXT("ball_l"):TEXT("ball_r"));
            if(FMath::Min3(Hip,Knee,Foot)<0 || Ball<0)return HipAtRest.Z;
            const FVector Shoe=Rest[Ball].GetLocation()-Rest[Foot].GetLocation();
            const FQuat Ground=FRotationMatrix::MakeFromZX(Footing.Normal,FVector::ForwardVector).ToQuat();
            Turn=Ground*FRotator(0,Footing.Side*13.-Shoe.Rotation().Yaw,0).Quaternion();
            Ankle=Footing.Point+Footing.Normal*FMath::Max(1.,Rest[Ball].GetLocation().Z)-Turn.RotateVector(Shoe);
            const double Reach=FVector::Distance(Rest[Hip].GetLocation(),Rest[Knee].GetLocation())+
                FVector::Distance(Rest[Knee].GetLocation(),Rest[Foot].GetLocation())-1.6;
            const double Rise=FMath::Sqrt(FMath::Max(0.,Reach*Reach-FVector::DistSquared2D(HipAtRest,Ankle)));
            return FMath::Min(HipAtRest.Z-3.,Ankle.Z+Rise);
        }

        void Swing(int32 Side,int32 Hip,int32 Knee,int32 Foot,FVector Pedal,FQuat PedalTurn,
            FVector Start,FQuat StartTurn,double U,double ShoeYaw)
        {
            Refresh(Hip);
            const FVector Root=Space[Hip].GetLocation();
            const FVector A=Rest[Knee].GetLocation()-Rest[Hip].GetLocation();
            const FVector B=Rest[Foot].GetLocation()-Rest[Knee].GetLocation();
            const double L1=A.Size(),L2=B.Size();
            auto Angles=[&](FVector Target)
            {
                const FVector V=Target-Root;
                const double D=FMath::Clamp(V.Size(),FMath::Abs(L1-L2)+.05,L1+L2-.1);
                return FVector(FMath::RadiansToDegrees(FMath::Atan2(-V.X,-V.Z)),
                    FMath::RadiansToDegrees(FMath::Asin(Side*V.GetSafeNormal().Y)),
                    FMath::RadiansToDegrees(FMath::Acos((D*D-L1*L1-L2*L2)/(2.*L1*L2))));
            };
            const FVector Key=SwingAngles(U,Angles(Start),Angles(Pedal));
            const double Sweep=FMath::DegreesToRadians(Key.X);
            const double Out=FMath::DegreesToRadians(Side*Key.Y);
            const double Flex=FMath::DegreesToRadians(FMath::Clamp(Key.Z,4.,145.));
            const double Fold=FMath::Atan2(L2*FMath::Sin(Flex),L1+L2*FMath::Cos(Flex));
            const double SwingWeight=Ease(0.,1.4,U)*(1.-Ease(4.5,6.,U));

            // Carry the knee's forward axis around the hip. When the thigh
            // points behind the rider the kneecap faces down, heel above it.
            const FVector Line(-FMath::Sin(Sweep)*FMath::Cos(Out),FMath::Sin(Out),-FMath::Cos(Sweep)*FMath::Cos(Out));
            const FVector Forward(FMath::Cos(Sweep),0,-FMath::Sin(Sweep));
            const FVector Pole(1.,.17*Side,.1);
            const FVector Neutral=FVector::VectorPlaneProject(Pole,Line).GetSafeNormal();
            const FVector Open=Forward+.38*Side*FVector::CrossProduct(Forward,Line);
            const FVector Front=FMath::Lerp(Neutral,Open,SwingWeight).GetSafeNormal();
            const FVector Hinge=FVector::CrossProduct(Front,Line).GetSafeNormal();
            const FVector Thigh=Line*FMath::Cos(Fold)+Front*FMath::Sin(Fold);
            const FVector Shin=Line*FMath::Cos(Flex-Fold)-Front*FMath::Sin(Flex-Fold);
            const FVector Mid=Root+Thigh*L1;
            const FVector Tip=Mid+Shin*L2;

            // Both segments share the hinge. Gradually let the ankle follow
            // the shin, then flatten the shoe again as it meets the pedal.
            auto Align=[&](FVector Bone,FVector Dir)
            {
                const FQuat RestFrame=FRotationMatrix::MakeFromZY(-Bone,FVector::RightVector).ToQuat();
                const FQuat Frame=FRotationMatrix::MakeFromZY(-Dir,Hinge).ToQuat();
                const FQuat Base=FQuat::FindBetweenNormals(Bone.GetSafeNormal(),Dir);
                return FQuat::Slerp(Base,Frame*RestFrame.Inverse(),SwingWeight);
            };
            const FQuat Relaxed=FRotationMatrix::MakeFromZY(-Shin,Hinge).ToQuat()*FRotator(-6.,Side*3.-ShoeYaw,0).Quaternion();
            const FQuat Turn=FQuat::Slerp(U<3.?StartTurn:PedalTurn,Relaxed,SwingWeight);
            Place(Hip,Align(A,Thigh)*Rest[Hip].GetRotation(),Root);
            Place(Knee,Align(B,Shin)*Rest[Knee].GetRotation(),Mid);
            Place(Foot,Turn*Rest[Foot].GetRotation(),Tip);
        }

        void Foot(int32 Side,double Phase,double Weight,FVector SupportAnkle,FQuat SupportTurn,
            const FBikeTransfer& Transfer)
        {
            const bool Left=Side<0;
            const int32 Hip=Index(Left?TEXT("thigh_l"):TEXT("thigh_r"));
            const int32 Knee=Index(Left?TEXT("calf_l"):TEXT("calf_r"));
            const int32 Foot=Index(Left?TEXT("foot_l"):TEXT("foot_r"));
            const int32 Ball=Index(Left?TEXT("ball_l"):TEXT("ball_r"));
            if(FMath::Min3(Hip,Knee,Foot)<0 || Ball<0)return;
            const FVector Shoe=Rest[Ball].GetLocation()-Rest[Foot].GetLocation();
            const double Tilt=5.+6.*Side*FMath::Sin(Phase);
            FQuat Turn=FRotator(-Tilt,-Shoe.Rotation().Yaw+Side*3.,0).Quaternion();
            FVector Ankle=UBikeRider::Pedal(Side,Phase)+FVector(0,0,3.6)-Turn.RotateVector(Shoe);
            if(Weight>0)
            {
                // Pick the shoe up and out over the platform, then lower it.
                const double Arc=4.*Weight*(1.-Weight);
                Ankle=FMath::Lerp(Ankle,SupportAnkle,Weight)+FVector(0,Side*7.,8.)*Arc;
                Turn=FQuat::Slerp(Turn,SupportTurn,Weight);
            }
            FVector Pole(1,(.17+.28*Weight)*Side,.1);
            if(Transfer.Time<.94 && Weight==0)
            {
                const double U=6.*FMath::Clamp((Transfer.Time-.32)/.62,0.,1.);
                const auto& Outside=Transfer.Outside;
                const FQuat Ground=FRotationMatrix::MakeFromZX(Outside.Normal,FVector::ForwardVector).ToQuat();
                const FQuat StartTurn=Ground*FRotator(0,Side*38.-Shoe.Rotation().Yaw,0).Quaternion();
                const FVector Start=Outside.Point+Outside.Normal*FMath::Max(1.,Rest[Ball].GetLocation().Z)-StartTurn.RotateVector(Shoe);
                Swing(Side,Hip,Knee,Foot,Ankle,Turn,Start,StartTurn,U,Shoe.Rotation().Yaw);
                return;
            }
            Limb(Hip,Knee,Foot,Ankle,Pole,Turn*Rest[Foot].GetRotation());
        }
    };
}

FAnimInstanceProxy* UBikeRider::CreateAnimInstanceProxy(){return new FBikePoseProxy(this);}
void UBikeRider::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy){delete static_cast<FBikePoseProxy*>(Proxy);}

#include "SwimPose.inl"

FVector UBikeRider::Grip(int32 Side,double Steering)
{
    return Pivot()+FRotator(0,Steering,0).RotateVector(FVector(0,Side*30.,20));
}

FVector UBikeRider::Pedal(int32 Side,double Crank)
{
    return Bracket()+FVector(16.5*Side*FMath::Cos(Crank),14.*Side,-16.5*Side*FMath::Sin(Crank));
}

// Sample the running locomotion graph before our post process. The return
// stance can face a different direction and be on entirely different terrain.
void UBikeRider::Landing(FBikeTransfer& Transfer,const FTransform& MeshInCapsule)
{
    auto* Body=GetSkelMeshComponent();
    auto* Walk=Body->GetAnimInstance();
    const auto* Mesh=Body->GetSkeletalMeshAsset();
    // Synchronize with the previous frame before preparing the retarget
    // graph. Its proxy only holds the mesh during an evaluation.
    GetProxyOnGameThread<FBikePoseProxy>();
    if(!Walk || Walk==this || !Walk->ParallelCanEvaluate(Mesh))return;
    Walk->PreEvaluateAnimation();
    FMemMark Mark(FMemStack::Get());
    FCompactPose Pose;
    FBlendedHeapCurve Curves;
    UE::Anim::FHeapAttributeContainer Attributes;
    FParallelEvaluationData Data={Curves,Pose,Attributes};
    Walk->ParallelEvaluateAnimation(false,Mesh,Data);
    const auto& Bones=Pose.GetBoneContainer();
    for(FCompactPoseBoneIndex I:Pose.ForEachBoneIndex())
    {
        const int32 Index=Bones.MakeMeshPoseIndex(I).GetInt();
        if(Transfer.Walk.IsValidIndex(Index))
            Transfer.Walk[Index]=Index==0?Pose[I]*MeshInCapsule:Pose[I];
    }
    Walk->PostEvaluateAnimation();
    Walk->FinalizeAnimation(true);
}

void UBikeRider::Pose(double Crank,double Steering,double SaddleLift,double Effort,const FBikeFooting& Footing,const FBikeTransfer& Transfer)
{
    auto* Body=GetSkelMeshComponent();
    FFit Fit(Body->GetSkeletalMeshAsset()->GetRefSkeleton(),GetProxyOnGameThread<FBikePoseProxy>().Local,Body->GetComponentScale().Z);
    const int32 Pelvis=Fit.Index(TEXT("pelvis")),Hip=Fit.Index(TEXT("thigh_l"));
    if(Pelvis<0 || Hip<0)return;
    Fit.StowAccessories();
    const double W=Footing.Weight;
    const double Rock=FMath::Cos(Crank)*Effort*(1.-W);
    const bool Tall=Fit.Index(TEXT("spine_05"))==INDEX_NONE;
    const double T=Transfer.Time;
    const double S=Footing.Side;
    const double Shift=1.-Ease(.28,.79,T);
    const double Across=Ease(.28,.62,T)*(1.-Ease(.63,.91,T));
    const FQuat Pitch=FRotator(-13.-42.*Across,-S*(48.*Shift+19.*Across),S*33.*Across).Quaternion();
    const double Height=99.5+SaddleLift+.54*Effort*FMath::Cos(2*Crank);
    const FVector Offset=Pitch.RotateVector(Fit.Rest[Hip].GetLocation()-Fit.Rest[Pelvis].GetLocation());
    FVector Hips(-25.-Offset.X,Rock*.8,Height-Offset.Z);
    FVector Ankle=FVector::ZeroVector;
    FQuat Shoe=FQuat::Identity;
    if(W>0)
    {
        const double Side=Footing.Side;
        // Slide forward off the saddle nose before lowering onto the support leg.
        Hips.X+=21.*(1.-FMath::Square(1.-W))-10.*Shift;
        // Centre the pelvis between the two hip sockets through the roll.
        const int32 RightHip=Fit.Index(TEXT("thigh_r"));
        if(RightHip>=0)
            Hips.X-=.5*Across*Pitch.RotateVector(Fit.Rest[RightHip].GetLocation()-Fit.Rest[Hip].GetLocation()).X;
        Hips.Y+=Side*(3.*W+28.*Shift);
        const int32 Bearing=Fit.Index(Side<0?TEXT("thigh_l"):TEXT("thigh_r"));
        const FVector Joint=Pitch.RotateVector(Fit.Rest[Bearing].GetLocation()-Fit.Rest[Pelvis].GetLocation());
        const FVector Standing(Hips.X+Joint.X,Hips.Y+Joint.Y,Height);
        const double Reach=Fit.Support(Footing,Standing,Ankle,Shoe);
        Hips.Z=FMath::Lerp(Hips.Z,Reach-Joint.Z-.9*Shift,W*W);
    }
    Fit.Place(Pelvis,Pitch*Fit.Rest[Pelvis].GetRotation(),Hips);
    const double Bend=Ease(.04,.31,T)*(1.-Ease(.68,.99,T));
    const FQuat Sway=FRotator(0,Steering*.31-S*Shift*19.,-Rock*1.65-S*(W*4.5+Shift*12.)).Quaternion();
    auto Lean=[&](const TCHAR* Name,double Degrees)
    {
        const int32 I=Fit.Index(Name);
        if(I>=0)Fit.Twist(I,Sway*FRotator(-Degrees-Bend*(Name[0]=='s'?30.:7.),0,0).Quaternion());
    };
    const double Rise=1.-FMath::Square(1.-W);
    Lean(TEXT("spine_01"),37+Effort*3-19*Rise);
    Lean(TEXT("spine_02"),46+Effort*3-23*Rise);
    Lean(TEXT("spine_03"),(Tall?47:44)-22*Rise);
    Lean(TEXT("spine_04"),41-20*Rise);
    Lean(TEXT("spine_05"),39-19*Rise);
    Lean(TEXT("neck_01"),29-13*Rise);
    Lean(TEXT("neck_02"),16-8*Rise);
    Lean(TEXT("head"),6);
    for(const int32 Side:{-1,1})
    {
        Fit.Foot(Side,Crank,Footing.Side==Side?W:0.,Ankle,Shoe,Transfer);
        Fit.Hold(Side,Steering);
    }
    if(T<.31 && Transfer.Walk.Num()==Fit.Local.Num())
    {
        // Keep the live locomotion pose at the handoff, including the root
        // offset from motion matching. Close the near hand first.
        const int32 NearArm=Fit.Index(S<0?TEXT("clavicle_l"):TEXT("clavicle_r"));
        const int32 FarArm=Fit.Index(S<0?TEXT("clavicle_r"):TEXT("clavicle_l"));
        TArray<double> Alpha;
        Alpha.SetNumUninitialized(Fit.Local.Num());
        for(int32 I=0;I<Fit.Local.Num();++I)
        {
            const int32 Parent=Fit.Ref.GetParentIndex(I);
            Alpha[I]=Parent<0?Ease(0.,.26,T):Alpha[Parent];
            if(I==NearArm)Alpha[I]=Ease(0.,.21,T);
            if(I==FarArm)Alpha[I]=Ease(.04,.31,T);
            const FTransform Walk=Parent<0?(Transfer.Walk[I]*Transfer.CapsuleInFrame).GetRelativeTransform(Fit.Basis):Transfer.Walk[I];
            Fit.Local[I].BlendWith(Walk,1.-Alpha[I]);
        }
        Fit.StowAccessories();
    }
}
