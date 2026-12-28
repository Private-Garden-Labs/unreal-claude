#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ValeFaunaBaker.generated.h"

class USkeletalMesh;
class UMaterialInterface;

// A row is a point in the skin, in centimetres. Attribute seams have their
// own points. The indices are already in Unreal's winding order.
USTRUCT(BlueprintType)
struct FValeAnimalSkin
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FVector> Points;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FVector> Normals;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FVector2D> Coordinates;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FLinearColor> Colours;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FIntVector> Bones;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FVector> Weights;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") TArray<FIntVector> Faces;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Vale") float ScreenSize = 1.f;
};

UCLASS()
class UValeFaunaBaker : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    /** Construct or update only a matching Vale fauna asset and skeleton.
        Saving is deliberately separate so authoring can back up and inspect. */
    UFUNCTION(BlueprintCallable, Category="Vale")
    static USkeletalMesh* BakeAnimal(const FString& Species, UMaterialInterface* Material,
        const TArray<FName>& Bones, const TArray<int32>& Parents,
        const TArray<FVector>& Positions, const TArray<FValeAnimalSkin>& Levels);

    UFUNCTION(BlueprintCallable, Category="Vale")
    static TArray<int32> InspectAnimal(USkeletalMesh* Mesh);
};
