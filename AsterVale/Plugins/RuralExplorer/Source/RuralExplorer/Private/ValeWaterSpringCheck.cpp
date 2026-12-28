#include "ValeWater.h"

#if !UE_BUILD_SHIPPING
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "MaterialShared.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "StaticMeshResources.h"

// Called once alongside an explicitly requested WaterInfo capture. Use
// the resident LOD0 buffers, including platform vertex colours and UVs.
// The generator retains these small CPU buffers on the two jets only.
void AValeWaterInteractions::CaptureSprings(const FString& ZoneName) const
{
    int32 Count = 0;
    int32 Valid = 0;
    int32 Exported = 0;
    FString Data = FString::Printf(TEXT("version,2,%.3f,%.3f\n"), LiftCm, double(GaugeSpanCm));
    for (const FReach& Reach : Reaches)
    {
        const AActor* SpringActor = Reach.Actor.Get();
        if (!SpringActor || !SpringActor->ActorHasTag(TEXT("Vale.Generated.Springs"))) continue;
        ++Count;
        const UStaticMeshComponent* Stream = Cast<UStaticMeshComponent>(SpringActor->GetRootComponent());
        UStaticMesh* Mesh = Stream ? Stream->GetStaticMesh().Get() : nullptr;
        const FStaticMeshRenderData* Render = Mesh ? Mesh->GetRenderData() : nullptr;
        const UMaterialInterface* Surface = Stream ? Stream->GetMaterial(0) : nullptr;
        const FMaterialResource* Material = Surface ? Surface->GetMaterialResource(GMaxRHIShaderPlatform) : nullptr;
        const int32 LODCount = Render ? Render->LODResources.Num() : 0;
        const bool bCPU = Mesh && Mesh->bAllowCPUAccess;
        const bool bVisible = Stream && Stream->IsVisible() && !SpringActor->IsHidden();
        const bool bCollision = Stream && Stream->IsCollisionEnabled();
        const bool bMoves = Stream && Stream->bEvaluateWorldPositionOffset;
        const bool bCompiled = Material && Material->HasValidGameThreadShaderMap();
        const bool bWPO = Material && Material->MaterialUsesWorldPositionOffset_GameThread();
        const bool bTranslucent = Material && IsTranslucentBlendMode(Material->GetBlendMode());
        const bool bReady = bCPU && LODCount == 1 && bVisible && !bCollision && bMoves && bCompiled && bWPO && bTranslucent;
        UE_LOG(LogTemp, Display, TEXT("ValeWater spring_resource actor=%s mesh=%s cpu=%d lods=%d visible=%d collision=%d ")
            TEXT("motion=%d material=%s resource=%d compiled=%d wpo=%d translucent=%d"),
            *SpringActor->GetName(),*GetNameSafe(Mesh),bCPU,LODCount,bVisible,bCollision,bMoves,
            *GetNameSafe(Surface),Material != nullptr,bCompiled,bWPO,bTranslucent);
        // A missing shader is a failed check. Retain any safe CPU geometry for
        // independent diagnosis of the contact, without counting it as valid.
        if (!bCPU || !LODCount || !Surface)
        {
            UE_LOG(LogTemp, Warning, TEXT("ValeWater spring buffers unavailable on %s"), *SpringActor->GetName());
            continue;
        }

        const auto& LOD = Render->LODResources[0];
        const auto& Positions = LOD.VertexBuffers.PositionVertexBuffer;
        const auto& UVs = LOD.VertexBuffers.StaticMeshVertexBuffer;
        const auto& Colours = LOD.VertexBuffers.ColorVertexBuffer;
        const uint32 Vertices = Positions.GetNumVertices();
        if (LOD.Sections.Num() != 1 || LOD.Sections[0].MaterialIndex != 0 || !Vertices ||
            !Positions.GetAllowCPUAccess() || !UVs.GetAllowCPUAccess() || !Colours.GetAllowCPUAccess() ||
            !Positions.GetVertexData() || !UVs.GetTexCoordData() || !Colours.GetVertexData() ||
            UVs.GetNumTexCoords() < 1 || UVs.GetNumVertices() != Vertices || Colours.GetNumVertices() != Vertices)
        {
            UE_LOG(LogTemp, Warning, TEXT("ValeWater spring attributes absent actor=%s sections=%d vertices=%u/%u/%u ")
                TEXT("uvs=%u cpu=%d/%d/%d buffers=%d/%d/%d"), *SpringActor->GetName(), LOD.Sections.Num(),
                Vertices, uint32(UVs.GetNumVertices()), uint32(Colours.GetNumVertices()), uint32(UVs.GetNumTexCoords()),
                int32(Positions.GetAllowCPUAccess()), int32(UVs.GetAllowCPUAccess()), int32(Colours.GetAllowCPUAccess()),
                Positions.GetVertexData()!=nullptr, UVs.GetTexCoordData()!=nullptr, Colours.GetVertexData()!=nullptr);
            continue;
        }

        const FTransform Pose = Stream->GetComponentTransform();
        const FVector Origin = Pose.GetLocation();
        const FVector Scale = Pose.GetScale3D();
        const FRotator SourceRotation = Pose.Rotator();
        const FVector Expected = Reach.Datum + FVector(0.,0.,LiftCm);
        const double ErrorCm = FVector::Dist(Origin,Expected);
        Data.Appendf(TEXT("site,%s,%s,%d,%u,%.5f,%.5f,%.5f,%.7f,%.7f,%.7f,%.6f,%.6f,%.6f,%.6f\n"),
            *Mesh->GetPathName(), *Surface->GetPathName(), LOD.GetNumTriangles(), Vertices,
            Origin.X, Origin.Y, Origin.Z, SourceRotation.Yaw, SourceRotation.Pitch, SourceRotation.Roll,
            Scale.X, Scale.Y, Scale.Z, ErrorCm);
        for (uint32 Index = 0; Index < Vertices; ++Index)
        {
            const FVector3f P = Positions.VertexPosition(Index);
            const FVector2f UV = UVs.GetVertexUV(Index,0);
            const FColor Colour = Colours.VertexColor(Index);
            Data.Appendf(TEXT("v,%.6f,%.6f,%.6f,%.8f,%.8f,%d,%d,%d,%d\n"),
                double(P.X),double(P.Y),double(P.Z),double(UV.X),double(UV.Y),
                int32(Colour.R),int32(Colour.G),int32(Colour.B),int32(Colour.A));
        }
        ++Exported;
        if (bReady) ++Valid;
    }
    if (!Count) return;
    const FString File = FPaths::Combine(FPaths::ProjectSavedDir(),TEXT("ValeWater"),ZoneName+TEXT(".springs.csv"));
    const bool bSaved = (Count == Exported) &&
        FFileHelper::SaveStringToFile(Data,*File,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    UE_LOG(LogTemp, Display, TEXT("ValeWater spring_geometry count=%d valid=%d saved=%d lift_cm=%.1f path=%s"),
        Count,Valid,bSaved,LiftCm,*File);
}
#endif
