#include "ValeWater.h"

#include "Camera/CameraTypes.h"
#include "Components/DirectionalLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "WaterBodyComponent.h"
#include "WaterSubsystem.h"

namespace
{
    // M_UnderWater_PostProcess_Volume uses exp(-distance_cm * RGB / A)
    // for absorption. Ambient & phase-colour alpha control their intensity.
    // These are artistic profiles, not water-quality measurements. Each
    // entry corresponds to an authored surface material in Water/assets.py.
    struct FValeWaterClarity
    {
        const TCHAR* Surface;
        FLinearColor Absorption;
        FLinearColor Ambient;
        FLinearColor Scatter;
        float Fog;
        float Focus;
    };
    const FValeWaterClarity Clarity[] = {
        {TEXT("MI_Marsh"),   { 8, 6,19, 6500}, {.32f,.33f,.12f,.25f}, {.87f,.88f,.39f,2.1f}, .00054f,.24f},
        {TEXT("MI_Pond"),    {12, 6,15, 7200}, {.19f,.34f,.16f,.24f}, {.72f,.91f,.52f,2.2f}, .00037f,.43f},
        {TEXT("MI_Lake"),    {13, 5, 8, 9400}, {.09f,.38f,.34f,.23f}, {.47f,.93f,.77f,2.4f}, .00019f,.89f},
        {TEXT("MI_Tarn"),    {14, 5, 4,13200}, {.07f,.34f,.47f,.22f}, {.35f,.83f,.94f,2.3f}, .00011f,.99f},
        {TEXT("MI_Creek"),   {11, 6,12, 7700}, {.18f,.34f,.20f,.24f}, {.70f,.89f,.57f,2.2f}, .00034f,.64f},
        {TEXT("MI_River"),   {13, 6, 9, 8200}, {.11f,.36f,.29f,.24f}, {.54f,.94f,.73f,2.4f}, .00024f,.81f},
        {TEXT("MI_Torrent"), {14, 6, 8, 7900}, {.14f,.38f,.33f,.26f}, {.60f,.91f,.79f,2.6f}, .00029f,.64f},
        {TEXT("MI_Spring"),  {13, 5, 5,12600}, {.08f,.38f,.46f,.23f}, {.42f,.90f,.96f,2.4f}, .00014f,.95f},
        {TEXT("MI_Ocean"),   {23, 5, 3, 8400}, {.08f,.36f,.61f,.24f}, {.45f,.86f,.91f,2.5f}, .00018f,.89f},
        {TEXT("MI_Shelf"),   {16, 5, 6, 8700}, {.12f,.37f,.32f,.25f}, {.56f,.90f,.81f,2.4f}, .00024f,.76f},
    };
}

void AValeWaterInteractions::RegisterOptics(UWaterBodyComponent* Body)
{
    const auto* Surface = Body->GetWaterMaterial();
    if (!Surface || !Surface->GetPathName().StartsWith(TEXT("/Game/Vale/Water/MI_"))) return;
    const FString Name = Surface->GetName();
    for (int32 I = 0; I < UE_ARRAY_COUNT(Clarity); ++I)
    {
        if (Name != Clarity[I].Surface) continue;
        auto* MID = Body->GetUnderwaterPostProcessMaterialInstance();
        if (MID && MID->Parent && MID->Parent->GetFName() == TEXT("M_UnderWater_PostProcess_Volume"))
            Immersions.Add({Body, MID, I});
        return;
    }
}

void AValeWaterInteractions::ApplyExtinction(float Fines)
{
    // Dry weather below bankfull can leave the values unchanged for hours.
    if (FMath::IsNearlyEqual(Fines, LastFines, .002f)) return;
    const bool bFirst = LastFines < 0.f;
    LastFines = Fines;
    for (const auto& Entry : Immersions)
    {
        auto* MID = Entry.Lens.Get();
        if (!MID) continue;
        const auto& Profile = Clarity[Entry.Profile];
        // The underwater lens decodes its own absorption profile as RGB / A.
        // Leave the clear alpine profiles a little less affected by runoff.
        const float Mixing = Fines * (Profile.Absorption.A > 10000.f ? .63f : .83f);
        const auto Absorb = FMath::Lerp(Profile.Absorption, FLinearColor(11,13,17,5350), Mixing);
        const auto Ambient = FMath::Lerp(Profile.Ambient, FLinearColor(.30f,.237f,.163f,.25f), Mixing);
        const auto Scatter = FMath::Lerp(Profile.Scatter, FLinearColor(.77f,.606f,.437f,2.10f), Mixing);
        const auto Band = FLinearColor(Ambient.R*.39f, Ambient.G*.55f, Ambient.B*.52f, 6.5f);
        const float Density = Profile.Fog + .00031f * Fines;
        MID->SetVectorParameterValue(TEXT("Absorption"), Absorb);
        MID->SetVectorParameterValue(TEXT("Fog Ambient Color"), Ambient);
        MID->SetVectorParameterValue(TEXT("Fog Scatter Color"), Scatter);
        MID->SetVectorParameterValue(TEXT("Band Color"), Band);
        MID->SetScalarParameterValue(TEXT("Fog"), Density);
        if (bAudit && (bFirst || Fines >= .999f || Fines <= .001f))
        {
            const auto Stored = MID->K2_GetVectorParameterValue(TEXT("Absorption"));
            UE_LOG(LogTemp, Display, TEXT("ValeWater lens=%s fines=%.4f fog=%.7f absorption=%.2f,%.2f,%.2f,%.1f"),
                Profile.Surface, Fines, MID->K2_GetScalarParameterValue(TEXT("Fog")), Stored.R, Stored.G, Stored.B, Stored.A);
        }
    }
}

void AValeWaterInteractions::PrepareSunlight()
{
    if (!FApp::CanEverRender() || Immersions.IsEmpty() ||
        FParse::Param(FCommandLine::Get(), TEXT("ValeNoCaustics"))) return;
    for (ADirectionalLight* Actor : TActorRange<ADirectionalLight>(GetWorld()))
    {
        if (Actor->ActorHasTag(TEXT("Vale.Moon"))) continue;
        auto* Light = Actor->FindComponentByClass<UDirectionalLightComponent>();
        if (Light && Light->Mobility == EComponentMobility::Movable && !Light->LightFunctionMaterial)
            Sunlight = Light;
    }
    // A region can opt out by omitting the light function. The original
    // SingleLayerWater shading still runs on all authored surfaces.
    if (!Sunlight.IsValid() || !FPackageName::DoesPackageExist(TEXT("/Game/Vale/Water/Swim/M_CurrentLight"))) return;
    if (auto* Source = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Vale/Water/Swim/M_CurrentLight.M_CurrentLight")))
        RefractedSun = UMaterialInstanceDynamic::Create(Source, this);
    if (bAudit) UE_LOG(LogTemp, Display, TEXT("ValeWater optics=%d light=%s available=%d"),
        Immersions.Num(), *GetNameSafe(Sunlight.Get()), int32(RefractedSun != nullptr));
}

void AValeWaterInteractions::ReleaseSunlight()
{
    if (!bRefracting) return;
    bRefracting = false;
    auto* Light = Sunlight.Get();
    if (!Light || Light->LightFunctionMaterial != RefractedSun) return;
    Light->SetLightFunctionMaterial(nullptr);
    Light->SetLightFunctionDisabledBrightness(PreviousDisabledBrightness);
    if (bAudit) UE_LOG(LogTemp, Display, TEXT("ValeWater caustics off"));
}

void AValeWaterInteractions::ObserveSunlight(float DeltaSeconds)
{
    // This pass affects only direct illumination. Sun shadows naturally
    // occlude the light under rocks, bridges and vegetation. Attach the
    // function once on immersion and remove it completely on surfacing.
    if (!RefractedSun) return;
    SunAge += DeltaSeconds;
    if (SunAge < .083f) return;
    SunAge = 0.f;
    auto* Light = Sunlight.Get();
    const auto* System = UWaterSubsystem::GetWaterSubsystem(GetWorld());
    const float Immersion = System ? System->GetCameraUnderwaterDepth() : -1.f;
    if (!Light || bSunBypass || Immersion < (bRefracting ? 3.f : 17.f) ||
        (Light->LightFunctionMaterial && Light->LightFunctionMaterial != RefractedSun))
    {
        ReleaseSunlight();
        return;
    }
    FMinimalViewInfo View;
    const FVector Beam = Light->GetForwardVector();
    if (!Light->IsVisible() || Beam.Z > -.10 || Light->Intensity < .01f || !ObservationPoint(View))
    {
        ReleaseSunlight();
        return;
    }
    const FVector Eye = View.Location;
    const FWaterField Field = ValeWater::At(GetWorld(), Eye);
    const auto* Lens = Immersions.FindByPredicate([&](const FImmersion& Entry)
    {
        const auto* Body = Entry.Body.Get();
        return Body && Field.BodyIndex != INDEX_NONE && Body->GetWaterBodyIndex() == Field.BodyIndex;
    });
    if (!Lens || !Covers(Eye) || !Field.Wet || Field.Surface <= Eye.Z)
    {
        ReleaseSunlight();
        return;
    }
    const auto& Profile = Clarity[Lens->Profile];
    const float Sun = FMath::SmoothStep(.1f, .52f, float(-Beam.Z)) * FMath::SmoothStep(1.f, 12.f, Light->Intensity);
    const float ClarityFactor = (1.f - .78f*LastFines) * (1.f - .63f*FMath::Clamp(RainIntensity, 0.f, 1.f));
    const float Focus = Profile.Focus * Sun * ClarityFactor * FMath::SmoothStep(2.f, 40.f, Immersion);
    // Snell's law, air into water. The refracted vertical component stays
    // above .66 even at a grazing angle, so the projection cannot diverge.
    const FVector2D Lateral = FVector2D(Beam) * .75;
    const double Vertical = FMath::Sqrt(1. - Lateral.SizeSquared());
    const FVector Slope = Field.Downstream * (Field.Grade * Field.BendScale);
    RefractedSun->SetVectorParameterValue(TEXT("Incident"), FLinearColor(float(Lateral.X), float(Lateral.Y), float(-Vertical), 1.f));
    RefractedSun->SetVectorParameterValue(TEXT("Anchor"), FLinearColor(float(Eye.X), float(Eye.Y), float(Field.Level), 1.f));
    RefractedSun->SetVectorParameterValue(TEXT("Grade"), FLinearColor(float(Slope.X), float(Slope.Y), Focus, 1.f));
    if (bRefracting) return;
    PreviousDisabledBrightness = Light->DisabledBrightness;
    Light->SetLightFunctionDisabledBrightness(1.f);
    Light->SetLightFunctionMaterial(RefractedSun);
    bRefracting = Light->LightFunctionMaterial == RefractedSun;
    if (bAudit) UE_LOG(LogTemp, Display, TEXT("ValeWater caustics on=%d profile=%s lens_cm=%.2f focus=%.3f"),
        int32(bRefracting), Profile.Surface, Immersion, Focus);
}
