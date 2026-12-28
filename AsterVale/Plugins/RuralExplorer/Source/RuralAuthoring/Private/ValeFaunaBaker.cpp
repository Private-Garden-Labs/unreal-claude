#include "ValeFaunaBaker.h"
#include "Animation/Skeleton.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "AssetUtils/CreateSkeletalMeshUtil.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "Misc/PackageName.h"
#include "ReferenceSkeleton.h"
#include "Rendering/SkeletalMeshModel.h"
#include "SkeletalMeshAttributes.h"
#include "UObject/Package.h"

namespace
{
const FName SkinSlot(TEXT("Skin"));

bool CheckLevel(const FValeAnimalSkin& L, int32 BoneCount)
{
    const int32 Count = L.Points.Num();
    if (Count < 3 || Count > 500000 || L.Faces.IsEmpty() || L.ScreenSize <= 0 ||
        L.Normals.Num() != Count || L.Colours.Num() != Count || L.Coordinates.Num() != Count ||
        L.Bones.Num() != Count || L.Weights.Num() != Count)
    {
        return false;
    }
    for (int32 I=0; I<Count; ++I)
    {
        if (L.Points[I].ContainsNaN() || L.Coordinates[I].ContainsNaN() ||
            L.Normals[I].ContainsNaN() || L.Normals[I].IsNearlyZero() || L.Weights[I].ContainsNaN())
            return false;
        double Sum = 0;
        for (int32 J=0; J<3; ++J)
        {
            if (L.Weights[I][J] < 0 || L.Bones[I][J] < 0 || L.Bones[I][J] >= BoneCount) return false;
            Sum += L.Weights[I][J];
        }
        if (!FMath::IsNearlyEqual(Sum, 1., .0001)) return false;
    }
    for (const FIntVector& F : L.Faces)
    {
        if (!L.Points.IsValidIndex(F.X) || !L.Points.IsValidIndex(F.Y) || !L.Points.IsValidIndex(F.Z) ||
            FVector::CrossProduct(L.Points[F.Y]-L.Points[F.X],L.Points[F.Z]-L.Points[F.X]).IsNearlyZero(1.e-7))
            return false;
    }
    return true;
}

void Describe(FMeshDescription& D, const FReferenceSkeleton& Ref, const FValeAnimalSkin& L)
{
    FSkeletalMeshAttributes A(D);
    A.Register();
    auto Names = A.GetBoneNames();
    auto Parents = A.GetBoneParentIndices();
    auto Poses = A.GetBonePoses();
    for (int32 I=0; I<Ref.GetRawBoneNum(); ++I)
    {
        const FBoneID ID = A.CreateBone();
        Names.Set(ID, Ref.GetRawRefBoneInfo()[I].Name);
        Parents.Set(ID, Ref.GetRawRefBoneInfo()[I].ParentIndex);
        Poses.Set(ID, Ref.GetRawRefBonePose()[I]);
    }
    const FPolygonGroupID Slot = D.CreatePolygonGroup();
    A.GetPolygonGroupMaterialSlotNames().Set(Slot,SkinSlot);
    auto Positions = A.GetVertexPositions();
    auto Skin = A.GetVertexSkinWeights();
    auto Normals = A.GetVertexInstanceNormals();
    auto UV = A.GetVertexInstanceUVs();
    UV.SetNumChannels(1);
    auto Colours = A.GetVertexInstanceColors();
    D.ReserveNewVertices(L.Points.Num());
    D.ReserveNewVertexInstances(L.Faces.Num()*3);
    D.ReserveNewTriangles(L.Faces.Num());
    for (int32 I=0; I<L.Points.Num(); ++I)
    {
        const FVertexID ID = D.CreateVertex();
        Positions.Set(ID,FVector3f(L.Points[I]));
        TArray<UE::AnimationCore::FBoneWeight,TInlineAllocator<3>> Weights;
        for (int32 J=0; J<3; ++J)
        {
            if (L.Weights[I][J] > .00001)
                Weights.Emplace(uint16(L.Bones[I][J]),float(L.Weights[I][J]));
        }
        Skin.Set(ID,MakeArrayView(Weights));
    }
    for (const FIntVector& Face : L.Faces)
    {
        FVertexInstanceID Wedge[3];
        for (int32 J=0; J<3; ++J)
        {
            const int32 I = Face[J];
            Wedge[J] = D.CreateVertexInstance(FVertexID(I));
            Normals.Set(Wedge[J],FVector3f(L.Normals[I].GetSafeNormal()));
            UV.Set(Wedge[J],0,FVector2f(L.Coordinates[I]));
            const FLinearColor& C = L.Colours[I];
            Colours.Set(Wedge[J], FVector4f(C.R,C.G,C.B,C.A));
        }
        D.CreateTriangle(Slot,MakeArrayView(Wedge));
    }
}
}

USkeletalMesh* UValeFaunaBaker::BakeAnimal(const FString& Species, UMaterialInterface* Material,
    const TArray<FName>& Bones, const TArray<int32>& Parents, const TArray<FVector>& Positions,
    const TArray<FValeAnimalSkin>& Levels)
{
    using namespace UE::AssetUtils;
    if (!Material || Species.IsEmpty() || Species.Len() > 48 || Levels.IsEmpty() || Levels.Num() > 6 ||
        Bones.IsEmpty() || Bones.Num() > 128 || Bones.Num()!=Parents.Num() || Bones.Num()!=Positions.Num())
        return nullptr;
    for (const TCHAR C : Species)
        if (!FChar::IsAlnum(C) && C != TEXT('_')) return nullptr;
    TSet<FName> Unique;
    for (int32 I=0; I<Bones.Num(); ++I)
    {
        if (Bones[I].IsNone() || Unique.Contains(Bones[I]) || Positions[I].ContainsNaN() ||
            (I==0 ? Parents[I]!=INDEX_NONE : Parents[I]<0 || Parents[I]>=I)) return nullptr;
        Unique.Add(Bones[I]);
    }
    for (const FValeAnimalSkin& L : Levels)
        if (!CheckLevel(L,Bones.Num())) return nullptr;

    const FString Root = TEXT("/Game/Vale/Fauna/");
    const FString SkeletalPath = Root+TEXT("SK_")+Species;
    const FString RigPath = Root+TEXT("SKEL_")+Species;
    const bool bNewMesh = !FPackageName::DoesPackageExist(SkeletalPath);
    const bool bNewRig = !FPackageName::DoesPackageExist(RigPath);
    if (bNewRig != bNewMesh) return nullptr;

    USkeleton* Skeleton = nullptr;
    if (bNewRig)
    {
        UPackage* Package = CreatePackage(*RigPath);
        Skeleton = NewObject<USkeleton>(Package,FName(*FPackageName::GetLongPackageAssetName(RigPath)),RF_Public|RF_Standalone);
    }
    else
    {
        Skeleton = LoadObject<USkeleton>(nullptr,*RigPath);
        USkeletalMesh* Existing = LoadObject<USkeletalMesh>(nullptr,*SkeletalPath);
        if (!Skeleton || !Existing || Existing->GetSkeleton()!=Skeleton) return nullptr;
        const FReferenceSkeleton& Old = Skeleton->GetReferenceSkeleton();
        if (Old.GetRawBoneNum()!=Bones.Num()) return nullptr;
        for (int32 I=0; I<Bones.Num(); ++I)
        {
            if (Old.GetRawRefBoneInfo()[I].Name!=Bones[I] ||
                Old.GetRawRefBoneInfo()[I].ParentIndex!=Parents[I]) return nullptr;
        }
    }

    FReferenceSkeleton Ref;
    {
        FReferenceSkeletonModifier Modifier(Ref,Skeleton);
        for (int32 I=0; I<Bones.Num(); ++I)
        {
            const FVector Local = I ? Positions[I]-Positions[Parents[I]] : Positions[I];
            Modifier.Add(FMeshBoneInfo(Bones[I],Bones[I].ToString(),Parents[I]),FTransform(Local));
        }
    }
    TArray<FMeshDescription> Descriptions;
    Descriptions.SetNum(Levels.Num());
    FSkeletalMeshAssetOptions Options;
    Options.NewAssetPath = SkeletalPath;
    Options.Skeleton = Skeleton;
    Options.RefSkeleton = &Ref;
    Options.SkeletalMaterials.Emplace(Material,SkinSlot,SkinSlot);
    Options.NumSourceModels = Levels.Num();
    for (int32 Lod=0; Lod<Levels.Num(); ++Lod)
    {
        Describe(Descriptions[Lod],Ref,Levels[Lod]);
        Options.SourceMeshes.MeshDescriptions.Add(&Descriptions[Lod]);
    }
    FSkeletalMeshResults Result;
    if (CreateSkeletalMeshAsset(Options,Result)!=ECreateSkeletalMeshResult::Ok) return nullptr;

    USkeletalMesh* Mesh = Result.SkeletalMesh;
    Skeleton->Modify();
    Skeleton->UpdateReferencePoseFromMesh(Mesh);
    Mesh->Modify();
    for (int32 Lod=0; Lod<Levels.Num(); ++Lod)
    {
        FSkeletalMeshLODInfo* Info = Mesh->GetLODInfo(Lod);
        if (!Info) return nullptr;
        Info->ScreenSize.Default = Levels[Lod].ScreenSize;
        Info->LODHysteresis = FMath::Min(.012f,Levels[Lod].ScreenSize*.1f);
    }
    Mesh->PostEditChange();
    if (bNewRig) FAssetRegistryModule::AssetCreated(Skeleton);
    if (bNewMesh) FAssetRegistryModule::AssetCreated(Mesh);
    Skeleton->MarkPackageDirty();
    Mesh->MarkPackageDirty();
    return Mesh;
}

TArray<int32> UValeFaunaBaker::InspectAnimal(USkeletalMesh* Mesh)
{
    if (!Mesh || !Mesh->GetSkeleton() || !Mesh->GetImportedModel()) return {};
    TArray<int32> Report = { Mesh->GetRefSkeleton().GetRawBoneNum(),
        Mesh->GetSkeleton()->GetReferenceSkeleton().GetRawBoneNum(),Mesh->GetMaterials().Num(),
        int32(Mesh->GetHasVertexColors()) };
    for (const FSkeletalMeshLODModel& LOD : Mesh->GetImportedModel()->LODModels)
    {
        Report.Add(LOD.NumVertices);
        Report.Add(LOD.IndexBuffer.Num()/3);
        Report.Add(LOD.ActiveBoneIndices.Num());
    }
    return Report;
}
