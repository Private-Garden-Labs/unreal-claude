#include "ValeFlock.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ValeWorld.h"
#include "ValeWildSound.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr double TwoPi=2.*UE_DOUBLE_PI;
FVector2D Direction(double Degrees)
{
    const double T=FMath::DegreesToRadians(Degrees);
    return FVector2D(FMath::Cos(T),FMath::Sin(T));
}

FVector2D PasturePoint(FRandomStream& Stream)
{
    return Direction(Stream.FRandRange(-180.f,180.f))*FMath::Sqrt(Stream.FRand());
}

float Ease(float V)
{
    const float T=FMath::Clamp(V,0.f,1.f);
    return T*T*(3.f-2.f*T);
}
}

bool UValeFlock::Floor(const FVector& Desired,double& Z,FVector* Normal) const
{
    if (!Owner.IsValid()) return false;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeGrazing),false,Owner.Get());
    if (!Owner->GetWorld()->LineTraceSingleByChannel(Hit,Desired+FVector(0,0,126.),
        Desired-FVector(0,0,193.),ECC_Visibility,Query) || Hit.ImpactNormal.Z<.76)
        return false;
    Z=Hit.ImpactPoint.Z;
    if (Normal) *Normal=Hit.ImpactNormal;
    return true;
}

void UValeFlock::Start(AValeWorld* InWorld)
{
    Owner=InWorld;
    for (TActorIterator<ATargetPoint> It(InWorld->GetWorld()); It; ++It)
    {
        FPasture P;
        P.Centre=It->GetActorLocation();
        for (const FName Tag:It->Tags)
        {
            FString Part=Tag.ToString();
            if (Part.RemoveFromStart(TEXT("Vale.Graze."))) P.Name=*Part;
            else if (Part.RemoveFromStart(TEXT("Vale.Range.")))
            {
                TArray<FString> Terms;
                if (Part.ParseIntoArray(Terms,TEXT("."))==3)
                {
                    P.Radius=FVector2D(FCString::Atod(*Terms[0]),FCString::Atod(*Terms[1]));
                    P.Count=FMath::Clamp(FCString::Atoi(*Terms[2]),0,24);
                }
            }
        }
        if (!P.Name.IsNone() && P.Count && P.Radius.GetMin()>100.) Hills.Add(P);
    }
    if (Hills.IsEmpty()) return;
    Hills.Sort([](const FPasture& A,const FPasture& B){return A.Name.LexicalLess(B.Name);});
    USkeletalMesh* Ewe=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Vale/Fauna/SK_FellEwe.SK_FellEwe"));
    if (!ensure(Ewe)) return;
    ValeWildSound::Load(Calls,TEXT("Ewe"));
    ValeWildSound::Load(Calls,TEXT("Lamb"));
    const auto& Rig=Ewe->GetRefSkeleton();
    Rest=Rig.GetRawRefBonePose();
    for (int32 I=0; I<Rest.Num(); ++I) Named.Add(Rig.GetBoneName(I),I);
    for (const TCHAR* Name:{TEXT("root"),TEXT("back"),TEXT("brisket"),TEXT("croup"),TEXT("nape"),
              TEXT("throat"),TEXT("skull"),TEXT("jaw"),TEXT("dock"),TEXT("ear_l"),TEXT("ear_r"),
              TEXT("lid_l"),TEXT("lid_r")})
        if (!ensure(Named.Contains(Name))) return;
    for (int32 K=0; K<4; ++K)
        for (int32 J=0; J<5; ++J)
        {
            const FName ID(*FString::Printf(TEXT("%s%d_%s"),K<2?TEXT("fore"):TEXT("hind"),
                             J,K%2?TEXT("l"):TEXT("r")));
            if (!ensure(Named.Contains(ID))) return;
            Legs[K][J]=Named.FindChecked(ID);
        }
    for (int32 Index=0; Index<Hills.Num(); ++Index)
    {
        const FPasture& P=Hills[Index];
        Hills[Index].QuietUntil=5.1f+Index*7.4f;
        const int32 First=Flock.Num();
        FRandomStream Plan(InWorld->State().Seed^FCrc::StrCrc32(*P.Name.ToString()));
        const int32 Young=FMath::Max(1,P.Count/4);
        for (int32 J=0; J<P.Count; ++J)
        {
            FAnimal A;
            A.Home=Index;
            A.Random.Initialize(Plan.GetUnsignedInt());
            A.Tone=A.Random.FRandRange(0.f,6.28f);
            A.Phase=A.Random.FRand();
            const bool bLamb=J>=P.Count-Young && Flock.Num()>First;
            const int32 Parent=First+J-(P.Count-Young);
            if (bLamb) A.Mother=FMath::Min(Parent,Flock.Num()-1);
            const float Season=(InWorld->State().Day-1)%112/112.f;
            A.Scale=(bLamb ? .555f+.353f*Season : 1.f)*A.Random.FRandRange(.93f,1.076f);
            A.Heading=A.Random.FRandRange(-180,180);
            bool bGround=false;
            for (int32 Attempt=0; Attempt<100 && !bGround; ++Attempt)
            {
                const FVector2D Trial=PasturePoint(Plan);
                FVector2D Offset=Trial*P.Radius*.83;
                if (bLamb && Attempt<60)
                {
                    const auto Base=FVector2D(Flock[A.Mother].Position-P.Centre);
                    Offset=Base+Trial.GetSafeNormal()*Plan.FRandRange(138.f,220.f);
                    if ((Offset/P.Radius).Size()>.89) continue;
                }
                A.Position=P.Centre+FVector(Offset,0.);
                for (int32 L=First; L<Flock.Num(); ++L)
                {
                    if (FVector::DistSquared2D(Flock[L].Position,A.Position)<FMath::Square(133.))
                    {
                        A.Position.Z=BIG_NUMBER;
                        break;
                    }
                }
                bGround=A.Position.Z<BIG_NUMBER && Floor(A.Position,A.Position.Z,&A.Normal);
            }
            if (!bGround) continue;
            A.Goal=FVector2D(A.Position);
            A.Delay=Plan.FRandRange(1.3f,13.2f);
            A.Browse=J%3 ? 1.f : .05f;
            auto* Skin=NewObject<UPoseableMeshComponent>(InWorld);
            Skin->SetMobility(EComponentMobility::Movable);
            Skin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Skin->SetGenerateOverlapEvents(false);
            Skin->SetCanEverAffectNavigation(false);
            Skin->SetSkinnedAssetAndUpdate(Ewe);
            Skin->SetBoundsScale(1.46f);
            Skin->SetCullDistance(16800.f);
            Skin->SetWorldLocation(A.Position);
            Skin->SetWorldScale3D(FVector(A.Scale));
            Skin->RegisterComponent();
            Skin->SetComponentTickEnabled(false);
            if (auto* Dye=Skin->CreateDynamicMaterialInstance(0))
            {
                const float Base=bLamb?.131f+.832f*Season:1.f;
                Dye->SetScalarParameterValue(TEXT("Fleece"),Base*A.Random.FRandRange(.68f,1.76f));
                Dye->SetScalarParameterValue(TEXT("Face"),bLamb?.091f+.83f*Season:A.Random.FRandRange(.72f,1.f));
            }
            A.Mesh=Skin;
            Place(A,0.f,true);
            Flock.Add(MoveTemp(A));
        }
    }
    UE_LOG(LogTemp,Display,TEXT("Vale pasture survey %d hills, %d sheep, %d bones"),
        Hills.Num(),Flock.Num(),Rest.Num());
}

void UValeFlock::Listen()
{
    Company.Reset();
    Bell=BIG_NUMBER;
    const AValeWorld* Valley=Owner.Get();
    bLived=Valley && Valley->Neighbours().Num()>0;
    if (!bLived) return;
    constexpr int32 Wren=FValeVillage::FirstPerson+Weirfold::Village::Shepherd;
    Bell=float(Valley->SinceBell());
    Shepherd=Valley->PersonAt(Wren);
    for (int32 I=0; I<Valley->Folk(); ++I)
    {
        const FVector Foot=Valley->PersonAt(I);
        if (I!=Wren && !Foot.IsZero()) Company.Add(Foot);
    }
}

void UValeFlock::Steer(int32 Index,float Dt,const FValeState& State,const FVector& Player,float PlayerSpeed)
{
    FAnimal& A=Flock[Index];
    const FPasture& P=Hills[A.Home];
    const FVector2D Centre(P.Centre),At(A.Position),Person(Player);
    const FVector2D FromPlayer=At-Person;
    const float Distance=FromPlayer.Size();
    float Alert=FMath::Clamp(315.f+.48f*PlayerSpeed,315.f,681.f)*A.Scale;
    // They know the shepherd. With her close by even a stranger may come nearer.
    const bool bGuarded=bLived && FVector::DistSquared(Shepherd,A.Position)<FMath::Square(900.);
    if (bGuarded) Alert*=.68f;
    const bool bNear=Distance<Alert && FMath::Abs(Player.Z-A.Position.Z)<300.;
    A.Alarm=FMath::Max(0.f,A.Alarm-Dt);
    A.Delay-=Dt;
    // Villagers walk past every day. A ewe looks up and steps aside for them
    // at a walk, without the alarm that spreads through the flock.
    FVector2D FromWalker=FVector2D::ZeroVector;
    double Walker=BIG_NUMBER;
    for (const FVector& Foot:Company)
    {
        const FVector2D Gap=At-FVector2D(Foot);
        if (Gap.SizeSquared()>=Walker*Walker || FMath::Abs(Foot.Z-A.Position.Z)>300.) continue;
        Walker=Gap.Size();
        FromWalker=Gap;
    }
    const bool bAside=!bNear && Walker<(bGuarded?140.:230.)*A.Scale;
    const bool bShelter=State.Rain>.56f || State.Daylight<.17f;
    if (bNear)
    {
        A.Alarm=2.65f;
        A.Delay=0;
        A.bSeeking=true;
        const FVector2D Away=FromPlayer.GetSafeNormal();
        const FVector2D Pivot=Centre-At;
        const FVector2D Side(-Away.Y,Away.X);
        // Roll along the enclosure instead of running through its wall.
        const double Sign=(Pivot|Side)>0.?1.:-1.;
        A.Goal=At+Away*345.+Side*(139.*Sign)+Pivot*.22;
    }
    else if (bAside)
    {
        A.Delay=0;
        A.bSeeking=true;
        A.Goal=At+FromWalker.GetSafeNormal()*185.+(Centre-At)*.14;
    }
    else if (A.Mother!=INDEX_NONE && FVector::DistSquared2D(A.Position,Flock[A.Mother].Position)>FMath::Square(246.))
    {
        A.Goal=FVector2D(Flock[A.Mother].Position)+FVector2D(76*FMath::Cos(A.Tone),67*FMath::Sin(A.Tone));
        A.bSeeking=true;
    }
    else if (A.bSeeking && (At-A.Goal).SizeSquared()<FMath::Square(46.))
    {
        A.bSeeking=false;
        A.Delay=A.Random.FRandRange(3.1f,14.f);
    }
    else if (A.Delay<=0 && !A.bSeeking)
    {
        const float Sun=(State.Hour-11.f)*.21f;
        const FVector2D Patch=bShelter ? FVector2D(.43,-.41) :
            FVector2D(.31*FMath::Sin(Sun+.47*A.Home),.27*FMath::Cos(Sun*2.));
        A.Goal=Centre+(Patch+PasturePoint(A.Random)*(bShelter?.43:.69))*P.Radius;
        A.bSeeking=true;
    }
    FVector2D Offset=(A.Goal-Centre)/P.Radius;
    if (Offset.SizeSquared()>.86*.86) A.Goal=Centre+Offset.GetSafeNormal()*P.Radius*.86;
    FVector2D Push=FVector2D::ZeroVector;
    for (int32 K=0; K<Flock.Num(); ++K)
    {
        if (K==Index || Flock[K].Home!=A.Home) continue;
        const auto& Other=Flock[K];
        const FVector2D Delta=At-FVector2D(Other.Position);
        const double Reach=80.*(A.Scale+Other.Scale);
        const double D=Delta.Size();
        if (D<Reach)
            Push+=Delta.GetSafeNormal()*(1.-D/Reach);
        if (!bNear && D<234. && Other.Alarm>2.42f && A.Alarm<.24f)
        {
            A.Alarm=1.36f;
            A.Goal=At+Direction(Other.Heading)*246.;
            A.bSeeking=true;
        }
    }
    const FVector2D Goal=A.Goal-At;
    FVector2D Steer=A.bSeeking ? Goal.GetSafeNormal() : FVector2D::ZeroVector;
    Steer+=Push*2.3;
    const bool bMoving=(A.bSeeking || Push.SizeSquared()>.073) && !Steer.IsNearlyZero();
    float Target=0;
    if (bMoving)
    {
        const double Desired=FMath::RadiansToDegrees(FMath::Atan2(Steer.Y,Steer.X));
        A.Heading=FMath::FixedTurn(A.Heading,float(Desired),Dt*(A.Alarm>0?211.f:85.f));
        const float Facing=FMath::Clamp(float(Direction(A.Heading)|Steer.GetSafeNormal()),0.f,1.f);
        Target=Facing*(A.Alarm>0?214.f:95.f+12.f*FMath::Sin(A.Tone))*A.Scale;
        if (!bNear && A.bSeeking) Target=FMath::Min(Target,float(Goal.Size())*1.72f);
    }
    A.Speed=FMath::FInterpConstantTo(A.Speed,Target,Dt,A.Alarm>0?423.f:206.f);
    FVector2D Next=At+Direction(A.Heading)*(A.Speed*Dt);
    bool bBlocked=((Next-Centre)/P.Radius).SizeSquared()>.948*.948;
    // Keep a minimum body-to-body distance independently of the steering
    // response. A lamb is allowed to follow directly behind its dam.
    for (const FAnimal& B:Flock)
    {
        if (&B==&A || B.Home!=A.Home) continue;
        const FVector2D D=Next-FVector2D(B.Position);
        if (D.SizeSquared()<FMath::Square(49.*(A.Scale+B.Scale)) &&
            D.SizeSquared()<(At-FVector2D(B.Position)).SizeSquared()) bBlocked=true;
    }
    if (bBlocked)
    {
        A.Speed=0;
        A.bSeeking=false;
        A.Delay=bNear?0.f:.53f;
    }
    else
    {
        A.Position.X=Next.X;
        A.Position.Y=Next.Y;
    }
    A.Gait=FMath::FInterpTo(A.Gait,FMath::Clamp(A.Speed/(84.f*A.Scale),0.f,1.f),Dt,11.f);
    const float Tempo=A.Speed/(A.Scale*FMath::Lerp(76.f,89.f,Ease((A.Speed/A.Scale-136.f)/70.f)));
    A.Phase=FMath::Frac(A.Phase+Tempo*Dt);
    // Heads come up one after another when the bell strikes.
    const bool bHeard=Bell>.12f+.09f*A.Tone && Bell<3.1f+.2f*A.Tone;
    const bool bWatch=Walker<560. && Walker<Distance;
    A.Attention=FMath::FInterpTo(A.Attention,Distance<749.f || bWatch || bHeard?1.f:0.f,Dt,4.f);
    const FVector2D FromSight=bWatch?FromWalker:FromPlayer;
    A.Look=FMath::FInterpTo(A.Look,FMath::Clamp(float(FMath::UnwindDegrees(
        FMath::RadiansToDegrees(FMath::Atan2(-FromSight.Y,-FromSight.X))-A.Heading)),-49.f,49.f),Dt,3.f);
    const bool bBrowse=Age>A.FinishCall+.41f && !bShelter && !bMoving && A.Alarm<=0 && A.Attention<.3f &&
        FMath::Sin(Age*.62f+A.Tone*2.2f)<.73f;
    A.Browse=FMath::FInterpConstantTo(A.Browse,bBrowse?1.f:0.f,Dt,bBrowse?.76f:1.9f);
}


void UValeFlock::Place(FAnimal& A,float Dt,bool bClose)
{
    UPoseableMeshComponent* Skin=A.Mesh.Get();
    if (!Skin || Skin->BoneSpaceTransforms.Num()!=Rest.Num()) return;
    A.GroundTime-=Dt;
    if (A.GroundTime<=0.f)
    {
        FVector Slope;
        double Ground;
        if (Floor(A.Position,Ground,&Slope) && FMath::Abs(Ground-A.Position.Z)<55.)
        {
            A.Position.Z=Ground;
            A.Normal=FMath::Lerp(A.Normal,Slope,bClose?.32:.74).GetSafeNormal();
        }
        A.GroundTime=bClose?.032f:.104f;
    }
    const FQuat Frame=FRotationMatrix::MakeFromXZ(FRotator(0,A.Heading,0).Vector(),A.Normal).ToQuat();
    const FTransform World(Frame,A.Position,FVector(A.Scale));
    Skin->SetWorldTransform(World);
    const float T=Age+A.Tone;
    const float Graze=Ease(A.Browse);
    const float Step=float(TwoPi)*A.Phase;
    const float Pulse=FMath::Sin(T*2.83f+A.Tone);
    const float Speed=A.Speed/A.Scale;
    const float Trot=Ease((Speed-120.f)/74.f);
    const float Dip=A.Gait*(1.9f+.84f*FMath::Cos(2*Step))+.47f*Graze;
    auto& Local=Skin->BoneSpaceTransforms;
    FMemory::Memcpy(Local.GetData(),Rest.GetData(),Rest.Num()*sizeof(FTransform));
    auto Rot=[&](FName Name,float P,float Yaw=0.f,float R=0.f)
    {
        Local[Named.FindChecked(Name)].SetRotation(FRotator(P,Yaw,R).Quaternion());
    };
    Local[Named.FindChecked(TEXT("back"))].AddToTranslation(FVector(0,0,Pulse*.17f-Dip));
    Rot(TEXT("back"),A.Gait*.93f*FMath::Cos(Step),0.f,.67f*A.Gait*FMath::Sin(Step));
    Rot(TEXT("brisket"),.22f*Pulse,.84f*A.Gait*FMath::Sin(Step));
    Rot(TEXT("croup"),-.26f*Pulse,-2.16f*A.Gait*FMath::Cos(Step));
    const float Yaw=FMath::Lerp(6.f*FMath::Sin(.82f*T),A.Look,A.Attention);
    const float Bob=1.64f*FMath::Sin(T*1.52f)+2.36f*A.Gait*FMath::Cos(2.f*Step);
    Rot(TEXT("nape"),FMath::Lerp(2.f*A.Attention+Bob,-71.5f+.45f*Pulse,Graze),.34f*Yaw);
    Rot(TEXT("throat"),FMath::Lerp(Bob*.4f,-14.f,Graze),.22f*Yaw);
    Rot(TEXT("skull"),FMath::Lerp(-3.9f+Bob*.63f,56.5f+.76f*FMath::Sin(T*5.4f),Graze),.44f*Yaw,
        3.f*FMath::Sin(T*.85f)*A.Attention);
    const float Chew=1.f-FMath::Sin(8.7f*T)*.5f;
    const float Open=Ease((Age-A.BeginCall)*6.f)*Ease((A.FinishCall-Age)*4.6f);
    Rot(TEXT("jaw"),-2.18f*Chew*(.32f+Graze)-7.2f*Open,.82f*Graze*FMath::Sin(8.7f*T));
    Rot(TEXT("dock"),3.4f*Pulse,9.f*FMath::Sin(6.31f*T)*Ease((Pulse-.37f)*2.f));
    const float Blink=Ease(1.f-FMath::Abs(FMath::Fmod(T,4.87f)-.15f)*9.1f);
    for (int32 Side=0; Side<2; ++Side)
    {
        const float Sign=Side?1.f:-1.f;
        const float Flick=FMath::Sin(T*26.f)*Ease((FMath::Sin(T*2.16f+Sign*1.8f)-.76f)*5.f);
        Rot(Side?TEXT("ear_l"):TEXT("ear_r"),0.f,Sign*(A.Attention*24.f-6.f+14.f*Flick),
            Sign*(9.f*Pulse+13.f*Flick+10.f*A.Attention));
        Local[Named.FindChecked(Side?TEXT("lid_l"):TEXT("lid_r"))].AddToTranslation(FVector(0,0,-.8f*Blink));
    }

    // Work in component space so a hoof can stay fixed on a bank while
    // the back and shoulder continue to rotate. Solve stifle and hock
    // independently on each side before returning to parent space.
    const auto& Rig=Skin->GetSkinnedAsset()->GetRefSkeleton();
    TArray<FTransform,TInlineAllocator<40>> Pose;
    Pose.Append(Local);
    for (int32 I=1; I<Local.Num(); ++I)
        Pose[I]=Local[I]*Pose[Rig.GetParentIndex(I)];
    for (int32 K=0; K<4; ++K)
    {
        const bool bFront=K<2;
        const int32* Id=Legs[K];
        const float Phase=FMath::Frac(A.Phase+(K%2?.5f:0.f)+(bFront?0.f:FMath::Lerp(.692f,.5f,Trot)));
        const float Stance=FMath::Lerp(.611f,.462f,Trot);
        const float Swing=(Phase-Stance)/(1.f-Stance);
        const float Lift=Swing>0?FMath::Sin(Swing*UE_PI)*A.Gait:0.f;
        const float Stride=FMath::Lerp(76.f,89.f,Trot);
        const float Reach=(Swing<=0.f?.5f-Phase/Stance:Ease(Swing)-.5f)*Stride*Stance*A.Gait;
        const double FootX=bFront?24.3:-28.;
        const double FootY=(K%2?-1.:1.)*(bFront?10.4:10.5);
        FVector Landing=World.TransformPosition(FVector(FootX+Reach,FootY,0.));
        FHoof& Hoof=A.Feet[K];
        bool bPlant=(Swing<=0.f || A.Gait<.07f) && bClose;
        if (bPlant && Hoof.bPlanted && FVector::DistSquared2D(Hoof.Contact,Landing)<FMath::Square(8.*A.Scale))
            Landing=Hoof.Contact;
        else
        {
            double Height;
            if (bClose && Floor(Landing,Height) && FMath::Abs(Height-Landing.Z)<17.) Landing.Z=Height;
            Hoof.Contact=Landing;
        }
        Hoof.bPlanted=bPlant;
        const FVector H=Pose[Id[0]].GetLocation();
        FVector Ankle=World.InverseTransformPosition(Landing)+FVector(0,0,bFront?6.1:5.9);
        Ankle.Z+=Lift*FMath::Lerp(7.5f,12.7f,Trot);
        // Folds of fore and hind legs face in opposite directions.
        const double A0=Rest[Id[1]].GetTranslation().Size();
        const double A1=Rest[Id[2]].GetTranslation().Size();
        const double A2=Rest[Id[3]].GetTranslation().Size();
        const FVector Axis=(Ankle-H).GetSafeNormal();
        const FVector Forward=(FVector::ForwardVector-Axis*Axis.X).GetSafeNormal();
        const double Flex=(bFront?1.:-1.)*(.09+.36*Lift);
        FVector Joint=Ankle-(Axis-Forward*Flex).GetSafeNormal()*A2;
        const FVector Along=(Joint-H).GetSafeNormal();
        const FVector Bent=(Forward-Along*(Along|Forward)).GetSafeNormal()*(bFront?-1.:1.);
        const double D=FMath::Clamp(FVector::Distance(H,Joint),FMath::Abs(A0-A1)+.01,A0+A1-.045);
        const double Adjacent=(A0*A0-A1*A1+D*D)/(2.*D);
        const double Opposite=FMath::Sqrt(FMath::Max(0.,A0*A0-Adjacent*Adjacent));
        const FVector Knee=H+Along*Adjacent+Bent*Opposite;
        const FVector Toe=Ankle+Rest[Id[4]].GetTranslation();
        const FVector Points[]={H,Knee,Joint,Ankle,Toe};
        for (int32 J=0; J<5; ++J)
        {
            FQuat Orientation=J==4?FRotator(-19.*Lift,0.,0.).Quaternion():
                FQuat::FindBetweenNormals(Rest[Id[J+1]].GetTranslation().GetSafeNormal(),
                    (Points[J+1]-Points[J]).GetSafeNormal());
            Pose[Id[J]]=FTransform(Orientation,Points[J]);
            Local[Id[J]]=Pose[Id[J]].GetRelativeTransform(Pose[Rig.GetParentIndex(Id[J])]);
        }
    }
    Skin->MarkRefreshTransformDirty();
    Skin->RefreshBoneTransforms();
    Skin->MarkRenderDynamicDataDirty();
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("ValeFlock")) && bClose)
    {
        ++AnimalsSeen;
        NumberMoving+=A.Speed>40;
        Alarmed+=A.Alarm>0;
        Browsing+=Graze>.92f;
        for (int32 K=0; K<4; ++K)
        {
            if (!A.Feet[K].bPlanted) continue;
            const FVector Toe=Skin->GetBoneTransform(Legs[K][4]).GetLocation();
            const FVector Pad=Toe-World.TransformVector(FVector(K<2?1.7:1.5,0,3.8));
            ++Planted;
            WorstSlip=FMath::Max(WorstSlip,FVector::Dist(A.Feet[K].Contact,Pad));
        }
    }
#endif
}

void UValeFlock::ExchangeCalls(const FValeState& State,const FVector& Ear)
{
    if (Calls.Num()!=6) return;
    for (int32 I=0; I<Hills.Num(); ++I)
    {
        auto& Hill=Hills[I];
        if (State.Daylight<.24f || State.Rain>.78f || FVector::DistSquared(Hill.Centre,Ear)>FMath::Square(5510.))
        {
            Hill.Answer=INDEX_NONE;
            Hill.QuietUntil=FMath::Max(Hill.QuietUntil,Age+3.46f);
            continue;
        }
        auto Speak=[this](FAnimal& Sheep,bool bYoung)
        {
            const int32 Variant=Sheep.Random.RandRange(0,2)+(bYoung?3:0);
            const float Pitch=1.f+.083f*FMath::Cos(Sheep.Tone);
            Sheep.BeginCall=Age;
            const float Duration=ValeWildSound::Play(Sheep.Mesh.Get(),Calls[Variant],FVector(15.,0.,-8.),
                bYoung?.214f:.187f,Pitch,bYoung?3030.f:4270.f,TEXT("skull"));
            Sheep.FinishCall=Age+Duration;
#if !UE_BUILD_SHIPPING
            if (FParse::Param(FCommandLine::Get(),TEXT("ValeFlock")))
            {
                Bleats+=bYoung && Duration>0;
                Responses+=!bYoung && Duration>0;
                UE_LOG(LogTemp,Display,TEXT("VALE_HEFT %s hill %d call %d %.3fs at %s"),
                    bYoung?TEXT("lamb"):TEXT("ewe"),Sheep.Home,Variant,Duration,*Sheep.Position.ToCompactString());
            }
#endif
        };
        if (Hill.Answer!=INDEX_NONE && Age>=Hill.AnswerAt)
        {
            Speak(Flock[Hill.Answer],false);
            Hill.Answer=INDEX_NONE;
        }
        if (Age<Hill.QuietUntil) continue;
        int32 Young=INDEX_NONE;
        double Furthest=0;
        for (int32 J=0; J<Flock.Num(); ++J)
        {
            const auto& Lamb=Flock[J];
            if (Lamb.Home!=I || Lamb.Mother==INDEX_NONE || !Flock.IsValidIndex(Lamb.Mother)) continue;
            const double Gap=FVector::DistSquared2D(Lamb.Position,Flock[Lamb.Mother].Position);
            if (Gap>Furthest) { Young=J; Furthest=Gap; }
        }
        Hill.QuietUntil=Age+.93f;
        if (Young==INDEX_NONE) continue;
        auto& Lamb=Flock[Young];
        if (Furthest<FMath::Square(193.) && Lamb.Alarm<=0.f) continue;
        Speak(Lamb,true);
        Hill.Answer=Lamb.Mother;
        Hill.AnswerAt=Lamb.FinishCall+Lamb.Random.FRandRange(.42f,1.79f);
        Hill.QuietUntil=Age+Lamb.Random.FRandRange(26.f,54.f);
    }
}

void UValeFlock::Update(float Seconds,const FValeState& State,APlayerController* PC)
{
    if (!PC || !PC->GetPawn() || Seconds<=0.f || Flock.IsEmpty()) return;
    const FVector Person=PC->GetPawn()->GetActorLocation();
    const FVector Camera=PC->PlayerCameraManager?PC->PlayerCameraManager->GetCameraLocation():Person;
    const float Speed=PC->GetPawn()->GetVelocity().Size2D();
    Age+=Seconds;
    Listen();
#if !UE_BUILD_SHIPPING
    static const bool bAudit=FParse::Param(FCommandLine::Get(),TEXT("ValeFlock"));
    const uint64 Before=bAudit?FPlatformTime::Cycles64():0;
#endif
    ExchangeCalls(State,Camera);
    for (int32 I=0; I<Flock.Num(); ++I)
    {
        auto& A=Flock[I];
        if (!A.Mesh.IsValid()) continue;
        const double Range=FMath::Min(FVector::DistSquared(A.Position,Person),FVector::DistSquared(A.Position,Camera));
        const bool bClose=Range<FMath::Square(1770.);
        A.Elapsed+=Seconds;
        if (Range>FMath::Square(16800.))
        {
            if (A.Elapsed>.82f)
            {
                Steer(I,.20f,State,Person,Speed);
                A.Elapsed=0;
            }
            continue;
        }
        if (!bClose && A.Elapsed<(Range<FMath::Square(5300.)?.043f:.108f)) continue;
        const float Dt=FMath::Min(A.Elapsed,.128f);
        A.Elapsed=0;
        Steer(I,Dt,State,Person,Speed);
        Place(A,Dt,bClose);
    }
#if !UE_BUILD_SHIPPING
    if (bAudit) Samples.Add(FPlatformTime::ToMilliseconds64(FPlatformTime::Cycles64()-Before));
#endif
}


#if !UE_BUILD_SHIPPING
bool UValeFlock::Observe(APlayerController* PC,int32 Shot,int32 Step)
{
    if (!PC || !PC->GetPawn() || Hills.Num()!=2 || Flock.Num()<7) return false;
    int32 Total=0;
    for (const auto& Hill:Hills) Total+=Hill.Count;
    if (Shot==0)
    {
        if (Samples.Num()==0) return false;
        Samples.Sort();
        int32 InBounds=0;
        for (const auto& A:Flock)
        {
            const FPasture& P=Hills[A.Home];
            if (A.Mesh.IsValid() && ((FVector2D(A.Position)-FVector2D(P.Centre))/P.Radius).Size()<1.)
                ++InBounds;
        }
        UE_LOG(LogTemp,Display,TEXT("VALE_HEFT survey %d expected %d present %d inside %d pose samples %d moving %d alarm %d browsing %d hoof anchors %d residual %.3f cm frame ms p50 %.4f p95 %.4f"),
            Hills.Num(),Total,Flock.Num(),InBounds,AnimalsSeen,NumberMoving,Alarmed,Browsing,Planted,WorstSlip,
            Samples[Samples.Num()/2],Samples[FMath::FloorToInt(Samples.Num()*.95)]);
        UE_LOG(LogTemp,Display,TEXT("VALE_HEFT calls %d replies %d"),Bleats,Responses);
        return InBounds==Total && Bleats>0 && Responses>0 && NumberMoving>0 && Alarmed>0 && Browsing>0 && Planted>100 && WorstSlip<1.;
    }
    if (Shot>12)
    {
        // Repeat the independent survey of the stone fold inside the complete valley.
        struct FFoldView { FVector From,To; float Field; };
        static const FFoldView Views[]={
            {{-16.64,-35.42,11.081},{-11.489,-30.217,9.956},80.f},
            {{-.379,-27.641,11.382},{6.441,-26.387,9.955},78.f},
            {{-14.862,-28.331,10.483},{-15.245,-31.014,9.816},65.f},
            {{-6.14,-34.288,10.075},{-6.812,-31.322,9.66},61.f},
            {{4.22,-30.118,10.747},{5.414,-28.728,9.682},67.f},
            {{302.883,-33.145,64.346},{309.132,-28.272,63.231},73.f},
            {{316.438,-28.682,64.506},{312.452,-29.772,63.016},62.f},
            {{316.178,-24.97,64.493},{321.032,-24.51,63.072},77.f},
        };
        if (!Lens.IsValid() || Shot>12+int32(UE_ARRAY_COUNT(Views))) return false;
        const auto& Site=Views[Shot-13];
        Lens->SetActorLocationAndRotation(Site.From*100.,(Site.To-Site.From).Rotation());
        Lens->GetCameraComponent()->SetFieldOfView(Site.Field);
        if (!Step)
        {
            PC->SetViewTarget(Lens.Get());
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        return true;
    }
    const int32 Start=Shot>6?Hills[0].Count:0;
    const int32 View=(Shot-1)%6;
    if (!Flock.IsValidIndex(Start+1)) return false;
    const int32 Subject=Start+(View==3?Hills[Shot>6?1:0].Count-1:View==2?1:0);
    if (!Flock.IsValidIndex(Subject)) return false;
    const auto& A=Flock[Subject];
    if (!A.Mesh.IsValid()) return false;
    const FPasture& P=Hills[A.Home];
    if (!Lens.IsValid())
    {
        Lens=PC->GetWorld()->SpawnActor<ACameraActor>();
        if (!Lens.IsValid()) return false;
    }
    if (Step==0)
    {
        if (View==0)
        {
            // Observe unprompted feeding before a real pawn enters the pasture.
            PC->GetPawn()->SetActorLocation(A.Home==0?FVector(100,900,1155):FVector(-1300,-3400,1011),
                false,nullptr,ETeleportType::TeleportPhysics);
        }
        if (View==4)
        {
            FVector Enter=A.Position+FVector(Direction(A.Heading)*188.,0.);
            double H;
            if (Floor(Enter,H)) Enter.Z=H;
            Enter.Z+=109.;
            PC->GetPawn()->SetActorLocation(Enter,false,nullptr,ETeleportType::TeleportPhysics);
        }
        PC->SetViewTarget(Lens.Get());
        PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    FVector Target=A.Position+FVector(0,0,45.*A.Scale);
    FVector At=P.Centre+FVector(-480,-845,256);
    float Angle=68;
    if (View==0 || View==5)
    {
        Target=P.Centre+FVector(0,0,44);
        At=P.Centre+(View==0?FVector(-480,-866,239):FVector(220,990,383));
        Angle=87;
    }
    else if (View==1 || View==2 || View==3)
    {
        const auto Body=A.Mesh->GetComponentTransform();
        Target=Body.TransformPosition(View==2?FVector(57.,0.,54.):FVector(7.,0.,42.));
        At=Body.TransformPosition(View==2?FVector(158.,80.,71.):View==1?
            FVector(23.,-268.,63.):FVector(189.,-249.,84.));
        Angle=View==2?46:49;
    }
    else
    {
        At=P.Centre+FVector(440.,-735.,193.);
        Target=(A.Position+PC->GetPawn()->GetActorLocation())*.5;
    }
    Lens->SetActorLocationAndRotation(At,(Target-At).Rotation());
    Lens->GetCameraComponent()->SetFieldOfView(Angle);
    if (Step==2)
    {
        UE_LOG(LogTemp,Display,TEXT("VALE_HEFT view %d %s index %d scale %.2f speed %.1f gaze %.2f at %s"),
            Shot,*P.Name.ToString(),Subject,A.Scale,A.Speed,A.Browse,*A.Position.ToCompactString());
    }
    return true;
}
#endif
