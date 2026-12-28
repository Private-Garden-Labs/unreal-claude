#include "ValeWater.h"

#if UE_BUILD_DEVELOPMENT
#include "AudioMixerBlueprintLibrary.h"
#include "BuoyancyComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DistrictSwim.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/TextureRenderTarget2DArray.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "InputKeyEventArgs.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/Float16Color.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "Slate/SceneViewport.h"
#include "TextureResource.h"
#include "UnrealClient.h"
#include "WaterBodyRiverActor.h"
#include "WaterSplineComponent.h"
#include "WaterSubsystem.h"
#include "WaterZoneActor.h"

// Explicit -ValeRiverCheck runs only on the played map. It observes the normal
// viewport swim controller and the actual buoyant bodies, without spawning
// substitutes. Teleports connect the river, lake and bank test locations.
struct FValeRiverCheck
{
    enum class EPhase : uint8
    {
        Start, Stand, Wade, Enter, Drift, Lake, Dive, WakePair, Under, Rise,
        Recover, Rocks, Eddy, EddyAgain, Pool, Return, End, Details, Light
    };

    EPhase Phase = EPhase::Start;
    double Elapsed = 0., Total = 0.;
    bool bFailed = false;
    bool bDone = false;
    bool bBound = false;
    bool bRings = false;
    bool bShallow = false;
    int32 EntrySteps = 0, EntryImpulses = 0, PoolImpulses = 0, Site = 0;
    FVector Bank = FVector::ZeroVector, Entry = FVector::ZeroVector;
    FVector DriftStart = FVector::ZeroVector, Flow = FVector::ZeroVector;
    FRotator Heading = FRotator::ZeroRotator;
    TWeakObjectPtr<ADistrictSwim> Swim;
    TWeakObjectPtr<ACameraActor> Camera;
    TMap<TWeakObjectPtr<UBuoyancyComponent>, FVector> Starts;
    TArray<FVector> PreviousVertices;
    int32 DetailIndex = 0;
    int32 Exposure = 0;
    int32 WakeFrame = 0;
    int32 PassiveVertices = 0;
    float NormalTime = 1.f;
    bool bTimedWake = false, bMatchedWake = false;
    FMinimalViewInfo FirstWakeEye;
    TArray<double> WakeSamples;

    void CheckWake(AValeWaterInteractions& Water, const FVector& Position)
    {
        int32 Active = 0, Aligned = 0;
        double Worst = 0., Extent = 0.;
        const auto* Arc = Water.Wake->GetProcMeshSection(Water.TrailSection);
        if (Arc)
        {
            for (const auto& Vertex : Arc->ProcVertexBuffer)
            {
                if (Vertex.Color.A < 12) continue;
                ++Active;
                const FVector At = Water.Wake->GetComponentTransform().TransformPosition(Vertex.Position);
                const auto Info = ValeWater::At(Water.GetWorld(),At);
                const double Error = FMath::Abs(At.Z-Info.Surface-2.2);
                Extent = FMath::Max(Extent,FVector::Dist2D(Position,At));
                Worst = FMath::Max(Worst,Error);
                if (Info.Wet && Error < 3.) ++Aligned;
            }
        }
        WakeSamples.Sort();
        const int32 Count = WakeSamples.Num();
        const int32 Size = Vertices(Water.Wake,Water.TrailSection);
        const double Median = Count ? WakeSamples[Count/2] : 0.;
        const double High = Count ? WakeSamples[(Count-1)*95/100] : 0.;
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER wake passive=%d vertices=%d active=%d aligned=%d worst_cm=%.3f reach_cm=%.2f samples=%d p50_us=%.2f p95_us=%.2f"),
            PassiveVertices, Size, Active, Aligned, Worst, Extent, Count, Median, High);
        bTimedWake = PassiveVertices == 0 && Size <= 440 && Active > 15 && Aligned*10 >= Active*9 &&
            Extent > 55. && Extent < 340. && Count >= 12 && Median > 0. && High < 1500.;
    }

    // Hide only the extra trail. Keep the same player, active pose, light,
    // camera and moving water. A brief slow-motion interval lets the temporal
    // image history settle independently for the two views.
    bool WakePair(AValeWaterInteractions& Water)
    {
        ++WakeFrame;
        if (WakeFrame == 1 || WakeFrame == 13)
            Water.Wake->SetMeshSectionVisible(Water.TrailSection,WakeFrame == 13);
        if (WakeFrame == 12 || WakeFrame == 24)
        {
            const bool bOn = Water.Wake->IsMeshSectionVisible(Water.TrailSection);
            FMinimalViewInfo Lens;
            const bool bValid = Water.ObservationPoint(Lens);
            if (WakeFrame == 12)
            {
                FirstWakeEye = Lens;
                bMatchedWake = bValid && !bOn;
            }
            else
            {
                bMatchedWake = bMatchedWake && bValid && bOn &&
                    FVector::Dist(Lens.Location,FirstWakeEye.Location) < 1.5 &&
                    Lens.Rotation.Equals(FirstWakeEye.Rotation,.15) &&
                    FMath::Abs(Lens.FOV-FirstWakeEye.FOV) < .02f;
            }
            const FString File = FString::Printf(TEXT("Vale_River_Wake_%02d.png"),WakeFrame/12);
            UE_LOG(LogTemp, Display, TEXT("VALE_SHOT %s enabled=%d position=%s pitch=%.3f yaw=%.3f roll=%.3f fov=%.2f"),
                *File, int32(bOn), *Lens.Location.ToString(), Lens.Rotation.Pitch, Lens.Rotation.Yaw, Lens.Rotation.Roll, Lens.FOV);
            FScreenshotRequest::RequestScreenshot(File,false,false);
        }
        return WakeFrame > 24;
    }

    void Check(bool bPass, const TCHAR* Name)
    {
        UE_LOG(LogTemp, Display, TEXT("VALE_CHECK %s River_%s"), bPass ? TEXT("PASS") : TEXT("FAIL"), Name);
        if (!bPass) bFailed = true;
    }

    void Finish()
    {
        bDone = true;
        UE_LOG(LogTemp, Display, TEXT("VALE_RUN %s"), bFailed ? TEXT("FAIL") : TEXT("PASS"));
        FPlatformMisc::RequestExit(false, TEXT("ValeRiverCheck"));
    }

    void Next()
    {
        Phase = static_cast<EPhase>(static_cast<uint8>(Phase) + 1);
        Elapsed = 0.;
    }

    static int32 Vertices(UProceduralMeshComponent* Component, int32 Section)
    {
        const auto* Mesh = Component ? Component->GetProcMeshSection(Section) : nullptr;
        return Mesh ? Mesh->ProcVertexBuffer.Num() : 0;
    }

    static bool FindBed(UWorld* World, ACharacter* Player, FVector& At, double Stage)
    {
        At.Z = Stage + 125.;
        FHitResult Hit;
        if (!World->LineTraceSingleByChannel(Hit, At, At - FVector(0., 0., 1600.), ECC_Pawn,
                FCollisionQueryParams(SCENE_QUERY_STAT(ValeRiverBed), false, Player)) ||
            !Cast<ALandscapeProxy>(Hit.GetActor())) return false;
        At.Z = Hit.ImpactPoint.Z;
        return true;
    }

    // Sample the original rectangular gap. Exclude real rocks, bridges and
    // shallow margins from the comparison with Landscape collision.
    bool CheckTerrain(AValeWaterInteractions& Water, ACharacter* Player)
    {
        AWaterZone* Zone = Water.ManagedZone.Get();
        auto* Info = Zone ? Zone->WaterInfoTextureArray.Get() : nullptr;
        if (!Info || Info->GetFormat() != PF_FloatRGBA || Info->Slices == 0) return false;
        auto* Target = Info->GameThread_GetRenderTargetResource();
        const FBox2D Rect = Zone->GetZoneBounds2D();
        const FVector2D Pixel = Rect.GetSize() / FVector2D(Info->SizeX, Info->SizeY);
        auto Texel = [&](double X, double Y)
        {
            return FIntPoint(FMath::FloorToInt32((X - Rect.Min.X) / Pixel.X),
                             FMath::FloorToInt32((Y - Rect.Min.Y) / Pixel.Y));
        };
        const FIntRect Area(Texel(-750., -700.), Texel(750., -210.) + FIntPoint(1, 1));
        if (Area.Min.X < 0 || Area.Min.Y < 0 || Area.Max.X > Info->SizeX || Area.Max.Y > Info->SizeY) return false;
        FReadSurfaceDataFlags Flags(RCM_MinMax, CubeFace_MAX);
        Flags.SetArrayIndex(0);
        TArray<FFloat16Color> Data;
        if (!Target || !Target->ReadFloat16Pixels(Data, Flags, Area) || Data.Num() != Area.Area()) return false;
        const FVector2f Limits = Zone->GetWaterHeightExtents();
        const double GroundMin = Zone->GetGroundZMin();
        int32 TotalWet = 0, Masked = 0, NoFlow = 0, Mismatch = 0;
        TSet<int32> Heights;
        FString Report(TEXT("x_cm,y_cm,i,j,survey_cm,surface_cm,ground_cm,bed_cm,r,g,masked\n"));
        for (int32 X = -600; X <= 600; X += 100)
        {
            for (int32 Y = -600; Y <= -300; Y += 75)
            {
                const FIntPoint Index = Texel(X, Y);
                const FVector2D P = Rect.Min + Pixel * FVector2D(Index.X + .5, Index.Y + .5);
                FVector Bed(P, 0.);
                const auto Field = ValeWater::At(Water.GetWorld(), Bed);
                if (!Field.Wet || Field.HalfWidth <= 0. || !FindBed(Water.GetWorld(), Player, Bed, Field.Level) ||
                    Field.Level - Bed.Z < 49.) continue;
                const auto& Value = Data[(Index.Y - Area.Min.Y) * Area.Width() + Index.X - Area.Min.X];
                const double R = Value.R.GetFloat(), G = Value.G.GetFloat();
                const double B = Value.B.GetFloat(), A = Value.A.GetFloat();
                const double Surface = Limits.X + B * (Limits.Y - Limits.X);
                const double Ground = GroundMin + A * (Limits.Y - GroundMin);
                if (!FMath::IsFinite(Surface) || !FMath::IsFinite(Ground)) return false;
                const bool bMasked = B <= 0. || Ground > Surface + 18.;
                Heights.Add(FMath::RoundToInt32(Ground));
                ++TotalWet;
                if (bMasked) ++Masked;
                if (R == 0. && G == 0.) ++NoFlow;
                if (FMath::Abs(Field.Level - Surface) > 18.) ++Mismatch;
                Report += FString::Printf(TEXT("%.3f,%.3f,%d,%d,%.3f,%.3f,%.3f,%.3f,%.5f,%.5f,%d\n"),
                    P.X, P.Y, Index.X, Index.Y, Field.Level, Surface, Ground, Bed.Z, R, G, int32(bMasked));
            }
        }
        const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("ValeWater"));
        IFileManager::Get().MakeDirectory(*Dir, true);
        const bool bSaved = FFileHelper::SaveStringToFile(Report, *FPaths::Combine(Dir, TEXT("RiverSamples.csv")),
            FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER seam wet=%d masked=%d stagnant=%d mismatch=%d heights=%d saved=%d"),
            TotalWet, Masked, NoFlow, Mismatch, Heights.Num(), int32(bSaved));
        return bSaved && TotalWet >= 24 && Heights.Num() > 14 &&
            Masked * 10 <= TotalWet && NoFlow * 10 <= TotalWet && Mismatch * 10 <= TotalWet;
    }

    bool CheckLogs(AValeWaterInteractions& Water)
    {
        int32 River = 0, Lake = 0;
        for (const auto& Ref : Water.BuoyantObjects)
        {
            const auto* Body = Ref.Get();
            const auto* Origin = Starts.Find(Ref);
            if (!Body || !Origin) continue;
            const FVector P = Body->GetOwner()->GetActorLocation();
            const auto Field = ValeWater::At(Water.GetWorld(), P);
            const double Moved = FVector::Dist2D(P, *Origin);
            const bool bWet = Field.Wet && Body->IsInWaterBody() && Body->IsOverlappingWaterBody() &&
                FMath::Abs(P.Z - Field.Surface) < 38.;
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER timber=%s stream=%d floating=%d moved_cm=%.2f freeboard_cm=%.2f"),
                *Body->GetOwner()->GetName(), int32(Field.HalfWidth > 0.), int32(bWet), Moved, P.Z - Field.Surface);
            if (bWet && Field.HalfWidth > 0. && Moved > 185.) ++River;
            if (bWet && Field.HalfWidth == 0. && Moved < 65.) ++Lake;
        }
        return River > 0 && Lake > 0;
    }

    static bool CheckBanks(UWorld* World)
    {
        // Development audit only. Compare a bank patch against new native
        // queries around it on both sides of every sloping river segment.
        // Also time batches of 64 of these queries on the game thread.
        TArray<double> Errors, BatchUsec;
        Errors.Reserve(4608);
        double PlainSquared = 0., CurvedSquared = 0., BatchSeconds = 0.;
        int32 Pending = 0;
        bool bBounded = true;
        for (const AWaterBodyRiver* Body : TActorRange<AWaterBodyRiver>(World))
        {
            const auto* Spline = Body->GetWaterSpline();
            if (!Spline) continue;
            for (int32 I = 1; I < Spline->GetNumberOfSplinePoints(); ++I)
            for (float Offset : {.25f, .5f, .75f})
            {
                const FVector Centre = Spline->GetLocationAtSplineInputKey(I - Offset, ESplineCoordinateSpace::World);
                const auto Reach = ValeWater::At(World, Centre);
                if (Reach.HalfWidth < 100. || FMath::Abs(Reach.Grade) < .012) continue;
                const FVector Right = FVector::CrossProduct(FVector::UpVector, Reach.Downstream);
                for (double Side : {-.79, .79})
                {
                    const FVector Point = Centre + Right * (Side * Reach.HalfWidth);
                    const auto Field = ValeWater::At(World, Point);
                    if (Field.HalfWidth <= 0.) continue;
                    bBounded &= Field.BendScale >= 1. / 1.3 && Field.BendScale <= 1. / .7;
                    AValeWaterInteractions::FSurfacePatch Patch;
                    Patch.Sample(Point, Field, 0.);
                    for (int32 J = 0; J < 12; ++J)
                    {
                        const double Angle = UE_TWO_PI * J / 12.;
                        const FVector Delta = FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.) * 62.;
                        const FVector Sample = Point + Delta;
                        if (Patch.Coverage(Sample) < .5) continue;
                        const double StartTime = FPlatformTime::Seconds();
                        const auto Measured = ValeWater::At(World, Sample);
                        BatchSeconds += FPlatformTime::Seconds() - StartTime;
                        if (++Pending == 64)
                        {
                            BatchUsec.Add(BatchSeconds * 1.e6);
                            BatchSeconds = 0.;
                            Pending = 0;
                        }
                        if (Measured.HalfWidth <= 0. || FVector::DotProduct(Field.Downstream, Measured.Downstream) < .9)
                            continue;
                        const double Plain = Field.Surface - Field.Grade * FVector::DotProduct(Delta, Field.Downstream);
                        const double Error = FMath::Abs(Patch.Height(Sample) - Measured.Surface);
                        PlainSquared += FMath::Square(Plain - Measured.Surface);
                        CurvedSquared += FMath::Square(Error);
                        Errors.Add(Error);
                    }
                }
            }
        }
        if (Errors.IsEmpty() || BatchUsec.IsEmpty()) return false;
        Errors.Sort();
        BatchUsec.Sort();
        const double P95 = Errors[(Errors.Num() - 1) * 95 / 100];
        const double Cost = BatchUsec[(BatchUsec.Num() - 1) * 95 / 100];
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER banks samples=%d bounded=%d grade_rms_cm=%.4f curved_rms_cm=%.4f p95_cm=%.4f worst_cm=%.4f batches=%d p95_64_us=%.2f"),
            Errors.Num(), int32(bBounded), FMath::Sqrt(PlainSquared / Errors.Num()),
            FMath::Sqrt(CurvedSquared / Errors.Num()), P95, Errors.Last(), BatchUsec.Num(), Cost);
        return bBounded && Errors.Num() >= 500 && P95 < 3. && Cost < 2000.;
    }

    static bool CheckGrade(AValeWaterInteractions& Water)
    {
        // Use the steepest usable reach of the actual loaded rivers. Compare
        // the projected ring with direct Water queries at all 24 vertices.
        UWorld* World = Water.GetWorld();
        FWaterField Reach;
        FVector Centre = FVector::ZeroVector;
        for (const AWaterBodyRiver* Body : TActorRange<AWaterBodyRiver>(World))
        {
            const auto* Spline = Body->GetWaterSpline();
            if (!Spline) continue;
            for (int32 I = 1; I < Spline->GetNumberOfSplinePoints(); ++I)
            {
                const FVector At = Spline->GetLocationAtSplineInputKey(I - .5f, ESplineCoordinateSpace::World);
                const auto Test = ValeWater::At(World, At);
                if (Test.HalfWidth > 100. && Test.Grade > Reach.Grade)
                {
                    Centre = At;
                    Reach = Test;
                }
            }
        }
        if (!Reach.Wet) return false;
        AValeWaterInteractions::FSurfacePatch Patch;
        Patch.Sample(Centre, Reach, 1.8);
        double Flat = 0., Tilted = 0.;
        for (int32 I = 0; I < 24; ++I)
        {
            const double Angle = UE_TWO_PI * I / 24.;
            const FVector At = Centre + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.) * 62.;
            const auto Test = ValeWater::At(World, At);
            if (!Test.Wet) return false;
            Flat = FMath::Max(Flat, FMath::Abs(Reach.Surface - Test.Surface));
            Tilted = FMath::Max(Tilted, FMath::Abs(Patch.Height(At) - 1.8 - Test.Surface));
        }
        const bool bClipped = Patch.Coverage(Centre + Patch.ToBank * (Reach.HalfWidth + 18.)) == 0.;

        int32 Visible = 0, Aligned = 0;
        double Worst = 0.;
        Water.MeasureFoam(Visible, Aligned, Worst);
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER alignment grade=%.4f flat_cm=%.3f tilted_cm=%.3f clipped=%d visible=%d aligned=%d worst_cm=%.3f"),
            Reach.Grade, Flat, Tilted, int32(bClipped), Visible, Aligned, Worst);
        return CheckBanks(World) && Flat > 10. && Tilted < 5. && bClipped && Visible > 12 && Aligned * 10 >= Visible * 9;
    }

    static bool CheckResponse(AValeWaterInteractions& Water, ACharacter* Player)
    {
        int32 Wet = 0;
        bool bBounded = true;
        double Fast = 0., Slow = 0., Lateral = 0.;
        for (const auto& Rock : Water.Obstacles)
        {
            const FVector Normal = FVector::CrossProduct(FVector::UpVector, Rock.Flow);
            for (double X : {-1.65, -.78, 0., .78, 1.65, 2.2})
            {
                for (double Y : {-1.54, -.73, 0., .73, 1.54})
                {
                    if (X*X + Y*Y < 1.) continue;
                    FVector At = Rock.Centre + Rock.Radius * (Rock.Flow*X + Normal*Y);
                    const auto Field = ValeWater::At(Water.GetWorld(), At);
                    const double Speed = Field.Current.Size2D();
                    if (Field.HalfWidth <= 0. || Speed < 35. ||
                        !FindBed(Water.GetWorld(), Player, At, Field.Level) || Field.Level - At.Z < 12.) continue;
                    At.Z = Field.Surface;
                    const FVector Along = Field.Current.GetSafeNormal2D();
                    const FVector Across = FVector::CrossProduct(FVector::UpVector, Along);
                    const FVector Surface = Water.SurfaceCurrent(At, Field);
                    const FVector Correction = (Surface - Field.Current) / Speed;
                    const FVector Deep = Water.SurfaceCurrent(At - FVector(0., 0., 205.), Field);
                    const double Delta = FVector::DotProduct(Correction, Along);
                    Fast = FMath::Max(Fast, Delta);
                    Slow = FMath::Min(Slow, Delta);
                    Lateral = FMath::Max(Lateral, FMath::Abs(FVector::DotProduct(Correction, Across)));
                    bBounded = bBounded && !Surface.ContainsNaN() &&
                        FMath::IsNearlyZero(Correction.Z) && Deep.Equals(Field.Current);
                    ++Wet;
                }
            }
        }
        bBounded = bBounded && Fast <= .26001 && Slow >= -.26001 && Lateral <= .12001;
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER response samples=%d fast=%.4f slow=%.4f lateral=%.4f bounded=%d"),
            Wet, Fast, Slow, Lateral, int32(bBounded));
        return bBounded && Wet >= 4 && Fast > .02 && Slow < -.02;
    }

    // Optional -ValeSiltCheck records two real-time views in each protected
    // pocket after the full swim test. The dry player remains at the bank.
    // Derive the lens poses from the managed actors, including storm lift.
    void InspectDetail(AValeWaterInteractions& Water, APlayerController* PC, float LensDepth)
    {
        struct FDetail
        {
            const TCHAR* Label;
            const TCHAR* Tag;
            FVector Offset;
            FRotator Rotation;
        };
        static const FDetail Poses[] = {
            {TEXT("Silt_Packway"), TEXT("ValeSuspension.Aster.Packway"), {0., -354., -454.}, {9., 90., 0.}},
            {TEXT("Silt_Fen"), TEXT("ValeSuspension.Aster.Snipe"), {-253., 0., -61.}, {1., 0., 0.}},
            {TEXT("Silt_Air"), TEXT("ValeWater.Aster.Falls_Seven_Veils"), {365., 0., -94.}, {10., 180., 0.}}
        };
        if (DetailIndex == UE_ARRAY_COUNT(Poses))
        {
            if (Elapsed < .4) return;
            if (FParse::Param(FCommandLine::Get(), TEXT("ValeSunBudget"))) { Next(); return; }
            PC->SetViewTarget(PC->GetPawn());
            if (Camera.IsValid()) Camera->Destroy();
            Finish();
            return;
        }
        const auto& Pose = Poses[DetailIndex];
        const bool bFall = DetailIndex == 2;
        AActor* Selected = nullptr;
        FVector Datum = FVector::ZeroVector;
        int32 Matches = 0;
        for (const auto& Reach : Water.Reaches)
        {
            AActor* Part = Reach.Actor.Get();
            if (Part && Part->ActorHasTag(FName(Pose.Tag)))
            {
                Selected = Part;
                Datum = Reach.Datum;
                ++Matches;
            }
        }
        const auto* Mesh = Selected ? Selected->FindComponentByClass<UStaticMeshComponent>() : nullptr;
        const auto* Mat = Mesh ? Mesh->GetMaterial(0) : nullptr;
        if (Matches != 1 || !Mesh || !Mesh->GetStaticMesh() || !Mat ||
            Mat->GetName() != (bFall ? TEXT("M_BrokenWater") : TEXT("M_Suspended")) ||
            Mesh->IsCollisionEnabled() || !Mesh->IsVisible() || (bFall && Water.Plunges.IsEmpty()))
        {
            Check(false, Pose.Label);
            Finish();
            return;
        }
        const FVector Origin = bFall ? Water.Plunges[0].Pool + FVector::UpVector*Water.LiftCm :
            Selected->GetActorLocation();
        const FRotator Axis = Selected->GetActorRotation();
        const FVector Eye = Origin + Axis.RotateVector(Pose.Offset);
        auto* World = Water.GetWorld();
        if (Exposure == 0)
        {
            if (!Camera.IsValid()) Camera = World->SpawnActor<ACameraActor>();
            if (!Camera.IsValid()) { Check(false, Pose.Label); Finish(); return; }
            Camera->SetActorLocationAndRotation(Eye, Axis + Pose.Rotation);
            Camera->GetCameraComponent()->SetFieldOfView(75.f);
            PC->SetViewTarget(Camera.Get());
            if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            Exposure = 1;
            Elapsed = 0.;
            return;
        }
        if (Elapsed < (Exposure == 1 ? 1.7 : 1.24)) return;
        if (!Camera.IsValid() || PC->GetViewTarget() != Camera.Get())
        {
            Check(false, Pose.Label);
            Finish();
            return;
        }
        const FVector Actual = Camera->GetActorLocation();
        const auto Info = ValeWater::At(World, Actual);
        const double Depth = Info.Surface - Actual.Z;
        const double Error = FMath::Abs(Selected->GetActorLocation().Z - Datum.Z - Water.LiftCm);
        const bool bWet = Info.Wet && LensDepth > 27.f && Depth > 28. && FMath::Abs(Depth - LensDepth) < 22.;
        if (Exposure == 2 || !bWet)
        {
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER %s lens_cm=%.2f water_cm=%.2f error_cm=%.3f eye=%s mesh=%s"),
                Pose.Label, LensDepth, Depth, Error, *Actual.ToString(), *Mesh->GetStaticMesh()->GetName());
            Check(bWet && Error < .1 && (bFall || (Info.HalfWidth == 0. && Info.Current.Size2D() < 5.)), Pose.Label);
            if (!bWet) { Finish(); return; }
        }
        const FString Name = FString::Printf(TEXT("Vale_River_%s_%02d.png"), Pose.Label, Exposure);
        UE_LOG(LogTemp, Display, TEXT("VALE_SHOT %s camera_depth_cm=%.2f position=%s"),
            *Name, LensDepth, *Actual.ToString());
        FScreenshotRequest::RequestScreenshot(Name, false, false);
        Elapsed = 0.;
        if (++Exposure == 3)
        {
            Exposure = 0;
            ++DetailIndex;
        }
    }

    void Tick(AValeWaterInteractions& Water, float Seconds)
    {
        if (bDone) return;
        const double Dt = FMath::Clamp(double(Seconds), 0., .1);
        Elapsed += Dt;
        Total += Dt;
        UWorld* World = Water.GetWorld();
        auto* PC = World->GetFirstPlayerController();
        auto* Player = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
        auto* Client = World->GetGameViewport();
        if (!Swim.IsValid())
        {
            for (ADistrictSwim* Existing : TActorRange<ADistrictSwim>(World))
                if (Existing->Player.Get() == Player) { Swim = Existing; break; }
        }
        if (Phase == EPhase::Light ? Total > 155. || Elapsed > 82. : Total > 79. || Elapsed > 14.)
        {
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER timeout phase=%d"), int32(Phase));
            Check(false, TEXT("Timeout"));
            Finish();
            return;
        }
        if (!Player || !Swim.IsValid() || !Swim->Body.IsValid() || !Client || !Client->Viewport) return;

        auto* Move = Player->GetCharacterMovement();
        auto* Capsule = Player->GetCapsuleComponent();
        auto* System = UWaterSubsystem::GetWaterSubsystem(World);
        const float LensDepth = System ? System->GetCameraUnderwaterDepth() : -1.f;
        static const bool bListen = FParse::Param(FCommandLine::Get(), TEXT("ValeListen")) &&
            FParse::Param(FCommandLine::Get(), TEXT("NonRealtimeAudio"));
        const FVector P = Player->GetActorLocation();
        const auto Field = ValeWater::At(World, P);
        auto Key = [&](FKey K, EInputEvent Event = IE_Pressed)
        {
            Client->InputKey(FInputKeyEventArgs(Client->Viewport, FInputDeviceId::CreateFromInternalId(0),
                K, Event, Event == IE_Released ? 0.f : 1.f, false, FPlatformTime::Cycles64()));
        };
        auto Place = [&](FVector Where, FRotator Facing)
        {
            Move->StopMovementImmediately();
            Player->SetActorLocationAndRotation(Where, FRotator(0., Facing.Yaw, 0.), false, nullptr, ETeleportType::TeleportPhysics);
            PC->SetControlRotation(Facing);
        };
        auto Photo = [&](const TCHAR* Label)
        {
            const FString Name = FString::Printf(TEXT("Vale_River_%s.png"), Label);
            UE_LOG(LogTemp, Display, TEXT("VALE_SHOT %s camera_depth_cm=%.2f position=%s"),
                *Name, LensDepth, *P.ToString());
            FScreenshotRequest::RequestScreenshot(Name, false, false);
        };
        if (Phase == EPhase::Stand || Phase == EPhase::Wade || Phase == EPhase::Enter)
        {
            bRings = bRings || Vertices(Water.Wake, 0) >= 72;
            bShallow = bShallow || (Water.bWading && !Swim->Active() && Move->IsMovingOnGround());
            if (!bBound)
            {
                for (const auto& Ref : Water.Surfaces)
                {
                    if (auto* Mat = Ref.Material.Get())
                    {
                        if (Cast<UTextureRenderTarget2D>(Mat->K2_GetTextureParameterValue(TEXT("NormalAndHeight"))))
                        {
                            bBound = true;
                            break;
                        }
                    }
                }
            }
        }
        if (FScreenshotRequest::IsScreenshotRequested()) return;
        switch (Phase)
        {
        case EPhase::Start:
        {
            if (Elapsed < 4.7 || (Water.bPendingTerrain && Elapsed < 10.)) break;
            Check(CheckTerrain(Water, Player), TEXT("WaterInfo"));
            Bank = P;
            Heading = PC->GetControlRotation();
            Swim->bAuditWater = true;
            for (const auto& Ref : Water.BuoyantObjects)
                if (Ref.IsValid()) Starts.Add(Ref, Ref->GetOwner()->GetActorLocation());
            EntrySteps = Water.Steps;
            EntryImpulses = Water.StepImpulses;
            // Seek shallow footing at the Millrace bank, with deeper water
            // ahead in the same straight line used by the action mapping.
            bool bFound = false;
            for (double X : {0., -175., 195., -356., 421.})
            {
                for (double Y : {-195., -222., -165., -141., -254., -128.})
                {
                    FVector Foot(X, Y, 725.);
                    const auto Info = ValeWater::At(World, Foot);
                    if (!Info.Wet || !FindBed(World, Player, Foot, Info.Level)) continue;
                    const double Depth = Info.Surface - Foot.Z;
                    if (Depth < 23. || Depth > 54.) continue;
                    FVector Deep(X, Y - 360., Info.Level);
                    if (!FindBed(World, Player, Deep, Info.Level) || Info.Level - Deep.Z < 151.) continue;
                    Entry = Foot + FVector(0., 0., Capsule->GetScaledCapsuleHalfHeight() + 5.);
                    bFound = true;
                    break;
                }
                if (bFound) break;
            }
            Check(bFound, TEXT("Footing"));
            if (!bFound) { Finish(); return; }
            if (bListen) UAudioMixerBlueprintLibrary::StartRecordingOutput(&Water, 20.f);
            Place(Entry, FRotator(-11., -90., 0.));
            Next();
            break;
        }
        case EPhase::Stand:
            if (Elapsed < 1.15) break;
            Key(EKeys::W);
            Next();
            break;
        case EPhase::Wade:
            if (Elapsed < .77) break;
            Photo(TEXT("Wade"));
            Next();
            break;
        case EPhase::Enter:
        {
            if ((!Swim->Active() || P.Y > Entry.Y - 346.) && Elapsed < 3.75) break;
            Key(EKeys::W, IE_Released);
            const int32 Steps = Water.Steps - EntrySteps;
            const int32 Pulses = Water.StepImpulses - EntryImpulses;
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER shallows steps=%d rings=%d impulses=%d material_target=%d travel_cm=%.2f"),
                Steps, int32(bRings), Pulses, int32(bBound), FVector::Dist2D(P, Entry));
            Check(bShallow && Steps >= 2 && (Entry.Y - P.Y) > 160., TEXT("Wade"));
            Check(bBound && bRings && Pulses >= 2, TEXT("Ripples"));
            Check(Swim->Active() && Field.HalfWidth > 0. && Capsule->GetScaledCapsuleHalfHeight() < 60., TEXT("Swim"));
            Check(CheckLogs(Water), TEXT("Buoyancy"));
            DriftStart = P;
            Flow = Field.Current.GetSafeNormal2D();
            PC->SetControlRotation(FRotator(-1., 8., 0.));
            Next();
            break;
        }
        case EPhase::Drift:
        {
            if (Elapsed < 2.45) break;
            const double Progress = FVector::DotProduct(P - DriftStart, Flow);
            PassiveVertices = Vertices(Water.Wake,Water.TrailSection);
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER drift_cm=%.2f current_cm_s=%.2f"), Progress, Swim->Drift.Size2D());
            Check(Swim->Active() && Swim->Drift.Size2D() > 45. && Progress > 47., TEXT("Current"));
            Photo(TEXT("Drift"));
            Next();
            break;
        }
        case EPhase::Lake:
        {
            if (Elapsed < .4) break;
            FVector Mere(-17700., -2300., 480.);
            const auto Info = ValeWater::At(World, Mere);
            Check(Info.Wet && Info.HalfWidth == 0., TEXT("Mere"));
            Mere.Z = Info.Level - 53.;
            Place(Mere, FRotator(-3., 116., 0.));
            Key(EKeys::W);
            Next();
            break;
        }
        case EPhase::Dive:
            if (Elapsed > .70 && Vertices(Water.Wake,Water.TrailSection) > 0)
                WakeSamples.Add(Water.WakeMicros);
            if (Elapsed < 2.15) break;
            Check(Swim->Active() && Field.HalfWidth == 0. && LensDepth < 20., TEXT("LakeSwim"));
            CheckWake(Water,P);
            Photo(TEXT("Swim"));
            NormalTime = World->GetWorldSettings()->TimeDilation;
            World->GetWorldSettings()->SetTimeDilation(.0001f);
            Next();
            break;
        case EPhase::WakePair:
            if (!WakePair(Water)) break;
            World->GetWorldSettings()->SetTimeDilation(NormalTime);
            Key(EKeys::C);
            Next();
            break;
        case EPhase::Under:
        {
            if (Elapsed < 1.87) break;
            Key(EKeys::C, IE_Released);
            const int32 FishVertices = Vertices(Swim->Shoal, 0);
            const int32 Remaining = Vertices(Water.Wake,Water.TrailSection);
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER wake_decay submerged=%d matched=%d"),
                Remaining, int32(bMatchedWake));
            Check(bTimedWake && bMatchedWake && Remaining == 0, TEXT("SwimWake"));
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER dive_cm=%.2f lens_cm=%.2f fish_vertices=%d"),
                Swim->Depth, LensDepth, FishVertices);
            Check(Swim->Subsurface && Swim->Depth > 90. && LensDepth > 55., TEXT("Dive"));
            Check(FishVertices > 0, TEXT("Fish"));
            Photo(TEXT("Dive"));
            Key(EKeys::SpaceBar);
            Next();
            break;
        }
        case EPhase::Rise:
            if (Elapsed < 2.45 || (Elapsed < 4. && (Swim->Subsurface || LensDepth > 0.f))) break;
            Key(EKeys::SpaceBar, IE_Released);
            Key(EKeys::W, IE_Released);
            Check(Swim->Active() && !Swim->Subsurface && Swim->Depth < 30. && LensDepth < 20., TEXT("Surface"));
            Place(Bank + FVector(0., 0., 7.), Heading);
            Next();
            break;
        case EPhase::Recover:
            if (Elapsed < 1.25) break;
            if (bListen)
            {
                UAudioMixerBlueprintLibrary::StopRecordingOutput(&Water, EAudioRecordingExportType::WavFile,
                    TEXT("Vale_Swim_01"), TEXT(""));
                UE_LOG(LogTemp, Display, TEXT("VALE_MIX Vale_Swim_01 palette River and Mere"));
            }
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER recovery capsule_cm=%.1f walking=%d ignored=%d"),
                Capsule->GetScaledCapsuleHalfHeight(), int32(Move->IsMovingOnGround()), int32(PC->IsMoveInputIgnored()));
            Check(!Swim->Active() && !PC->IsMoveInputIgnored() && Move->IsMovingOnGround() &&
                FMath::Abs(Capsule->GetScaledCapsuleHalfHeight() - 94.) < 1., TEXT("Recovery"));
            Photo(TEXT("Bank"));
            Next();
            break;
        case EPhase::Rocks:
        {
            if (Elapsed < .95) break;
            // Each station is near a real stream-edge assembly. Let normal
            // proximity logic select the wet component and render its wakes.
            static const FVector2D Sites[] = {
                {1830., -810.}, {4220., -475.}, {11240., -740.}, {150., -1420.}, {8380., -239.}
            };
            const auto* Arc = Water.Wake ? Water.Wake->GetProcMeshSection(1) : nullptr;
            if (Site == 0 || !Arc || Arc->ProcVertexBuffer.IsEmpty() || Water.Obstacles.IsEmpty() ||
                Swim->Active() || Water.ActiveMarks == 0)
            {
                while (Site < UE_ARRAY_COUNT(Sites))
                {
                    FVector Foot(Sites[Site++], 770.);
                    const auto Info = ValeWater::At(World, Foot);
                    if (!Info.Wet || !FindBed(World, Player, Foot, Info.Level) || Info.Level - Foot.Z > 104.) continue;
                    Place(Foot + FVector(0., 0., 100.), FRotator(-7., 8., 0.));
                    Elapsed = 0.;
                    return;
                }
                Check(false, TEXT("RockContacts"));
                Phase = EPhase::Pool;
                Elapsed = 0.;
                break;
            }
            const auto& Rock = Water.Obstacles[0];
            const FVector Side = FVector::CrossProduct(FVector::UpVector, Rock.Flow);
            FVector Eye = Rock.Centre - Rock.Flow*(346. + .8*Rock.Radius);
            for (double Sign : {1., -1.})
            {
                const FVector Candidate = Eye + Side*(Sign*217.);
                const auto Info = ValeWater::At(World, Candidate);
                if (Info.Wet && FVector::DistSquared2D(Candidate, P) > FMath::Square(133.))
                {
                    Eye = Candidate;
                    Eye.Z = Info.Level;
                    break;
                }
            }
            Eye.Z += 94.;
            Camera = World->SpawnActor<ACameraActor>();
            Check(Camera.IsValid(), TEXT("RockContacts"));
            if (!Camera.IsValid()) { Finish(); return; }
            Camera->SetActorLocationAndRotation(Eye, (Rock.Centre - Eye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(68.f);
            PC->SetViewTarget(Camera.Get());
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER rock_site=%d radius_cm=%.2f speed_cm_s=%.2f eye=%s centre=%s"),
                Site, Rock.Radius, Rock.Speed, *Eye.ToString(), *Rock.Centre.ToString());
            Next();
            break;
        }
        case EPhase::Eddy:
        {
            if (Elapsed < 1.85) break;
            const auto* Arc = Water.Wake ? Water.Wake->GetProcMeshSection(1) : nullptr;
            if (Arc)
                for (const auto& Vertex : Arc->ProcVertexBuffer) PreviousVertices.Add(Vertex.Position);
            Photo(TEXT("Eddy_01"));
            Next();
            break;
        }
        case EPhase::EddyAgain:
        {
            if (Elapsed < 1.36) break;
            const auto* Arc = Water.Wake ? Water.Wake->GetProcMeshSection(1) : nullptr;
            double Displaced = 0.;
            if (Arc)
            {
                const int32 Count = FMath::Min(PreviousVertices.Num(), Arc->ProcVertexBuffer.Num());
                for (int32 I = 0; I < Count; ++I)
                    Displaced = FMath::Max(Displaced, FVector::Dist(PreviousVertices[I], Arc->ProcVertexBuffer[I].Position));
            }
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER rocks=%d marks=%d wake_vertices=%d displacement_cm=%.2f"),
                Water.Obstacles.Num(), Water.ActiveMarks, PreviousVertices.Num(), Displaced);
            const bool bAligned = CheckGrade(Water);
            Check(CheckResponse(Water, Player) && bAligned && Camera.IsValid() && PC->GetViewTarget() == Camera.Get() &&
                Water.ActiveMarks > 0 && !PreviousVertices.IsEmpty() && Displaced > .05, TEXT("Eddies"));
            Photo(TEXT("Eddy_02"));
            Next();
            break;
        }
        case EPhase::Pool:
        {
            if (Elapsed < .45) break;
            PC->SetViewTarget(Player);
            if (Camera.IsValid()) Camera->Destroy();
            if (Water.Plunges.IsEmpty()) { Check(false, TEXT("Plunge")); Finish(); return; }
            const auto& Fall = Water.Plunges[0];
            const FVector Down = (Fall.Pool - Fall.Lip).GetSafeNormal2D();
            FVector Impact = Fall.Pool + Down*335.;
            Impact.Z = ValeWater::At(World, Impact).Level - 54.;
            Place(Impact, FRotator(23., (-Down).Rotation().Yaw, 0.));
            PoolImpulses = Water.PlungeImpulses;
            Next();
            break;
        }
        case EPhase::Return:
            if (Elapsed < 1.9) break;
            UE_LOG(LogTemp, Display, TEXT("VALE_RIVER plume impulses=%d"), Water.PlungeImpulses - PoolImpulses);
            Check(Water.PlungeImpulses > PoolImpulses, TEXT("Plunge"));
            Photo(TEXT("Plunge"));
            Next();
            break;
        case EPhase::End:
            if (Elapsed < .45) break;
            if (FVector::DistSquared2D(P, Bank) > FMath::Square(1000.))
            {
                Place(Bank + FVector(0., 0., 7.), Heading);
                return;
            }
            if (Elapsed < 1.65) break;
            Check(!Swim->Active() && !PC->IsMoveInputIgnored() && Move->IsMovingOnGround(), TEXT("Return"));
            if (FParse::Param(FCommandLine::Get(), TEXT("ValeSiltCheck"))) Next();
            else if (FParse::Param(FCommandLine::Get(), TEXT("ValeSunBudget"))) { Phase = EPhase::Light; Elapsed = 0.; }
            else Finish();
            break;
        case EPhase::Details:
            InspectDetail(Water, PC, LensDepth);
            break;
        case EPhase::Light:
            if (!Camera.IsValid()) Camera = World->SpawnActor<ACameraActor>();
            if (const auto Result = Water.TestSunlight(PC, Camera.Get(), false); Result.IsSet())
            {
                Check(Result.GetValue(), TEXT("Caustics"));
                PC->SetViewTarget(Player);
                if (Camera.IsValid()) Camera->Destroy();
                Finish();
            }
            break;
        }
    }
};

void AValeWaterInteractions::RunRiverCheck(float DeltaSeconds)
{
    if (!RiverCheck) RiverCheck = MakeShared<FValeRiverCheck>();
    RiverCheck->Tick(*this, DeltaSeconds);
}
#endif
