#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ValeEditorTasks.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

/** Project-local helpers for operations missing from Unreal Python. */
UCLASS()
class UValeEditorTasks final : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category = "Vale|Authoring")
    static bool Advance(UWorld* World, bool FinishCompilation=false);

    /** One persistent static instance group, with world-space survey poses. */
    UFUNCTION(BlueprintCallable, Category = "Vale|Authoring")
    static UInstancedStaticMeshComponent* MakeGroup(UWorld* World, UStaticMesh* Mesh,
        const TArray<FTransform>& Poses, int32 VisibleCM, bool Solid);
};
