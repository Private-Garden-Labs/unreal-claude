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

// The four neighbours, by their own index. Each begins with the palette of
// the resident on the same rig and changes only what tells them apart.
constexpr FAdjustment Neighbours[] = {
    // Wren. Red hair, weathered skin, grey-green eyes.
    {0, "MI_Head_Echo", "Tint", 0.841, 0.791, 0.702},
    {0, "MI_Head_Echo", "CheekMult", 1.29},
    {0, "MI_Echo_Skin", "Tint", 0.741, 0.791, 0.744, 0},
    {0, "MI_Echo_Leather", "AlbedoMult", 0.41},
    {0, "MI_Hair_Cards_Blonde", "RootColor", 0.071, 0.024, 0.011, 0},
    {0, "MI_Hair_Cards_Blonde", "MidColor", 0.297, 0.092, 0.033, 0},
    {0, "MI_Hair_Cards_Blonde", "TipColor", 0.507, 0.204, 0.083, 0},
    {0, "MI_Hair_Cards_Blonde", "ColorStraitions", 0.243, 0.081, 0.031, 0},
    {0, "MI_EyeRefractive", "IrisTint", 0.447, 0.563, 0.392},
    // Osric. Grey hair and brows over an outdoor face.
    {1, "M_TwinBlast_ActionMovie_Head_Shirt", "ShirtColor", 0.246, 0.229, 0.187},
    {1, "M_TwinBlast_ActionMovie_Head_Shirt", "FabricTint", 1.21, 1.18, 1.07},
    {1, "M_TwinBlast_ActionMovie_Head_Skin", "BaseColortint", 0.691, 0.571, 0.471},
    {1, "M_TwinBlast_ActionMovie_Head_Skin", "BrightnessAdjust", 1.03},
    {1, "M_TwinBlast_ActionMovie_LowerBody", "PantsColor", 0.061, 0.066, 0.071},
    {1, "MI_TwinBlast_ActionMovie_Hair", "RootColor", 0.187, 0.182, 0.174},
    {1, "MI_TwinBlast_ActionMovie_Hair", "TipColor", 0.523, 0.511, 0.487},
    {1, "MI_TwinBlast_ActionMovie_Eyebrow", "TipColor", 0.417, 0.405, 0.383},
    // Maud. Ash-fair hair going white, brown eyes, warm from the oven.
    {2, "MI_Head_Echo", "Tint", 0.869, 0.841, 0.783},
    {2, "MI_Head_Echo", "CheekMult", 1.37},
    {2, "MI_Echo_Skin", "Tint", 0.794, 0.891, 0.909, 0},
    {2, "MI_Hair_Cards_Blonde", "RootColor", 0.163, 0.136, 0.104, 0},
    {2, "MI_Hair_Cards_Blonde", "MidColor", 0.397, 0.347, 0.281, 0},
    {2, "MI_Hair_Cards_Blonde", "TipColor", 0.623, 0.571, 0.489, 0},
    {2, "MI_Hair_Cards_Blonde", "ColorStraitions", 0.331, 0.287, 0.229, 0},
    {2, "MI_EyeRefractive", "IrisTint", 0.472, 0.301, 0.171},
    // Corin. Chestnut hair, an undyed shirt and a paler skin.
    {3, "M_TwinBlast_ActionMovie_Head_Shirt", "ShirtColor", 0.473, 0.401, 0.269},
    {3, "M_TwinBlast_ActionMovie_Head_Shirt", "FabricTint", 1.44, 1.31, 1.02},
    {3, "M_TwinBlast_ActionMovie_Head_Skin", "BaseColortint", 0.741, 0.642, 0.541},
    {3, "M_TwinBlast_ActionMovie_Head_Skin", "BrightnessAdjust", 1.157},
    {3, "M_TwinBlast_ActionMovie_LowerBody", "PantsColor", 0.137, 0.103, 0.067},
    {3, "MI_TwinBlast_ActionMovie_Hair", "RootColor", 0.079, 0.032, 0.014},
    {3, "MI_TwinBlast_ActionMovie_Hair", "TipColor", 0.361, 0.161, 0.071},
    {3, "MI_TwinBlast_ActionMovie_Eyebrow", "TipColor", 0.231, 0.107, 0.052},
};

// Neighbours follow the kernel's three residents in the shared index.
constexpr int32 FirstNeighbour = 3;

struct FWardrobe
{
    int32 Base;               // the resident on the same rig
    const TCHAR* Hat;         // or bare-headed
    uint32 Dyes[3];           // shirt, scarf and trousers, or coat and sleeves
};
constexpr FWardrobe Pegs[] = {
    {0, nullptr, {0x5f6a49, 0xa8752f, 0x3f3a33}},
    {1, TEXT("SM_WF_MillCap"), {0x33424f, 0x3d352c, 0}},
    {2, TEXT("SM_WF_KeeperBonnet"), {0xcbb994, 0x4f6f88, 0x5a4a3c}},
    {1, nullptr, {0x7b4b2d, 0x6b4c30, 0}},
};

template <int32 Count>
void Tint(USkeletalMeshComponent* Model, int32 Resident, const FAdjustment (&Table)[Count])
{
    if (!Model->GetSkeletalMeshAsset()) return;
    const auto& Slots = Model->GetSkeletalMeshAsset()->GetMaterials();
    for (int32 I=0; I<Slots.Num(); ++I)
    {
        const auto* Original = Slots[I].MaterialInterface.Get();
        if (!Original) continue;
        const FString Name = Original->GetName();
        UMaterialInstanceDynamic* Dye = nullptr;
        for (const auto& Entry : Table)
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

void Wear(USkeletalMeshComponent* Model, const TCHAR* Key, int32 Person)
{
    // Pivots were fitted to the same skeleton's reference head in the editor.
    static const FName Head(TEXT("head"));
    static const FName Uniform(TEXT("Vale.Headwear"));
    if (Model->GetBoneIndex(Head) == INDEX_NONE) return;
    for (const USceneComponent* Child : Model->GetAttachChildren())
        if (Child && Child->ComponentHasTag(Uniform)) return;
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
        UE_LOG(LogTemp, Display, TEXT("Vale resident %d wearing %s"), Person, Key);
    }
}
}

void Apply(USkeletalMeshComponent* Model, int32 ResidentIndex, bool bEcho)
{
    if (!IsValid(Model) || !Model->GetOwner() || !Model->GetSkeletalMeshAsset()) return;

    // The sample's coat was tuned for a running player. On a walking
    // resident its skirt can fling out at a sharp lane corner. Limit the
    // cloth envelope on this component, preserving the original simulation.
    Model->SetClothMaxDistanceScale(bEcho ? .81f : .44f);
    Tint(Model, ResidentIndex, Palette);
    if (bEcho)
    {
        for (USceneComponent* Child : Model->GetAttachChildren())
            if (auto* Hair = Cast<USkeletalMeshComponent>(Child))
                Tint(Hair, ResidentIndex, Palette);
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

    Wear(Model, bEcho ? (bFarmer ? TEXT("SM_WF_FieldHat") : TEXT("SM_WF_KeeperBonnet"))
                      : TEXT("SM_WF_MillCap"), ResidentIndex);
}

void ApplyNeighbour(USkeletalMeshComponent* Model, int32 Index, bool bEcho)
{
    if (!IsValid(Model) || !Model->GetOwner() || !Model->GetSkeletalMeshAsset() ||
        Index < 0 || Index >= int32(UE_ARRAY_COUNT(Pegs))) return;
    const FWardrobe& Peg = Pegs[Index];
    Model->SetClothMaxDistanceScale(bEcho ? .81f : .44f);
    Tint(Model, Peg.Base, Palette);
    Tint(Model, Index, Neighbours);
    if (bEcho)
    {
        for (USceneComponent* Child : Model->GetAttachChildren())
            if (auto* Hair = Cast<USkeletalMeshComponent>(Child))
            {
                Tint(Hair, Peg.Base, Palette);
                Tint(Hair, Index, Neighbours);
            }
        // Wren narrows her eyes at the weather. Maud has a rounder, open look.
        const bool bHill = Index == 0;
        Model->SetMorphTarget(TEXT("browDownLeft"), bHill ? .071f : .019f);
        Model->SetMorphTarget(TEXT("browDownRight"), bHill ? .118f : .008f);
        Model->SetMorphTarget(TEXT("browInnerUp"), bHill ? .009f : .131f);
        Model->SetMorphTarget(TEXT("browOuterUpLeft"), bHill ? .058f : .107f);
        Model->SetMorphTarget(TEXT("browOuterUpRight"), bHill ? .021f : .069f);
        Model->SetMorphTarget(TEXT("eyeSquintLeft"), bHill ? .223f : .049f);
        Model->SetMorphTarget(TEXT("eyeSquintRight"), bHill ? .241f : .061f);
        Model->SetMorphTarget(TEXT("cheekSquintLeft"), bHill ? .024f : .172f);
        Model->SetMorphTarget(TEXT("cheekSquintRight"), bHill ? .031f : .159f);
        Model->SetMorphTarget(TEXT("mouthDimpleRight"), bHill ? .109f : .083f);
    }
    // The three finishes were fitted to one costume section each. Keep that
    // match and change the dye alone.
    const auto& Slots = Model->GetSkeletalMeshAsset()->GetMaterials();
    for (int32 I = 0; I < Slots.Num(); ++I)
    {
        const auto* Original = Slots[I].MaterialInterface.Get();
        if (!Original) continue;
        const FString Name = Original->GetName();
        const TCHAR* Key = Finish(Name, bEcho, true);
        if (!Key) continue;
        const int32 Piece = Name.EndsWith(TEXT("_Scarf")) || Name.EndsWith(TEXT("_Arms")) ? 1 :
                            Name.EndsWith(TEXT("_Pants")) ? 2 : 0;
        const uint32 Hex = Peg.Dyes[Piece];
        auto* Cloth = Garment<UMaterialInterface>(Key);
        if (!Cloth) continue;
        auto* Dyed = UMaterialInstanceDynamic::Create(Cloth, Model);
        Dyed->SetVectorParameterValue(TEXT("Dye"), FLinearColor::FromSRGBColor(
            FColor(uint8(Hex >> 16), uint8(Hex >> 8), uint8(Hex))));
        Model->SetMaterial(I, Dyed);
    }
    if (Peg.Hat) Wear(Model, Peg.Hat, FirstNeighbour + Index);
}

static void Face(USkeletalMeshComponent* Model, double T, double Interval, float Content, bool bSpeaking)
{
    // Slowly vary the interval. Closing the eyes takes less time than opening them.
    const float Phase = float(FMath::Fmod(T + .31*FMath::Sin(T*.67), Interval));
    const float Blink = FMath::Clamp(FMath::Min(Phase/.064f, (.212f-Phase)/.148f), 0.f, 1.f);
    const float Smile = Content + (bSpeaking ? .109f : 0.f);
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

void Animate(USkeletalMeshComponent* Model, int32 ResidentIndex, double Time, bool bSpeaking)
{
    if (!IsValid(Model) || (ResidentIndex != 0 && ResidentIndex != 2)) return;
    const bool bFarm = ResidentIndex == 0;
    Face(Model, Time + (bFarm ? 1.33 : 2.64), bFarm ? 4.93 : 4.07, bFarm ? .15f : .039f, bSpeaking);
}

void AnimateNeighbour(USkeletalMeshComponent* Model, int32 Index, double Time, bool bSpeaking)
{
    // Only the Echo rig carries facial shapes.
    if (!IsValid(Model) || (Index != 0 && Index != 2)) return;
    const bool bHill = Index == 0;
    Face(Model, Time + (bHill ? 3.91 : .57), bHill ? 5.61 : 3.79, bHill ? .021f : .187f, bSpeaking);
}
}
