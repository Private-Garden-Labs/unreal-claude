#pragma once

#include "CoreMinimal.h"

class AActor;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UProceduralMeshComponent;
class UValeResidentMesh;

// A visible consequence of the completed job. Only ValeLife changes stock.
// Geometry and axes are local to the mill so the opposite bank can mirror it.
struct FValeMillDrive
{
    static bool Fit(AActor& Owner,UStaticMeshComponent& Housing,FValeMillDrive& Result);
    static UStaticMeshComponent* FitPit(AActor& Owner,UStaticMeshComponent& Pier);
    void Step(float Seconds,double Turn,const FVector& Eye,bool bStaffed,const UValeResidentMesh* Miller);
    UProceduralMeshComponent* Readout() const;
    void Stop();

#if !UE_BUILD_SHIPPING
    int32 AtHead() const { return Discharged; }
    bool Inspect(bool bDrained) const;
#endif

private:
    static constexpr int32 Count=26;
    using FPart=TWeakObjectPtr<UStaticMeshComponent>;
    FPart Frame,Lower,Upper,Stone,Nut;
    TWeakObjectPtr<UInstancedStaticMeshComponent> Cups,Loads;
    TWeakObjectPtr<UProceduralMeshComponent> Stream,CountBoard;
    FVector Foot,Head,Intake,Spout;
    double Radius=0.,Run=0.,Circuit=0.,Travel=0.,Angle=0.;
    double FeedDelay=0.,OutletDelay=0.,LastKernel=0.,Flow=0.;
    int32 Reserve=0,Discharged=0;
    uint32 Full=0;
    bool bFeeding=false,bInView=false;
    TArray<FTransform> EmptyPoses,FullPoses;
    FTransform Link(double Along) const;
    void Display();
};
