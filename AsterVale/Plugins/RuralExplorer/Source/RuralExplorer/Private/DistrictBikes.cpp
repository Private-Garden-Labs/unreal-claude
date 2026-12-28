#include "DistrictBikes.h"
#include "ValeWorld.h"
#include "TownSound.h"
#include "Engine/TargetPoint.h"
#include "EngineUtils.h"
#include "BikeRider.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedPlayerInput.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

DEFINE_LOG_CATEGORY_STATIC(LogTrail,Log,All);
namespace Trail
{
    constexpr double Radius=36.5;
    constexpr double RearX=-59.;
    constexpr double FrontX=63.; // Match the fork dropouts in district_bike.py.
    constexpr double Wheelbase=FrontX-RearX;
    enum EAxis { Pedal,Back,Left,Right,Brake,StickX,StickY,Throttle,Lever,LookX,LookY };
    double Stick(float X)
    {
        return FMath::Sign(X)*FMath::Clamp((FMath::Abs(X)-.16)/.84,0.,1.);
    }
    UEnhancedInputLocalPlayerSubsystem* Mapping(APlayerController* PC)
    {
        return ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer());
    }
}

ADistrictBikes::ADistrictBikes()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Bikes")));
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.bStartWithTickEnabled=false;
}

void ADistrictBikes::BeginPlay()
{
    Super::BeginPlay();
    RidingContext=NewObject<UInputMappingContext>(this);
    for(const FKey& Key:{EKeys::W,EKeys::S,EKeys::A,EKeys::D,EKeys::SpaceBar,
        EKeys::Gamepad_LeftX,EKeys::Gamepad_LeftY,EKeys::Gamepad_RightTriggerAxis,
        EKeys::Gamepad_LeftTriggerAxis,EKeys::Gamepad_RightX,EKeys::Gamepad_RightY})
    {
        auto* Action=NewObject<UInputAction>(this);
        Action->ValueType=EInputActionValueType::Axis1D;
        RidingContext->MapKey(Action,Key);
        Axes.Add(Action);
    }

    auto Pivot=[this](USceneComponent* Parent,FVector Offset)
    {
        auto* Joint=NewObject<USceneComponent>(this);
        Joint->SetupAttachment(Parent);
        Joint->SetRelativeLocation(Offset);
        Joint->RegisterComponent();
        return Joint;
    };
    auto Part=[this](USceneComponent* Parent,const TCHAR* Name,FVector Offset=FVector::ZeroVector)
    {
        auto* Mesh=NewObject<UStaticMeshComponent>(this);
        Mesh->SetupAttachment(Parent);
        Mesh->SetRelativeLocationAndRotation(Offset,FRotator(0,180,0));
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCullDistance(7900);
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*FString::Printf(TEXT("/Game/Vale/Travel/SM_Trail%s.SM_Trail%s"),Name,Name));
        if(!Asset)UE_LOG(LogTrail,Error,TEXT("Missing bike part %s"),Name);
        Mesh->SetStaticMesh(Asset);
        Mesh->RegisterComponent();
        return Mesh;
    };
    for(int32 I=0;I<3;++I)
    {
        auto& Bike=Bikes[I];
        const FName Tag(*FString::Printf(TEXT("Vale.Bike.%d"),I+1));
        ATargetPoint* Marker=nullptr;
        for(TActorIterator<ATargetPoint> It(GetWorld()); It; ++It)
            if(It->ActorHasTag(Tag)){ Marker=*It; break; }
        if(!Marker)continue;
        FRotator Facing(0,Marker->GetActorRotation().Yaw,0);
        FVector Dock=Marker->GetActorLocation();
        if(!FitWheels(Dock,Facing.Vector(),Facing.Pitch,TraceParams()))
        {
            UE_LOG(LogTrail, Warning, TEXT("Unsafe bike dock %d at %s"), I+1,*Dock.ToString());
            continue;
        }
        Bike.Dock=FTransform(Facing,Dock);
        // Docks can be moved without renumbering the survey. Use the closest
        // arrival to recover a bike left on the far side of the valley.
        double Nearest=TNumericLimits<double>::Max();
        for(int32 Stop=1;Stop<=8;++Stop)
        {
            FTransform Pose;
            FString Name;
            if(!AValeWorld::StopPose(GetWorld(),Stop,Pose,Name))continue;
            const double Distance=FVector::DistSquared(Pose.GetLocation(),Dock);
            if(Distance<Nearest){Nearest=Distance;Bike.HomeStop=Stop;}
        }
        Bike.Frame=Pivot(GetRootComponent(),Dock);
        Bike.Frame->SetWorldTransform(Bike.Dock);
        Bike.Fork=Pivot(Bike.Frame.Get(),UBikeRider::Pivot());
        Bike.Saddle=Pivot(Bike.Frame.Get(),FVector::ZeroVector);
        Part(Bike.Frame.Get(),TEXT("Frame_flat"));
        Part(Bike.Fork.Get(),TEXT("Fork_flat"));
        Part(Bike.Fork.Get(),TEXT("Fork_lit"));
        Part(Bike.Saddle.Get(),TEXT("Saddle_flat"));
        Part(Bike.Saddle.Get(),TEXT("Saddle_lit"));
        Bike.Stand=Part(Bike.Frame.Get(),TEXT("Stand_flat"));
        Bike.Rear=Part(Bike.Frame.Get(),TEXT("Wheel_flat"),FVector(Trail::RearX,0,Trail::Radius));
        Bike.Front=Part(Bike.Fork.Get(),TEXT("Wheel_flat"),FVector(Trail::FrontX,0,Trail::Radius)-UBikeRider::Pivot());
        Bike.Cranks=Part(Bike.Frame.Get(),TEXT("Cranks_flat"),UBikeRider::Bracket());
        for(auto& Platform:Bike.Pedals)Platform=Part(Bike.Frame.Get(),TEXT("Pedal_flat"));
        Place(Bike,0);
    }
}

void ADistrictBikes::Place(FBike& Bike,double Angle)
{
    Bike.Saddle->SetRelativeLocation({0,0,Bike.SaddleLift});
    Bike.Fork->SetRelativeRotation(FRotator(0,Angle,0));
    const FRotator Spin(FMath::RadiansToDegrees(Bike.Wheel),180,0);
    Bike.Rear->SetRelativeRotation(Spin);
    Bike.Front->SetRelativeRotation(Spin);
    Bike.Cranks->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(Bike.Crank),180,0));
    for(int32 I=0;I<2;++I)Bike.Pedals[I]->SetRelativeLocation(UBikeRider::Pedal(2*I-1,Bike.Crank));
}

int32 ADistrictBikes::Nearby(const APawn* Player) const
{
    int32 Result=INDEX_NONE;
    double Best=335;
    if(Player)
        for(int32 I=0;I<3;++I)
        {
            if(!Bikes[I].Frame.IsValid())continue;
            const FVector Delta=Player->GetActorLocation()-Bikes[I].Frame->GetComponentLocation();
            if(Delta.Size2D()<Best && FMath::Abs(Delta.Z)<200){Best=Delta.Size2D();Result=I;}
        }
    return Result;
}

FText ADistrictBikes::Hint(const APawn* Player) const
{
    if(GetWorld()->GetTimeSeconds()<BlockedUntil)
        return FText::FromString(Riding()?TEXT("Move the bike to clear ground to dismount"):TEXT("Approach the bike from a clear side"));
    if(!Riding())return Nearby(Player)==INDEX_NONE?FText::GetEmpty():FText::FromString(TEXT("E   /   X     Ride bike"));
    if(Stage==EStage::Approach)return FText::FromString(TEXT("E   /   X     Cancel"));
    if(Stage==EStage::Braking)return FText::FromString(TEXT("Stopping to dismount"));
    if(Stage!=EStage::Riding)return FText::GetEmpty();
    const int32 Kmh=FMath::RoundToInt32(FMath::Abs(Speed)*.036);
    if(GetWorld()->GetTimeSeconds()>=RideHelpUntil)
        return Kmh>0 ? FText::FromString(FString::Printf(TEXT("%d km/h"),Kmh)) : FText::GetEmpty();
    return FText::FromString(FString::Printf(TEXT("%d km/h    ·    %s"),Kmh,
        bController?TEXT("RT  Pedal    LT  Brake    RB  Bell    Y  View    X  Dismount"):
        TEXT("WASD  Ride    Space  Brake    Q  Bell    V  View    E  Dismount")));
}

bool ADistrictBikes::Input(FKey K,APlayerController* PC,USkeletalMeshComponent* Visual)
{
    const bool Use=K==EKeys::E || K==EKeys::Gamepad_FaceButton_Left;
    if(Riding())
    {
        bController=K.IsGamepadKey();
        if((K==EKeys::Q || K==EKeys::Gamepad_RightShoulder) && Stage==EStage::Riding)
        {
            TownSound::Play(this,Position+FVector(0,0,100),TownSound::ECue::Bicycle);
            return true;
        }
        if(Use)
        {
            if(Stage==EStage::Approach)Stop();
            else if(Stage==EStage::Riding)Stage=EStage::Braking;
            return true;
        }
        return K==EKeys::C || K==EKeys::N || K==EKeys::Gamepad_FaceButton_Bottom || K==EKeys::Gamepad_FaceButton_Right;
    }
    if(!Use)return false;
    const int32 At=Nearby(PC->GetPawn());
    if(At==INDEX_NONE)return false;
    bController=K.IsGamepadKey();
    Mount(At,PC,Visual);
    return true;
}

void ADistrictBikes::Mount(int32 Index,APlayerController* PC,USkeletalMeshComponent* Visual)
{
    auto* Character=Cast<ACharacter>(PC->GetPawn());
    auto* Input=Trail::Mapping(PC);
    if(!Visual || !Visual->GetSkeletalMeshAsset() || !Character || !Input ||
       !Character->GetCharacterMovement()->IsMovingOnGround())return;
    BlockedUntil=0;
    MountIndex=Index;
    auto& Bike=Bikes[Index];
    Rider=Character;
    Controller=PC;
    Body=Visual;
    Position=Bike.Frame->GetComponentLocation();
    const auto Facing=Bike.Frame->GetComponentRotation();
    Heading=Facing.Yaw;
    Slope=Facing.Pitch;
    FitWheels(Position,FRotator(0,Heading,0).Vector(),Slope,TraceParams());
    const FVector Offset=Bike.Frame->GetComponentTransform().InverseTransformPosition(Character->GetActorLocation());
    const int32 NearSide=Offset.Y>0?1:-1;
    if(!FindEdge(NearSide) && (FMath::Abs(Offset.Y)>18. || !FindEdge(-NearSide)))
    {
        BlockedUntil=GetWorld()->GetTimeSeconds()+2.;
        Rider.Reset();
        Controller.Reset();
        Body.Reset();
        MountIndex=INDEX_NONE;
        return;
    }
    Stage=EStage::Approach;
    ApproachTime=Settled=0;
    Speed=Steering=Lean=Effort=ReverseWait=0;
    BrakePressure=0;
    OrbitDelay=OrbitYaw=OrbitPitch=0;
    Character->UnCrouch();
    PC->FlushPressedKeys();
    PC->SetIgnoreLookInput(true);
    PC->SetIgnoreMoveInput(true);
    AddTickPrerequisiteActor(PC);
    SetActorTickEnabled(true);
    UE_LOG(LogTrail,Display,TEXT("Approaching bike %d from side %d, %.0f cm"),Index+1,SupportSide,
        FVector::Dist2D(EdgePose.GetLocation(),Character->GetActorLocation()));
}

// Reserve room beside the frame for the character capsule and a stable
// landing for the returning shoe. Do this before taking over the skeleton.
bool ADistrictBikes::FindEdge(int32 Side)
{
    const FTransform Level(FRotator(0,Heading,0),Position);
    const auto Query=TraceParams();
    const auto* Capsule=Rider->GetCapsuleComponent();
    const double Half=Capsule->GetScaledCapsuleHalfHeight();
    auto Floor=[&](double X,double Y,FHitResult& Hit)
    {
        const FVector Point=Level.TransformPosition({X,Y*Side,0});
        return GetWorld()->LineTraceSingleByChannel(Hit,Point+FVector(0,0,45),Point-FVector(0,0,55),ECC_Pawn,Query)
            && Hit.ImpactNormal.Z>.74 && FMath::Abs(Hit.ImpactPoint.Z-Position.Z)<24.;
    };
    FHitResult Edge,Shoe,Support;
    if(!Floor(-13,59,Edge) || !Floor(-19,54,Shoe) || !Floor(5,32,Support))return false;
    const FVector Exit=Edge.ImpactPoint+FVector(0,0,Half+2.2);
    const FCollisionShape Shape=FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),Half-9.);
    if(GetWorld()->SweepTestByChannel(Position+FVector(0,0,Half+3),Exit,FQuat::Identity,ECC_Pawn,Shape,Query))return false;
    EdgePose=FTransform(FRotator(0,Heading-Side*54.,0),Exit);
    OutsidePoint=Shoe.ImpactPoint;
    OutsideNormal=Shoe.ImpactNormal;
    SupportSide=Side;
    return true;
}

void ADistrictBikes::Approach(float Dt)
{
    ApproachTime+=Dt;
    const auto* Movement=Rider->GetCharacterMovement();
    if(ApproachTime>4.5 || !Movement->IsMovingOnGround())
    {
        Stop();
        return;
    }
    const FTransform Level(FRotator(0,Heading,0),Position);
    const FVector Here=Rider->GetActorLocation();
    const FVector Local=Level.InverseTransformPosition(Here);
    FVector Goal=EdgePose.GetLocation();
    // Go around the wheel when approaching along the bike's centreline.
    if(FMath::Abs(Local.X)>78 && SupportSide*Local.Y<41)
        Goal=Level.TransformPosition({FMath::Sign(Local.X)*102.,SupportSide*55.,0});
    FVector Delta=Goal-Here;
    Delta.Z=0;
    if(Delta.Size()>10.)
    {
        Settled=0;
        // The game's normal motion-matched gait drives the whole approach.
        Rider->AddMovementInput(Delta.GetSafeNormal(),FMath::Clamp(Delta.Size()/36.,.34,1.),true);
        return;
    }
    if(Movement->Velocity.Size2D()>12.)return;
    if((Settled+=Dt)<.34)return;
    TakeHold();
}

void ADistrictBikes::TakeHold()
{
    auto* PC=Controller.Get();
    auto* Visual=Body.Get();
    auto* Input=Trail::Mapping(PC);
    auto& Bike=Bikes[MountIndex];
    if(!Input){Stop();return;}
    EdgePose=Rider->GetActorTransform();
    WalkLook=PC->GetControlRotation();
    Transfer.Time=0;
    Transfer.Walk=Visual->GetBoneSpaceTransforms();
    if(Transfer.Walk.IsEmpty()){Stop();return;}
    Transfer.Walk[0]*=Visual->GetComponentTransform().GetRelativeTransform(EdgePose);
    Rider->GetCharacterMovement()->StopMovementImmediately();
    Rider->GetCharacterMovement()->DisableMovement();
    Input->AddMappingContext(RidingContext,100);
    Bike.SaddleLift=Visual->GetBoneIndex(TEXT("spine_05"))==INDEX_NONE?4.:0.;
    OriginalOffset=Visual->GetRelativeTransform();
    OriginalPostProcess=Visual->OverridePostProcessAnimBP;
    bAbsolutePosition=Visual->IsUsingAbsoluteLocation();
    bAbsoluteRotation=Visual->IsUsingAbsoluteRotation();
    bPostDisabled=Visual->GetDisablePostProcessBlueprint();
    Visual->SetAbsolute(true,true,Visual->IsUsingAbsoluteScale());
    // Keep motion matching and retargeting alive under a temporary final
    // pose. Restarting the original Blueprint can expose its bind pose.
    Visual->SetOverridePostProcessAnimBP(UBikeRider::StaticClass(),false);
    Visual->InitializeAnimScriptInstance(false);
    Visual->SetDisablePostProcessBlueprint(false);
    Visual->AddTickPrerequisiteActor(this);
    bRigActive=true;
    Stage=EStage::Mounting;
    MountView=SupportSide;
    PlantPhase=1;
    bSettingDown=true;
    ChooseFoot(SupportSide);
    Follow();
}

void ADistrictBikes::BeginExit()
{
    if(!FindEdge(SupportSide))
    {
        Stage=EStage::Riding;
        BlockedUntil=GetWorld()->GetTimeSeconds()+2.;
        UE_LOG(LogTrail,Display,TEXT("No safe landing beside bike"));
        return;
    }
    BlockedUntil=0;
    Stage=EStage::Dismounting;
    Transfer.Time=1;
    WalkLook=FRotator(-9,Heading-SupportSide*48.,0);
}

void ADistrictBikes::MoveAcross(float Dt)
{
    const bool Boarding=Stage==EStage::Mounting;
    Transfer.Time=FMath::Clamp(Transfer.Time+(Boarding?1.:-1.)*Dt/1.82,0.,1.);
    Follow();
    if(Boarding && Transfer.Time>=1.)
    {
        Stage=EStage::Riding;
        RideHelpUntil=GetWorld()->GetTimeSeconds()+7.5;
        UE_LOG(LogTrail,Display,TEXT("Mounted bike %d with %s on side %d"),MountIndex+1,*Body->GetName(),SupportSide);
    }
    else if(!Boarding && Transfer.Time<=0.)Stop();
}

FCollisionQueryParams ADistrictBikes::TraceParams() const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BikeContact),false,this);
    if(Rider.IsValid())Query.AddIgnoredActor(Rider.Get());
    if(Body.IsValid())Query.AddIgnoredActor(Body->GetOwner());
    return Query;
}

bool ADistrictBikes::FitWheels(FVector& Base,const FVector& Direction,double& Pitch,const FCollisionQueryParams& Query) const
{
    using namespace Trail;
    double Height[2];
    for(int32 J=0;J<2;++J)
    {
        const double X=J?FrontX:RearX;
        FVector P=Base+Direction*X;
        P.Z+=X*FMath::Tan(FMath::DegreesToRadians(Pitch));
        FHitResult Hit;
        if(!GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,42),P-FVector(0,0,68),ECC_Pawn,Query)
           || Hit.ImpactNormal.Z<.70 || FMath::Abs(Hit.ImpactPoint.Z-P.Z)>25)return false;
        Height[J]=Hit.ImpactPoint.Z;
    }
    Base.Z=FMath::Lerp(Height[0],Height[1],-RearX/Wheelbase);
    Pitch=FMath::RadiansToDegrees(FMath::Atan2(Height[1]-Height[0],Wheelbase));
    return true;
}

bool ADistrictBikes::Advance(double Step)
{
    using namespace Trail;
    // Integrate the bicycle around its rear wheel. Test both tyre contacts
    // and sweep the rider plus each wheel before accepting the step.
    const double Delta=Step*FMath::Tan(FMath::DegreesToRadians(Steering))/Wheelbase;
    const double Yaw=FRotator::NormalizeAxis(Heading+FMath::RadiansToDegrees(Delta));
    const FVector OldDir=FRotator(0,Heading,0).Vector(),Dir=FRotator(0,Yaw,0).Vector();
    FVector Next=Position+(OldDir+Dir)*(.5*Step)-(Dir-OldDir)*RearX;
    const auto Query=TraceParams();
    double NewSlope=Slope;
    if(!FitWheels(Next,Dir,NewSlope,Query))return false;
    if(FMath::Abs(Next.Z-Position.Z)>18)return false;
    auto Blocked=[&](FVector A,FVector B,double Rad,double Half)
    {
        return GetWorld()->SweepTestByChannel(A,B,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Rad,Half),Query);
    };
    if(Blocked(Position+FVector(0,0,104),Next+FVector(0,0,104),38,82))return false;
    for(int32 I=0;I<2;++I)
    {
        const double X=I?FrontX:RearX;
        FVector A=Position+OldDir*X,B=Next+Dir*X;
        A.Z+=X*FMath::Tan(FMath::DegreesToRadians(Slope))+49;
        B.Z+=X*FMath::Tan(FMath::DegreesToRadians(NewSlope))+49;
        if(Blocked(A,B,29,30))return false;
    }
    Position=Next;
    Heading=Yaw;
    Slope=NewSlope;
    return true;
}

void ADistrictBikes::Simulate(float Dt,float Drive,float Turn,float Lever)
{
    BrakePressure=Lever;
    const bool Brake=Lever>0;
    const double Fast=FMath::Clamp(FMath::Abs(Speed)/1100.,0.,1.);
    const double Limit=FMath::Lerp(34.,5.5,FMath::Sqrt(Fast));
    Steering=FMath::FInterpTo(Steering,Turn*Limit,Dt,9.);
    if(Brake || Drive>-.01)ReverseWait=0;
    else if(Speed<=1.)ReverseWait+=Dt;
    const double Target=Brake?0.:Drive<0?(ReverseWait>.38?Drive*180.:0.):Drive*1100.;
    const bool Slowing=Speed*Drive<0 || Brake;
    // Take up the cable gently before the pads bite. Full travel (or
    // keyboard) preserves the old stopping distance and dismount timing.
    const double Accel=Brake?85.+555.*Lever:Slowing?640.:FMath::Abs(Drive)<.01?85.:Speed<0?215.:FMath::Clamp(354.-Slope*8,130.,465.);
    Speed=FMath::FInterpConstantTo(Speed,Target,Dt,Accel);
    const double Step=Speed*Dt;
    if(FMath::Abs(Step)>.001 && !Advance(Step))Speed=0;
    const double Centripetal=Speed*Speed*FMath::Tan(FMath::DegreesToRadians(Steering))/Trail::Wheelbase;
    Lean=FMath::FInterpTo(Lean,FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan(Centripetal/980.)),-21.,21.),Dt,6.);
    auto& Bike=Bikes[MountIndex];
    const bool Power=!Brake && Speed*Drive>0;
    Effort=FMath::FInterpTo(Effort,Power?1.:0.,Dt,9.);
    // The freewheel lets the tyres keep rolling when the rider coasts.
    Bike.Wheel=FMath::Fmod(Bike.Wheel+Speed*Dt/Trail::Radius,2*PI);
    if(Power)Bike.Crank=FMath::Fmod(Bike.Crank+Speed*Dt/(52.+Fast*58.),2*PI);

    // Begin to unclip during the last part of braking. Only transfer weight
    // fully once stopped. Hysteresis keeps the chosen leg stable on short taps.
    bSettingDown=!Power && FMath::Abs(Speed)<(PlantPhase>0?60.:42.);
    if(bSettingDown && PlantPhase==0)ChooseFoot();
    const double Rest=FMath::Abs(Speed)<1.?1.:.52;
    PlantPhase=FMath::FInterpConstantTo(PlantPhase,bSettingDown?Rest:0.,Dt,bSettingDown?2.45:2.65);
}

void ADistrictBikes::ChooseFoot(int32 RequiredSide)
{
    const FRotator Facing(0,Heading,0);
    const auto Query=TraceParams();
    const double Phase=Bikes[MountIndex].Crank;
    double Best=-DBL_MAX;
    for(const int32 Side:{-1,1})
    {
        if(RequiredSide && Side!=RequiredSide)continue;
        const FVector P=Position+Facing.RotateVector({5.,Side*32.,0.});
        FHitResult Hit;
        const bool Valid=GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,26),P-FVector(0,0,38),ECC_Pawn,Query)
            && Hit.ImpactNormal.Z>.74 && FMath::Abs(Hit.ImpactPoint.Z-P.Z)<22.;
        // Favour the higher side on a camber. On level terrain leave the
        // forward pedal under the other foot, ready for the first downstroke.
        const double Score=(Valid?Hit.ImpactPoint.Z-P.Z:-100.)+Side*(2.*FMath::Sin(Phase)-3.*FMath::Cos(Phase));
        if(Score<=Best)continue;
        Best=Score;
        SupportSide=Side;
        PlantPoint=Valid?Hit.ImpactPoint:P;
        PlantNormal=Valid?Hit.ImpactNormal:FVector::UpVector;
    }
}

void ADistrictBikes::Follow()
{
    auto& Bike=Bikes[MountIndex];
    const double Weight=PlantWeight();
    const double T=Transfer.Time;
    const double TakeWeight=FMath::SmoothStep(.13,.5,T);
    const FRotator Rotation(Slope,Heading,FMath::Lerp(Lean,SupportSide*5.5,Weight*TakeWeight));
    Bike.Stand->SetVisibility(T<.31);
    Bike.Frame->SetWorldLocationAndRotation(Position,Rotation);
    Place(Bike,Steering);
    const FTransform Mounted(FRotator(0,Heading,0),Position+FVector(0,0,99));
    FTransform Capsule=Mounted;
    FRotator Look(0,Heading+OrbitYaw,0);
    if(T<1.)
    {
        const double Step=.4*FMath::SmoothStep(0.,.31,T)+.6*FMath::SmoothStep(.31,.91,T);
        Capsule.Blend(EdgePose,Mounted,Step);
        // Give locomotion time to face the landing before it regains control.
        if(Stage==EStage::Dismounting)
            Capsule.SetRotation(FQuat::Slerp(EdgePose.GetRotation(),Mounted.GetRotation(),FMath::SmoothStep(.38,.93,T)));
        Look=FMath::Lerp(WalkLook,Look,FMath::SmoothStep(.05,.81,T));
        const auto& Frame=Bike.Frame->GetComponentTransform();
        Transfer.CapsuleInFrame=EdgePose.GetRelativeTransform(Frame);
        Transfer.Outside.Point=Frame.InverseTransformPosition(OutsidePoint);
        Transfer.Outside.Normal=Frame.InverseTransformVectorNoScale(OutsideNormal);
    }
    Rider->SetActorLocationAndRotation(Capsule.GetLocation(),Capsule.GetRotation(),false,nullptr,ETeleportType::None);
    Controller->SetControlRotation(Look);
    Body->SetWorldLocationAndRotation(Position,Rotation.Quaternion()*UBikeRider::MeshBasis());
    if(auto* Rig=Cast<UBikeRider>(Body->GetPostProcessInstance()))
    {
        if(Stage==EStage::Dismounting && T<.31)
        {
            FTransform Relative=OriginalOffset;
            if(auto* Parent=Body->GetAttachParent())
                Relative*=Parent->GetSocketTransform(Body->GetAttachSocketName());
            Rig->Landing(Transfer,Relative.GetRelativeTransform(Rider->GetActorTransform()));
        }
        FBikeFooting Footing;
        Footing.Side=SupportSide;
        Footing.Weight=Weight;
        if(Weight>0)
        {
            // Track the surface while braking. On push-off ease away from the
            // last footprint as the shoe clears the ground and picks up speed.
            const FTransform Level(FRotator(0,Heading,0),Position);
            const FVector Candidate=Level.TransformPosition({5.,SupportSide*32.,0.});
            if(bSettingDown && FMath::Abs(Speed)>1.)
            {
                FHitResult Hit;
                if(GetWorld()->LineTraceSingleByChannel(Hit,Candidate+FVector(0,0,24),Candidate-FVector(0,0,36),ECC_Pawn,TraceParams())
                    && Hit.ImpactNormal.Z>.74 && FMath::Abs(Hit.ImpactPoint.Z-Position.Z)<22.)
                {
                    PlantPoint=Hit.ImpactPoint;
                    PlantNormal=Hit.ImpactNormal;
                }
            }
            const auto& Frame=Bike.Frame->GetComponentTransform();
            const FVector Projected=FVector::PointPlaneProject(Candidate,PlantPoint,PlantNormal);
            const FVector Contact=bSettingDown?PlantPoint:FMath::Lerp(Projected,PlantPoint,Weight);
            Footing.Point=Frame.InverseTransformPosition(Contact);
            Footing.Normal=Frame.InverseTransformVectorNoScale(PlantNormal);
        }
        Rig->Pose(Bike.Crank,Steering,Bike.SaddleLift,Effort,Footing,Transfer);
    }
}

void ADistrictBikes::Tick(float Seconds)
{
    Super::Tick(Seconds);
    if(!Riding())return;
    if(!Rider.IsValid() || !Body.IsValid() || !Controller.IsValid() || Controller->GetPawn()!=Rider.Get()){Stop();return;}
    const float Dt=FMath::Min(Seconds,.12f);
    if(Stage==EStage::Approach){Approach(Dt);return;}
    if(Stage==EStage::Mounting || Stage==EStage::Dismounting){MoveAcross(Dt);return;}
    const auto* Input=Cast<UEnhancedPlayerInput>(Controller->PlayerInput);
    if(!Input){Stop();return;}
    const auto Value=[&](Trail::EAxis Axis){return Input->GetActionValue(Axes[Axis]).Get<float>();};
    const double StickX=Trail::Stick(Value(Trail::StickX));
    const double StickY=Trail::Stick(Value(Trail::StickY));
    const double Right=Trail::Stick(Value(Trail::LookX)),Up=Trail::Stick(Value(Trail::LookY));
    const double Gas=Trail::Stick(Value(Trail::Throttle));
    if(StickX || StickY || Right || Up || Gas || Value(Trail::Lever)>.12)bController=true;
    const float Drive=FMath::Clamp(Value(Trail::Pedal)-Value(Trail::Back)+StickY+Gas,-1.,1.);
    const float Turn=FMath::Clamp(Value(Trail::Right)-Value(Trail::Left)+StickX,-1.,1.);
    const float Lever=Value(Trail::Brake)>.1?1.f:FMath::Clamp((Value(Trail::Lever)-.1f)/.9f,0.f,1.f);
    float MX=0,MY=0;
    Controller->GetInputMouseDelta(MX,MY);
    if(MX || MY || Right || Up)
    {
        OrbitYaw=FRotator::NormalizeAxis(OrbitYaw+MX*.21+Right*127*Seconds);
        OrbitPitch=FMath::Clamp(OrbitPitch+MY*.17+Up*75*Seconds,-36.,21.);
        OrbitDelay=1.5;
    }
    else if((OrbitDelay-=Seconds)<0 && FMath::Abs(Speed)>50)
    {
        OrbitYaw=FMath::FInterpTo(OrbitYaw,0.,Seconds,3.);
        OrbitPitch=FMath::FInterpTo(OrbitPitch,0.,Seconds,3.);
    }
    const bool Leaving=Stage==EStage::Braking;
    const int32 Count=FMath::Max(1,FMath::CeilToInt32(Dt*90));
    for(int32 I=0;I<Count;++I)Simulate(Dt/Count,Leaving?0:Drive,Leaving?0:Turn,Leaving?1.f:Lever);
    // Hold the view on the boarding side while stationary. Once moving,
    // ease into the chase view independently of any manual camera orbit.
    if(FMath::Abs(Speed)>1. || FMath::Abs(MountView)<1.)
        MountView=FMath::FInterpTo(MountView,0.,Dt,2.6);
    if(Leaving && Speed==0 && PlantPhase==1. && FMath::Abs(Steering)<.4)
    {
        Steering=Lean=Effort=0;
        BeginExit();
    }
    Follow();
}

bool ADistrictBikes::RideView(FMinimalViewInfo& View,bool FirstPerson) const
{
    if(!bRigActive)return false;
    const FMinimalViewInfo Walk=View;
    const double T=Transfer.Time;
    const auto& Bike=Bikes[MountIndex];
    const auto& Frame=Bike.Frame->GetComponentTransform();
    if(FirstPerson)
    {
        // Straightening the torso raises the sight line. Follow it so the
        // lower edge of the view stays ahead of the collar and elbows.
        View.PerspectiveNearClipPlane=21.f;
        const double Rise=1.-FMath::Square(1.-PlantWeight());
        View.Location=Frame.TransformPosition(FVector(14.-Rise*3.5,0,152+Bike.SaddleLift));
        View.Rotation=FRotator(Slope*.72-21.+Rise*8.+OrbitPitch,Heading+FMath::Clamp(OrbitYaw,-96.,96.),Lean*.55);
        View.FOV=View.DesiredFOV=115.f;
        if(T<1.)
        {
            const double Across=FMath::SmoothStep(.09,.36,T)*(1.-FMath::SmoothStep(.72,1.,T));
            const FVector Head=Frame.TransformPosition({30.,SupportSide*8.,147.+Bike.SaddleLift});
            View.Location=FMath::Lerp(View.Location,Head,Across);
            View.Rotation.Pitch-=20.*Across;
        }
    }
    else
    {
        const FVector Center=Position+FVector(0,0,103);
        const double Rest=FMath::Abs(MountView);
        const double Yaw=Heading+OrbitYaw-14.*(1.-Rest)-MountView*50.;
        View.Rotation=FRotator(-11+OrbitPitch+.3*Slope,Yaw,0);
        if(T<1.)
        {
            // A three-quarter view exposes the reach, planted leg and swing.
            const double Show=1.-FMath::SmoothStep(.57,1.,T);
            View.Rotation=FMath::Lerp(View.Rotation,FRotator(-10,Heading-SupportSide*63.,0),Show);
        }
        // Frame the gesture closer than the normal following distance.
        const double Distance=FMath::Lerp(310.,415.-70.*Rest,FMath::SmoothStep(.57,1.,T));
        const FVector Desired=Center-View.Rotation.Vector()*(Distance+FMath::Abs(Speed)*.038);
        FHitResult Hit;
        View.Location=GetWorld()->SweepSingleByChannel(Hit,Center,Desired,FQuat::Identity,ECC_Camera,
            FCollisionShape::MakeSphere(13),TraceParams()) && !Hit.bStartPenetrating ? Hit.Location : Desired;
        View.FOV=View.DesiredFOV=79.f;
    }
    if(T<.34)
    {
        const double Alpha=FMath::SmoothStep(0.,.34,T);
        View.Location=FMath::Lerp(Walk.Location,View.Location,Alpha);
        View.Rotation=FMath::Lerp(Walk.Rotation,View.Rotation,Alpha);
        View.FOV=View.DesiredFOV=FMath::Lerp(Walk.FOV,View.FOV,Alpha);
    }
    return true;
}

void ADistrictBikes::Stop()
{
    if(!Riding())return;
    auto& Bike=Bikes[MountIndex];
    SetActorTickEnabled(false);
    Bike.Frame->SetWorldRotation(FRotator(Slope,Heading,0));
    Bike.Stand->SetVisibility(true);
    Place(Bike,0);
    if(Rider.IsValid() && bRigActive)Rider->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    if(Body.IsValid() && bRigActive)
    {
        Body->RemoveTickPrerequisiteActor(this);
        Body->SetAbsolute(bAbsolutePosition,bAbsoluteRotation,Body->IsUsingAbsoluteScale());
        Body->SetRelativeTransform(OriginalOffset);
        Body->SetOverridePostProcessAnimBP(OriginalPostProcess,false);
        Body->InitializeAnimScriptInstance(false);
        Body->SetDisablePostProcessBlueprint(bPostDisabled);
    }
    if(Controller.IsValid())
    {
        RemoveTickPrerequisiteActor(Controller.Get());
        if(auto* Input=Trail::Mapping(Controller.Get()))Input->RemoveMappingContext(RidingContext);
        Controller->FlushPressedKeys();
        Controller->SetIgnoreLookInput(false);
        Controller->SetIgnoreMoveInput(false);
    }
    UE_LOG(LogTrail,Display,TEXT("Parked bike %d at %s"),MountIndex+1,*Position.ToString());
    Stage=EStage::Walking;
    Transfer=FBikeTransfer();
    bRigActive=false;
    MountIndex=INDEX_NONE;
    Body.Reset();
    Rider.Reset();
    Controller.Reset();
    OriginalPostProcess=nullptr;
}

void ADistrictBikes::Travel(int32 StopNumber)
{
    Stop();
    // Return a displaced bike when fast travelling back to its home stop.
    for(auto& Bike:Bikes)
    {
        if(Bike.HomeStop==StopNumber && Bike.Frame.IsValid())Bike.Frame->SetWorldTransform(Bike.Dock);
    }
}
