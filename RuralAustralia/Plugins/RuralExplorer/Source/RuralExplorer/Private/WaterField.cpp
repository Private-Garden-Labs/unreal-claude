#include "WaterField.h"

#include "Engine/World.h"
#include "WaterBodyManager.h"
#include "WaterBodyRiverComponent.h"
#include "WaterSplineComponent.h"

namespace
{
    double SurfaceGradeScale(const UWaterSplineComponent* Spline, float Key,
        const FVector& Right, double Across, double Grade)
    {
        // A bank parallel to the channel gains or loses Across * turn in
        // length along a bend. Divide the rise by that shorter or longer run.
        // Two tangents approximate the turn, with a bound for tight corners.
        if (FMath::Abs(Grade) < .012 || FMath::Abs(Across) < 12.) return 1.;
        const float A = FMath::Max(0.f, Key - .02f);
        const float B = FMath::Min(Spline->GetNumberOfSplinePoints() - 1.f, Key + .02f);
        const FVector Start = Spline->GetTangentAtSplineInputKey(A, ESplineCoordinateSpace::World);
        const FVector End = Spline->GetTangentAtSplineInputKey(B, ESplineCoordinateSpace::World);
        const double Span = .5 * (B - A) * (Start.Size2D() + End.Size2D());
        if (Span < 1.) return 1.;
        const double Turn = FVector::DotProduct(Right, End.GetSafeNormal2D() - Start.GetSafeNormal2D());
        return 1. / FMath::Clamp(1. - Across * Turn / Span, .7, 1.3);
    }
}

FWaterField ValeWater::At(const UWorld* World, const FVector& Position)
{
    FWaterField Result;
    if (!World) return Result;
    FWaterBodyManager::ForEachWaterBodyComponent(World, [&](UWaterBodyComponent* Body)
    {
        const EWaterBodyType Type = Body->GetWaterBodyType();
        if (Type != EWaterBodyType::Lake && Type != EWaterBodyType::River && Type != EWaterBodyType::Ocean) return true;
        if (!Body->Bounds.GetBox().IsInsideXY(Position)) return true;
        const UWaterSplineComponent* Spline = Body->GetWaterSpline();
        if (!Spline || Spline->GetNumberOfSplinePoints() < 2) return true;

        // Water's nearest-info query extends a surface past its physical bounds.
        // Reject points outside the surveyed river ribbon or closed lake shore.
        float Key = Body->FindInputKeyClosestToWorldLocation(Position);
        if (Type == EWaterBodyType::River)
        {
            // Water's nearest point is three-dimensional. Project the stage
            // along the local tangent before the second query. This gives
            // the exact XY projection on a straight grade and a close first
            // estimate on a bend, independent of how deep the swimmer is.
            const FVector First = Spline->GetLocationAtSplineInputKey(Key, ESplineCoordinateSpace::World);
            const double Vertical = FMath::Abs(First.Z - Position.Z);
            if (Vertical > 2.)
            {
                const FVector Tangent = Spline->GetDirectionAtSplineInputKey(Key, ESplineCoordinateSpace::World);
                const FVector Offset = Position - First;
                const double Projected = (Offset.X * Tangent.X + Offset.Y * Tangent.Y) * Tangent.Z /
                    FMath::Max(.0001, Tangent.SizeSquared2D());
                const double Stage = First.Z + FMath::Clamp(Projected, -Vertical, Vertical);
                Key = Body->FindInputKeyClosestToWorldLocation(FVector(Position.X, Position.Y, Stage));
            }
        }
        const FVector Center = Spline->GetLocationAtSplineInputKey(Key, ESplineCoordinateSpace::World);
        const FVector Direction = Spline->GetDirectionAtSplineInputKey(Key, ESplineCoordinateSpace::World);
        const FVector Delta = Position - Center;
        const FVector Right = FVector::CrossProduct(FVector::UpVector, Direction).GetSafeNormal();
        const double Across = FVector::DotProduct(Right, Delta);
        double HalfWidth = 0;
        if (const auto* River = Cast<UWaterBodyRiverComponent>(Body))
        {
            HalfWidth = River->GetRiverWidthAtSplineInputKey(Key) * 0.5;
            if (HalfWidth <= 0 || FMath::Abs(Across) > HalfWidth) return true;
            const double Along = FVector::DotProduct(Delta, Direction.GetSafeNormal2D());
            if ((Key < 1.e-3 && Along < -1.) ||
                (Key > Spline->GetNumberOfSplinePoints() - 1.001 && Along > 1.)) return true;
        }
        // The survey stores closed contours counter-clockwise. A lake fills
        // the interior, an ocean fills the exterior inside its zone bounds.
        else if (Type == EWaterBodyType::Ocean ? Across > 0. : Across < 0.) return true;

        constexpr auto Flags = EWaterBodyQueryFlags::ComputeLocation | EWaterBodyQueryFlags::ComputeVelocity |
            EWaterBodyQueryFlags::IncludeWaves | EWaterBodyQueryFlags::SimpleWaves;
        const auto Query = Body->TryQueryWaterInfoClosestToWorldLocation(Position, Flags, Key);
        if (!Query.HasValue() || Query.GetValue().IsInExclusionVolume()) return true;
        const auto& Water = Query.GetValue();
        const double Plane = Water.GetWaterPlaneLocation().Z;
        // At an inlet, prefer the river velocity at the same height as the lake.
        if (Result.Wet && (Result.Level > Plane + 1. ||
            (FMath::Abs(Result.Level - Plane) <= 1. && Result.HalfWidth > 0.))) return true;
        Result.Wet = true;
        Result.BodyIndex = Body->GetWaterBodyIndex();
        Result.Level = Plane;
        Result.Surface = Water.GetWaterSurfaceLocation().Z;
        Result.Centre = Center;
        Result.Downstream = Direction.GetSafeNormal2D();
        Result.HalfWidth = HalfWidth;
        Result.Across = HalfWidth > 0. ? Across / HalfWidth : 0.;
        Result.Grade = HalfWidth > 0. ? -Direction.Z / FMath::Max(.01, Direction.Size2D()) : 0.;
        Result.BendScale = SurfaceGradeScale(Spline, Key, Right, Across, Result.Grade);
        Result.Current = Water.GetVelocity();
        const bool bWaves = EnumHasAnyFlags(Water.GetQueryFlags(), EWaterBodyQueryFlags::ComputeDepth) && Body->HasWaves();
        Result.Waves = bWaves ? Body : nullptr;
        Result.WaveDepth = bWaves ? Water.GetWaterPlaneDepth() : 0.f;
        return true;
    });
    return Result;
}
