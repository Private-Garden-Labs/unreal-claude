#include "ValeSwifts.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Sound/SoundBase.h"
#include "ValeWildSound.h"
#include "ValeWorld.h"

namespace
{
constexpr float Tau=2.f*UE_PI;
constexpr auto WorldSpace=ESplineCoordinateSpace::World;
float WrapAlong(float Along,float Length)
{
    return Along-Length*FMath::FloorToFloat(Along/Length);
}
}

AValeFlyway::AValeFlyway()
{
    PrimaryActorTick.bCanEverTick=false;
    Guide=CreateDefaultSubobject<USplineComponent>(TEXT("Guide"));
    SetRootComponent(Guide);
    Guide->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Guide->SetCanEverAffectNavigation(false);
    Guide->SetClosedLoop(true);
    Guide->SetHiddenInGame(true);
    Guide->ReparamStepsPerSegment=32;
}

bool UValeSwifts::Foraging(const FValeState& State)
{
    // A northern breeding season, with early arrivals at spring blossom.
    const int32 Year=(State.Day-1+16)%112;
    return Year>=13 && Year<63 && State.Daylight>.185f &&
        State.TemperatureC>4.5f && State.Rain<.68f;
}

void UValeSwifts::Start(AValeWorld* InWorld)
{
    Owner=InWorld;
    for (TActorIterator<AValeFlyway> It(InWorld->GetWorld()); It; ++It)
    {
        if (It->Habitat.IsNone() || !It->Guide || !It->Guide->IsClosedLoop() ||
            It->Birds<1 || It->Birds>8 || It->Guide->GetNumberOfSplinePoints()<4) continue;
        const float Length=It->Guide->GetSplineLength();
        if (Length<It->Birds*840.f) continue;
        FBeat Loop;
        Loop.Actor=*It;
        Loop.Length=Length;
        Loops.Add(Loop);
    }
    if (Loops.IsEmpty()) return;
    Loops.Sort([](const FBeat& A,const FBeat& B){return A.Actor->Habitat.LexicalLess(B.Actor->Habitat);});
    USkeletalMesh* Swift=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Vale/Fauna/SK_Swift.SK_Swift"));
    if (!ensure(Swift)) { Loops.Reset(); return; }
    const auto& Rig=Swift->GetRefSkeleton();
    Rest=Rig.GetRawRefBonePose();
    const TCHAR* Parts[]={TEXT("keel"),TEXT("head"),TEXT("arm_r"),TEXT("wrist_r"),TEXT("prim_r"),
        TEXT("fork_r"),TEXT("arm_l"),TEXT("wrist_l"),TEXT("prim_l"),TEXT("fork_l")};
    for (int32 I=0;I<int32(UE_ARRAY_COUNT(Parts));++I)
    {
        Bones[I]=Rig.FindBoneIndex(Parts[I]);
        if (!ensure(Bones[I]>=0)) { Loops.Reset(); return; }
    }
    ValeWildSound::Load(Calls,TEXT("Swift"));
    for (FBeat& Loop:Loops)
    {
        const auto* A=Loop.Actor.Get();
        Loop.Sequence.Initialize(FCrc::StrCrc32(*A->Habitat.ToString())^InWorld->State().Seed^0x45A1);
        Loop.First=Flock.Num();
        Loop.Migration=Foraging(InWorld->State())?0.f:1.f;
        Loop.NextCall=Loop.Sequence.FRandRange(3.2f,9.3f);
        const float Start=WrapAlong(InWorld->State().Hour*784.f,Loop.Length);
        for (int32 K=0; K<A->Birds; ++K)
        {
            FBird B;
            auto* Skin=NewObject<UPoseableMeshComponent>(InWorld);
            Skin->SetMobility(EComponentMobility::Movable);
            Skin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Skin->SetGenerateOverlapEvents(false);
            Skin->SetCanEverAffectNavigation(false);
            Skin->SetSkinnedAssetAndUpdate(Swift);
            Skin->SetBoundsScale(1.37f);
            Skin->SetCullDistance(15200.f);
            Skin->SetWorldScale3D(FVector(Loop.Sequence.FRandRange(.952f,1.04f)));
            Skin->SetVisibility(false);
            Skin->RegisterComponent();
            Skin->SetComponentTickEnabled(false);
            B.Mesh=Skin;
            // Pairs draft for a few beats without occupying the same path.
            B.Distance=WrapAlong(Start+K/2*Loop.Length/float((A->Birds+1)/2)+K%2*604.f,Loop.Length);
            B.Speed=FMath::Clamp(A->Cruise,700.f,1460.f);
            B.Phase=Loop.Sequence.FRand();
            B.Tone=Loop.Sequence.FRandRange(0.f,Tau);
            B.Flap=Loop.Sequence.FRand();
            Flock.Add(B);
        }
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_WINGS routes %d birds %d bones %d daylight %.2f warmth %.2f"),
        Loops.Num(),Flock.Num(),Rest.Num(),InWorld->State().Daylight,InWorld->State().TemperatureC);
}

void UValeSwifts::Pose(FBird& A,float Pitch,float Turn,float Sweep,float Air)
{
    auto* Skin=A.Mesh.Get();
    if (!Skin || Skin->BoneSpaceTransforms.Num()!=Rest.Num()) return;
    auto& Local=Skin->BoneSpaceTransforms;
    FMemory::Memcpy(Local.GetData(),Rest.GetData(),Rest.Num()*sizeof(FTransform));
    auto Set=[&](int32 K,float P,float Yaw,float R)
    {
        Local[Bones[K]].SetRotation(FRotator(P,Yaw,R).Quaternion());
    };
    const float T=A.Flap*Tau;
    const float Flex=FMath::Sin(T);
    const float Back=FMath::Cos(T);
    const float Stroke=Flex*A.Beat;
    const float Lift=A.Beat*FMath::Max(0.f,Back);
    const float Full=FMath::Abs(Turn);
    Set(0,4.1f+1.6f*Lift+.58f*Air,.4f*Stroke,-.7f*Air);
    Set(1,-5.7f-.55f*Pitch,9.f*Turn+2.7f*FMath::Sin(Age*2.7f+A.Tone),-.81f*A.Bank);
    for (int32 I=0; I<2; ++I)
    {
        const float Sign=I?-1.f:1.f;
        const int32 Root=2+I*4;
        const float Inside=Turn*Sign;
        const float Inner=6.f+27.f*Stroke+1.51f*Air-1.6f*Inside;
        const float Wrist=-5.4f+12.6f*A.Beat*FMath::Sin(T-.54f)-6.3f*Lift;
        // Folding on recovery reduces the projected span. The primaries
        // trail the wrist. The outside wing extends on a tight turn.
        Set(Root,-6.8f*Back*A.Beat,Sign*(3.f+3.4f*Inside+4.1f*Lift),-Sign*Inner);
        Set(Root+1,3.8f*Stroke,Sign*(Sweep*6.f+7.6f*Lift+1.9f*Inside),-Sign*Wrist);
        Set(Root+2,-1.7f*Stroke,Sign*(4.4f*Lift+2.f*Sweep),
            -Sign*(A.Beat*6.4f*FMath::Sin(T-1.11f)-2.46f*Air));
        Set(Root+3,-2.8f*Full+1.7f*Air,-Sign*(5.1f*Full-7.5f*Sweep)-4.f*Turn,-11.f*Turn);
    }
    Skin->MarkRefreshTransformDirty();
    Skin->RefreshBoneTransforms();
    Skin->MarkRenderDynamicDataDirty();
}

void UValeSwifts::Fly(const FBeat& Loop,FBird& A,int32 Index,float Dt,const FValeState& State,
    const FVector& Person,const FVector& Ear)
{
    const auto* Route=Loop.Actor.Get();
    auto* Skin=A.Mesh.Get();
    if (!Skin || !Route) return;
    auto* Curve=Route->Guide.Get();
    auto Along=[&](float D){return WrapAlong(A.Distance+D,Loop.Length);};
    const FVector Centre=Curve->GetLocationAtDistanceAlongSpline(A.Distance,WorldSpace);
    const FVector Axis=Curve->GetDirectionAtDistanceAlongSpline(A.Distance,WorldSpace);
    const double Range=FVector::DistSquared(Centre,Ear);
    const float Wind=State.Wind;
    const float Headwind=float(Axis.X*.75-Axis.Y*.66)*Wind;
    // Leave room to pass and follow. Look across the spline seam too.
    float Front=Loop.Length;
    for (int32 Other=0; Other<Route->Birds; ++Other)
    {
        if (Other==Index) continue;
        const float Gap=WrapAlong(Flock[Other+Loop.First].Distance-A.Distance,Loop.Length);
        Front=FMath::Min(Front,Gap);
    }
    const float Braking=1.f-FMath::SmoothStep(164.f,550.f,Front);
    const float Cruise=FMath::Clamp(Route->Cruise,700.f,1460.f);
    const float Target=Cruise-89.f*Headwind+53.f*FMath::Sin(Age*.89f+A.Tone)-87.f*float(Axis.Z)-204.f*Braking;
    A.Speed=FMath::FInterpTo(A.Speed,FMath::Clamp(Target,602.f,1583.f),Dt,3.6f);
    const bool bActive=Range<FMath::Square(15400.) && Loop.Migration<1.f;
    if (bActive!=A.bActive)
    {
        Skin->SetVisibility(bActive);
        A.bActive=bActive;
        A.Time=1.f;
        A.Last=FVector::ZeroVector;
    }
    A.Distance=Along(A.Speed*Dt);
    if (!A.bActive) return;
    A.Time+=Dt;
    if (Range>FMath::Square(9600.) && A.Time<.047f) return;
    const float Elapsed=FMath::Min(A.Time,.084f);
    A.Time=0;
    const FVector Right=FVector::CrossProduct(FVector::UpVector,Axis).GetSafeNormal();
    const FVector After=Curve->GetDirectionAtDistanceAlongSpline(Along(79.f),WorldSpace);
    const FVector Prior=Curve->GetDirectionAtDistanceAlongSpline(Along(-158.f),WorldSpace);
    const float Signed=float((After-Prior)|Right)/237.f;
    const float Tilt=FMath::RadiansToDegrees(FMath::Atan(Signed*A.Speed*A.Speed/980.f));
    A.Bank=FMath::FInterpTo(A.Bank,FMath::Clamp(Tilt,-69.f,69.f),Elapsed,8.7f);
    const float Flare=FMath::SmoothStep(35.f,68.f,FMath::Abs(A.Bank));
    const float Air=FMath::Sin(Age*3.86f+A.Tone)+.28f*FMath::Cos(Age*6.32f+2.1f*A.Tone);
    const float Lead=float((Person-Centre)|Axis);
    const float Near=FMath::Clamp(1.f-float(FVector::Dist(Centre+Axis*FMath::Clamp(Lead,0.f,512.f),Person))/293.f,0.f,1.f);
    const float Avoid=Near*Near*(2.f-Near);
    const float Drift=(Index%2?-1.f:1.f)*(25.f+15.f*FMath::Cos(Age*1.41f+A.Tone))+
        (9.f+7.f*Wind)*FMath::Sin(Age*.58f+A.Tone);
    const float Lift=17.f*Air+27.f+23.f*FMath::Cos(.91f*Age+A.Tone)+Wind*24.f+226.f*Avoid+
        11730.f*Loop.Migration;
    const float OldLift=A.Last.IsZero()?Lift:A.Lift,OldShift=A.Shift;
    A.Lift=A.Last.IsZero()?Lift:FMath::FInterpTo(A.Lift,Lift,Elapsed,7.2f);
    A.Shift=FMath::FInterpTo(A.Shift,Drift,Elapsed,6.6f);
    const FVector At=Centre+Right*A.Shift+FVector::UpVector*A.Lift;
    const FVector Velocity=Axis*A.Speed+((A.Lift-OldLift)*FVector::UpVector+(A.Shift-OldShift)*Right)
        /FMath::Max(Elapsed,.001f);
    FRotator Orientation=(Velocity+FVector(75.,-61.,0.)*Wind).Rotation();
    Orientation.Roll=A.Bank;
    Skin->SetWorldLocationAndRotation(At,Orientation);
    A.Last=At;
    A.Phase=FMath::Frac(A.Phase+Elapsed*(.373f+.054f*FMath::Sin(A.Tone)));
    const float Fraction=FMath::Clamp(.21f+float(Axis.Z)*.47f+Headwind*.087f+.088f*Flare,.07f,.71f);
    const float Power=A.Phase<Fraction?1.f:0.f;
    A.Beat=FMath::FInterpConstantTo(A.Beat,Power,Elapsed,9.2f);
    A.Flap=FMath::Frac(A.Flap+Elapsed*(9.31f+.46f*FMath::Cos(A.Tone)+.48f*Headwind));
    Pose(A,float(Orientation.Pitch),A.Bank/69.f,FMath::SmoothStep(772.f,1240.f,A.Speed),Air);
#if !UE_BUILD_SHIPPING
    static const bool bTest=FParse::Param(FCommandLine::Get(),TEXT("ValeSwifts"));
    if (bTest)
    {
        Strokes+=A.Beat>.5f;
        Glides+=A.Beat<=.5f;
        Trips+=A.Distance<A.Speed*Dt;
        MinSpeed=FMath::Min(MinSpeed,A.Speed);
        MaxSpeed=FMath::Max(MaxSpeed,A.Speed);
        PeakBank=FMath::Max(PeakBank,FMath::Abs(A.Bank));
        WorstSpacing=FMath::Min(WorstSpacing,double(Front));
    }
#endif
}

void UValeSwifts::Update(float Seconds,const FValeState& State,APlayerController* PC)
{
    if (!PC || !PC->GetPawn() || Seconds<=0.f || Loops.IsEmpty()) return;
    const FVector Person=PC->GetPawn()->GetActorLocation();
    const FVector Ear=PC->PlayerCameraManager?PC->PlayerCameraManager->GetCameraLocation():Person;
#if !UE_BUILD_SHIPPING
    static const bool bTest=FParse::Param(FCommandLine::Get(),TEXT("ValeSwifts"));
    const uint64 Before=bTest?FPlatformTime::Cycles64():0;
#endif
    Age+=Seconds;
    for (auto& Loop:Loops)
    {
        const auto* Route=Loop.Actor.Get();
        if (!Route) continue;
        // On changes of weather and light the party climbs out over its
        // open corridor, returning gradually if the conditions recover.
        Loop.Migration=FMath::FInterpConstantTo(Loop.Migration,Foraging(State)?0.f:1.f,Seconds,.031f);
        int32 Heard=INDEX_NONE;
        double Distance=FMath::Square(4360.);
        for (int32 I=0; I<Route->Birds; ++I)
        {
            auto& Bird=Flock[Loop.First+I];
            Fly(Loop,Bird,I,FMath::Min(.097f,Seconds),State,Person,Ear);
            if (!Bird.bActive) continue;
            const double Gap=FVector::DistSquared(Ear,Bird.Last);
            if (Gap<Distance) { Heard=I; Distance=Gap; }
        }
        if (Age<Loop.NextCall || Calls.Num()!=3) continue;
        if (Heard==INDEX_NONE || !Foraging(State))
        {
            Loop.NextCall=Age+Loop.Sequence.FRandRange(2.2f,4.7f);
            Loop.Reply=INDEX_NONE;
            continue;
        }
        const bool bAnswer=Loop.Reply!=INDEX_NONE;
        const int32 Caller=bAnswer?Loop.Reply:Loop.First+Heard;
        auto& Bird=Flock[Caller];
        const float Duration=ValeWildSound::Play(Bird.Mesh.Get(),Calls[Loop.Sequence.RandRange(0,2)],
            FVector(4.,0.,1.),.098f,1.f+.044f*FMath::Sin(Bird.Tone),4040.f);
        if (!bAnswer && Route->Birds>1 && Loop.Sequence.FRand()<.71f)
        {
            Loop.Reply=Loop.First+(Heard+1)%Route->Birds;
            Loop.NextCall=Age+Duration*Loop.Sequence.FRandRange(.59f,1.88f);
        }
        else
        {
            Loop.NextCall=Age+Loop.Sequence.FRandRange(12.1f,37.4f);
            Loop.Reply=INDEX_NONE;
        }
#if !UE_BUILD_SHIPPING
        CallsHeard+=Duration>0;
#endif
    }
#if !UE_BUILD_SHIPPING
    if (bTest) Samples.Add(FPlatformTime::ToMilliseconds64(FPlatformTime::Cycles64()-Before));
#endif
}

#if !UE_BUILD_SHIPPING
bool UValeSwifts::Observe(APlayerController* PC,int32 Shot,int32 Step)
{
    if (!PC || !Owner.IsValid() || Loops.IsEmpty()) return false;
    if (Shot==0)
    {
        if (Samples.IsEmpty()) return false;
        Samples.Sort();
        auto Clone=Owner->State();
        const bool Spring=Foraging(Clone);
        Clone.Day=81;
        const bool Winter=Foraging(Clone);
        Clone=Owner->State();
        Clone.Rain=.9f;
        const bool Storm=Foraging(Clone);
        Clone=Owner->State();
        Clone.Daylight=.01f;
        const bool Night=Foraging(Clone);
        UE_LOG(LogTemp,Display,TEXT("VALE_WINGS survey %d routes %d birds, %d gliding %d stroking %d wraps %d calls min gap %.1f cm speed %.1f-%.1f cm/s max bank %.2f season %d winter %d storm %d night %d ms p50 %.4f p95 %.4f"),
              Loops.Num(),Flock.Num(),Glides,Strokes,Trips,CallsHeard,WorstSpacing,MinSpeed,MaxSpeed,
              PeakBank,Spring,Winter,Storm,Night,Samples[Samples.Num()/2],Samples[FMath::FloorToInt(Samples.Num()*.95)]);
        return Spring && !Winter && !Storm && !Night && Loops.Num()==3 && Flock.Num()==10 &&
               Glides>Strokes && Strokes>60 && Trips>0 && PeakBank>27.f &&
               WorstSpacing>78. && MinSpeed>=600.f && MaxSpeed<=1590.f && CallsHeard>0;
    }
    const int32 Index=(Shot-1)/4,View=(Shot-1)%4;
    if (!Loops.IsValidIndex(Index)) return false;
    if (!Lens.IsValid())
    {
        Lens=PC->GetWorld()->SpawnActor<ACameraActor>();
        if (!Lens.IsValid()) return false;
    }
    auto& Loop=Loops[Index];
    const auto* Route=Loop.Actor.Get();
    if (!Route || !Route->Guide) return false;
    if (Step==0)
    {
        Closest=Loop.First;
        PC->SetViewTarget(Lens.Get());
        PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    const auto& A=Flock[Closest];
    if (!A.Mesh.IsValid() || (Step==2 && !A.bActive)) return false;
    const FVector Axis=Route->Guide->GetDirectionAtDistanceAlongSpline(A.Distance,WorldSpace);
    const FVector Right=FVector::CrossProduct(FVector::UpVector,Axis).GetSafeNormal();
    const FVector Aim=A.bActive?A.Last:Route->Guide->GetLocationAtDistanceAlongSpline(A.Distance,WorldSpace);
    const FVector At=Aim+((View==0)?Right*361.-Axis*379.+FVector(0,0,82.):
        (View==1)?Right*51.+Axis*73.+FVector(0,0,31.):
        (View==2)?Right*19.-Axis*87.+FVector(0,0,49.):
        -Right*213.+Axis*115.-FVector(0,0,45.));
    Lens->SetActorLocationAndRotation(At,(Aim-At).Rotation());
    Lens->GetCameraComponent()->SetFieldOfView(View==0?72.f:View==3?43.f:38.f);
    if (Step==2)
    {
        const auto& Skin=*A.Mesh.Get();
        const double Span=(Skin.GetBoneTransform(Bones[4]).GetLocation()-
            Skin.GetBoneTransform(Bones[8]).GetLocation()).Size();
        UE_LOG(LogTemp,Display,TEXT("VALE_WINGS %s shot %d distance %.1f stroke %.2f roll %.1f primaries %.2f cm at %s"),
            *Route->Habitat.ToString(),Shot,A.Distance,A.Beat,A.Bank,Span,*Aim.ToCompactString());
        if (Span<12. || Span>28. || !Skin.IsVisible()) return false;
    }
    return true;
}
#endif
