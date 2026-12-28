#include "ValeResidentMesh.h"
#include "ValeKernels.h"

#include "Components/StaticMeshComponent.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

namespace ValeKernels
{
constexpr int32 Count=176;
constexpr int32 Vertices=Count*6;
constexpr double Gravity=980.;

// A kernel has two tapered ends and four points around its waist. The
// rotating basis follows the whole flight, including the last thin tail.
static void Grain(const FVector& Where,int32 I,double Age,TArray<FVector>& Position,
                  TArray<FVector>& Normal,TArray<FProcMeshTangent>& Tangent)
{
    const double A=2.4*I+Age*(12.+I%5);
    const double B=1.72*I+Age*(I%2?17.:-19.);
    const FVector Broad(FMath::Cos(A),FMath::Sin(A),0.);
    const FVector Along(-Broad.Y*FMath::Sin(B),Broad.X*FMath::Sin(B),FMath::Cos(B));
    const FVector Across=Along.Cross(Broad);
    const double Scale=.95+.047*(I%7);
    for (const FVector& Ray : { Along, -Along, Broad, Across, -Broad, -Across })
    {
        const int32 J=Position.Num()%6;
        Position.Add(Where+Ray*(Scale*(J<2?.654:J%2?.266:.339)));
        Normal.Add(Ray);
        Tangent.Emplace(J<2?Broad:Along,false);
    }
}
}

void UValeResidentMesh::PourGrain(double Distance)
{
    using namespace ValeKernels;
    auto* Surface=Spill.Get();
    if (Stage!=EStage::Tip || StageTime<1.46f || StageTime>=2.54f || Distance>1850. ||
        !Burden.IsValid() || !Burden->IsVisible())
    {
        if (Surface && Surface->IsVisible()) Surface->SetVisibility(false);
        PourFrame=INDEX_NONE;
        return;
    }
    const int32 Beat=FMath::FloorToInt((StageTime-1.46f)*32.f);
    if (Beat==PourFrame) return;
    PourFrame=Beat;
    if (!Surface)
    {
        Surface=ValeKernels::Make(GetOwner());
        Spill=Surface;
    }
    const FVector Lip=Burden->GetComponentTransform().TransformPosition(FVector(1.05,-.76,61.4));
    ValeKernels::Pour(Surface,Lip,GrainTarget()-FVector(0,0,15.),double(StageTime)-1.46,.81);
}

UProceduralMeshComponent* ValeKernels::Make(AActor* Owner)
{
    auto* Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Vale/Hamlet/Finishes/M_WF_Lime.M_WF_Lime"));
    if (!Finish) return nullptr;
    auto* Surface=NewObject<UProceduralMeshComponent>(Owner);
    Surface->SetupAttachment(Owner->GetRootComponent());
    Surface->SetAbsolute(true,true,true);
    Surface->SetMobility(EComponentMobility::Movable);
    Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Surface->SetGenerateOverlapEvents(false);
    Surface->SetCanEverAffectNavigation(false);
    Surface->SetCastShadow(false);
    Surface->SetVisibleInRayTracing(false);
    Surface->SetCullDistance(1900.f);
    Surface->SetMaterial(0,Finish);
    Surface->SetVisibility(false);
    Surface->RegisterComponent();
    return Surface;
}

void ValeKernels::Pour(UProceduralMeshComponent* Surface,const FVector& From,const FVector& To,
                       double Elapsed,double Duration)
{
    if (!Surface) return;
    const FVector ReleasePoint=From-To;
    Surface->SetWorldLocation(To);
    Surface->SetVisibility(true);
    TArray<FVector> P,N;
    TArray<FProcMeshTangent> T;
    TArray<FVector2D> UV;
    TArray<FColor> C;
    P.Reserve(Vertices);
    N.Reserve(Vertices);
    T.Reserve(Vertices);
    const bool bNew=Surface->GetNumSections()==0;
    for (int32 I=0;I<Count;++I)
    {
        const double Push=37.+(I*41)%21;
        const double Time=(FMath::Sqrt(Push*Push+2.*Gravity*FMath::Max(ReleasePoint.Z,1.))-Push)/Gravity;
        const double Part=FMath::Frac(Elapsed/Time+.61803399*I);
        const double Age=Part*Time;
        const double SpinAzimuth=I*2.39996323;
        const double Radius=(.41+1.82*FMath::Sqrt((.5+I)/Count))*(1.+.27*Part);
        FVector Centre=ReleasePoint*(1.-Part)+FVector(Radius*FMath::Cos(SpinAzimuth),Radius*FMath::Sin(SpinAzimuth),0.);
        Centre.Z=ReleasePoint.Z-Age*(Push+.5*Gravity*Age);
        // Keep a fixed vertex count as the flow starts and tails away.
        const double Born=Elapsed-Age;
        if (Born<0. || Born>Duration-.006*(I%11)) Centre.Z=-6.;
        Grain(Centre,I,Age,P,N,T);
    }
    if (bNew)
    {
        TArray<int32> Faces;
        Faces.Reserve(Count*24);
        C.Reserve(Vertices);
        UV.Reserve(Vertices);
        for (int32 I=0;I<Count;++I)
        {
            const int32 K=6*I;
            for (int32 J=0;J<4;++J)
            {
                const int32 U=K+2+J, V=K+2+(J+1)%4;
                Faces.Append({K,V,U,K+1,U,V});
            }
            const float Sun=.75f+.025f*((I*17)%11);
            const auto Husk=FLinearColor(1.f*Sun,.63f*Sun,.202f*Sun,1.f).ToFColor(false);
            for (int32 J=0;J<6;++J)
            {
                C.Add(Husk);
                UV.Add(FVector2D(.013*I,.003*J));
            }
        }
        Surface->CreateMeshSection(0,P,Faces,N,UV,C,T,false);
    }
    else Surface->UpdateMeshSection(0,P,N,UV,C,T);
}

#if !UE_BUILD_SHIPPING
bool UValeResidentMesh::CheckGrain() const
{
    const auto* Surface=Spill.Get();
    if (!Surface || !Surface->IsRegistered() || !Surface->IsVisible() || Surface->IsCollisionEnabled() ||
        Surface->GetNumSections()!=1) return false;
    const auto* Mesh=Spill->GetProcMeshSection(0);
    if (!Mesh || Mesh->ProcVertexBuffer.Num()!=ValeKernels::Vertices ||
        Mesh->ProcIndexBuffer.Num()!=ValeKernels::Count*24 || Mesh->bEnableCollision) return false;
    int32 Through=0;
    double Low=100.,High=0.;
    for (int32 I=0;I<ValeKernels::Count;++I)
    {
        const FVector Centre=.5*(Mesh->ProcVertexBuffer[I*6].Position+Mesh->ProcVertexBuffer[I*6+1].Position);
        if (Centre.Z<0.) continue;
        if (Centre.Z<6. && Centre.SizeSquared2D()>FMath::Square(3.84)) return false;
        Low=FMath::Min(Centre.Z,Low);
        High=FMath::Max(Centre.Z,High);
        ++Through;
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_KERNELS visible %d bottom %.2f top %.2f cm"),Through,Low,High);
    return Through>=ValeKernels::Count/2 && Low<5. && High>32. && High<47.;
}
#endif
