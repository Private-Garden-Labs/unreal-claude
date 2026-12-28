#pragma once

#include "CoreMinimal.h"
#include "ValeLife.h"

class AActor;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;

// Non-authoritative, reversible view of this season's harvest. A replay,
// load or accepted server snapshot can move directly to any projection.
struct FValeRushScene
{
    void Install(AActor& Owner);
    void Show(const FValeRushes& Crop);
    static FString At(const FValeState& State,const FVector& Here);
#if !UE_BUILD_SHIPPING
    bool Inspect(int Step) const;
#endif
private:
    TWeakObjectPtr<UInstancedStaticMeshComponent> Standing[3], Rail[2];
    TWeakObjectPtr<UStaticMeshComponent> Stubble[3], Thread, Frame, Cover[2];
    int32 Shown=-1;
};
