#pragma once

#include "CoreMinimal.h"

class AActor;
class UProceduralMeshComponent;

// Share the same grain, tint, ballistic model and culling at both ends of a lift.
namespace ValeKernels
{
    UProceduralMeshComponent* Make(AActor* Owner);
    void Pour(UProceduralMeshComponent* Surface,const FVector& From,const FVector& To,
              double Elapsed,double Duration);
}
