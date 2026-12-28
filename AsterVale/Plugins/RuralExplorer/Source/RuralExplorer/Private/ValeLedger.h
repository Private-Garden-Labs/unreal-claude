#pragma once

#include "CoreMinimal.h"

class AActor;
class UProceduralMeshComponent;
class USceneComponent;
struct FValeState;

// SM_WF_Ledger has a fixed +X face and its own post collision. Only the
// writing changes. One component, one lit material and no tick of its own.
namespace ValeLedger
{
    UProceduralMeshComponent* Mount(AActor& Owner, USceneComponent* Board);
    FString Account(const FValeState& State);
    void Write(UProceduralMeshComponent& Surface, const FValeState& State);
    void WriteMill(UProceduralMeshComponent& Surface,const FValeState& State);

#if !UE_BUILD_SHIPPING
    bool Matches(UProceduralMeshComponent* Surface, const FValeState& State, const FString& LastAccount);
    bool MillMatches(UProceduralMeshComponent* Surface,const FValeState& State);
#endif
}
