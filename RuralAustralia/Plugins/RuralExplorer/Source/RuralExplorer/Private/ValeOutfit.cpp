#include "ValeOutfit.h"

#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"

namespace ValeOutfit
{
namespace
{
struct FAdjustment
{
    int32 Resident;
    const char* Surface;
    const char* Name;
    double Value;
    double Green = -1.;
    double Blue = -1.;
    double Alpha = 1.;
};

constexpr FAdjustment Palette[] = {
#include "ValeOutfit.Palette.inl"
};

void Tint(USkeletalMeshComponent* Model, int32 Resident)
{
    if (!Model->GetSkeletalMeshAsset()) return;
    const auto& Slots = Model->GetSkeletalMeshAsset()->GetMaterials();
    for (int32 I=0; I<Slots.Num(); ++I)
    {
        const auto* Original = Slots[I].MaterialInterface.Get();
        if (!Original) continue;
        const FString Name = Original->GetName();
        UMaterialInstanceDynamic* Dye = nullptr;
        for (const auto& Entry : Palette)
        {
            if (Entry.Resident != Resident || Name != UTF8_TO_TCHAR(Entry.Surface)) continue;
            if (!Dye) Dye = Model->CreateDynamicMaterialInstance(I);
            if (!Dye) break;
            const FName Param(UTF8_TO_TCHAR(Entry.Name));
            if (Entry.Green < 0.)
                Dye->SetScalarParameterValue(Param, float(Entry.Value));
            else
                Dye->SetVectorParameterValue(Param, FLinearColor(float(Entry.Value), float(Entry.Green),
                    float(Entry.Blue), float(Entry.Alpha)));
        }
    }
}

template <typename T>
T* Garment(const TCHAR* Name)
{
    const FString Package = FString(TEXT("/Game/Vale/Hamlet/Wardrobe/")) + Name;
    if (!FPackageName::DoesPackageExist(Package)) return nullptr;
    return LoadObject<T>(nullptr, *(Package + TEXT(".") + Name));
}

const TCHAR* Finish(const FString& Original, bool bEcho, bool bFarmer)
{
    if (bEcho)
    {
        if (Original == TEXT("MI_Echo_Shirt")) return bFarmer ? TEXT("MI_WF_Flax") : TEXT("MI_WF_Indigo");
        if (Original == TEXT("MI_Echo_Scarf")) return bFarmer ? TEXT("MI_WF_Madder") : TEXT("MI_WF_Sage");
        if (Original == TEXT("MI_Echo_Pants")) return TEXT("MI_WF_Twill");
    }
    else
    {
        if (Original.EndsWith(TEXT("_Coat"))) return TEXT("MI_WF_Fustian");
        if (Original.EndsWith(TEXT("_Arms"))) return TEXT("MI_WF_Suede");
    }
    return nullptr;
}
}

void Apply(USkeletalMeshComponent* Model, int32 ResidentIndex, bool bEcho)
{
    if (!IsValid(Model) || !Model->GetOwner() || !Model->GetSkeletalMeshAsset()) return;

    // The sample's coat was tuned for a running player. On a walking
    // resident its skirt can fling out at a sharp lane corner. Limit the
    // cloth envelope on this component, preserving the original simulation.
    Model->SetClothMaxDistanceScale(bEcho ? .81f : .44f);
    Tint(Model, ResidentIndex);
    if (bEcho)
    {
        for (USceneComponent* Child : Model->GetAttachChildren())
            if (auto* Hair = Cast<USkeletalMeshComponent>(Child))
                Tint(Hair, ResidentIndex);
        const bool bFarm = ResidentIndex == 0;
        Model->SetMorphTarget(TEXT("browDownLeft"), bFarm ? .124f : .012f);
        Model->SetMorphTarget(TEXT("browOuterUpRight"), bFarm ? .009f : .155f);
        Model->SetMorphTarget(TEXT("browInnerUp"), bFarm ? .018f : .088f);
        Model->SetMorphTarget(TEXT("eyeSquintLeft"), bFarm ? .176f : .095f);
        Model->SetMorphTarget(TEXT("eyeSquintRight"), bFarm ? .162f : .078f);
        Model->SetMorphTarget(TEXT("browDownRight"), bFarm ? .07f : .028f);
        Model->SetMorphTarget(TEXT("browOuterUpLeft"), bFarm ? .027f : .094f);
        Model->SetMorphTarget(TEXT("cheekSquintLeft"), bFarm ? .136f : .007f);
        Model->SetMorphTarget(TEXT("cheekSquintRight"), bFarm ? .12f : .011f);
        Model->SetMorphTarget(TEXT("mouthDimpleLeft"), bFarm ? .064f : .132f);
        Animate(Model, ResidentIndex, 0., false);
    }

    // Match original asset slots, including those with a per-character dye instance.
    const bool bFarmer = ResidentIndex == 0;
    const auto& Slots = Model->GetSkeletalMeshAsset()->GetMaterials();
    for (int32 I = 0; I < Slots.Num(); ++I)
    {
        const auto* Original = Slots[I].MaterialInterface.Get();
        if (!Original) continue;
        const TCHAR* Key = Finish(Original->GetName(), bEcho, bFarmer);
        if (!Key) continue;
        if (auto* Cloth = Garment<UMaterialInterface>(Key))
            Model->SetMaterial(I, Cloth);
    }

    // Pivots were fitted to the same skeleton's reference head in the editor.
    static const FName Head(TEXT("head"));
    static const FName Uniform(TEXT("Vale.Headwear"));
    if (Model->GetBoneIndex(Head) == INDEX_NONE) return;
    for (const USceneComponent* Child : Model->GetAttachChildren())
        if (Child && Child->ComponentHasTag(Uniform)) return;
    const TCHAR* Key = bEcho ? (bFarmer ? TEXT("SM_WF_FieldHat") : TEXT("SM_WF_KeeperBonnet"))
                             : TEXT("SM_WF_MillCap");
    if (auto* Mesh = Garment<UStaticMesh>(Key))
    {
        auto* Hat = NewObject<UStaticMeshComponent>(Model->GetOwner());
        Hat->ComponentTags.Add(Uniform);
        Hat->SetMobility(EComponentMobility::Movable);
        Hat->SetupAttachment(Model, Head);
        Hat->SetStaticMesh(Mesh);
        Hat->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Hat->SetCanEverAffectNavigation(false);
        Hat->SetCullDistance(14000.f);
        Hat->RegisterComponent();
        UE_LOG(LogTemp, Display, TEXT("Vale resident %d wearing %s"), ResidentIndex, Key);
    }
}

void Animate(USkeletalMeshComponent* Model, int32 ResidentIndex, double Time, bool bSpeaking)
{
    if (!IsValid(Model) || (ResidentIndex != 0 && ResidentIndex != 2)) return;
    const bool bFarm = ResidentIndex == 0;
    const double T = Time + (bFarm ? 1.33 : 2.64);
    // Slowly vary the interval. Closing the eyes takes less time than opening them.
    const float Phase = float(FMath::Fmod(T + .31*FMath::Sin(T*.67), bFarm ? 4.93 : 4.07));
    const float Blink = FMath::Clamp(FMath::Min(Phase/.064f, (.212f-Phase)/.148f), 0.f, 1.f);
    const float Smile = (bFarm ? .15f : .039f) + (bSpeaking ? .109f : 0.f);
    const float Speech = bSpeaking ? FMath::Max(0.f, float(.059 + .071*FMath::Sin(16.1*T)
        + .049*FMath::Sin(28.67*T) + .043*FMath::Sin(5.47*T))) : 0.f;
    auto Pose = [Model](FName Name, float Value)
    {
        if (FMath::Abs(Model->GetMorphTarget(Name)-Value) > .0015f)
            Model->SetMorphTarget(Name, Value);
    };
    static const FName BlinkL(TEXT("eyeBlinkLeft")), BlinkR(TEXT("eyeBlinkRight"));
    static const FName SmileL(TEXT("mouthSmileLeft")), SmileR(TEXT("mouthSmileRight"));
    static const FName Jaw(TEXT("jawOpen")), Mouth(TEXT("mouthFunnel"));
    Pose(BlinkL, Blink);
    Pose(BlinkR, Blink);
    Pose(SmileL, Smile);
    Pose(SmileR, Smile*.81f);
    Pose(Jaw, Speech);
    Pose(Mouth, Speech*.35f);
}
}
