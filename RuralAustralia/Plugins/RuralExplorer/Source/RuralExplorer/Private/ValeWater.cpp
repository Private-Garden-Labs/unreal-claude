#include "ValeWater.h"

#include "BuoyancyComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/Level.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/TextureRenderTarget2DArray.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "LandscapeComponent.h"
#include "LandscapeProxy.h"
#include "Misc/App.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "TownSound.h"
#include "WaterBodyActor.h"
#include "WaterBodyManager.h"
#include "WaterMeshComponent.h"
#include "WaterSubsystem.h"
#include "WaterTerrainComponent.h"
#include "WaterZoneActor.h"

#if !UE_BUILD_SHIPPING
#include "HAL/FileManager.h"
#include "Math/Float16Color.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "TextureResource.h"

// Optional diagnostics. A readback stalls the renderer, so this is a single
// explicit request in a test process, never part of interaction or gameplay.
static void ValeSaveWaterInfo(AWaterZone& Zone)
{
    UTextureRenderTarget2DArray* Texture = Zone.WaterInfoTextureArray.Get();
    if (!Texture || Texture->GetFormat() != PF_FloatRGBA || Texture->Slices < 1)
    {
        UE_LOG(LogTemp, Warning, TEXT("ValeWater pixel readback requires an RGBA16f WaterInfo array"));
        return;
    }
    FTextureRenderTargetResource* Resource = Texture->GameThread_GetRenderTargetResource();
    TArray<FFloat16Color> Data;
    FReadSurfaceDataFlags Flags(RCM_MinMax, CubeFace_MAX);
    Flags.SetArrayIndex(0);
    if (!Resource || !Resource->ReadFloat16Pixels(Data, Flags) || Data.Num() != Texture->SizeX * Texture->SizeY)
    {
        UE_LOG(LogTemp, Warning, TEXT("ValeWater readback failed for %s"), *Zone.GetName());
        return;
    }
    const FBox2D Rect = Zone.GetZoneBounds2D();
    const FVector2f Levels = Zone.GetWaterHeightExtents();
    const FString Folder = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("ValeWater"));
    IFileManager::Get().MakeDirectory(*Folder, true);
    const FString Base = FPaths::Combine(Folder, Zone.GetName());
    const FString Header = FString::Printf(
        TEXT("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n")
        TEXT("%d,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n"),
        Texture->SizeX, Texture->SizeY, Rect.Min.X, Rect.Min.Y, Rect.Max.X, Rect.Max.Y,
        Levels.X, Levels.Y, Zone.GetGroundZMin());
    const TArrayView64<const uint8> Bytes(reinterpret_cast<const uint8*>(Data.GetData()),
                                        int64(Data.Num()) * sizeof(FFloat16Color));
    const bool bSaved = FFileHelper::SaveArrayToFile(Bytes, *(Base + TEXT(".rgba16f"))) &&
        FFileHelper::SaveStringToFile(Header, *(Base + TEXT(".csv")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    UE_LOG(LogTemp, Display, TEXT("ValeWater pixels saved=%d count=%d path=%s"), bSaved, Data.Num(), *Base);
}
#endif

bool UValeBankTerrain::IsBank(const UPrimitiveComponent* Component)
{
    return Component && (Component->ComponentHasTag(TEXT("Vale_rock")) ||
        Component->ComponentHasTag(TEXT("Vale_scree")) ||
        Component->ComponentHasTag(TEXT("Vale_fallen")) ||
        Component->ComponentHasTag(TEXT("ValeWaterTerrain")));
}

TArray<UPrimitiveComponent*> UValeBankTerrain::GetTerrainPrimitives() const
{
    auto Selected = Super::GetTerrainPrimitives();
    Selected.RemoveAllSwap([](const UPrimitiveComponent* Part) { return !IsBank(Part); });
    return Selected;
}

FBox2D UValeBankTerrain::GetTerrainBounds() const
{
    FBox2D Bounds(ForceInit);
    for (const UPrimitiveComponent* Part : GetTerrainPrimitives())
    {
        const FBox Box = Part->Bounds.GetBox();
        Bounds += FVector2D(Box.Min);
        Bounds += FVector2D(Box.Max);
    }
    return Bounds;
}

AValeWaterInteractions::AValeWaterInteractions()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Water")));
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PostPhysics;
}

int32 AValeWaterInteractions::RegisterBank(AActor* Actor, bool bLate)
{
    if (!IsValid(Actor) || Actor->IsActorBeingDestroyed() || Actor->GetWorld() != GetWorld()) return 0;
    const bool bWhole = Actor->ActorHasTag(TEXT("ValeWaterTerrain"));
    TInlineComponentArray<UPrimitiveComponent*> Parts(Actor);
    int32 Selected = 0;
    for (auto* Part : Parts)
    {
        if (!Part || !Part->IsRegistered()) continue;
        if (!bWhole && !UValeBankTerrain::IsBank(Part)) continue;
        const FBox Bounds = Part->Bounds.GetBox();
        if (ManagedZone && !ManagedZone->GetZoneBounds2D().Intersect(
            FBox2D(FVector2D(Bounds.Min), FVector2D(Bounds.Max)))) continue;
        if (bLate) BankComponents.AddUnique(Part);
        else BankComponents.Add(Part);
        ++Selected;
    }
    // A PCG tile may intersect two catchments. Register terrain once, but
    // give both managers their own local splash candidates.
    if (Selected && !Actor->FindComponentByClass<UWaterTerrainComponent>())
    {
        if (bWhole) NewObject<UWaterTerrainComponent>(Actor, NAME_None, RF_Transient)->RegisterComponent();
        else NewObject<UValeBankTerrain>(Actor, NAME_None, RF_Transient)->RegisterComponent();
    }
    return Selected;
}

void AValeWaterInteractions::QueueBank(AActor* Actor)
{
    // One deferred pass lets the caller finish assigning the mesh and tags,
    // even if the actor was initially spawned with no primitive components.
    if (IsValid(Actor) && Actor != this) PendingBanks.Add(Actor);
}

void AValeWaterInteractions::LevelArrived(ULevel* Level, UWorld* World)
{
    if (World == GetWorld() && Level)
        for (AActor* Actor : Level->Actors) QueueBank(Actor);
}

void AValeWaterInteractions::RefreshBanks()
{
    if (PendingBanks.IsEmpty()) return;
    auto Pending = MoveTemp(PendingBanks);
    bool bChanged = false;
    for (const auto& Ref : Pending)
        if (RegisterBank(Ref.Get(), true) > 0) bChanged = true;
    if (bChanged)
    {
        BankAge = 1.;
        // Existing owners can gain a new tagged component without registering
        // a second terrain provider. Ensure its cached depth also updates.
        if (ManagedZone) ManagedZone->MarkForRebuild(EWaterZoneRebuildFlags::UpdateWaterInfoTexture, this);
    }
}

void AValeWaterInteractions::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
#if UE_BUILD_DEVELOPMENT
    RestorePlankwayView();
#endif
    ReleaseSunlight();
    if (SpawnedBanks.IsValid() && GetWorld()) GetWorld()->RemoveOnActorSpawnedHandler(SpawnedBanks);
    if (AddedLevel.IsValid()) FWorldDelegates::LevelAddedToWorld.Remove(AddedLevel);
    Super::EndPlay(EndPlayReason);
}

void AValeWaterInteractions::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        SetActorTickEnabled(false);
        return;
    }

    Wake = NewObject<UProceduralMeshComponent>(this);
    Wake->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Wake->SetCanEverAffectNavigation(false);
    Wake->SetCastShadow(false);
    Wake->SetMaterial(0, RippleMaterial);
    Wake->SetMaterial(1, RippleMaterial);
    Wake->SetMaterial(TrailSection, RippleMaterial);
    Wake->RegisterComponent();
    WetMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Vale/Water/Swim/M_WetMargin.M_WetMargin"));
    Rings.Reserve(24);
    int32 TerrainCount = 0;
    int32 BankLayers = 0;
    for (AActor* Actor : TActorRange<AActor>(GetWorld()))
    {
        const int32 Selected = RegisterBank(Actor, false);
        if (Actor->ActorHasTag(TEXT("ValeWaterTerrain"))) TerrainCount += int32(Selected > 0);
        else BankLayers += Selected;
        if (CatchmentTag.IsNone() || !Actor->ActorHasTag(CatchmentTag)) continue;
        if (Actor->ActorHasTag(TEXT("ValeDriftwood")))
        {
            if (auto* Floating = Actor->FindComponentByClass<UBuoyancyComponent>())
                BuoyantObjects.Add(Floating);
            continue;
        }
        if (auto* Body = Cast<AWaterBody>(Actor))
        {
            auto* Component = Body->GetWaterBodyComponent();
            RegisterOptics(Component);
            TrackSurface(Component->GetWaterMaterialInstance());
            TrackSurface(Component->GetRiverToLakeTransitionMaterialInstance());
            TrackSurface(Component->GetRiverToOceanTransitionMaterialInstance());
        }
        if (Actor->GetRootComponent() && Actor->GetRootComponent()->Mobility == EComponentMobility::Movable)
        {
            Reaches.Add({Actor, Actor->GetActorLocation()});
        }
    }
    SpawnedBanks = GetWorld()->AddOnActorSpawnedHandler(
        FOnActorSpawned::FDelegate::CreateUObject(this, &AValeWaterInteractions::QueueBank));
    AddedLevel = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &AValeWaterInteractions::LevelArrived);
    bAudit = FParse::Param(FCommandLine::Get(), TEXT("ValeWaterAudit"));
#if UE_BUILD_DEVELOPMENT
    bRiverCheck = FParse::Param(FCommandLine::Get(), TEXT("ValeRiverCheck")) &&
        GetWorld()->GetMapName().EndsWith(TEXT("L_AsterVale"));
    bAudit = bAudit || bRiverCheck;
    bPlankwayCheck = bAudit && FParse::Param(FCommandLine::Get(), TEXT("ValeScenery")) &&
        FParse::Param(FCommandLine::Get(), TEXT("SurveyGorge"));
#endif
    // WaterInfo caches the terrain it sees on its first pass, which may be
    // coarse streaming mips. Request only heightmaps in this catchment.
    if (ManagedZone && FApp::CanEverRender())
    {
        const FBox2D ZoneBounds = ManagedZone->GetZoneBounds2D();
        for (ALandscapeProxy* Terrain : TActorRange<ALandscapeProxy>(GetWorld()))
        {
            for (ULandscapeComponent* Section : Terrain->LandscapeComponents)
            {
                if (!Section) continue;
                const FBox Bounds = Section->Bounds.GetBox();
                if (!ZoneBounds.Intersect(FBox2D(FVector2D(Bounds.Min), FVector2D(Bounds.Max)))) continue;
                if (auto* Height = Section->GetHeightmap()) TerrainHeights.AddUnique(Height);
            }
        }
        bPendingTerrain = !TerrainHeights.IsEmpty();
        RefreshTerrain();
    }
#if !UE_BUILD_SHIPPING
    bCapture = FParse::Param(FCommandLine::Get(), TEXT("ValeWaterCapture")) &&
        GetWorld()->GetMapName().EndsWith(TEXT("L_Hydrology"));
    bTestSwimming = bCapture && FParse::Param(FCommandLine::Get(), TEXT("ValeWaterSwimTest"));
    // Process-only experiments to distinguish texture resolution from the
    // depth clipping threshold without changing a saved map or material.
    if (bAudit && ManagedZone)
    {
        int32 PixelWidth = 0, PixelHeight = 0;
        if (FParse::Value(FCommandLine::Get(), TEXT("ValeWaterWidth="), PixelWidth) &&
            FParse::Value(FCommandLine::Get(), TEXT("ValeWaterHeight="), PixelHeight) &&
            FMath::IsWithinInclusive(PixelWidth, 256, 4096) && FMath::IsWithinInclusive(PixelHeight, 256, 4096))
        {
            ManagedZone->SetRenderTargetResolution(FIntPoint(PixelWidth, PixelHeight));
            UE_LOG(LogTemp, Display, TEXT("ValeWater test info=%dx%d"), PixelWidth, PixelHeight);
        }
        float MaskOffset = 0.f;
        if (FParse::Value(FCommandLine::Get(), TEXT("ValeWaterMaskOffset="), MaskOffset) &&
            FMath::IsWithinInclusive(MaskOffset, -512.f, 0.f))
        {
            for (const FSurface& Surface : Surfaces)
                if (auto* MID = Surface.Material.Get())
                    MID->SetScalarParameterValue(TEXT("Water Opacity Mask Offset"), MaskOffset);
            UE_LOG(LogTemp, Display, TEXT("ValeWater test opacity offset=%.2f"), MaskOffset);
        }
    }
#endif
    PrepareSunlight();
    PrepareRain();
    UpdateWeather();
    DryingLineCm = LiftCm;
    UE_LOG(LogTemp, Display, TEXT("ValeWater terrain=%d bankLayers=%d buoyant=%d reaches=%d materials=%d rippleMaterial=%s"),
        TerrainCount, BankLayers, BuoyantObjects.Num(), Reaches.Num(), Surfaces.Num(), *GetNameSafe(RippleMaterial.Get()));
}

void AValeWaterInteractions::RefreshTerrain()
{
    if (!ManagedZone || TerrainHeights.IsEmpty()) return;
    const double Now = FApp::GetCurrentTime();
    const bool bRenew = Now >= RenewTerrainAt;
    if (!bRenew && !bPendingTerrain) return;
    int32 Loading = 0;
    int32 WorstMip = 0;
    for (const auto& Ref : TerrainHeights)
    {
        if (auto* Height = Ref.Get())
        {
            if (bRenew) Height->SetForceMipLevelsToBeResident(15.f);
            if (!Height->IsFullyStreamedIn()) ++Loading;
            if (bAudit) WorstMip = FMath::Max(WorstMip, Height->GetNumMips() - Height->GetNumResidentMips());
        }
    }
    const bool bInitial = RenewTerrainAt == 0.;
    if (bRenew) RenewTerrainAt = Now + 8.;
    bPendingTerrain = bPendingTerrain || Loading > 0;
    if (bAudit && bPendingTerrain)
        UE_LOG(LogTemp, Display, TEXT("ValeWater heightmaps=%d loading=%d coarsest_mip=%d"),
            TerrainHeights.Num(), Loading, WorstMip);
    if (!bInitial && bPendingTerrain && Loading == 0)
    {
        ManagedZone->MarkForRebuild(EWaterZoneRebuildFlags::UpdateWaterInfoTexture, this);
        bPendingTerrain = false;
        if (bAudit) UE_LOG(LogTemp, Display, TEXT("ValeWater terrain refreshed time=%.2f"), GetWorld()->GetTimeSeconds());
    }
}

void AValeWaterInteractions::TrackSurface(UMaterialInstanceDynamic* Material)
{
    if (!Material) return;
    Surfaces.Add({Material, Material->K2_GetVectorParameterValue(TEXT("Scattering")),
        Material->K2_GetVectorParameterValue(TEXT("Absorption")),
        Material->K2_GetScalarParameterValue(TEXT("Water Roughness")),
        Material->K2_GetScalarParameterValue(TEXT("Default Near Normal Strength")),
        Material->K2_GetScalarParameterValue(TEXT("Foam Opacity")),
        Material->K2_GetScalarParameterValue(TEXT("River Normal Flatness"))});
}

void AValeWaterInteractions::UpdateWeather()
{
    const float Stage = FMath::Clamp(RiverGauge, 0.f, 1.f);
    const float Exposure = FMath::Clamp(Wind, 0.f, 1.f);
    const float Rain = FMath::Clamp(RainIntensity, 0.f, 1.f);
    const FVector Weather(Stage, Exposure, Rain);
    if (Weather.Equals(LastWeather, .002)) return;
    LastWeather = Weather;

    // Translate the Water bodies and their baked meshes together. This keeps
    // the collision volumes, splines, underwater queries and Chaos buoyancy
    // in the same frame. WaterInfo is expensive so refresh only at 2 cm steps.
    const double Next = 2. * FMath::RoundToDouble((Stage - .38f) * FMath::Clamp(GaugeSpanCm, 0.f, 100.f) * .5);
    if (Next != LiftCm && ManagedZone && !Reaches.IsEmpty())
    {
        // Gauge changes can be larger than the visual surface bias. Refresh
        // the cached patches and wet contacts before drawing another frame.
        for (auto& Ring : Rings)
        {
            Ring.Patch.Origin.Z += Next - LiftCm;
            Ring.Refresh = 0.;
        }
        BankAge = 1.;
        FoamAge = .1;
        LiftCm = Next;
        for (const FReach& Reach : Reaches)
        {
            if (AActor* Body = Reach.Actor.Get())
                Body->SetActorLocation(Reach.Datum + FVector(0., 0., LiftCm), false, nullptr, ETeleportType::TeleportPhysics);
        }
        ManagedZone->MarkForRebuild(EWaterZoneRebuildFlags::All, this);
        if (auto* Manager = UWaterSubsystem::GetWaterBodyManager(GetWorld())) Manager->RequestGPUDataRebuild();
        if (bAudit)
            UE_LOG(LogTemp, Display, TEXT("ValeWater gauge=%.3f lift_cm=%.1f reaches=%d"),
                Stage, LiftCm, Reaches.Num());
    }

    // Suspended fines rise with catchment runoff. Wind roughens the short
    // waves even after the storm has travelled beyond the immediate valley.
    const float Fines = FMath::SmoothStep(.39f, .94f, Stage);
    ApplyExtinction(Fines);
    // Let the short waves steepen in a squall. Changing only their amplitude
    // retains their existing phase, advection, depth and interaction normals.
    const float Squall = FMath::SmoothStep(.2f, .89f, Rain) * (.61f + .39f * Exposure);
#if !UE_BUILD_SHIPPING
    bool bSampleStorm = bAudit && !Weather.Equals(LastStormSample, .015);
#endif
    for (const FSurface& Surface : Surfaces)
    {
        if (auto* MID = Surface.Material.Get())
        {
            // Epic's Water_Material uses Scattering.rgb * A / 1000 and
            // 1 / (Absorption.rgb * A). Add the suspended load in inverse
            // centimetres, then encode again. Always start from the original
            // material so a receding flood restores the local water colour.
            const auto& Clear = Surface.Scattering;
            FLinearColor Scatter = Clear;
            FLinearColor Absorb = Surface.Absorption;
            if (Fines > 0.f && Clear.A > 0.f && Absorb.A > 0.f)
            {
                const float SedimentLoad = Fines * FMath::Min(1.f, .50f + .55f * Clear.A);
                Scatter.A = Clear.A + .77f * SedimentLoad;
                Scatter.R = (Clear.R * Clear.A + .770f * SedimentLoad) / Scatter.A;
                Scatter.G = (Clear.G * Clear.A + .295f * SedimentLoad) / Scatter.A;
                Scatter.B = (Clear.B * Clear.A + .144f * SedimentLoad) / Scatter.A;
                Absorb.R /= 1.f + .00127f * SedimentLoad * Absorb.R * Absorb.A;
                Absorb.G /= 1.f + .00476f * SedimentLoad * Absorb.G * Absorb.A;
                Absorb.B /= 1.f + .00525f * SedimentLoad * Absorb.B * Absorb.A;
            }
            MID->SetVectorParameterValue(TEXT("Scattering"), Scatter);
            MID->SetVectorParameterValue(TEXT("Absorption"), Absorb);
            MID->SetScalarParameterValue(TEXT("Water Roughness"),
                Surface.Roughness + .034f * Exposure + .047f * Rain - .014f * Squall);
            MID->SetScalarParameterValue(TEXT("Default Near Normal Strength"),
                Surface.Strength * (.76f + 1.2f * Exposure + .44f * Rain) * (1.f + .31f * Squall));
            MID->SetScalarParameterValue(TEXT("River Normal Flatness"),
                Surface.Flatness * (1.f - Rain * (.21f + .12f * Exposure)) * (1.f - .36f * Squall));
            MID->SetScalarParameterValue(TEXT("Foam Opacity"), Surface.Foam + .18f * Fines);
#if !UE_BUILD_SHIPPING
            if (bSampleStorm && MID->Parent && MID->Parent->GetFName() == TEXT("MI_River"))
            {
                const auto ReadS = MID->K2_GetVectorParameterValue(TEXT("Scattering"));
                const auto ReadA = MID->K2_GetVectorParameterValue(TEXT("Absorption"));
                UE_LOG(LogTemp, Display, TEXT("ValeWater sediment=MI_River gauge=%.4f fines=%.4f rain=%.4f wind=%.4f scatter=%.5f,%.5f,%.5f,%.5f absorb=%.4f,%.4f,%.4f,%.4f near=%.4f flatness=%.4f roughness=%.4f"),
                    Stage, Fines, Rain, Exposure, ReadS.R, ReadS.G, ReadS.B, ReadS.A, ReadA.R, ReadA.G, ReadA.B, ReadA.A,
                    MID->K2_GetScalarParameterValue(TEXT("Default Near Normal Strength")),
                    MID->K2_GetScalarParameterValue(TEXT("River Normal Flatness")),
                    MID->K2_GetScalarParameterValue(TEXT("Water Roughness")));
                LastStormSample = Weather;
                bSampleStorm = false;
            }
#endif
        }
    }
}

void AValeWaterInteractions::FSurfacePatch::Sample(FVector At, const FWaterField& Field, double Bias)
{
    Origin = At;
    Origin.Z = Field.Surface + Bias;
    Slope = Field.Downstream * (Field.Grade * Field.BendScale);
    ToBank = FVector::CrossProduct(FVector::UpVector, Field.Downstream) * (Field.Across < 0. ? -1. : 1.);
    Margin = Field.HalfWidth > 0. ? Field.HalfWidth * (1. - FMath::Abs(Field.Across)) : 100000.;
}

double AValeWaterInteractions::FSurfacePatch::Height(const FVector& Point) const
{
    return Origin.Z - FVector::DotProduct(Point - Origin, Slope);
}

double AValeWaterInteractions::FSurfacePatch::Coverage(const FVector& Point) const
{
    if (Margin < 0.) return 0.;
    return FMath::SmoothStep(0., 11., Margin - FVector::DotProduct(Point - Origin, ToBank));
}

void AValeWaterInteractions::AddRing(FVector Point, const FWaterField& Field, double Scale,
    bool bSubmitImpulse, bool bSwash)
{
    if (!Field.Wet || Rings.Num() >= 24) return;
    Point.Z = Field.Surface + 1.8;
    const FVector LocalFlow = SurfaceCurrent(Point, Field);
    Rings.Add({Point, LocalFlow * .74, Scale, 0., Random.FRand() * 6.28});
    Rings.Last().bSwash = bSwash;
    Rings.Last().Patch.Sample(Point, Field, 1.8);
    if (bSubmitImpulse && Scale >= .31)
        Disturb(Point, .11 * LocalFlow - FVector::UpVector * (58. * Scale), float(16. * Scale));
}

bool AValeWaterInteractions::Covers(const FVector& Point) const
{
    return ManagedZone && ManagedZone->GetZoneBounds2D().IsInside(FVector2D(Point));
}

void AValeWaterInteractions::Stroke(const FVector& Point, const FWaterField& Field, float Effort)
{
    if (Covers(Point)) AddRing(Point, Field, .36 + .42 * FMath::Clamp(Effort, 0.f, 1.f), true, true);
}

void AValeWaterInteractions::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
    if (bCapture) CaptureFixture();
#endif
    WeatherAge += DeltaSeconds;
    // The highest wet mark lingers after the water recedes. Rain slows
    // evaporation and a fresh rise wets newly exposed stone immediately.
    DryingLineCm = FMath::Max(LiftCm, DryingLineCm - DeltaSeconds *
        FMath::Lerp(.21, .018, double(FMath::Clamp(RainIntensity, 0.f, 1.f))));
    if (WeatherAge >= .5)
    {
        WeatherAge = 0.;
        RefreshBanks();
        RefreshTerrain();
        UpdateWeather();
    }
    DrawSwimWake(FMath::Min(.1f, DeltaSeconds));
#if UE_BUILD_DEVELOPMENT
    if (bRiverCheck) RunRiverCheck(DeltaSeconds);
    if (bPlankwayCheck) TestPlankwayView();
#endif
    ObserveSunlight(DeltaSeconds);
    UpdateRainContacts(DeltaSeconds);
    const auto* PC = GetWorld()->GetFirstPlayerController();
    const auto* Player = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
    if (!Player) return;

    const double Dt = FMath::Min(.1f, DeltaSeconds);
    const FVector P = Player->GetActorLocation();
    if (!Covers(P))
    {
        bWading = false;
        StepDistance = 0.;
        if (ActiveMarks) RefreshWetMarks({});
        if (!Obstacles.IsEmpty())
        {
            Obstacles.Reset();
            Wake->ClearMeshSection(1);
        }
        DrawRings(float(Dt));
        return;
    }
    const FWaterField Water = ValeWater::At(GetWorld(), P);
    const double HalfHeight = Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const double Feet = P.Z - HalfHeight;
    const double Depth = Water.Surface - Feet;
    const bool bInShallows = HalfHeight > 54. && Water.Wet && Depth > 1. && Depth < 120.;
    SplashAge += Dt;
    if (bInShallows)
    {
        const double Travel = FVector::Dist2D(P, LastPosition);
        if (Travel < 160.) StepDistance += Travel;
        if ((!bWading || StepDistance > 83.) && SplashAge > .16)
        {
            const FVector Side = Player->GetActorRightVector() * ((Steps % 2) ? 13. : -13.);
            const double Strength = FMath::Clamp(.84 + Player->GetVelocity().Size2D() * .0009, .8, 1.46);
            const int32 Before = Impulses;
            AddRing(P + Side, Water, Strength, true, true);
            StepImpulses += Impulses - Before;
            TownSound::Play(this, P + Side, TownSound::ECue::Splash, float(.38 * Strength));
            StepDistance = SplashAge = 0.;
            ++Steps;
            if (bAudit)
                UE_LOG(LogTemp, Display, TEXT("ValeWater step=%d depth_cm=%.1f flow_cm_s=%.1f position=%s"),
                    Steps, Depth, Water.Current.Size(), *P.ToString());
        }
    }
    else StepDistance = 0.;
    bWading = bInShallows;
    LastPosition = P;
    UpdateBanks(P, Dt);
    if (!Plunges.IsEmpty()) UpdatePlunges(P, Dt);

    // Keep only wakes the player can see. Chaos and Water own all object motion.
    WakeAge += Dt;
    if (WakeAge > .32)
    {
        WakeAge = 0.;
        for (const auto& Weak : BuoyantObjects)
        {
            auto* Float = Weak.Get();
            if (!Float || !Float->IsInWaterBody()) continue;
            const FVector Point = Float->GetOwner()->GetActorLocation();
            if (FVector::DistSquared(P, Point) > FMath::Square(2500.)) continue;
            const auto Field = ValeWater::At(GetWorld(), Point);
            if ((Float->GetOwner()->GetVelocity() - Field.Current).Size2D() > 5.)
                AddRing(Point, Field, .69);
        }
    }

    DrawRings(float(Dt));
    if (bAudit && GetWorld()->GetTimeSeconds() >= NextAudit)
    {
        Audit();
        NextAudit += NextAudit < 8. ? 2. : 10.;
    }
}

void AValeWaterInteractions::DrawRings(float Dt)
{
    if (!RippleMaterial || Rings.IsEmpty()) return;

    // Two bands per ring. The alternating highlights and shadows complement
    // Niagara's normal displacement and still work at lower effects quality.
    TArray<FVector> Points, Normals;
    TArray<FColor> Colors;
    TArray<int32> Indices;
    constexpr int32 Segments = 24;
    Points.Reserve(Rings.Num() * Segments * 3);
    Normals.Reserve(Points.Max());
    Colors.Reserve(Points.Max());
    Indices.Reserve(Rings.Num() * Segments * 12);
    for (int32 I = Rings.Num() - 1; I >= 0; --I)
    {
        FRing& Ring = Rings[I];
        Ring.Age += Dt / (.36 + .63 * Ring.Scale);
        if (Ring.Age >= 1.)
        {
            Rings.RemoveAtSwap(I, EAllowShrinking::No);
            continue;
        }
        Ring.Position += Ring.Velocity * Dt;
        Ring.Position.Z = Ring.Patch.Height(Ring.Position);
        Ring.Refresh -= Dt;
        if (Ring.Refresh <= 0.)
        {
            const auto Field = ValeWater::At(GetWorld(), Ring.Position);
            if (!Field.Wet || FMath::Abs(Field.Surface + 1.8 - Ring.Position.Z) > 85.)
            {
                Rings.RemoveAtSwap(I, EAllowShrinking::No);
                continue;
            }
            Ring.Patch.Sample(Ring.Position, Field, 1.8);
            Ring.Position = Ring.Patch.Origin;
            Ring.Refresh = .13;
        }
        const FVector Normal = (FVector::UpVector + Ring.Patch.Slope).GetSafeNormal();
        const double Radius = Ring.Scale * (8. + 76. * Ring.Age);
        const int32 First = Points.Num();
        for (int32 J = 0; J < Segments; ++J)
        {
            const double A = UE_TWO_PI * J / Segments;
            const double Crest = .58 + .28 * FMath::Cos(4. * A + Ring.Seed) + .13 * FMath::Sin(9. * A + Ring.Age * 3.);
            FVector Radial(FMath::Cos(A), FMath::Sin(A), 0.);
            Radial.Z = -FVector::DotProduct(Radial, Ring.Patch.Slope);
            const FVector Point = Ring.Position + Radial * (Radius * (1. + Crest * .081));
            // Fingers and walking boots shed short, interrupted highlights.
            const double Breakup = Ring.bSwash ? .07 + .93 * FMath::SmoothStep(.29, .72,
                Crest + .22 * FMath::Sin(3. * A - Ring.Seed + Ring.Age*5.)) : 1.;
            const uint8 Alpha = uint8(142. * Breakup * FMath::Square(1. - Ring.Age) * Crest * Ring.Patch.Coverage(Point));
            const double Width = (.36 + 2.8 * Ring.Scale) * Crest;
            Points.Append({Point - Radial * Width, Point, Point + Radial * Width});
            Normals.Append({Normal, Normal, Normal});
            Colors.Append({FColor(9,36,37,Alpha/2), FColor(172,216,222,Alpha), FColor(223,243,235,0)});
            const int32 K = First + J * 3;
            const int32 N = First + ((J + 1) % Segments) * 3;
            Indices.Append({K,N,N+1, K,N+1,K+1, K+1,N+1,N+2, K+1,N+2,K+2});
        }
    }
    if (Points.IsEmpty())
    {
        Wake->ClearMeshSection(0);
        return;
    }
    const auto* Section = Wake->GetProcMeshSection(0);
    if (Section && Section->ProcVertexBuffer.Num() == Points.Num())
        Wake->UpdateMeshSection(0, Points, Normals, {}, Colors, {});
    else
        Wake->CreateMeshSection(0, Points, Indices, Normals, {}, Colors, {}, false);
}

void AValeWaterInteractions::Audit() const
{
    int32 Bodies = 0;
    int32 BoundTargets = 0;
    int32 RenderingBodies = 0;
    FWaterBodyManager::ForEachWaterBodyComponent(GetWorld(), [&](UWaterBodyComponent* Body)
    {
        ++Bodies;
        if (Body->ShouldRender() && Body->AffectsWaterInfo() && Body->GetWaterZone() == ManagedZone)
            ++RenderingBodies;
        if (auto* Surface = Body->GetWaterMaterialInstance())
            if (Cast<UTextureRenderTarget2D>(Surface->K2_GetTextureParameterValue(TEXT("NormalAndHeight"))))
                ++BoundTargets;
        return true;
    });
    UE_LOG(LogTemp, Display, TEXT("ValeWater audit time=%.2f waterBodies=%d shallowTargets=%d steps=%d rings=%d lift_cm=%.1f rain=%.2f"),
        GetWorld()->GetTimeSeconds(), Bodies, BoundTargets, Steps, Rings.Num(), LiftCm, RainIntensity);
    if (ManagedZone)
    {
        const auto* Mesh = ManagedZone->GetWaterMeshComponent();
        const auto* Info = ManagedZone->WaterInfoTextureArray.Get();
        const FVector2f Limits = ManagedZone->GetWaterHeightExtents();
        UE_LOG(LogTemp, Display, TEXT("ValeWater zone surface=%d info=%d mesh=%d height_cm=[%.1f,%.1f] ground_min_cm=%.1f channel=%s"),
            RenderingBodies, Info != nullptr, Mesh && Mesh->ShouldRender(), Limits.X, Limits.Y,
            ManagedZone->GetGroundZMin(), *GetNameSafe(CollisionDataChannel.Get()));
#if !UE_BUILD_SHIPPING
        if (NextAudit >= 4. && NextAudit < 6. && FParse::Param(FCommandLine::Get(), TEXT("ValeWaterPixels")))
        {
            ValeSaveWaterInfo(*ManagedZone);
            CaptureSprings(ManagedZone->GetName());
        }
#endif
    }
    if (const auto* PC = GetWorld()->GetFirstPlayerController())
    {
        if (const APawn* Player = PC->GetPawn())
        {
            TArray<AActor*> Overlaps;
            Player->GetOverlappingActors(Overlaps, AWaterBody::StaticClass());
            const FVector P = Player->GetActorLocation();
            const auto Field = ValeWater::At(GetWorld(), P);
            UE_LOG(LogTemp, Display, TEXT("ValeWater contact bodies=%d obstacles=%d impulses=%d wet=%d stage_cm=%.1f marks=%d plunges=%d plunge_impulses=%d pawn=%s"),
                Overlaps.Num(), Obstacles.Num(), Impulses, Field.Wet, Field.Surface, ActiveMarks, PlungePulses, PlungeImpulses, *P.ToString());
        }
    }
    for (const auto& Weak : BuoyantObjects)
    {
        if (const auto* Float = Weak.Get())
        {
            const AActor* Object = Float->GetOwner();
            const FVector P = Object->GetActorLocation();
            const auto Field = ValeWater::At(GetWorld(), P);
            UE_LOG(LogTemp, Display, TEXT("ValeWater float=%s overlap=%d wet=%d z_relative_cm=%.2f speed_cm_s=%.1f position=%s"),
                *Object->GetName(), Float->IsOverlappingWaterBody(), Float->IsInWaterBody(),
                P.Z - Field.Surface, Object->GetVelocity().Size(), *P.ToString());
        }
    }
}
