#include "ValeWater.h"

#if UE_BUILD_DEVELOPMENT
#include "Camera/CameraTypes.h"
#include "Engine/TextureRenderTarget2DArray.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Math/Float16Color.h"
#include "Misc/Crc.h"
#include "TextureResource.h"
#include "UnrealClient.h"
#include "WaterBodyManager.h"
#include "WaterMeshComponent.h"
#include "WaterSubsystem.h"
#include "WaterZoneActor.h"

namespace
{
// The distant lens looks down the near-bank cut. A second lower lens is
// the control at the opposite end of the fallen spruce. Inspect the same
// stored texels from both views to distinguish visibility from hydraulics.
void InspectPlankwayPixels(AWaterZone& Zone, const FString& Label)
{
    UTextureRenderTarget2DArray* Texture = Zone.WaterInfoTextureArray.Get();
    if (!Texture || Texture->GetFormat() != PF_FloatRGBA || Texture->Slices < 1) return;
    const FBox2D Rect = Zone.GetZoneBounds2D();
    const FVector2D Span = Rect.GetSize();
    if (Span.X <= 0. || Span.Y <= 0.) return;
    auto Texel = [&](double X, double Y)
    {
        return FIntPoint(FMath::FloorToInt((X - Rect.Min.X) * Texture->SizeX / Span.X),
                         FMath::FloorToInt((Y - Rect.Min.Y) * Texture->SizeY / Span.Y));
    };
    const FIntRect Patch(Texel(-700., -17300.), Texel(1500., -15000.));
    if (Patch.Min.X < 0 || Patch.Min.Y < 0 || Patch.Max.X > Texture->SizeX || Patch.Max.Y > Texture->SizeY ||
        Patch.Width() < 4 || Patch.Height() < 4) return;
    FTextureRenderTargetResource* Resource = Texture->GameThread_GetRenderTargetResource();
    TArray<FFloat16Color> Data;
    FReadSurfaceDataFlags Flags(RCM_MinMax, CubeFace_MAX);
    Flags.SetArrayIndex(0);
    if (!Resource || !Resource->ReadFloat16Pixels(Data, Flags, Patch) || Data.Num() != Patch.Area())
    {
        UE_LOG(LogTemp, Warning, TEXT("ValeWater plankway readback unavailable on %s"), *Label);
        return;
    }
    const FVector2f Levels = Zone.GetWaterHeightExtents();
    const double Floor = Zone.GetGroundZMin();
    const auto Bed = [&](const FFloat16Color& P) {return Floor + (Levels.Y - Floor) * P.A.GetFloat();};
    const auto Stage = [&](const FFloat16Color& P)
    {
        return P.B.GetFloat() > 0.f ? Levels.X + (Levels.Y - Levels.X) * double(P.B.GetFloat()) : Bed(P) - 256.;
    };
    auto Sample = [&](double X, double Y) -> const FFloat16Color&
    {
        const FIntPoint Local = Texel(X,Y) - Patch.Min;
        return Data[Local.Y*Patch.Width()+Local.X];
    };
    const auto& Upper = Sample(620., -16031.);
    const auto& Lower = Sample(-51., -16374.);
    const auto& Mid = Sample(300., -16600.);
    int32 Wet = 0;
    for (const FFloat16Color& P : Data) if (Stage(P) > Bed(P)) ++Wet;
    const uint32 Hash = FCrc::MemCrc32(Data.GetData(), Data.Num()*int32(sizeof(FFloat16Color)));
    UE_LOG(LogTemp, Display, TEXT("ValeWater plankway_pixels %s wet=%d/%d crc=%08x upper_bed=%.2f upper_depth=%.2f ")
        TEXT("lower_bed=%.2f lower_depth=%.2f bridge_bed=%.2f bridge_stage=%.2f bridge_depth=%.2f"),
        *Label,Wet,Data.Num(),Hash,Bed(Upper),Stage(Upper)-Bed(Upper),Bed(Lower),Stage(Lower)-Bed(Lower),
        Bed(Mid),Stage(Mid),Stage(Mid)-Bed(Mid));
}
}

void AValeWaterInteractions::RestorePlankwayView()
{
    if (!bHidPlankwaySurface) return;
    auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    if (PC && ManagedZone)
        PC->HiddenPrimitiveComponents.Remove(ManagedZone->GetWaterMeshComponent());
    bHidPlankwaySurface = false;
}

// Runs only inside the explicit Gorge survey. Leave the normal 3.6 s
// survey capture untouched. The 'off' control excludes one render proxy
// from this player only, keeping waves, exposure, fog and river state live.
void AValeWaterInteractions::TestPlankwayView()
{
    auto* PC = GetWorld()->GetFirstPlayerController();
    UWaterMeshComponent* Sheet = ManagedZone ? ManagedZone->GetWaterMeshComponent() : nullptr;
    FMinimalViewInfo Lens;
    const bool bLens = PC && Sheet && ObservationPoint(Lens);
    const int32 Number = !bLens ? 0 :
        FVector::DistSquared(Lens.Location, FVector(620., -16031., 1992.)) < 100. ? 19 :
        FVector::DistSquared(Lens.Location, FVector(-51., -16374., 1792.)) < 100. ? 20 : 0;
    const double Now = FPlatformTime::Seconds();
    if (PlankwayCamera != Number)
    {
        RestorePlankwayView();
        PlankwayCamera = Number;
        PlankwayPhase = 0;
        PlankwayElapsed = 0.;
        PlankwayFrame = Now;
    }
    if (!Number || PlankwayPhase >= 5) return;
    PlankwayElapsed += FMath::Min(.08, Now-PlankwayFrame);
    PlankwayFrame = Now;
    constexpr double Times[] = {.75, 1.01, 1.56, 1.86, 2.98};
    if (PlankwayElapsed >= 3.28)
    {
        RestorePlankwayView();
        PlankwayPhase = 5;
        return;
    }
    if (PlankwayElapsed < Times[PlankwayPhase] || FScreenshotRequest::IsScreenshotRequested()) return;
    const int32 Phase = PlankwayPhase++;
    if (Phase == 1)
    {
        if (!PC->HiddenPrimitiveComponents.Contains(Sheet))
        {
            PC->HiddenPrimitiveComponents.Add(Sheet);
            bHidPlankwaySurface = true;
        }
        return;
    }
    if (Phase == 3)
    {
        RestorePlankwayView();
        ManagedZone->MarkForRebuild(EWaterZoneRebuildFlags::All, this);
        if (auto* Manager = UWaterSubsystem::GetWaterBodyManager(GetWorld())) Manager->RequestGPUDataRebuild();
        return;
    }
    const FString Label = FString::Printf(TEXT("Vale_River_Deck_%02d_%s"), Number,
        Phase == 0 ? TEXT("On") : Phase == 2 ? TEXT("Off") : TEXT("Rebuilt"));
    FHitResult Overhead;
    GetWorld()->LineTraceSingleByChannel(Overhead, Lens.Location + FVector(0.,0.,2500.), Lens.Location,
        ECC_Pawn, FCollisionQueryParams(SCENE_QUERY_STAT(ValePlankwayRoof),false,this));
    const auto Field = ValeWater::At(GetWorld(), Lens.Location);
    const auto* Water = UWaterSubsystem::GetWaterSubsystem(GetWorld());
    UE_LOG(LogTemp, Display, TEXT("ValeWater plankway_view %s t=%.3f eye=%s lift=%.2f field=%d level=%.2f width=%.2f ")
        TEXT("underwater=%.2f roof=%s roof_z=%.2f visible=%d hidden=%d recent=%d tile=%.2f tess=%d lod=%.3f"),
        *Label,PlankwayElapsed,*Lens.Location.ToString(),LiftCm,Field.Wet,Field.Surface,Field.HalfWidth*2.,
        Water ? Water->GetCameraUnderwaterDepth() : 0.f,*GetNameSafe(Overhead.GetActor()),Overhead.ImpactPoint.Z,
        Sheet->IsVisible(),PC->HiddenPrimitiveComponents.Contains(Sheet),Sheet->WasRecentlyRendered(.15f),
        Sheet->GetTileSize(),Sheet->GetTessellationFactor(),Sheet->GetLODScale());
    if (Phase != 2) InspectPlankwayPixels(*ManagedZone, Label);
    FScreenshotRequest::RequestScreenshot(Label + TEXT(".png"),false,false);
}
#endif
