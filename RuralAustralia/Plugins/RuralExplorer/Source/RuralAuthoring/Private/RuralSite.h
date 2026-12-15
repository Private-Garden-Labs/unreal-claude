#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RuralSite.generated.h"

// Editor-only bridge. Instance edits must update the foliage actor's spatial hash as well as the render component.
UCLASS()
class URuralSite : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    // Each vector is a ground-plane disk in cm, with its radius in Z.
    UFUNCTION(BlueprintCallable, Category="Rural Australia")
    static int32 ClearGround(UWorld* World, const TArray<FVector>& Disks);

    UFUNCTION(BlueprintCallable, Category="Rural Australia")
    static void RefreshFence(AActor* Fence);
};
