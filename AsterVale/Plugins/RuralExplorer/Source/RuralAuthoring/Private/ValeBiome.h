#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ValeBiome.generated.h"

class UPCGComponent;

/** Drive asynchronous PCG from Unreal's non-ticking Python commandlet. */
UCLASS()
class UValeBiome : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    /** Run a batch of independent components. Submit upstream and downstream batches separately. */
    UFUNCTION(BlueprintCallable, Category = "Vale|Authoring")
    static bool GenerateAndWait(const TArray<UPCGComponent*>& Components, float TimeoutSeconds = 180.0f);
};
