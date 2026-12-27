#include "ValeWater.h"

#if UE_BUILD_DEVELOPMENT
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "DynamicRHI.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "RHI.h"
#include "UnrealClient.h"
#include "WaterSubsystem.h"

// -ValeSunBudget extends either the isolated capture or -ValeRiverCheck.
// Two identical-camera pairs per site. Discard frames after camera cuts,
// material changes and screenshots. Report total frame cost, never GPU
// timings for a single pass inferred from a single frame.
TOptional<bool> AValeWaterInteractions::TestSunlight(APlayerController* PC, ACameraActor* View, bool bIsolated)
{
    if (!PC || !PC->PlayerCameraManager || !View || Plunges.IsEmpty() || !RefractedSun || !Sunlight.IsValid())
        return false;
    if (FScreenshotRequest::IsScreenshotRequested()) return {};
    if (!SunProbe) SunProbe = MakeUnique<FSunProbe>();
    auto& Probe = *SunProbe;
    if (Probe.Block == 8 && Probe.Frame == 0)
    {
        // Maps without the optional plunging-air volume keep the original
        // two timing sites. Select the gauged actor at this exact landing.
        for (const FReach& Reach : Reaches)
        {
            AActor* Candidate = Reach.Actor.Get();
            if (Candidate && Candidate->ActorHasTag(TEXT("Vale.Generated.Aeration")) &&
                Reach.Datum.Equals(Plunges[0].Pool, .5))
            {
                if (Probe.Volume.IsValid() || Candidate->IsHidden()) return false;
                Probe.Volume = Candidate;
            }
        }
        if (!Probe.Volume.IsValid()) return Probe.bAligned;
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER aeration_budget=1"));
    }
    if (Probe.Block >= 12)
    {
        if (Probe.Volume.IsValid() && Probe.Volume->IsHidden()) Probe.Volume->SetActorHiddenInGame(false);
        return Probe.bAligned && Probe.Volume.IsValid();
    }

    const bool bPool = Probe.Block >= 4;
    const bool bAir = Probe.Block >= 8;
    AActor* VolumeActor = Probe.Volume.Get();
    if (bAir && !VolumeActor) return false;
    const int32 Pattern = Probe.Block % 4;
    const bool bOn = Pattern == 1 || Pattern == 2;
    const bool bLit = bAir || bOn;
    const TCHAR* Site = bAir ? TEXT("Air") : (bPool ? TEXT("Pool") : TEXT("Lake"));
    constexpr int32 Samples = 48;
    const int32 Settle = (Pattern == 0 ? 50 : 23);
    if (Probe.Frame++ == 0)
    {
        // Fix caustics on for the third pair. The sole toggled component
        // is the volume. Keep the underlying curtain, spray and bubbles.
        if (bAir) VolumeActor->SetActorHiddenInGame(!bOn);
        bSunBypass = !bLit;
        SunAge = 1.f;
        if (Pattern == 0)
        {
            Probe.Off.Reset(2*Samples);
            Probe.On.Reset(2*Samples);
            const auto& Fall = Plunges[0];
            const FVector Out = (Fall.Pool - Fall.Lip).GetSafeNormal2D();
            // Use the Mere's open east shelf. The old westward station now
            // intersects the pack road, even though its terrain is submerged.
            Probe.Eye = bPool ? Fall.Pool + Out*(bAir ? 255. : 345.) :
                (bIsolated ? FVector(1140., 2070., 500.) : FVector(-17300., -4200., 480.));
            const FWaterField Water = ValeWater::At(GetWorld(), Probe.Eye);
            Probe.Eye.Z = Water.Level - (bAir ? 86. : 92.);
            Probe.bAligned &= Water.Wet && (Water.HalfWidth > 0.) == bPool;
            const FRotator Look = bAir ? FRotator(4., (-Out).Rotation().Yaw, 0.) :
                FRotator(-31., bPool ? Out.Rotation().Yaw : -98., 0.);
            if (!bPool && !bIsolated)
            {
                const FCollisionQueryParams Params(SCENE_QUERY_STAT(ValeSunShelf), false, PC->GetPawn());
                const bool bClear = !GetWorld()->SweepTestByChannel(Probe.Eye, Probe.Eye + Look.Vector()*105.,
                    FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(35.f), Params);
                FHitResult Bed;
                const bool bBottom = GetWorld()->LineTraceSingleByChannel(Bed, Probe.Eye,
                    Probe.Eye - FVector::UpVector*530., ECC_Pawn, Params);
                Probe.bAligned &= bClear && bBottom && Bed.Distance > 110.f;
                UE_LOG(LogTemp, Display, TEXT("VALE_RIVER sun_shelf clear=%d bed_cm=%.2f"), int32(bClear), Bed.Distance);
            }
            View->SetActorLocationAndRotation(Probe.Eye, Look);
            View->GetCameraComponent()->SetFieldOfView(75.f);
            PC->SetViewTarget(View);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
    }
    if (Probe.Frame <= Settle) return {};
    const auto* System = UWaterSubsystem::GetWaterSubsystem(GetWorld());
    const float Depth = System ? System->GetCameraUnderwaterDepth() : 0.f;
    const bool bLinked = Sunlight->LightFunctionMaterial == RefractedSun;
    if (bAir)
    {
        const FVector Origin = Plunges[0].Pool + FVector::UpVector*LiftCm;
        Probe.bAligned &= VolumeActor->IsHidden() == !bOn && VolumeActor->GetActorLocation().Equals(Origin, .5);
    }
    Probe.bAligned &= Depth > 45.f && bRefracting == bLit && bLinked == bLit &&
        PC->GetViewTarget() == View && PC->PlayerCameraManager->GetCameraLocation().Equals(Probe.Eye, .5);
    const float Ms = float(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
    if (FMath::IsFinite(Ms) && Ms > 0.f) (bOn ? Probe.On : Probe.Off).Add(Ms);
    if (Probe.Frame < Settle + Samples) return {};
    const FString Filename = FString::Printf(TEXT("Vale_River_Sun_%s_%02d.png"), Site, Pattern + 1);
    UE_LOG(LogTemp, Display, TEXT("VALE_SHOT %s camera_depth_cm=%.2f position=%s light=%d focus=%.4f air=%d"),
        *Filename, Depth, *Probe.Eye.ToString(), int32(bLinked), RefractedSun->K2_GetVectorParameterValue(TEXT("Grade")).B,
        bAir ? int32(!VolumeActor->IsHidden()) : -1);
    FScreenshotRequest::RequestScreenshot(Filename, false, false);
    if (Pattern == 3)
    {
        Probe.Off.Sort();
        Probe.On.Sort();
        auto Percentile = [](const TArray<float>& Values, int32 P)
        {
            return Values.IsEmpty() ? 0.f : Values[(Values.Num()-1)*P/100];
        };
        const float Baseline = Percentile(Probe.Off, 50);
        const float Active = Percentile(Probe.On, 50);
        Probe.bAligned &= Probe.On.Num() >= Samples && Probe.Off.Num() >= Samples;
        UE_LOG(LogTemp, Display, TEXT("VALE_RIVER Sun_%s aligned=%d off_samples=%d on_samples=%d off_p50_ms=%.4f on_p50_ms=%.4f delta_ms=%.4f off_p95_ms=%.4f on_p95_ms=%.4f"),
            Site, int32(Probe.bAligned), Probe.Off.Num(), Probe.On.Num(), Baseline, Active, Active - Baseline,
            Percentile(Probe.Off, 95), Percentile(Probe.On, 95));
    }
    ++Probe.Block;
    Probe.Frame = 0;
    return {};
}
#endif
