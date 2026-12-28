#include "ExplorerPlayerInput.h"

#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "UObject/UnrealType.h"

void UExplorerPlayerInput::BindGaitFields(UClass* PawnClass)
{
    BoundClass = PawnClass;
    Walk = Sprint = nullptr;
    State = FindFProperty<FStructProperty>(PawnClass, TEXT("CharacterInputState"));
    if (!State) return;

    // Blueprint structure members have generated suffixes in cooked builds.
    for (TFieldIterator<FBoolProperty> Field(State->Struct); Field; ++Field)
    {
        const FString Name = Field->GetName();
        if (Name.StartsWith(TEXT("WantsToWalk_"))) Walk = *Field;
        if (Name.StartsWith(TEXT("WantsToSprint_"))) Sprint = *Field;
    }
    ensureMsgf(Walk && Sprint, TEXT("Check S_PlayerInputState after updating the animation sample"));
}

void UExplorerPlayerInput::ProcessInputStack(const TArray<UInputComponent*>& Stack, float DeltaTime, bool bPaused)
{
    Super::ProcessInputStack(Stack, DeltaTime, bPaused);
    APawn* Pawn = GetOuterAPlayerController()->GetPawn();
    if (!Pawn) return;
    if (BoundClass.Get() != Pawn->GetClass()) BindGaitFields(Pawn->GetClass());
    if (!State || !Walk || !Sprint) return;

    // The sample's sprint action clears the walk toggle. Resolve both flags
    // together so a short tap or key release always returns to a walk.
    const bool bShift = IsPressed(EKeys::LeftShift) || IsPressed(EKeys::RightShift);
    const bool bSprint = !bPaused && (bShift || IsPressed(EKeys::Gamepad_LeftShoulder));
    void* Input = State->ContainerPtrToValuePtr<void>(Pawn);
    Sprint->SetPropertyValue_InContainer(Input, bSprint);
    Walk->SetPropertyValue_InContainer(Input, !bSprint);
}
