#include "ValeWater.h"

#if !UE_BUILD_SHIPPING
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraTypes.h"
#include "Components/CapsuleComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DistrictSwim.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "ProceduralMeshComponent.h"
#include "Slate/SceneViewport.h"
#include "UnrealClient.h"
#include "WaterSubsystem.h"

void AValeWaterInteractions::MeasureFoam(int32& Visible, int32& Aligned, double& Worst) const
{
    Visible = Aligned = 0;
    Worst = 0.;
    const auto* Arc = Wake ? Wake->GetProcMeshSection(1) : nullptr;
    if (!Arc) return;
    UWorld* World = GetWorld();
    for (int32 I = 1; I < Arc->ProcVertexBuffer.Num(); I += 3)
    {
        const auto& Vertex = Arc->ProcVertexBuffer[I];
        if (Vertex.Color.A < 12) continue;
        ++Visible;
        const FVector At = Wake->GetComponentTransform().TransformPosition(Vertex.Position);
        const auto Field = ValeWater::At(World, At);
        if (!Field.Wet) continue;
        const double Error = FMath::Abs(Field.Surface + 2.8 - At.Z);
        Worst = FMath::Max(Worst, Error);
        if (Error < 5.) ++Aligned;
    }
}

// An optional isolated test places an existing scanned stone during play.
// The actor receives only a component tag after spawning. The same normal
// path that handles streamed level content must discover and remove it.
void AValeWaterInteractions::CheckBankSpawn(double Time)
{
    if (BankCheck == 3 || !FParse::Param(FCommandLine::Get(), TEXT("ValeWaterSpawnTest"))) return;
    const FVector Position(358., -1700., 590.);
    if (BankCheck == 0 && Time >= .2)
    {
        BeforeSpawn = BankComponents.Num();
        UStaticMesh* Stone = nullptr;
        for (const auto& Ref : BankComponents)
        {
            if (auto* Mesh = Cast<UStaticMeshComponent>(Ref.Get())) Stone = Mesh->GetStaticMesh();
            if (Stone) break;
        }
        if (!Stone) { BankCheck = 3; return; }
        FActorSpawnParameters Options;
        Options.ObjectFlags |= RF_Transient;
        auto* Actor = GetWorld()->SpawnActor<AStaticMeshActor>(Position, FRotator::ZeroRotator, Options);
        if (!Actor) { BankCheck = 3; return; }
        auto* Part = Actor->GetStaticMeshComponent();
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetStaticMesh(Stone);
        Part->ComponentTags.Add(TEXT("Vale_rock"));
        const auto Box = Stone->GetBoundingBox();
        const double Scale = 78. / FMath::Max(Box.GetExtent().X, Box.GetExtent().Y);
        FVector Centre = Position;
        Centre.Z = ValeWater::At(GetWorld(), Position).Surface;
        Actor->SetActorScale3D(FVector(Scale));
        Actor->SetActorLocation(Centre - Box.GetCenter() * Scale);
        SpawnedStone = Actor;
        BankCheck = 1;
    }
    auto Contact = [&]()
    {
        return Obstacles.ContainsByPredicate([&](const FObstacle& Site)
        {
            return FVector::DistSquared2D(Site.Centre, Position) < 1.;
        });
    };
    if (BankCheck == 1 && Time >= 2.2)
    {
        AActor* Actor = SpawnedStone.Get();
        const bool bFound = Actor && Actor->FindComponentByClass<UValeBankTerrain>();
        UE_LOG(LogTemp, Display, TEXT("ValeWater spawned initial=%d count=%d registered=%d contact=%d"),
            BeforeSpawn, BankComponents.Num(), int32(bFound), int32(Contact()));
        if (Actor) Actor->Destroy();
        BankCheck = 2;
    }
    if (BankCheck == 2 && Time >= 4.)
    {
        UE_LOG(LogTemp, Display, TEXT("ValeWater retired count=%d contact=%d"), BankComponents.Num(), int32(Contact()));
        BankCheck = 3;
    }
}

// Only activated by -ValeWaterCapture on the separate L_Hydrology fixture.
// No game input, player transformation or save files are used by normal play.
void AValeWaterInteractions::CaptureFixture()
{
    APlayerController* PC = GetWorld()->GetFirstPlayerController();
    ACharacter* Player = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
    if (!Player) return;
    // Let the selected Game Animation Sample visual replace the temporary
    // mannequin. Visit the lake and the subsurface shader before recording.
    const double T = GetWorld()->GetTimeSeconds() - 6.;
    if (T < 0.) CheckBankSpawn(T + 6.);
    if (!TestCamera.IsValid())
    {
        TestCamera = GetWorld()->SpawnActor<ACameraActor>();
        if (!TestCamera.IsValid()) return;
        TestCamera->GetCameraComponent()->SetFieldOfView(66.f);
    }
    if (T < 0.)
    {
        const FVector Eye(1240., 4520., T < -3. ? 632. : 388.);
        TestCamera->SetActorLocationAndRotation(Eye, (FVector(1300., 3910., 492.) - Eye).Rotation());
        if (PC->GetViewTarget() != TestCamera.Get()) PC->SetViewTarget(TestCamera.Get());
        return;
    }
    if (T > .8 && T < 2.95)
        Player->AddMovementInput(FVector(0, 1, 0), 1.f, true);

    struct FView
    {
        double Time;
        FVector Eye;
        FVector LookAt;
        const TCHAR* Name;
    };
    static const FView Views[] = {
        { .45, FVector(810, -1190, 776), FVector(312, -1680, 632), TEXT("Wade") },
        { 3.10, FVector(590, -1420, 828), FVector(0, -3670, 1040), TEXT("Spill") },
        { 5.20, FVector(-320, -2705, 720), FVector(204, -3615, 1096), TEXT("Impact") },
        { 7.30, FVector(1240, 4520, 578), FVector(1340, 3900, 504), TEXT("Snag") },
        { 9.40, FVector(1400, 4440, 389), FVector(1300, 3900, 506), TEXT("Subsurface") },
        { 11.50, FVector(908, -594, 1640), FVector(15, -1680, 560), TEXT("Channel") }
    };
    const int32 Index = CaptureStep / 2;
    if (Index >= UE_ARRAY_COUNT(Views))
    {
#if UE_BUILD_DEVELOPMENT
        if (T >= 31.5 && FParse::Param(FCommandLine::Get(), TEXT("ValeSunBudget")))
        {
            TestSunlight(PC, TestCamera.Get(), true);
            return;
        }
#endif
        if (T >= 24. && FParse::Param(FCommandLine::Get(), TEXT("ValeWaterRunoffTest")))
        {
            // Repeat one view at high and receding stage. The solver, collision
            // and decals run normally after each change in weather inputs.
            constexpr int32 FirstRunoff = 2 * UE_ARRAY_COUNT(Views);
            constexpr double Checkpoints[] = {24., 26.35, 27., 29., 31.};
            const int32 TestIndex = CaptureStep - FirstRunoff;
            if (TestIndex >= UE_ARRAY_COUNT(Checkpoints) || T < Checkpoints[TestIndex]) return;
            if (TestIndex == 0 || TestIndex == 2)
            {
                if (TestIndex == 0)
                {
                    const FVector Eye(525., -1880., 729.);
                    TestCamera->SetActorLocationAndRotation(Eye, (FVector(209., -2400., 601.) - Eye).Rotation());
                    TestCamera->GetCameraComponent()->SetFieldOfView(67.f);
                    PC->SetViewTarget(TestCamera.Get());
                }
                RiverGauge = TestIndex == 0 ? .94f : .22f;
                RainIntensity = TestIndex == 0 ? .83f : 0.f;
                Wind = TestIndex == 0 ? .82f : .18f;
                UpdateWeather();
            }
            else
            {
                const TCHAR* PhaseName = TestIndex == 1 ? TEXT("Peak") :
                    TestIndex == 3 ? TEXT("Receded") : TEXT("Drying");
                const FWaterField Sample = ValeWater::At(GetWorld(), FVector(55., -2290., 600.));
                const FString Filename = FString::Printf(TEXT("Hydrology_%s.png"), PhaseName);
                int32 Visible = 0, Aligned = 0;
                double Worst = 0.;
                MeasureFoam(Visible, Aligned, Worst);
                UE_LOG(LogTemp, Display, TEXT("ValeWater runoff stage=%s time=%.2f lift_cm=%.2f level_cm=%.2f wet_line_cm=%.3f marks=%d rain=%.2f visible=%d aligned=%d worst_cm=%.3f"),
                    PhaseName, T, LiftCm, Sample.Level, DryingLineCm, ActiveMarks, RainIntensity, Visible, Aligned, Worst);
                if (TestIndex != 4)
                {
                    FScreenshotRequest::RequestScreenshot(Filename, false, false);
                    const auto* Subsystem = UWaterSubsystem::GetWaterSubsystem(GetWorld());
                    const float Depth = Subsystem ? Subsystem->GetCameraUnderwaterDepth() : 0.f;
                    UE_LOG(LogTemp, Display, TEXT("ValeWater shot=%s camera_depth_cm=%.1f"), *Filename, Depth);
                }
            }
            ++CaptureStep;
            return;
        }
        if (!bTestSwimming || !TestCamera.IsValid()) return;
        if (!bTestedPlunge && T >= 13.42 && !Plunges.IsEmpty())
        {
            // Briefly bring the local Niagara grid over the plunge pool
            // before starting the separate lake swimming exercise.
            const FValePlunge& Fall = Plunges[0];
            const FVector Flow = (Fall.Pool - Fall.Lip).GetSafeNormal2D();
            const FVector Position = Fall.Pool + Flow * 310. + FVector::UpVector * (LiftCm + 123.);
            Player->SetActorLocation(Position, false, nullptr, ETeleportType::TeleportPhysics);
            bTestedPlunge = true;
        }
        if (T < 14.) return;
        // The game map's viewport has its own swim controller. The standalone
        // test world has none, so bind one to the sample's actual visual.
        auto* Client = GetWorld()->GetGameViewport();
        if (!Client || !Client->Viewport) return;
        if (!TestSwimmer.IsValid())
        {
            USkeletalMeshComponent* Body = nullptr;
            TInlineComponentArray<UChildActorComponent*> PlayerAttachments(Player);
            for (auto* Child : PlayerAttachments)
            {
                if (!Child->GetChildActor() || Child->GetFName() != TEXT("VisualOverride")) continue;
                TInlineComponentArray<USkeletalMeshComponent*> Meshes(Child->GetChildActor());
                for (auto* Part : Meshes)
                {
                    if (!Part->GetSkeletalMeshAsset() || !Part->DoesSocketExist(TEXT("pelvis"))) continue;
                    if (!Body || Part->GetNumBones() > Body->GetNumBones()) Body = Part;
                }
            }
            if (!Body) return;
            TestSwimmer = GetWorld()->SpawnActor<ADistrictSwim>();
            if (!TestSwimmer.IsValid()) return;
            TestSwimmer->Watch(PC, Body, false);
            PC->SetControlRotation(FRotator::ZeroRotator);
            Player->SetActorLocationAndRotation(FVector(-610., 3930., 474.), FRotator::ZeroRotator,
                                               false, nullptr, ETeleportType::TeleportPhysics);
            UE_LOG(LogTemp, Display, TEXT("ValeWater test swimmer=%s"), *Body->GetName());
        }
        auto Key = [&](FKey K, EInputEvent Event = IE_Pressed)
        {
            Client->InputKey(FInputKeyEventArgs(Client->Viewport, FInputDeviceId::CreateFromInternalId(0),
                K, Event, Event == IE_Released ? 0.f : 1.f, false, FPlatformTime::Cycles64()));
        };
        auto Photo = [&](const TCHAR* Name)
        {
            FScreenshotRequest::RequestScreenshot(FString(Name), false, false);
            const auto* Subsystem = UWaterSubsystem::GetWaterSubsystem(GetWorld());
            const float Depth = Subsystem ? Subsystem->GetCameraUnderwaterDepth() : 0.f;
            UE_LOG(LogTemp, Display, TEXT("ValeWater shot=%s camera_depth_cm=%.1f pawn=%s steps=%d"),
                Name, Depth, *Player->GetActorLocation().ToString(), Steps);
        };
        if (TestSwimmer->Active())
        {
            FMinimalViewInfo Pose;
            Pose.Location = TestCamera->GetActorLocation();
            Pose.Rotation = TestCamera->GetActorRotation();
            TestSwimmer->WaterView(Pose, false);
            TestCamera->SetActorLocationAndRotation(Pose.Location, Pose.Rotation);
            TestCamera->GetCameraComponent()->SetFieldOfView(Pose.FOV);
        }
        constexpr double Times[] = {14.55, 15.85, 16.20, 17.95, 18.50, 19.35, 21.75, 22.50, 23.50};
        if (SwimStep >= UE_ARRAY_COUNT(Times) || T < Times[SwimStep]) return;
        switch (SwimStep++)
        {
        case 0: Key(EKeys::W); break;
        case 1: Photo(TEXT("Hydrology_Swim.png")); break;
        case 2: Key(EKeys::C); break;
        case 3: Key(EKeys::C, IE_Released); break;
        case 4: Photo(TEXT("Hydrology_Dive.png")); break;
        case 5: Key(EKeys::SpaceBar); break;
        case 6: Key(EKeys::SpaceBar, IE_Released); Key(EKeys::W, IE_Released); break;
        case 7:
            Player->SetActorLocation(FVector(495., -1440., 624.), false, nullptr, ETeleportType::TeleportPhysics);
            break;
        case 8:
            UE_LOG(LogTemp, Display, TEXT("ValeWater resume floating=%d capsule_cm=%.1f ignore_move=%d"),
                TestSwimmer->Active(), Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(),
                PC->IsMoveInputIgnored());
            bTestSwimming = false;
            break;
        }
        return;
    }
    const FView& View = Views[Index];
    if (T < View.Time) return;
    if (!(CaptureStep % 2))
    {
        TestCamera->SetActorLocationAndRotation(View.Eye, (View.LookAt - View.Eye).Rotation());
        PC->SetViewTarget(TestCamera.Get());
        ++CaptureStep;
    }
    else if (T >= View.Time + 1.65 && !FScreenshotRequest::IsScreenshotRequested())
    {
        const auto* Subsystem = UWaterSubsystem::GetWaterSubsystem(GetWorld());
        const float Depth = Subsystem ? Subsystem->GetCameraUnderwaterDepth() : 0.f;
        const FString Name = FString::Printf(TEXT("Hydrology_%s.png"), View.Name);
        FScreenshotRequest::RequestScreenshot(Name, false, false);
        UE_LOG(LogTemp, Display, TEXT("ValeWater shot=%s camera_depth_cm=%.1f pawn=%s steps=%d"),
            *Name, Depth, *Player->GetActorLocation().ToString(), Steps);
        ++CaptureStep;
    }
}
#endif
