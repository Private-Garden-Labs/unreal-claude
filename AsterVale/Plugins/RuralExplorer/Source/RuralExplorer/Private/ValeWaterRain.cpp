#include "ValeWater.h"

#include "Camera/CameraTypes.h"
#include "Engine/World.h"
#include "ExplorerViewport.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "ProceduralMeshComponent.h"
#include "ValeShelter.h"
#include "WaterBodyComponent.h"
#include "WaterSubsystem.h"

// The exploration boom, first person, diving, bikes and survey cameras
// can all put the rendered eye a long way from the pawn.
bool AValeWaterInteractions::ObservationPoint(FMinimalViewInfo& Lens) const
{
    auto* PC = GetWorld()->GetFirstPlayerController();
    if (!PC || !PC->PlayerCameraManager) return false;
    if (auto* Local = Cast<UExplorerLocalPlayer>(PC->GetLocalPlayer())) Local->GetViewPoint(Lens);
    else PC->GetPlayerViewPoint(Lens.Location, Lens.Rotation);
    return true;
}

struct AValeWaterInteractions::FRainContacts
{
    struct FDrop
    {
        FSurfacePatch Patch;
        FVector Drift;
        TWeakObjectPtr<UWaterBodyComponent> Waves;
        float WaveDepth;
        double Gauge;
        double Age;
        double Life;
        double Size;
        double Seed;
    };

    static constexpr int32 MaxRings = 384;
    static constexpr int32 MaxCrowns = 128;
    static constexpr int32 Section = 2;
    static constexpr double Range = 2500.;
    TArray<FDrop> Drops;
    FRandomStream Stream{50339};
    double Debt = 0., Accumulated = 0.;
    int32 Capacity = 0;
    TArray<FVector> P, N;
    TArray<FVector2D> UV;
    TArray<FColor> C;
    int32 Crowns = 0, Undulating = 0;
    bool bMeasure = false;
    double Report = 0., Farthest = 0.;
    int32 Trials = 0, Hits = 0, Sheltered = 0;
    TArray<float> Microseconds;

    // Keep the index buffer stable while the shower changes density.
    // Unused slots collapse to zero area at one of the active contacts.
    void Draw(UProceduralMeshComponent* Mesh, const FVector& Eye, const FVector& Right, double Gauge)
    {
        P.Reset();
        N.Reset();
        UV.Reset();
        C.Reset();
        Crowns = Undulating = 0;
        Farthest = 0.;
        auto Quad = [&](const FVector& Centre, const FVector& A, const FVector& B,
                        const FVector& Normal, const FColor& Colour, double U)
        {
            P.Append({Centre-A-B, Centre-A+B, Centre+A+B, Centre+A-B});
            N.Append({Normal, Normal, Normal, Normal});
            UV.Append({FVector2D(U-1.,-1.), FVector2D(U-1.,1.), FVector2D(U+1.,1.), FVector2D(U+1.,-1.)});
            C.Append({Colour, Colour, Colour, Colour});
        };
        for (const auto& Drop : Drops)
        {
            const double T = Drop.Age / Drop.Life;
            FVector Point = Drop.Patch.Origin + Drop.Drift * Drop.Age;
            Point.Z = Drop.Patch.Height(Point) + Gauge - Drop.Gauge;
            const double Distance2 = FVector::DistSquared(Eye, Point);
            if (Distance2 > Range*Range) continue;
            const double Fade = Drop.Patch.Coverage(Point) *
                (1. - FMath::SmoothStep(2040.*2040., Range*Range, Distance2));
            if (Fade < .015) continue;
            if (const auto* Body = Drop.Waves.Get())
            {
                FWaveInfo Wave;
                Body->GetWaveInfoAtPosition(Point, Drop.WaveDepth, true, Wave);
                Point.Z += Wave.Height;
                ++Undulating;
            }
            Farthest = FMath::Max(Farthest, Distance2);
            const auto& Slope = Drop.Patch.Slope;
            const double Radius = (3.4 + (13. + 13.5*Drop.Size)*T);
            const FColor Colour(uint8(255.*T), uint8(255.*Drop.Seed), uint8(255.*Drop.Size), uint8(255.*Fade));
            Quad(Point, FVector(1.,0.,-Slope.X)*Radius, FVector(0.,1.,-Slope.Y)*Radius,
                 (FVector::UpVector + Slope).GetSafeNormal(), Colour, 0.);
            // A central jet and two outward beads share one small vertical
            // silhouette. Most older contacts need only the surface quad.
            if (T < .35 && Crowns < MaxCrowns)
            {
                const double Reach = 3.2 + 3.4*Drop.Size;
                const FVector Rise = FVector::UpVector * Reach;
                Quad(Point+Rise, Right*(1.46*Reach), Rise, (Eye-Point).GetSafeNormal(), Colour, 4.);
                ++Crowns;
            }
        }
        if (P.IsEmpty())
        {
            if (Capacity > 0) Mesh->ClearMeshSection(Section);
            Capacity = 0;
            return;
        }

        const int32 Needed = (P.Num()/4 + 63) / 64 * 64;
        const int32 Slots = FMath::Max(Capacity, Needed);
        const FVector Anchor = P[0];
        while (P.Num() < Slots*4)
        {
            P.Add(Anchor);
            N.Add(FVector::UpVector);
            UV.Add(FVector2D::ZeroVector);
            C.Add(FColor(0,0,0,0));
        }
        if (Needed <= Capacity)
            Mesh->UpdateMeshSection(Section, P, N, UV, C, {});
        else
        {
            Capacity = Needed;
            TArray<int32> Indices;
            Indices.Reserve(6*Capacity);
            for (int32 K = 0; K < 4*Capacity; K += 4)
                Indices.Append({K,K+1,K+2, K,K+2,K+3});
            Mesh->CreateMeshSection(Section, P, Indices, N, UV, C, {}, false);
        }
    }

    void Record(const FVector& Eye, double Amount, double Dt, double Start)
    {
        if (!bMeasure) return;
        Microseconds.Add(float((FPlatformTime::Seconds() - Start)*1.e6));
        Report += Dt;
        if (Report < .8 && (Amount >= .015 || !Drops.IsEmpty())) return;
        Microseconds.Sort();
        const int32 Last = Microseconds.Num() - 1;
        UE_LOG(LogTemp, Display, TEXT("ValeWater rain eye_cm=%.1f,%.1f,%.1f amount=%.3f attempts=%d sheltered=%d contacts=%d active=%d crowns=%d waves=%d farthest_cm=%.1f samples=%d p50_us=%.2f p95_us=%.2f"),
            Eye.X, Eye.Y, Eye.Z, Amount, Trials, Sheltered, Hits, Drops.Num(), Crowns, Undulating,
            FMath::Sqrt(Farthest), Last+1, Microseconds[Last/2], Microseconds[95*Last/100]);
        Trials = Hits = Sheltered = 0;
        Report = 0.;
        Microseconds.Reset();
    }
};

void AValeWaterInteractions::PrepareRain()
{
    if (!FApp::CanEverRender() || FParse::Param(FCommandLine::Get(), TEXT("ValeNoRainContacts")) ||
        !FPackageName::DoesPackageExist(TEXT("/Game/Vale/Water/Swim/M_RainContacts"))) return;
    auto* Surface = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Vale/Water/Swim/M_RainContacts.M_RainContacts"));
    if (!Surface) return;
    Wake->SetMaterial(FRainContacts::Section, Surface);
    Shower = MakeShared<FRainContacts>();
    Shower->bMeasure = bAudit || FParse::Param(FCommandLine::Get(), TEXT("ValeWeather"));
}

void AValeWaterInteractions::UpdateRainContacts(float DeltaSeconds)
{
    const double Amount = RainIntensity < .015f ? 0. : FMath::Min(1.f, RainIntensity);
    if (!Shower || (Amount == 0. && Shower->Drops.IsEmpty())) return;
    auto& Batch = *Shower;
    Batch.Accumulated += DeltaSeconds;
    if (Batch.Accumulated < .024) return;
    const double Dt = FMath::Min(.1, Batch.Accumulated);
    Batch.Accumulated = 0.;
    const double Start = Batch.bMeasure ? FPlatformTime::Seconds() : 0.;
    FMinimalViewInfo Lens;
    const auto* Water = UWaterSubsystem::GetWaterSubsystem(GetWorld());
    if ((Water && Water->GetCameraUnderwaterDepth() > 2.f) || !ObservationPoint(Lens))
    {
        Batch.Drops.Reset();
        Batch.Draw(Wake, FVector::ZeroVector, FVector::RightVector, LiftCm);
        return;
    }
    const FVector Eye = Lens.Location;
    const FVector Forward = Lens.Rotation.Vector();
    const double Azimuth = FMath::DegreesToRadians(Lens.Rotation.Yaw);
    const double Fan = FMath::DegreesToRadians(FMath::Clamp(.55*Lens.FOV + 4., 36., 84.));
    const double Limit = FMath::Cos(Fan + .14);
    const FVector Right(-FMath::Sin(Azimuth), FMath::Cos(Azimuth), 0.);
    for (int32 I = Batch.Drops.Num()-1; I >= 0; --I)
    {
        auto& Drop = Batch.Drops[I];
        Drop.Age += Dt;
        const FVector Delta = Drop.Patch.Origin - Eye;
        if (Drop.Age >= Drop.Life || Delta.SizeSquared() > FMath::Square(FRainContacts::Range) ||
            FVector::DotProduct(Delta, Forward) < Limit*Delta.Size())
            Batch.Drops.RemoveAtSwap(I, EAllowShrinking::No);
    }

    // Sample a cone in front of the actual lens. The distribution favours
    // nearby water without wasting a large fraction of impacts behind us.
    // Discard any work debt from a hitch and keep the swim impulse cap free.
    auto& Stream = Batch.Stream;
    Batch.Debt += 985.*Dt*Amount;
    const int32 Attempts = FMath::Min(36, FMath::FloorToInt(Batch.Debt));
    Batch.Debt -= FMath::FloorToDouble(Batch.Debt);
    const FCollisionQueryParams Sky(SCENE_QUERY_STAT(ValeRainWater), false, this);
    // Test the same upstream column as the falling streak. A shorter
    // ray can start inside a cave roof and miss its outward-facing side.
    const FVector Down = FValeShelter::RainVelocity(Wind);
    const FVector Upwind = Down * (FValeShelter::SkyReachCm / Down.Z);
    const double Pitch = FMath::Clamp(-Forward.Z, 0., 1.);
    for (int32 I = 0; I < Attempts && Batch.Drops.Num() < FRainContacts::MaxRings; ++I)
    {
        ++Batch.Trials;
        const double U = Stream.FRand();
        const double Reach = 50. + (2260. - 1750.*Pitch*Pitch)*(.54*U + .46*FMath::Sqrt(U));
        const double Angle = Azimuth + (2.*Stream.FRand()-1.)*FMath::Lerp(Fan, UE_DOUBLE_PI, Pitch*Pitch*Pitch);
        FVector Point = Eye + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.)*Reach;
        if (!Covers(Point)) continue;
        const auto Field = ValeWater::At(GetWorld(), Point);
        if (!Field.Wet || Eye.Z - Field.Surface < 1. || Eye.Z - Field.Surface > 860.) continue;
        Point.Z = Field.Surface;
        const FVector Delta = Point - Eye;
        if (FVector::DotProduct(Delta, Forward) < Limit*Delta.Size()) continue;
        // A water polygon can continue under a bank, a rock or a bridge.
        // Match the streak direction and reject occluded landing sites.
        if (GetWorld()->LineTraceTestByChannel(Point+Upwind, Point-FVector(0,0,1.5), ECC_Pawn, Sky))
        {
            ++Batch.Sheltered;
            continue;
        }
        const double Size = Stream.FRand();
        const double Life = .36 + .20*Size;
        const FVector Drift = SurfaceCurrent(Point, Field).GetClampedToMaxSize2D(210.)*.75;
        FSurfacePatch Patch;
        Patch.Sample(Point, Field, 1.7);
        if (Patch.Margin < 10. + 13.*Size + FMath::Max(0., FVector::DotProduct(Drift, Patch.ToBank)*Life)) continue;
        if (Field.Waves.IsValid()) Patch.Origin.Z = Field.Level + 1.7;
        Batch.Drops.Add({Patch, Drift, Field.Waves, Field.WaveDepth, LiftCm,
                         Dt*.7*Stream.FRand(), Life, Size, Stream.FRand()});
        ++Batch.Hits;
    }
    Batch.Draw(Wake, Eye, Right, LiftCm);
    Batch.Record(Eye, Amount, Dt, Start);
}
