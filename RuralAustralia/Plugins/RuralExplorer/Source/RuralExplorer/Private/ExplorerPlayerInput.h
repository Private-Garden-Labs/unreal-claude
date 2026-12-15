#pragma once

#include "CoreMinimal.h"
#include "EnhancedPlayerInput.h"
#include "ExplorerPlayerInput.generated.h"

/** Keep the sample's gait request in sync with held keys after Enhanced Input dispatch. */
UCLASS()
class UExplorerPlayerInput : public UEnhancedPlayerInput
{
    GENERATED_BODY()

public:
    virtual void ProcessInputStack(const TArray<UInputComponent*>& Stack, float DeltaTime, bool bPaused) override;

private:
    TWeakObjectPtr<UClass> BoundClass;
    FStructProperty* State = nullptr;
    FBoolProperty* Walk = nullptr;
    FBoolProperty* Sprint = nullptr;
    void BindGaitFields(UClass* PawnClass);
};
