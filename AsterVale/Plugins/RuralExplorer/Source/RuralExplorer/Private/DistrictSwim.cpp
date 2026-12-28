#include "DistrictSwim.h"
#include "ValeWater.h"
#include "Camera/CameraTypes.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedPlayerInput.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundWave.h"

namespace Swimming
{
    enum EAxis { Forward,Back,Left,Right,Dive,Rise,Quick,QuickR,StickX,StickY,Down,Up,Fast };
    UEnhancedInputLocalPlayerSubsystem* Mapping(APlayerController* PC)
    {
        return ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer());
    }
    double Stick(float V){return FMath::Sign(V)*FMath::Clamp((FMath::Abs(V)-.14)/.86,0.,1.);}
}

ADistrictSwim::ADistrictSwim()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Swimmer")));
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PrePhysics;
}

void ADistrictSwim::BeginPlay()
{
    Super::BeginPlay();
    bAuditWater=FParse::Param(FCommandLine::Get(),TEXT("ValeWaterAudit"));
    Context=NewObject<UInputMappingContext>(this);
    for(const FKey& Key:{EKeys::W,EKeys::S,EKeys::A,EKeys::D,EKeys::C,EKeys::SpaceBar,
        EKeys::LeftShift,EKeys::RightShift,EKeys::Gamepad_LeftX,EKeys::Gamepad_LeftY,
        EKeys::Gamepad_LeftTriggerAxis,EKeys::Gamepad_RightTriggerAxis,EKeys::Gamepad_LeftShoulder})
    {
        auto* Action=NewObject<UInputAction>(this);
        Action->ValueType=EInputActionValueType::Axis1D;
        Context->MapKey(Action,Key);
        Axes.Add(Action);
    }
    auto MakeMesh=[&](const TCHAR* Material)
    {
        auto* Mesh=NewObject<UProceduralMeshComponent>(this);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);
        Mesh->RegisterComponent();
        Mesh->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,Material));
        return Mesh;
    };
    Wake=MakeMesh(TEXT("/Game/Vale/Water/Swim/M_WaterDroplets.M_WaterDroplets"));
    Shoal=MakeMesh(TEXT("/Game/Vale/Water/Swim/M_SilverBream.M_SilverBream"));
    Sound=NewObject<UAudioComponent>(this);
    Sound->bAutoActivate=false;
    Sound->bAllowSpatialization=false;
    Sound->bStopWhenOwnerDestroyed=true;
    Sound->SetSound(LoadObject<USoundWave>(nullptr,TEXT("/Game/Vale/Water/Swim/S_Undercurrent.S_Undercurrent")));
    Sound->SetPitchMultiplier(.6f);
    Sound->SetLowPassFilterEnabled(true);
    Sound->SetLowPassFilterFrequency(570.f);
    Sound->RegisterComponent();
}

void ADistrictSwim::Watch(APlayerController* OwnerPC,USkeletalMeshComponent* Visual,bool Riding)
{
    auto* NewPlayer=Cast<ACharacter>(OwnerPC->GetPawn());
    if(NewPlayer!=Player.Get() || Body.Get()!=Visual || Riding)
    {
        if(Floating)Stop();
        Player=NewPlayer;
        Body=Visual;
    }
    if(Controller.Get()!=OwnerPC)
    {
        if(Controller.IsValid())RemoveTickPrerequisiteActor(Controller.Get());
        Controller=OwnerPC;
        AddTickPrerequisiteActor(OwnerPC);
    }
    Unavailable=Riding;
}

FCollisionQueryParams ADistrictSwim::Trace() const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(Swimmer),false,Player.Get());
    if(Body.IsValid())Q.AddIgnoredActor(Body->GetOwner());
    return Q;
}

double ADistrictSwim::Floor(FVector Point,double Stage) const
{
    // A diver can pass beneath the submerged arches. Starting at the
    // surface there would mistake the bridge deck overhead for the bed.
    FHitResult Hit;
    Point.Z=(Floating && Point.Z<Stage-95.) ? Point.Z+12. : Stage+39.;
    return GetWorld()->LineTraceSingleByChannel(Hit,Point,Point-FVector(0,0,2400),ECC_Pawn,Trace())?
        Hit.ImpactPoint.Z:Stage-1600;
}

void ADistrictSwim::Enter(const FWaterField& Field)
{
    auto* PC=Controller.Get();
    auto* Mapping=Swimming::Mapping(PC);
    if(!Mapping || !Body->GetSkeletalMeshAsset())return;
    Walk=Body->GetBoneSpaceTransforms();
    if(Walk.IsEmpty())return;
    auto* Move=Player->GetCharacterMovement();
    Speed=Move->Velocity.GetClampedToMaxSize(380.);
    Speed.Z=FMath::Clamp(Speed.Z,-280.,40.);
    Player->StopJumping();
    Player->UnCrouch();
    if(Player->bIsCrouched)Move->UnCrouch();
    Move->StopMovementImmediately();
    Move->DisableMovement();
    Player->ConsumeMovementInputVector();
    PC->SetIgnoreMoveInput(true);
    FModifyContextOptions Options;
    Options.bIgnoreAllPressedKeysUntilRelease=false;
    Mapping->AddMappingContext(Context,110,Options);
    auto* Capsule=Player->GetCapsuleComponent();
    Standing=Capsule->GetUnscaledCapsuleHalfHeight();
    Capsule->SetCapsuleHalfHeight(51.f);
    Offset=Body->GetRelativeTransform();
    Previous=Body->OverridePostProcessAnimBP;
    AbsolutePosition=Body->IsUsingAbsoluteLocation();
    AbsoluteRotation=Body->IsUsingAbsoluteRotation();
    NoPost=Body->GetDisablePostProcessBlueprint();
    Body->SetAbsolute(true,true,Body->IsUsingAbsoluteScale());
    Body->SetOverridePostProcessAnimBP(UBikeRider::StaticClass(),false);
    Body->InitializeAnimScriptInstance(false);
    Body->SetDisablePostProcessBlueprint(false);
    Body->ForceClothNextUpdateTeleportAndReset();
    Body->AddTickPrerequisiteActor(this);
    Heading=Player->GetActorRotation().Yaw;
    Pose=FStroke();
    Floating=true;
    Subsurface=false;
    Level=Field.Surface;
    WaterInteraction.Reset();
    for (AValeWaterInteractions* Manager : TActorRange<AValeWaterInteractions>(GetWorld()))
    {
        if (Manager->Covers(Player->GetActorLocation()))
        {
            WaterInteraction=Manager;
            break;
        }
    }
    School=FVector::ZeroVector;
    Age=Depth=SprayTime=0;
    bUnderwaterSound=false;
    NextAudit=.5;
    if(bAuditWater)
        UE_LOG(LogTemp,Display,TEXT("ValeWater swim enter stage_cm=%.1f flow_cm_s=%.1f position=%s"),
            Level,Field.Current.Size(),*Player->GetActorLocation().ToString());
    Sound->SetVolumeMultiplier(.035f);
    Sound->FadeIn(.18f);
    Follow();
}

void ADistrictSwim::Stop()
{
    if(!Floating)return;
    if(bAuditWater)
        UE_LOG(LogTemp,Display,TEXT("ValeWater swim exit duration=%.2f depth_cm=%.1f"),Age,Depth);
    Floating=false;
    Subsurface=false;
    if(Body.IsValid())
    {
        Body->RemoveTickPrerequisiteActor(this);
        Body->SetAbsolute(AbsolutePosition,AbsoluteRotation,Body->IsUsingAbsoluteScale());
        Body->SetRelativeTransform(Offset);
        Body->SetOverridePostProcessAnimBP(Previous,false);
        Body->InitializeAnimScriptInstance(false);
        Body->SetDisablePostProcessBlueprint(NoPost);
        Body->ForceClothNextUpdateTeleportAndReset();
    }
    if(Player.IsValid())
    {
        LastWater=Player->GetActorLocation();
        auto* Capsule=Player->GetCapsuleComponent();
        Capsule->SetCapsuleHalfHeight(Standing);
        Player->StopJumping();
        Player->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    }
    if(Controller.IsValid())
    {
        if(auto* Input=Swimming::Mapping(Controller.Get()))Input->RemoveMappingContext(Context);
        Controller->SetIgnoreMoveInput(false);
    }
    Previous=nullptr;
    Walk.Reset();
    Drops.Reset();
    Wake->ClearAllMeshSections();
    Shoal->ClearAllMeshSections();
    Sound->FadeOut(.18f,0.f);
    WaterInteraction.Reset();
    EntryDelay=.38;
    Depth=0;
    Drift=Speed=FVector::ZeroVector;
}

bool ADistrictSwim::Advance(double Dt,FVector Aim,double Vertical,bool Quick)
{
    const FVector P=Player->GetActorLocation();
    const auto F=ValeWater::At(GetWorld(),P);
    const double Stage=F.Wet?F.Level:Level;
    const double Bed=Floor(P,Stage);
    const double Water=Stage-Bed;
    if(!F.Wet || (Water<101 && P.Z<Bed+155))
    {
        if(F.Wet || FMath::Abs(P.Z-Bed)<157.)
        {
            // Recover the standing capsule before handing ground contact back to CMC.
            FVector Landing=P;
            Landing.Z=Bed+Standing+8;
            if(!GetWorld()->OverlapBlockingTestByChannel(Landing,FQuat::Identity,ECC_Pawn,
                FCollisionShape::MakeCapsule(Player->GetCapsuleComponent()->GetScaledCapsuleRadius()-.8,Standing-1.),Trace()))
            {
                const FVector ExitSpeed=Speed.GetSafeNormal2D()*FMath::Min(170.,Speed.Size2D());
                Player->SetActorLocation(Landing,false,nullptr,ETeleportType::TeleportPhysics);
                Stop();
                auto* Move=Player->GetCharacterMovement();
                Move->SetMovementMode(MOVE_Walking);
                Move->Velocity=ExitSpeed;
                return false;
            }
        }
        if(!F.Wet){Stop();return false;}
    }
    Age+=Dt;
    const double Run=Aim.Size2D();
    const double Below=F.Surface-P.Z;
    if(Vertical<-.12 && Water>138)Subsurface=true;
    if((Vertical>.12 && Below<84) || (Below<60 && Vertical>=0) || Water<131)Subsurface=false;
    Pose.Immersion=FMath::FInterpTo(Pose.Immersion,Subsurface?1.:0.,Dt,3.8);
    const double Deep=FMath::SmoothStep(101.,157.,Water);
    const double Active=FMath::Max(Run,FMath::Abs(Vertical)*Pose.Immersion);
    Pose.Effort=FMath::FInterpTo(Pose.Effort,Active*Deep,Dt,Deep<.97?9.:3.3);
    Pose.Blend=FMath::SmoothStep(0.,.48,Age);
    Pose.Cycle=FMath::Fmod(Pose.Cycle+Dt*(.47+Pose.Effort*(Quick?.41:.16)),1.);
    const double Phase=2*PI*Pose.Cycle;
    const double Glide=.5-.5*cos(Phase);
    const double Pulse=FMath::Lerp(.58+.7*Glide+.42*FMath::Square(sin(Phase)),.99-.14*cos(4*Phase),Pose.Immersion);
    const double TargetYaw=Run>.08?Aim.Rotation().Yaw:Heading;
    const double Diff=FMath::FindDeltaAngleDegrees(Heading,TargetYaw);
    Heading=FRotator::NormalizeAxis(Heading+FMath::Clamp(Diff*Dt*6.,-Dt*207.,Dt*207.));
    Pose.Turn=FMath::FInterpTo(Pose.Turn,FMath::Clamp(Diff/68.,-1.,1.),Dt,5.);
    const FVector Direction=FRotator(0,Heading,0).Vector();
    const double BedDrag=.42+.58*FMath::SmoothStep(43.,161.,P.Z-Bed);
    // Most of a swimmer's body is below the thin turbulent layer. Keep its
    // contribution small and fade it entirely on a deep dive.
    const auto* Interaction=WaterInteraction.Get();
    const FVector Transport=Interaction?FMath::Lerp(F.Current,Interaction->SurfaceCurrent(P,F),.48):F.Current;
    Drift=Transport*BedDrag;
    FVector Relative=Speed-Drift;
    Relative.Z=0;
    // Thrust acts on the body heading, drag on velocity relative to the moving
    // water. Broadside drag damps sideways slip faster than forward glide.
    const FVector Side=Relative-Direction*Relative.Dot(Direction);
    const double Pace=Quick?216.:143.;
    const double Power=(.86+.0068*Pace)*Pace*Run*Pulse;
    const FVector Acceleration=Direction*Power-(.86+.0068*Relative.Size())*Relative-1.6*Side;
    Speed.X+=Acceleration.X*Dt;
    Speed.Y+=Acceleration.Y*Dt;
    const double Chest=FMath::Lerp(61.,30.,Pose.Effort)-6.*Glide*Pose.Effort;
    const double Equilibrium=FMath::Lerp(Bed+Standing,F.Surface-Chest+2.6*sin(Phase),Deep);
    // A critically damped buoyant float follows the swell. A dive breaks
    // surface tension and trades the spring for fin thrust and a slow rise.
    if(P.Z>F.Surface+19 && F.Grade>.65)
        Speed.Z=FMath::Max(-1450.,Speed.Z-980.*Dt);
    else if(Subsurface)
    {
        const double Desired=Vertical*(Quick?189.:143.)+10.+FMath::Max(-260.,Drift.Z);
        Speed.Z+=(Desired-Speed.Z)*Dt*3.1;
    }
    else
    {
        const double TargetZ=FMath::Clamp(-FVector::DotProduct(Speed,F.Downstream)*F.Grade,-430.,240.);
        Speed.Z+=FMath::Clamp(31.*(Equilibrium-P.Z)+9.4*(TargetZ-Speed.Z),-1010.,1080.)*Dt;
    }
    const double Tilt=FMath::RadiansToDegrees(atan2(Speed.Z,FMath::Max(64.,Speed.Size2D())));
    Pose.Pitch=FMath::FInterpTo(Pose.Pitch,FMath::Clamp(Tilt,-57.,56.),Dt,3.7);
    FVector Delta=Speed*Dt;
    const double Reach=59.+FMath::Max(0.,-Pose.Pitch)*Pose.Immersion*1.03;
    Delta.Z=FMath::Max(Delta.Z,FMath::Min(85.*Dt,Bed+Reach-P.Z));
    if(Delta.Z>Speed.Z*Dt && Speed.Z<0.)Speed.Z=Delta.Z/Dt;
    FHitResult Hit;
    Player->SetActorLocationAndRotation(P+Delta,FRotator(0,Heading,0),true,&Hit,ETeleportType::None);
    if(Hit.bBlockingHit)
    {
        Speed=FVector::VectorPlaneProject(Speed,Hit.Normal);
        const FVector Slide=FVector::VectorPlaneProject(Delta,Hit.Normal)*(1.-Hit.Time);
        Player->AddActorWorldOffset(Slide,true);
    }
    Level=F.Surface;
    Depth=FMath::Max(0.,F.Surface-Player->GetActorLocation().Z-Chest);
    return true;
}

void ADistrictSwim::Follow()
{
    Body->SetWorldLocationAndRotation(Player->GetActorLocation()-FVector(0,0,94),
        FRotator(0,Heading,0).Quaternion()*UBikeRider::MeshBasis());
    if(auto* Rig=Cast<UBikeRider>(Body->GetPostProcessInstance()))Rig->Swim(Pose,Walk);
}

void ADistrictSwim::Tick(float Seconds)
{
    Super::Tick(Seconds);
    if(!Player.IsValid() || !Body.IsValid() || !Controller.IsValid() || Unavailable)
    {
        Stop();return;
    }
    const double Dt=FMath::Min(Seconds,.12f);
    EntryDelay-=Dt;
    const FVector P=Player->GetActorLocation();
    if(!Floating)
    {
        const FWaterField F=ValeWater::At(GetWorld(),P);
        const double Feet=P.Z-Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        AtShore=F.Wet && Feet<F.Level+32 && Feet>F.Level-123;
        if(!F.Wet || Feet>F.Level-121 || EntryDelay>0)return;
        Enter(F);
        if(!Floating)return;
    }
    const auto* Input=Cast<UEnhancedPlayerInput>(Controller->PlayerInput);
    if(!Input)return;
    auto Value=[&](Swimming::EAxis Axis){return Input->GetActionValue(Axes[Axis]).Get<float>();};
    using namespace Swimming;
    const double X=Value(Swimming::Forward)-Value(Back)+Stick(Value(StickY));
    const double Y=Value(Right)-Value(Left)+Stick(Value(StickX));
    const double Climb=FMath::Clamp(Value(Rise)-Value(Dive)+Value(Up)-Value(Down),-1.f,1.f);
    if(Value(Down)+Value(Up)+FMath::Abs(Value(StickY))+FMath::Abs(Value(StickX))>.2)UsingPad=true;
    if(Value(Swimming::Forward)+Value(Rise)+Value(Dive)+Value(Left)+Value(Right)+Value(Back)>.2)UsingPad=false;
    const FVector Aim=FRotator(0,Controller->GetControlRotation().Yaw,0).RotateVector(FVector(X,Y,0)).GetClampedToMaxSize(1.);
    const int Count=FMath::Max(1,FMath::CeilToInt(Dt*100));
    const bool Sprint=Value(Quick)+Value(QuickR)+Value(Fast)>.2;
    const double PreviousCycle=Pose.Cycle;
    for(int I=0;I<Count;++I)if(!Advance(Dt/Count,Aim,Climb,Sprint))return;
    Follow();
    Disturb(Dt);
    Fish(Dt);
    WaterSound(PreviousCycle);
    if(bAuditWater && Age>=NextAudit)
    {
        const auto* FishMesh=Shoal->GetProcMeshSection(0);
        UE_LOG(LogTemp,Display,TEXT("ValeWater swim time=%.2f diving=%d depth_cm=%.1f fish_vertices=%d flow_cm_s=%.1f position=%s"),
            Age,Subsurface,Depth,FishMesh?FishMesh->ProcVertexBuffer.Num():0,Drift.Size(),*Player->GetActorLocation().ToString());
        NextAudit+=1.;
    }
}

bool ADistrictSwim::Framing() const
{
    return Floating || (EntryDelay>0 && Player.IsValid() &&
        FVector::DistSquared(LastWater,Player->GetActorLocation())<FMath::Square(320.));
}

void ADistrictSwim::WaterView(FMinimalViewInfo& View,bool First) const
{
    if(!Body.IsValid() || !Player.IsValid() || !Controller.IsValid())return;
    const FVector P=Player->GetActorLocation();
    FRotator Rot=Controller->GetControlRotation().GetNormalized();
    Rot.Pitch=FMath::Clamp(Rot.Pitch,-80.,76.);
    Rot.Roll=0;
    FVector Eye;
    const double Immersed=FMath::SmoothStep(20.,95.,Depth);
    if(First)
    {
        const FVector Neck=Body->GetSocketLocation(TEXT("neck_01"));
        Eye=Neck+FRotator(0,Heading,0).Vector()*8+FVector(0,0,23.);
        Eye.Z=FMath::Lerp(Level+16.+sin(2*PI*Pose.Cycle)*2.,Eye.Z,Immersed);
        View.PerspectiveNearClipPlane=3;
    }
    else
    {
        const FVector Up=FVector::UpVector;
        const FVector Center=P+Up*FMath::Lerp(51.,7.,Immersed);
        Rot.Pitch=FMath::Clamp(Rot.Pitch-11.*(1.-Immersed),-78.,60.);
        const FVector Side=FRotationMatrix(Rot).GetScaledAxis(EAxis::Y);
        Eye=Center-Rot.Vector()*FMath::Lerp(313.,290.,Immersed)+Side*(39.+36.*Immersed);
        const FWaterField Edge=ValeWater::At(GetWorld(),Eye);
        const double Surface=Edge.Wet?Edge.Surface:Level;
        if(Immersed<1.)Eye.Z=FMath::Lerp(FMath::Max(Eye.Z,Surface+43.),Eye.Z,Immersed);
        if(Immersed>.6)Eye.Z=FMath::Lerp(Eye.Z,FMath::Min(Surface-19.,Eye.Z),Immersed);
        FHitResult Hit;
        if(GetWorld()->SweepSingleByChannel(Hit,Center,Eye,FQuat::Identity,ECC_Camera,
            FCollisionShape::MakeSphere(13),Trace()) && !Hit.bStartPenetrating)Eye=Hit.Location;
    }
    const double Weight=Floating?Pose.Blend:FMath::SmoothStep(0.,.38,EntryDelay);
    View.Rotation=FQuat::Slerp(View.Rotation.Quaternion(),Rot.Quaternion(),Weight).Rotator();
    View.Location=FMath::Lerp(View.Location,Eye,Weight);
    View.FOV=View.DesiredFOV=FMath::Lerp(View.FOV,First?103.f:79.f,float(Weight));
    // Epic Water resolves the lens immersion from the final camera location.
    // Its per-body blendable is the only underwater post-process pass.
}

FText ADistrictSwim::Hint() const
{
    if(!Floating)return AtShore?FText::FromString(TEXT("Wade in to swim     /     C   Dive     Space   Surface")):FText::GetEmpty();
    const TCHAR* Keys=UsingPad?TEXT("LT   Dive     RT   Rise     LB   Fast"):TEXT("C   Dive     Space   Rise     Shift   Fast");
    const double Current=Drift.Size2D()/100.;
    if(Depth<35 && Current<.35 && Age>11)return FText::GetEmpty();
    const FString Readout=Depth>35?FString::Printf(TEXT("%.1f m deep"),Depth*.01):
        Current>.35?FString::Printf(TEXT("Drifting   %.1f m/s"),Current):FString(TEXT("Swim"));
    return FText::FromString(Age>9.?Readout:Readout+TEXT("    ·    ")+Keys);
}
