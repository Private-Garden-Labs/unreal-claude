#include "ValeWater.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2DArray.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NiagaraDataChannelAccessor.h"
#include "NiagaraDataChannelFunctionLibrary.h"
#include "NiagaraDataChannelAsset.h"
#include "ProceduralMeshComponent.h"
#include "TownSound.h"
#include "WaterZoneActor.h"

FVector AValeWaterInteractions::SurfaceCurrent(const FVector& Point, const FWaterField& Field) const
{
    const FVector Base = Field.Current;
    if (!Field.Wet || Field.HalfWidth <= 0. || Obstacles.IsEmpty()) return Base;
    const double Speed = Base.Size2D();
    if (Speed < 35. || FMath::Abs(Point.Z - Field.Surface) >= 180.) return Base;
    const FVector Forward = Base.GetSafeNormal2D();
    const FVector Side = FVector::CrossProduct(FVector::UpVector, Forward);
    double Along = 0., Across = 0.;
    for (const FObstacle& Rock : Obstacles)
    {
        const FVector Delta = Point - Rock.Centre;
        const double RadiusSq = Rock.Radius * Rock.Radius;
        const double D2 = Delta.SizeSquared2D() / RadiusSq;
        if (D2 >= 16. || FVector::DotProduct(Rock.Flow, Forward) < .75) continue;
        const double Expected = Rock.Centre.Z - FVector::DotProduct(Delta, Rock.Flow) * Rock.Grade;
        if (FMath::Abs(Field.Surface - Expected) > 60.) continue;

        // Local potential flow around a cylinder, softened inside each
        // estimated waterline and tapered to zero at four radii. Two facing
        // stones add axial speed in the gap. A leeward pocket sheds speed.
        const double X = FVector::DotProduct(Delta, Forward) / Rock.Radius;
        const double Y = FVector::DotProduct(Delta, Side) / Rock.Radius;
        const double Outer = 1. - FMath::SmoothStep(4., 16., D2);
        const double Inverse = Outer / FMath::Square(FMath::Max(1., D2));
        const double WakeLoss = FMath::SmoothStep(.4, 1.4, X) * (1. - FMath::SmoothStep(.1, 1.3, FMath::Abs(Y)));
        Along += .36 * (Y*Y - X*X) * Inverse - .16 * WakeLoss * Outer;
        Across -= .43 * X*Y * Inverse;
    }
    // Taper cross-stream corrections near the channel limit and at depth.
    // The correction never reverses flow or adds vertical momentum.
    const double Edge = 1. - FMath::SmoothStep(.64, .98, FMath::Abs(Field.Across));
    const double Surface = 1. - FMath::SmoothStep(38., 180., FMath::Abs(Field.Surface - Point.Z));
    const double CurrentScale = FMath::Min(195., Speed) * Surface;
    return Base + CurrentScale * (Forward * FMath::Clamp(Along, -.26, .26) +
        Side * (Edge * FMath::Clamp(Across, -.12, .12)));
}

void AValeWaterInteractions::Disturb(FVector Position, FVector Speed, float Radius)
{
    // Same channel and field names as WaterAdvanced's shallow-water subsystem.
    // World positions are already projected onto water. Re-tracing with a
    // blocking query would skip the project's overlap-only water volumes.
    if (!ManagedZone || !ManagedZone->WaterInfoTextureArray || !CollisionDataChannel) return;
    const auto* PC = GetWorld()->GetFirstPlayerController();
    const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
    if (!Pawn || FVector::DistSquared2D(Pawn->GetActorLocation(), Position) > FMath::Square(690.)) return;
    static const IConsoleVariable* Enabled = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ShallowWater.Enabled"));
    if (!Enabled || !Enabled->GetInt()) return;
    auto* Channel = Cast<UNiagaraDataChannelAsset>(CollisionDataChannel.Get());
    if (!Channel) return;
    FNiagaraDataChannelSearchParameters Search(Position);
    auto* Writer = UNiagaraDataChannelLibrary::WriteToNiagaraDataChannel(
        this, Channel, Search, 1, false, true, true, TEXT("ValeContact"));
    if (Writer)
    {
        Writer->WritePosition(TEXT("Position"), 0, Position);
        Writer->WriteVector(TEXT("Velocity"), 0, Speed);
        Writer->WriteFloat(TEXT("Radius"), 0, Radius);
        ++Impulses;
    }
}

void AValeWaterInteractions::UpdatePlunges(const FVector& Point, double Dt)
{
    // Break the impact line into short-lived disturbances across the lip.
    // The local solver receives only a fraction of the incoming momentum.
    // The larger air/water plume is rendered by the falling sheet material.
    PlungeAge -= Dt;
    if (PlungeAge > 0.) return;
    PlungeAge = Random.FRandRange(.078f, .145f);
    for (const FValePlunge& Fall : Plunges)
    {
        const double Drop = Fall.Lip.Z - Fall.Pool.Z;
        if (Drop < 5. || Fall.Width <= 0.f ||
            FVector::DistSquared(Point, Fall.Pool) > FMath::Square(2000.)) continue;
        const FVector Flow = (Fall.Pool - Fall.Lip).GetSafeNormal2D();
        const FVector Across = FVector::CrossProduct(FVector::UpVector, Flow);
        FVector Landing = Fall.Pool + FVector::UpVector * LiftCm;
        Landing += Flow * Random.FRandRange(22.f, 129.f);
        Landing += Across * (Fall.Width * Random.FRandRange(-.47f, .47f));
        auto Field = ValeWater::At(GetWorld(), Landing);
        if (!Field.Wet || FMath::Abs(Landing.Z - Field.Level) > 125.) continue;
        Landing.Z = Field.Surface;
        const double Splash = FMath::Clamp(FMath::Sqrt(1960. * Drop) * .105, 72., 255.);
        const double Radius = FMath::Clamp(.046 * Fall.Width, 10., 49.);
        const FVector Side = Across * Random.FRandRange(-58.f, 58.f);
        const int32 Before = Impulses;
        Disturb(Landing, Flow * (.37 * Splash) + Side - FVector::UpVector * Splash, float(Radius));
        PlungeImpulses += Impulses - Before;
        Field.Current = Field.Current * .58 + Side + Flow * (.38 * Splash);
        AddRing(Landing, Field, Random.FRandRange(.49f, .94f), false);
        ++PlungePulses;
    }
}

FVector AValeWaterInteractions::FObstacle::Crest(int32 Ribbon, double U, double Wobble, FVector& Across) const
{
    const FVector Side = FVector::CrossProduct(FVector::UpVector, Flow);
    if (Ribbon)
    {
        const double Strength = FMath::Clamp(Speed / 170., .24, 1.);
        const double Tail = U * (1.42 + 2.24 * Strength);
        Across = Side * double(Ribbon);
        return Centre + Radius * (Flow * Tail + Across * (1.04 + U * (.32 + .16 * Wobble)));
    }
    const double Angle = (U - .5) * UE_PI;
    Across = Side * FMath::Sin(Angle) - Flow * FMath::Cos(Angle);
    return Centre + Radius * (1.01 + .046 * Wobble) * Across;
}

void AValeWaterInteractions::LocateObstacles(const FVector& Point)
{
    // HISM components can span a valley. Search only their nearby instances
    // and cap the number of accents. WaterInfo still sees the entire terrain.
    constexpr double Range = 1700.;
    BankComponents.RemoveAllSwap([](const TWeakObjectPtr<UPrimitiveComponent>& Ref)
    {
        const UPrimitiveComponent* Part = Ref.Get();
        return !Part || !Part->IsRegistered();
    }, EAllowShrinking::No);
    TArray<FObstacle> Previous = MoveTemp(Obstacles);
    Obstacles.Reserve(Previous.Num());
    TArray<FObstacle> Marks;
    Marks.Reserve(24);
    auto Include = [&](const FVector& Centre, const FVector& Extent)
    {
        if (Extent.Z < 6. || FVector::DistSquared2D(Centre, Point) > FMath::Square(Range)) return;
        const auto Field = ValeWater::At(GetWorld(), Centre);
        if (!Field.Wet || FMath::Abs(Point.Z - Field.Surface) > 560.) return;
        const double Z = (Field.Surface - Centre.Z) / Extent.Z;
        if (Z > 1.04 || Z < -1. - (DryingLineCm - LiftCm + 12.) / Extent.Z) return;
        const double Radius = .73 * FMath::Sqrt(Extent.X * Extent.Y * FMath::Max(.16, 1. - Z*Z));
        if (Radius < 15. || Radius > 380.) return;
        const double Phase = FMath::Fmod(Centre.X * .037 + Centre.Y * .011, 6.28);
        Marks.Add({FVector(Centre.X, Centre.Y, Field.Surface), Field.Downstream,
            Radius, Field.Current.Size2D(), Field.Grade, Phase});
        if (Field.HalfWidth < 1. || Field.Current.Size2D() < 42. || Z < -1. || Radius > 232.) return;
        const FVector Origin(Centre.X, Centre.Y, Field.Surface + 2.8);
        Obstacles.Add({Origin, Field.Current.GetSafeNormal2D(), Radius, Field.Current.Size2D(), Field.Grade, Phase});
    };
    for (const auto& Ref : BankComponents)
    {
        const auto* Part = Ref.Get();
        if (!Part || Part->Bounds.GetBox().ComputeSquaredDistanceToPoint(Point) > FMath::Square(Range)) continue;
        if (const auto* Instances = Cast<UInstancedStaticMeshComponent>(Part))
        {
            const UStaticMesh* Mesh = Instances->GetStaticMesh();
            if (!Mesh) continue;
            const auto Local = Mesh->GetBoundingBox();
            for (const int32 Index : Instances->GetInstancesOverlappingSphere(Point, float(Range), true))
            {
                FTransform Transform;
                if (!Instances->GetInstanceTransform(Index, Transform, true)) continue;
                const FBox Bounds = Local.TransformBy(Transform);
                Include(Bounds.GetCenter(), Bounds.GetExtent());
            }
        }
        else Include(Part->Bounds.Origin, Part->Bounds.BoxExtent);
    }
    auto Rank = [&](const FObstacle& A, const FObstacle& B)
    {
        return FVector::DistSquared(A.Centre, Point) / A.Radius < FVector::DistSquared(B.Centre, Point) / B.Radius;
    };
    Marks.Sort(Rank);
    RefreshWetMarks(Marks);
    Obstacles.Sort(Rank);
    if (Obstacles.Num() > 9) Obstacles.SetNum(9, EAllowShrinking::No);
    // Sample both flanks on the same broad-phase cadence as the contact
    // search. This avoids spline queries inside the per-vertex wake loop.
    for (FObstacle& Rock : Obstacles)
    {
        const FVector Offset = FVector::CrossProduct(FVector::UpVector, Rock.Flow) * (1.13 * Rock.Radius);
        auto Flank = [&](const FVector& Sample)
        {
            const auto Field = ValeWater::At(GetWorld(), Sample);
            return Field.HalfWidth > 0. ? SurfaceCurrent(Sample, Field) : Rock.Flow * Rock.Speed;
        };
        Rock.LeftCurrent = Flank(Rock.Centre - Offset);
        Rock.RightCurrent = Flank(Rock.Centre + Offset);

        // A single tangent extrapolated over a boulder-length wake can
        // hang in the air on a bend. Cache the three strips against the
        // actual spline and reject banks or discontinuities at a fall.
        // A new ranking changes the flank currents, but the 21 spline
        // samples per stationary rock only depend on its crest and stage.
        // Keep sampling moving contacts and rebuild on a change of waterline.
        if (auto* Cached = Previous.FindByPredicate([&](const FObstacle& Old)
        {
            return Old.Centre == Rock.Centre && Old.Flow == Rock.Flow && Old.Radius == Rock.Radius &&
                Old.Grade == Rock.Grade && Old.Speed == Rock.Speed && !Old.Patches.IsEmpty();
        }))
        {
            Rock.Patches = MoveTemp(Cached->Patches);
            continue;
        }
        Rock.Patches.Reserve(3 * FObstacle::Stations);
        for (int32 Ribbon = -1; Ribbon <= 1; ++Ribbon)
        {
            for (int32 J = 0; J < FObstacle::Stations; ++J)
            {
                FVector Across;
                const double U = double(J) / (FObstacle::Stations - 1);
                FVector Place = Rock.Crest(Ribbon, U, 0., Across);
                Place.Z -= FVector::DotProduct(Place - Rock.Centre, Rock.Flow) * Rock.Grade;
                const auto Field = ValeWater::At(GetWorld(), Place);
                auto& Patch = Rock.Patches.AddDefaulted_GetRef();
                if (Field.HalfWidth > 0. && FMath::Abs(Field.Surface + 2.8 - Place.Z) <= 68. &&
                    FVector::DotProduct(Field.Downstream, Rock.Flow) > .12)
                    Patch.Sample(Place, Field, 2.8);
                else
                {
                    Patch.Origin = Place;
                    Patch.Slope = Rock.Flow * Rock.Grade;
                    Patch.Margin = -1.;
                }
            }
        }
    }
    LastBankSearch = Point;
}

void AValeWaterInteractions::RefreshWetMarks(const TArray<FObstacle>& Sites)
{
    // Local DBuffer marks darken and smooth wet contact patches. Retain the
    // scanned materials and share a small pool of projectors between banks.
    if (!WetMaterial) return;
    ActiveMarks = FMath::Min(12, Sites.Num());
    for (int32 I = 0; I < ActiveMarks; ++I)
    {
        const FObstacle& Site = Sites[I];
        if (I == WetMarks.Num())
        {
            auto* Decal = NewObject<UDecalComponent>(this, NAME_None, RF_Transient);
            Decal->SetMobility(EComponentMobility::Movable);
            Decal->DecalSize = FVector::OneVector;
            Decal->SetDecalMaterial(WetMaterial);
            Decal->CreateDynamicMaterialInstance();
            Decal->SetFadeScreenSize(.003f);
            Decal->RegisterComponent();
            WetMarks.Add(Decal);
        }
        auto* Decal = WetMarks[I].Get();
        auto* MID = Cast<UMaterialInstanceDynamic>(Decal->GetDecalMaterial());
        if (!MID) continue;
        const double Width = FMath::Min(535., Site.Radius * 1.73);
        const double Tide = FMath::Max(0., DryingLineCm - LiftCm);
        const double Spray = 7. + FMath::Min(15., Site.Speed * .071) + Tide + 6. * RainIntensity;
        const double Height = 34. + Spray + Width * FMath::Abs(Site.Grade);
        MID->SetVectorParameterValue(TEXT("Waterline"), FLinearColor(Site.Centre.X, Site.Centre.Y, Site.Centre.Z));
        MID->SetVectorParameterValue(TEXT("Slope"),
            FLinearColor(Site.Flow.X * Site.Grade, Site.Flow.Y * Site.Grade, Spray));
        MID->SetScalarParameterValue(TEXT("Width"), float(Width));
        Decal->SetWorldTransform(FTransform(FRotator(-90., 0., 0.), Site.Centre, FVector(Height, Width, Width)));
        Decal->SetVisibility(true);
    }
    for (int32 I = ActiveMarks; I < WetMarks.Num(); ++I)
        WetMarks[I]->SetVisibility(false);
}

void AValeWaterInteractions::UpdateBanks(const FVector& Point, double Dt)
{
    BankAge += Dt;
    FoamAge += Dt;
    ImpulseAge += Dt;
    if (BankAge >= .8 || FVector::DistSquared(Point, LastBankSearch) > FMath::Square(360.))
    {
        BankAge = 0.;
        LocateObstacles(Point);
        const auto* Foam = Wake->GetProcMeshSection(1);
        if (Obstacles.IsEmpty() && Foam && !Foam->ProcVertexBuffer.IsEmpty()) Wake->ClearMeshSection(1);
    }
    if (Obstacles.IsEmpty()) return;
    if (ImpulseAge >= .31)
    {
        ImpulseAge = 0.;
        const double T = GetWorld()->GetTimeSeconds();
        // Let the closest strong eddy break through the continuous river bed.
        // Keep this separate from the random stream that drives the solver.
        FRandomStream SpraySound{int32(GetTypeHash(FVector(Point.X, Point.Y, T)))};
        FVector EddySource = FVector::ZeroVector;
        double Loudest = 0.;
        for (const FObstacle& Rock : Obstacles)
        {
            const double Side = FMath::Sin(2.61*T + Rock.Phase) > 0. ? 1. : -1.;
            const FVector Normal = FVector::CrossProduct(FVector::UpVector, Rock.Flow) * Side;
            const FVector Flank = Side > 0. ? Rock.RightCurrent : Rock.LeftCurrent;
            const FVector Deflected = Flank * (.38 / Rock.Speed) + Normal * .51 - FVector::UpVector * .32;
            const FVector Contact = Rock.Centre + Normal * Rock.Radius;
            Disturb(Contact, Deflected * FMath::Min(132., Rock.Speed),
                float(FMath::Clamp(Rock.Radius * .21, 6., 23.)));
            const double Nearness = 1. - FVector::DistSquared(Point, Contact) / FMath::Square(1120.);
            if (Nearness <= 0.) continue;
            const double Surge = FMath::Clamp((Rock.Speed - 42.) / 155., 0., 1.);
            const double Exposure = FMath::Min(1., Rock.Radius / 73.);
            const double Strength = Nearness * Surge * (.42 + .58*Exposure) * (.69 + .31*RiverGauge);
            if (Strength <= Loudest) continue;
            EddySource = Contact;
            Loudest = Strength;
        }
        if (Loudest > .06 && SpraySound.FRand() < .08 + .26*Loudest)
        {
            const bool bLow = Point.Z < EddySource.Z || SpraySound.FRand() < .38f;
            const auto Cue = bLow ? TownSound::ECue::Bubbles : TownSound::ECue::Splash;
            const float Gain = float(.048 + .14*Loudest) * SpraySound.FRandRange(.76f, 1.08f);
            TownSound::Play(this, EddySource, Cue, Gain);
            if (bAudit)
                UE_LOG(LogTemp, Display, TEXT("ValeWater eddy gain=%.3f muffled=%d position=%s"),
                    Gain, bLow, *EddySource.ToString());
        }
    }
    if (FoamAge >= .067)
    {
        FoamAge = 0.;
        DrawEddies();
    }
}

void AValeWaterInteractions::DrawEddies()
{
    if (!RippleMaterial) return;
    // A pressure arc on the upstream face and two fraying wakes. This small
    // visual approximation follows spline grade and speed. Niagara supplies
    // the local surface displacement within the player's simulation grid.
    constexpr int32 Segments = 22;
    const double T = GetWorld()->GetTimeSeconds();
    TArray<FVector> P, N;
    TArray<FVector2D> Velocity;
    TArray<int32> I;
    TArray<FColor> C;
    P.Reserve(Obstacles.Num() * 3 * (Segments + 1) * 3);
    N.Reserve(P.Max());
    Velocity.Reserve(P.Max());
    C.Reserve(P.Max());
    I.Reserve(Obstacles.Num() * 3 * Segments * 12);
    for (const FObstacle& Rock : Obstacles)
    {
        const double Radius = Rock.Radius;
        const double Strength = FMath::Clamp(Rock.Speed / 170., .24, 1.);
        const double Phase = Rock.Phase - T * FMath::Min(7., Rock.Speed / Radius * 1.6);
        for (int32 Ribbon = -1; Ribbon <= 1; ++Ribbon)
        {
            const FVector Transport = Ribbon < 0 ? Rock.LeftCurrent :
                (Ribbon > 0 ? Rock.RightCurrent : Rock.Flow * (.74 * Rock.Speed));
            const FVector2D Flow = FVector2D(Transport) * .01;
            for (int32 J = 0; J <= Segments; ++J)
            {
                const double U = double(J) / Segments;
                const double Wobble = FMath::Sin(11.*U + Phase) + .47 * FMath::Cos(31.*U + 1.6*Phase);
                const double Mist = FMath::Clamp(.58 + .28*Wobble + .23*FMath::Cos(62.*U + 1.8*Phase), 0., 1.);
                FVector Across;
                FVector Centre = Rock.Crest(Ribbon, U, Wobble, Across);
                const double Key = U * (FObstacle::Stations - 1);
                const int32 At = FMath::Min(int32(Key), FObstacle::Stations - 2);
                const int32 Start = (Ribbon + 1) * FObstacle::Stations + At;
                const auto& A = Rock.Patches[Start];
                const auto& B = Rock.Patches[Start + 1];
                const double Weight = Key - At;
                const double Edge = FMath::Lerp(A.Coverage(Centre), B.Coverage(Centre), Weight);
                const FVector Slope = FMath::Lerp(A.Slope, B.Slope, Weight);
                const FVector Normal = (FVector::UpVector + Slope).GetSafeNormal();
                Across.Z = -FVector::DotProduct(Across, Slope);
                Centre.Z = FMath::Lerp(A.Height(Centre), B.Height(Centre), Weight);
                const double Fade = Ribbon ? FMath::Square(1.-U) : .6 + .4 * FMath::Sin(U*UE_PI);
                const FVector Width = Across * FMath::Min(11., Radius * (.043 + .106*Mist)) * (.32 + .68*Fade);
                const uint8 Alpha = uint8(171. * Strength * Fade * Mist * FMath::SmoothStep(.3, 1., Edge));
                const int32 K = P.Num();
                P.Append({Centre - Width, Centre, Centre + Width});
                Velocity.Append({Flow, Flow, Flow});
                N.Append({Normal, Normal, Normal});
                C.Append({FColor(85,148,147,0), FColor(198,221,214,Alpha), FColor(234,244,238,0)});
                if (J)
                    I.Append({K-3,K,K+1, K-3,K+1,K-2, K-2,K+1,K+2, K-2,K+2,K-1});
            }
        }
    }
    const auto* Section = Wake->GetProcMeshSection(1);
    if (Section && Section->ProcVertexBuffer.Num() == P.Num())
        Wake->UpdateMeshSection(1, P, N, Velocity, C, {});
    else
        Wake->CreateMeshSection(1, P, I, N, Velocity, C, {}, false);
}
