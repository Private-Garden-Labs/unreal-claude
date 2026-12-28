#include "ValeMeadow.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/PackageName.h"
#include "ValeFlock.h"
#include "ValeWorld.h"
#if !UE_BUILD_SHIPPING
#include "Components/InstancedStaticMeshComponent.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#endif

namespace
{
// Matches Biomes/Contact/pressure.py. A negative weight is a low contact.
constexpr float PlayerReach=46.f, WalkerReach=34.f, LowReach=15.f;
constexpr double MeadowRange=1000.;
constexpr int32 AnimalStride=5;

float Visibility(const FVector& Point, const FVector& Eye)
{
    const double Distance2=FVector::DistSquared(Point, Eye);
    return 1.f-float(FMath::SmoothStep(FMath::Square(720.), FMath::Square(MeadowRange), Distance2));
}

#if !UE_BUILD_SHIPPING
void PreviewContactMaterials(UWorld& World)
{
    // Review in an isolated -game world. Only the live component overrides
    // change. Their shared mesh packages and the level remain untouched.
    if (!World.IsGameWorld()) return;
    auto Material=[](const TCHAR* Path)
    {
        return LoadObject<UMaterialInterface>(nullptr,Path);
    };
    auto* Meadow=Material(TEXT("/Game/Vale/Biomes/Botany/M_Vale_Meadow.M_Vale_Meadow"));
    auto* Flowers=Material(TEXT("/Game/Vale/Biomes/Botany/MI_Vale_Wildflower.MI_Vale_Wildflower"));
    auto* Flight=Material(TEXT("/Game/Vale/Biomes/Flight/M_Vale_Flight.M_Vale_Flight"));
    auto* Study=Material(TEXT("/Game/Vale/Biomes/Contact/M_StudyMeadow.M_StudyMeadow"));
    auto* Wing=Material(TEXT("/Game/Vale/Biomes/Contact/M_StudyFlight.M_StudyFlight"));
    if (!Meadow || !Flowers || !Flight || !Study || !Wing) return;
    auto* Heads=UMaterialInstanceDynamic::Create(Study,&World);
    if (!Heads) return;
    Heads->SetScalarParameterValue(TEXT("Blossom"),1.f);
    int32 Groups=0, Stems=0, Blooms=0, Insects=0;
    for (TActorIterator<AActor> It(&World); It; ++It)
    {
        TInlineComponentArray<UInstancedStaticMeshComponent*> Batch(*It);
        for (auto* C:Batch)
        {
            if (!C || C->GetNumMaterials()!=1) continue;
            const auto* Original=C->GetMaterial(0);
            if (Original==Meadow)
            {
                C->SetMaterial(0,Study);
                Stems+=C->GetInstanceCount();
            }
            else if (Original==Flowers)
            {
                C->SetMaterial(0,Heads);
                Blooms+=C->GetInstanceCount();
            }
            else if (Original==Flight)
            {
                C->SetMaterial(0,Wing);
                Insects+=C->GetInstanceCount();
            }
            else continue;
            ++Groups;
        }
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_PRESSURE_STUDY groups=%d stems=%d blooms=%d insects=%d"),
        Groups,Stems,Blooms,Insects);
}
#endif
}

UMaterialParameterCollection* FValeMeadow::Start(UWorld& World)
{
    if (World.GetNetMode()==NM_DedicatedServer) return nullptr;
#if !UE_BUILD_SHIPPING
    const bool bStudy=FParse::Param(FCommandLine::Get(),TEXT("ValePressureStudy"));
    bMeasure=bStudy || FParse::Param(FCommandLine::Get(),TEXT("ValePressure"));
    if (FParse::Param(FCommandLine::Get(),TEXT("NoValePressure"))) return nullptr;
#endif
    // Older maps can still run without the optional contact material.
    const FString Package=TEXT("/Game/Vale/Biomes/Contact/MPC_Vale_Pressure");
    if (!FPackageName::DoesPackageExist(Package)) return nullptr;
    auto* Source=LoadObject<UMaterialParameterCollection>(nullptr,*(Package+TEXT(".MPC_Vale_Pressure")));
    if (!Source) return nullptr;
    Buffer=World.GetParameterCollectionInstance(Source);
    for (int32 I=0; I<Slots; ++I) Last[I]=Older[I]=FLinearColor::Transparent;
#if !UE_BUILD_SHIPPING
    if (bStudy) PreviewContactMaterials(World);
#endif
    return Source;
}

bool FValeMeadow::Begin(APlayerController& Viewer, float Seconds)
{
    if (!Buffer.IsValid() || Seconds<=0.f) return false;
#if !UE_BUILD_SHIPPING
    if (bMeasure) Began=FPlatformTime::Cycles64();
#endif
    const FVector Next=Viewer.PlayerCameraManager
        ? Viewer.PlayerCameraManager->GetCameraLocation() : Viewer.GetPawn()->GetActorLocation();
    bCut=Seconds>.2f || FVector::DistSquared(Next,Eye)>FMath::Square(300.);
    if (bCut)
    {
        for (FTouch& Slot:Nearby) Slot={};
        for (FTouch& Slot:Feet) Slot={};
        HistoryCount=0;
    }
    Eye=Next;
    Dt=FMath::Min(Seconds,.128f);
    NumBest=0;
    Step(Viewer);
    return true;
}

void FValeMeadow::Step(APlayerController& Viewer)
{
    const auto* Person=Cast<ACharacter>(Viewer.GetPawn());
    const auto* Move=Person ? Person->GetCharacterMovement() : nullptr;
    // Mounting and swimming disable walking. Falling has no supporting floor.
    if (!Move || !Move->IsMovingOnGround() || !Move->CurrentFloor.IsWalkableFloor() ||
        !Close(Person->GetActorLocation()))
    {
        HistoryCount=0;
        for (FTouch& Foot:Feet) Foot.Weight=FMath::Max(0.f,Foot.Weight-Dt*7.f);
        return;
    }
    const FVector P=Move->CurrentFloor.HitResult.ImpactPoint;
    if (HistoryCount && FVector::DistSquared(Feet[0].Position,P)>FMath::Square(145.))
    {
        HistoryCount=0;
        bCut=true;
    }
    if (!HistoryCount) for (FTouch& Foot:Feet) Foot={};
    const float Speed=Person->GetVelocity().Size2D();
    const float Pace=FMath::SmoothStep(0.f,260.f,Speed);
    const float Sprint=FMath::SmoothStep(210.f,690.f,Speed);
    const float Load=Visibility(P,Eye);
    Feet[0].Position=P;
    Feet[0].Weight=FMath::FInterpConstantTo(Feet[0].Weight,Load*(.2f+.58f*Pace+.22f*Sprint),Dt,9.f);

    // Time-sample the path rather than extrapolating velocity through a turn.
    // Even at very high refresh rates retain at least 180 ms of measured path.
    for (int32 I=0; I<HistoryCount; ++I) History[I].Age+=Dt;
    if (!HistoryCount || History[0].Age>=.012f)
    {
        HistoryCount=FMath::Min(HistoryCount+1, HistorySize);
        for (int32 I=HistoryCount-1; I>0; --I) History[I]=History[I-1];
        History[0]={P,0.f};
    }
    for (int32 J=1; J<=2; ++J)
    {
        FTouch& Slot=Feet[J];
        const float Delay=.058f*J;
        FSample A{P,0.f};
        for (int32 I=0; I<HistoryCount; ++I)
        {
            const FSample& B=History[I];
            if (B.Age>=Delay)
            {
                A.Position=FMath::Lerp(A.Position,B.Position,(Delay-A.Age)/(B.Age-A.Age));
                break;
            }
            A=B;
        }
        Slot.Position=A.Position;
        const float Stretch=FMath::SmoothStep(2.f,20.f,float(FVector::Dist2D(P,Slot.Position)));
        Slot.Weight=FMath::FInterpConstantTo(Slot.Weight,
            Load*Stretch*Pace*(J==1 ? .61f : .32f),Dt,5.f);
    }
}

bool FValeMeadow::Close(const FVector& Point) const
{
    return FVector::DistSquared(Eye,Point)<FMath::Square(MeadowRange+115.);
}

void FValeMeadow::Resident(int32 Index, const FVector& Position)
{
    Offer(Index+1,Position,.71f);
}

void FValeMeadow::Graze(int32 Index, const FVector& Mouth, float Strength)
{
    Offer(-AnimalStride*(Index+1),Mouth,-Strength);
}

void FValeMeadow::Hoof(int32 Index, int32 Leg, const FVector& Foot)
{
    Offer(-AnimalStride*(Index+1)+Leg+1,Foot,-.83f);
}

void FValeMeadow::Offer(int32 Key, const FVector& Position, float Weight)
{
    if (!Close(Position)) return;
    Weight*=Visibility(Position,Eye);
    if (FMath::Abs(Weight)<.004f) return;
    double Score=FVector::DistSquared(Eye,Position);
    // Keep an already visible patch as near-equal animals pass each other.
    for (const FTouch& Slot:Nearby) if (Slot.Key==Key) Score*=.75;
    int32 At=0;
    while (At<NumBest && Best[At].Score<=Score) ++At;
    if (At>=Visitors) return;
    NumBest=FMath::Min(Visitors, NumBest+1);
    for (int32 I=NumBest-1; I>At; --I) Best[I]=Best[I-1];
    Best[At]={Key,Position,Weight,Score};
}

void FValeMeadow::Finish()
{
    // Do not move an occupied slot into a different animal's patch. Release
    // it at its last measured location before assigning a new contact.
    bool Used[Visitors]={};
    for (FTouch& Slot:Nearby)
    {
        if (!Slot.Key) continue;
        int32 I=0;
        while (I<NumBest && Best[I].Key!=Slot.Key) ++I;
        if (I==NumBest)
        {
            Slot.Weight=FMath::FInterpConstantTo(Slot.Weight,0.f,Dt,7.f);
            if (Slot.Weight==0.f) Slot={};
        }
        else
        {
            Slot.Position=Best[I].Position;
            Slot.Weight=FMath::FInterpConstantTo(Slot.Weight,Best[I].Weight,Dt,11.f);
            Used[I]=true;
        }
    }
    for (int32 I=0; I<NumBest; ++I)
    {
        if (Used[I]) continue;
        for (FTouch& Slot:Nearby)
        {
            if (Slot.Key) continue;
            Slot=Best[I];
            Slot.Weight=FMath::FInterpConstantTo(0.f,Slot.Weight,Dt,11.f);
            break;
        }
    }
    FVector2D Low(BIG_NUMBER,BIG_NUMBER), High(-BIG_NUMBER,-BIG_NUMBER);
    FLinearColor Data[Slots];
    Data[0]=FLinearColor::Transparent;
    for (int32 I=0; I<Slots-1; ++I)
    {
        const FTouch& Slot=I<3 ? Feet[I] : Nearby[I-3];
        Data[I+1]=FLinearColor::Transparent;
        if (!Slot.Weight) continue;
        const FVector P=Slot.Position;
        Data[I+1]=FLinearColor(float(P.X),float(P.Y),float(P.Z),Slot.Weight);
        const float Radius=I<3 ? PlayerReach : Slot.Weight<0.f ? LowReach : WalkerReach;
        Low.X=FMath::Min(Low.X,P.X-Radius);
        Low.Y=FMath::Min(Low.Y,P.Y-Radius);
        High.X=FMath::Max(High.X,P.X+Radius);
        High.Y=FMath::Max(High.Y,P.Y+Radius);
    }
    if (Low.X<=High.X)
    {
        const FVector2D Centre=(Low+High)*.5;
        const FVector2D Half=(High-Low)*.5+FVector2D(.1,.1);
        Data[0]=FLinearColor(float(Centre.X),float(Centre.Y),float(Half.X),float(Half.Y));
    }
    Publish(Data);
#if !UE_BUILD_SHIPPING
    if (bMeasure)
    {
        TotalUs+=FPlatformTime::ToMilliseconds64(FPlatformTime::Cycles64()-Began)*1000.;
        ++Frames;
        Active+=Data[0].A>0.f;
        Cuts+=bCut;
        Sprinting+=Feet[2].Weight>.23f;
        MaxArea=FMath::Max(MaxArea,Data[0].A*Data[0].B*.0004f);
        for (const FTouch& Item:Nearby)
        {
            Walker+=Item.Key>0;
            Browsing+=Item.Key<0 && Item.Key%AnimalStride==0;
            Planted+=Item.Key<0 && Item.Key%AnimalStride!=0;
        }
    }
#endif
}

void FValeMeadow::Publish(const FLinearColor (&Current)[Slots])
{
    static const FName Keys[Slots]={
        TEXT("Gate"),TEXT("Stride"),TEXT("TrailA"),TEXT("TrailB"),
        TEXT("NearA"),TEXT("NearB"),TEXT("NearC"),TEXT("NearD")};
    static const FName Prev[Slots]={
        TEXT("LastGate"),TEXT("LastStride"),TEXT("LastTrailA"),TEXT("LastTrailB"),
        TEXT("LastNearA"),TEXT("LastNearB"),TEXT("LastNearC"),TEXT("LastNearD")};
    auto* Targets=Buffer.Get();
    if (!Targets) return;
    for (int32 I=0; I<Slots; ++I)
    {
        const FLinearColor Previous=bCut ? Current[I] : Last[I];
        if (Previous!=Older[I]) Targets->SetVectorParameterValue(Prev[I],Previous);
        if (Current[I]!=Last[I]) Targets->SetVectorParameterValue(Keys[I],Current[I]);
        Older[I]=Previous;
        Last[I]=Current[I];
    }
}

void FValeMeadow::Clear()
{
    if (!Buffer.IsValid()) return;
    bCut=true;
    HistoryCount=0;
    for (FTouch& Slot:Feet) Slot={};
    for (FTouch& Slot:Nearby) Slot={};
    FLinearColor Empty[Slots];
    for (FLinearColor& V:Empty) V=FLinearColor::Transparent;
    Publish(Empty);
}

void FValeMeadow::Stop()
{
    Clear();
    Buffer.Reset();
#if !UE_BUILD_SHIPPING
    if (bMeasure)
        UE_LOG(LogTemp,Display,TEXT("VALE_PRESSURE frames=%d active=%d trail=%d resident=%d jaw=%d hoof=%d cuts=%d peak_m2=%.2f mean_us=%.2f"),
            Frames,Active,Sprinting,Walker,Browsing,Planted,Cuts,MaxArea,TotalUs/FMath::Max(1,Frames));
#endif
}

void UValeFlock::Contacts(FValeMeadow& Meadow) const
{
    for (int32 I=0; I<Flock.Num(); ++I)
    {
        const FAnimal& Animal=Flock[I];
        if (!Animal.Mesh.IsValid() || !Meadow.Close(Animal.Position)) continue;
        if (Animal.Browse>.68f)
        {
            // Lower lip landmark from Fauna/heft.py, in jaw-bone space.
            const FTransform Jaw=Animal.Mesh->GetBoneTransform(Named.FindChecked(TEXT("jaw")));
            const FVector Lip=Jaw.TransformPosition(FVector(16.42,0.,-11.64));
            const double Height=(Lip-Animal.Position).Dot(Animal.Normal);
            const float Contact=1.f-float(FMath::SmoothStep(12.,23.,Height));
            Meadow.Graze(I,Lip,Contact*FMath::SmoothStep(.68f,.96f,Animal.Browse));
        }
        else if (Animal.Speed>18.f)
        {
            for (int32 Leg=0; Leg<4; ++Leg)
                if (Animal.Feet[Leg].bPlanted)
                    Meadow.Hoof(I,Leg,Animal.Feet[Leg].Contact);
        }
    }
}

void AValeWorld::TouchMeadow(float Seconds)
{
    if (!Meadow.Begin(*Player.Get(),Seconds)) return;
    for (int32 I=0; I<Walkers.Num(); ++I)
        if (Walkers[I].bMoving && Walkers[I].Mesh.IsValid())
            Meadow.Resident(I,Walkers[I].Mesh->GetComponentLocation());
    if (Flock) Flock->Contacts(Meadow);
    Meadow.Finish();
}
