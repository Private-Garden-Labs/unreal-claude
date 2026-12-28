#pragma once

#if !UE_BUILD_SHIPPING
#include "CoreMinimal.h"

class UInstancedStaticMeshComponent;

// Transient, isolated comparison of the components the player can see.
// Every intervention is restored before the next survey. No CVar changes.
class FValeLayerComparison
{
public:
    bool Begin(UWorld* World);
    void Select(int32 Step);
    int32 Size() const;
    const TCHAR* Label(int32 Step) const;
    void Finish();
private:
    struct FRow
    {
        TWeakObjectPtr<UInstancedStaticMeshComponent> Mesh;
        int32 Kind=0;
        bool bShadow=false;
        int32 Start=0,End=0;
        int32 Wind=0;
        uint8 Invalidation=0;
        bool bDistanceLighting=false;
    };
    TArray<FRow> Rows;
    bool bBoughs=false;
};
#endif
