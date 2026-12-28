#include "ValeMillDrive.h"
#include "ValeKernels.h"
#include "ValeLedger.h"
#include "ValeResidentMesh.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"

namespace ValeDrive
{
    constexpr double View=3400.;
    constexpr int32 Batch=9;

    template<typename T=UStaticMeshComponent>
    T* Part(AActor& Owner,UStaticMeshComponent& Parent,const TCHAR* Key,const FVector& Location)
    {
        const FString Path=FString::Printf(TEXT("/Game/Vale/Hamlet/Millworks/SM_WF_%s.SM_WF_%s"),Key,Key);
        UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*Path);
        if (!Mesh) return nullptr;

        auto* Piece=NewObject<T>(&Owner);
        Piece->SetupAttachment(&Parent);
        Piece->SetMobility(EComponentMobility::Movable);
        Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Piece->SetGenerateOverlapEvents(false);
        Piece->SetCanEverAffectNavigation(false);
        Piece->SetStaticMesh(Mesh);
        Piece->SetRelativeLocation(Location);
        Piece->SetCullDistance(float(View));
        Piece->RegisterComponent();
        return Piece;
    }

    void BatchPoses(UInstancedStaticMeshComponent& Instances,const TArray<FTransform>& Poses)
    {
        if (Instances.GetInstanceCount()!=Poses.Num())
        {
            Instances.ClearInstances();
            if (!Poses.IsEmpty()) Instances.AddInstances(Poses,false,false,false);
        }
        else if (!Poses.IsEmpty())
        {
            Instances.BatchUpdateInstancesTransforms(0,Poses,false,true,false);
        }
    }
}

void FValeMillDrive::Step(float Seconds,double Turn,const FVector& Eye,bool bStaffed,
                          const UValeResidentMesh* Miller)
{
    if (!Frame.IsValid() || !Cups.IsValid() || !Loads.IsValid() || !Lower.IsValid() ||
        !Upper.IsValid() || !Nut.IsValid() || !Stone.IsValid()) return;

    // Accept one visual batch at the intake nearest the witnessed transfer.
    // No loose material on a restart, a cancelled job or an unvisited change.
    const bool bHere=Miller && Miller->Feeding() &&
        FVector::DistSquared(Intake,Miller->GrainTarget())<FMath::Square(14.);
    if (bHere && !bFeeding)
    {
        Reserve=ValeDrive::Batch;
        Discharged=0;
        FeedDelay=.47;
    }
    bFeeding=bHere;
    FeedDelay=FMath::Max(0.,FeedDelay-Seconds);
    const double Range2=FVector::DistSquared(Eye,Intake);
    const bool bNear=Range2<FMath::Square(ValeDrive::View);
    // The stone nut stays in mesh with the pit wheel. Disengage the stone
    // and the belt after hours, but clear any grain still in transit.
    const double Spindle=Turn*(32./9.);
    if (Spindle>0.)
        Nut->AddLocalRotation(FQuat(FVector::ZAxisVector,-Spindle));

    const double Rotation=bStaffed || Reserve || Full ? Spindle*6. : 0.;
    const double Advance=Rotation*Radius;
    if (Advance>0.)
    {
        Stone->AddLocalRotation(FQuat(FVector::ZAxisVector,-Spindle*3.));
        if (Reserve || Full)
        {
            for (int32 I=0;I<Count;++I)
            {
                const double Start=FMath::Fmod(Travel+I*Circuit/Count,Circuit);
                const auto Crossed=[&](double Mark)
                {
                    const double Gap=Mark-Start;
                    return (Gap>0. ? Gap : Circuit+Gap)<=Advance;
                };
                const uint32 Bit=1u<<I;
                if (Reserve && FeedDelay<=0. && Crossed(3.))
                {
                    --Reserve;
                    Full|=Bit;
                }
                if ((Full&Bit) && Crossed(Run+1.94*Radius))
                {
                    Full&=~Bit;
                    ++Discharged;
                    // Grain runs down the enclosed spout before emerging.
                    if (LastKernel<=0.)
                    {
                        OutletDelay=.56;
                        Flow=0.;
                    }
                    LastKernel=.56+.33+.42;
                }
            }
        }
        Travel=FMath::Fmod(Travel+Advance,Circuit);
        Angle=FMath::Fmod(Angle+Rotation,2.*UE_DOUBLE_PI);
    }
    if (bNear && (Advance>0. || !bInView)) Display();
    bInView=bNear;

    auto* Grain=Stream.Get();
    if (!Grain) return;
    if (LastKernel>0.)
    {
        OutletDelay=FMath::Max(0.,OutletDelay-Seconds);
        LastKernel=FMath::Max(0.,LastKernel-Seconds);
    }
    if (LastKernel>0. && OutletDelay<=0. && Range2<FMath::Square(1850.))
    {
        const FTransform& Mill=Frame->GetComponentTransform();
        const FVector Lip=Mill.TransformPosition(Spout+FVector(0,0,4.));
        const FVector EyeOfStone=Mill.TransformPosition(Stone->GetRelativeLocation()+FVector(0,0,44.));
        Flow+=Seconds;
        ValeKernels::Pour(Grain,Lip,EyeOfStone,Flow,Flow+LastKernel-.42);
    }
    else if (Grain->IsVisible()) Grain->SetVisibility(false);
}

UProceduralMeshComponent* FValeMillDrive::Readout() const
{
    return CountBoard.Get();
}

void FValeMillDrive::Stop()
{
    for (auto Part : {Lower,Upper,Stone,Nut})
        if (Part.IsValid()) Part->DestroyComponent();
    if (Loads.IsValid()) Loads->DestroyComponent();
    if (Cups.IsValid()) Cups->DestroyComponent();
    if (Stream.IsValid()) Stream->DestroyComponent();
    if (CountBoard.IsValid()) CountBoard->DestroyComponent();
    Frame.Reset();
}

#if !UE_BUILD_SHIPPING
bool FValeMillDrive::Inspect(bool bDrained) const
{
    if (!Frame.IsValid() || !Cups.IsValid() || !Loads.IsValid() || !Stream.IsValid() ||
        !bInView || Cups->GetInstanceCount()!=Count || Cups->IsCollisionEnabled() ||
        Loads->IsCollisionEnabled() || Stream->IsCollisionEnabled()) return false;
    for (auto Part : {Lower,Upper,Stone,Nut})
        if (!Part.IsValid() || !Part->IsRegistered() || Part->IsCollisionEnabled() ||
            Part->Mobility!=EComponentMobility::Movable || !Part->GetStaticMesh()) return false;
    int32 Filled=0;
    for (int32 I=0;I<Count;++I)
    {
        FTransform Pose;
        if (!Cups->GetInstanceTransform(I,Pose)) return false;
        const FVector P=Pose.GetLocation();
        const FVector Closest(Foot.X,Foot.Y,FMath::Clamp(P.Z,Foot.Z,Head.Z));
        if (FMath::Abs(FVector::Distance(P,Closest)-Radius)>.1 ||
            FVector::DotProduct(Pose.GetUnitAxis(EAxis::Y),P-Closest)<Radius-.1) return false;
        if (Full&(1u<<I))
        {
            FTransform Grain;
            if (!Loads->GetInstanceTransform(Filled++,Grain) || !Grain.Equals(Pose,.01)) return false;
        }
    }
    const bool bStream=Stream->IsVisible() && Stream->GetNumSections()==1;
    UE_LOG(LogTemp,Display,TEXT("VALE_DRIVE cups %d reserve %d loaded %d discharged %d stream %d run %.1f cm"),
        Count,Reserve,Filled,Discharged,bStream,Run);
    if (Loads->GetInstanceCount()!=Filled || Reserve+Filled+Discharged!=ValeDrive::Batch) return false;
    return bDrained ? Discharged==ValeDrive::Batch && !Stream->IsVisible() && LastKernel<=0. :
        Discharged>0 && Filled>0 && bStream;
}
#endif

UStaticMeshComponent* FValeMillDrive::FitPit(AActor& Owner,UStaticMeshComponent& Pier)
{
    const FName Socket=TEXT("Vale_PitWheel");
    if (!Pier.DoesSocketExist(Socket)) return nullptr;
    return ValeDrive::Part(Owner,Pier,TEXT("PitWheel"),Pier.GetSocketTransform(Socket,RTS_Component).GetLocation());
}

bool FValeMillDrive::Fit(AActor& Owner,UStaticMeshComponent& Housing,FValeMillDrive& Result)
{
    if (!Housing.DoesSocketExist(TEXT("Vale_ElevatorFoot"))) return false;
    for (const FName Key : {FName(TEXT("Vale_ElevatorHead")),FName(TEXT("Vale_ElevatorRadius")),
                            FName(TEXT("Vale_Feed")),FName(TEXT("Vale_HeadSpout")),
                            FName(TEXT("Vale_Runner")),FName(TEXT("Vale_Nut")),
                            FName(TEXT("Vale_Slate")),FName(TEXT("Vale_SlateFace"))})
        if (!Housing.DoesSocketExist(Key)) return false;

    const auto Site=[&Housing](FName Name) { return Housing.GetSocketTransform(Name,RTS_Component).GetLocation(); };
    Result.Frame=&Housing;
    Result.Foot=Site(TEXT("Vale_ElevatorFoot"));
    Result.Head=Site(TEXT("Vale_ElevatorHead"));
    Result.Radius=FVector::Distance(Site(TEXT("Vale_ElevatorRadius")),Result.Foot);
    Result.Run=Result.Head.Z-Result.Foot.Z;
    Result.Circuit=2.*(Result.Run+UE_DOUBLE_PI*Result.Radius);
    if (Result.Radius<5. || Result.Run<100. || FVector::DistSquared2D(Result.Head,Result.Foot)>.1)
        return false;
    Result.Intake=Housing.GetSocketLocation(TEXT("Vale_Feed"));
    Result.Spout=Site(TEXT("Vale_HeadSpout"));
    Result.Stone=ValeDrive::Part(Owner,Housing,TEXT("Runner"),Site(TEXT("Vale_Runner")));
    Result.Nut=ValeDrive::Part(Owner,Housing,TEXT("Nut"),Site(TEXT("Vale_Nut")));
    Result.Upper=ValeDrive::Part(Owner,Housing,TEXT("Drum"),Result.Head);
    Result.Lower=ValeDrive::Part(Owner,Housing,TEXT("Drum"),Result.Foot);
    Result.Cups=ValeDrive::Part<UInstancedStaticMeshComponent>(Owner,Housing,TEXT("Scoop"),FVector::ZeroVector);
    Result.Loads=ValeDrive::Part<UInstancedStaticMeshComponent>(Owner,Housing,TEXT("Charge"),FVector::ZeroVector);
    if (!Result.Upper.IsValid() || !Result.Lower.IsValid() || !Result.Stone.IsValid() ||
        !Result.Nut.IsValid() || !Result.Cups.IsValid() || !Result.Loads.IsValid())
    {
        Result.Stop();
        return false;
    }
    for (auto* Member : {Result.Cups.Get(),Result.Loads.Get()})
    {
        Member->SetCastShadow(false);
        Member->SetVisibleInRayTracing(false);
        Member->SetCullDistances(2800,3200);
    }
    Result.Stream=ValeKernels::Make(&Owner);
    if (auto* Board=ValeLedger::Mount(Owner,&Housing))
    {
        const FVector Centre=Site(TEXT("Vale_Slate"));
        Board->SetRelativeLocationAndRotation(Centre,(Site(TEXT("Vale_SlateFace"))-Centre).Rotation());
        Result.CountBoard=Board;
    }
    Result.EmptyPoses.Reserve(Count);
    Result.FullPoses.Reserve(ValeDrive::Batch);
    Result.Display();
    return true;
}

// The same arclength drives both drums and every rivet. On the return leg
// the open mouths face downwards. Neither endpoint wraps discontinuously.
FTransform FValeMillDrive::Link(double Along) const
{
    const double Arc=UE_DOUBLE_PI*Radius;
    double Phase=0.;
    FVector Axis=Foot;
    if (Along<Run) Axis.Z+=Along;
    else if (Along<Run+Arc)
    {
        Axis=Head;
        Phase=(Along-Run)/Radius;
    }
    else if (Along<2.*Run+Arc)
    {
        Phase=UE_DOUBLE_PI;
        Axis.Z+=2.*Run+Arc-Along;
    }
    else Phase=UE_DOUBLE_PI+(Along-2.*Run-Arc)/Radius;
    const FQuat Tilt(FVector::XAxisVector,Phase);
    return FTransform(Tilt,Axis+Tilt.RotateVector(FVector(0,Radius,0)));
}

void FValeMillDrive::Display()
{
    const FQuat Pulley(FVector::XAxisVector,Angle);
    Lower->SetRelativeRotation(Pulley);
    Upper->SetRelativeRotation(Pulley);
    EmptyPoses.Reset();
    FullPoses.Reset();
    for (int32 I=0;I<Count;++I)
    {
        const double Along=FMath::Fmod(Travel+I*Circuit/Count,Circuit);
        const FTransform Pose=Link(Along);
        EmptyPoses.Add(Pose);
        if (Full & (1u<<I)) FullPoses.Add(Pose);
    }
    ValeDrive::BatchPoses(*Cups.Get(),EmptyPoses);
    ValeDrive::BatchPoses(*Loads.Get(),FullPoses);
}
