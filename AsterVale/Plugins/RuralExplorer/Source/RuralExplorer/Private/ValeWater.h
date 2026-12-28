#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WaterField.h"
#include "WaterTerrainComponent.h"
#include "ValeWater.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;
class UBuoyancyComponent;
class UMaterialInstanceDynamic;
class AWaterZone;
class ACameraActor;
class UDecalComponent;
class UDirectionalLightComponent;
class UWaterBodyComponent;
class ADistrictSwim;
class UTexture2D;
class ULevel;
struct FMinimalViewInfo;

/** Lip and nominal landing are world centimetres at the survey datum. */
USTRUCT(BlueprintType)
struct FValePlunge
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Water")
    FVector Lip = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Water")
    FVector Pool = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Water", meta=(ClampMin="1"))
    float Width = 100.f;
};

/** PCG tiles mix trees and stones on the same actor. Do not write an entire
 * canopy into the water-depth map simply because its tile contains one rock. */
UCLASS()
class UValeBankTerrain final : public UWaterTerrainComponent
{
    GENERATED_BODY()

public:
    static bool IsBank(const UPrimitiveComponent* Component);
    virtual TArray<UPrimitiveComponent*> GetTerrainPrimitives() const override;
    virtual FBox2D GetTerrainBounds() const override;
};

/**
 * One per authored catchment. Water supplies the actual surface, velocity,
 * underwater post processing and buoyancy. This actor registers wet geology
 * as WaterInfo terrain and adds short-lived surface accents and foot sounds.
 */
UCLASS()
class AValeWaterInteractions final : public AActor
{
    GENERATED_BODY()

public:
    AValeWaterInteractions();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    bool Covers(const FVector& Point) const;
    void Stroke(const FVector& Point, const FWaterField& Field, float Effort);
    void SwimWake(const FVector& Hips, const FVector& Relative, double Cycle, double Effort);
    // Bounded local surface approximation. Leaves Epic's underlying query
    // unchanged, including vertical velocity and the buoyancy calculation.
    FVector SurfaceCurrent(const FVector& Point, const FWaterField& Field) const;

    // Newly spawned and streamed actors are detected automatically. Use
    // this hook for a compatible component added to an existing actor.
    UFUNCTION(BlueprintCallable, Category="Water", meta=(DisplayName="Refresh Bank Actor"))
    void QueueBank(AActor* Actor);

    UPROPERTY(EditAnywhere, Category="Water")
    TObjectPtr<UMaterialInterface> RippleMaterial;

    // The shallow-water subsystem requests these project defaults by soft path.
    // Hold hard references for the cooker without pulling in the sample levels.
    UPROPERTY(EditAnywhere, Category="Water|Niagara")
    TObjectPtr<UObject> SimulationSystem;

    UPROPERTY(EditAnywhere, Category="Water|Niagara")
    TObjectPtr<UObject> CollisionDataChannel;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Water", meta=(ClampMin="0", ClampMax="1"))
    float RainIntensity = 0.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Water", meta=(ClampMin="0", ClampMax="1"))
    float Wind = .2f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Water", meta=(ClampMin="0", ClampMax="1"))
    float RiverGauge = .38f;

    // At 0.38, the gauge is at the authored datum. Zero disables vertical
    // movement without disabling weather-driven turbidity or rain effects.
    UPROPERTY(EditAnywhere, Category="Water", meta=(ClampMin="0", ClampMax="100"))
    float GaugeSpanCm = 60.f;

    UPROPERTY(EditInstanceOnly, Category="Water")
    TObjectPtr<AWaterZone> ManagedZone;

    UPROPERTY(EditInstanceOnly, Category="Water")
    FName CatchmentTag;

    UPROPERTY(EditInstanceOnly, Category="Water")
    TArray<FValePlunge> Plunges;

private:
    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> Wake;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> WetMaterial;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UDecalComponent>> WetMarks;
    struct FSurfacePatch
    {
        FVector Origin = FVector::ZeroVector;
        FVector Slope = FVector::ZeroVector;
        FVector ToBank = FVector::ZeroVector;
        double Margin = -1.;
        void Sample(FVector At, const FWaterField& Field, double Bias);
        double Height(const FVector& Point) const;
        double Coverage(const FVector& Point) const;
    };
    struct FRing
    {
        FVector Position;
        FVector Velocity;
        double Scale;
        double Age;
        double Seed;
        FSurfacePatch Patch = {};
        double Refresh = .13;
        bool bSwash = false;
    };
    TArray<FRing> Rings;
    struct FSwimWake;
    TSharedPtr<FSwimWake> Trail;
    static constexpr int32 TrailSection = 3;
    void DrawSwimWake(double Dt);
    TArray<TWeakObjectPtr<UBuoyancyComponent>> BuoyantObjects;
    struct FObstacle
    {
        FVector Centre;
        FVector Flow;
        double Radius;
        double Speed;
        double Grade;
        double Phase;
        FVector LeftCurrent = FVector::ZeroVector;
        FVector RightCurrent = FVector::ZeroVector;
        static constexpr int32 Stations = 7;
        TArray<FSurfacePatch> Patches = {};
        FVector Crest(int32 Ribbon, double U, double Wobble, FVector& Across) const;
    };
    TArray<TWeakObjectPtr<UPrimitiveComponent>> BankComponents;
    TSet<TWeakObjectPtr<AActor>> PendingBanks;
    FDelegateHandle SpawnedBanks;
    FDelegateHandle AddedLevel;
    int32 RegisterBank(AActor* Actor, bool bLate);
    void LevelArrived(ULevel* Level, UWorld* World);
    void RefreshBanks();
    TArray<FObstacle> Obstacles;
    FVector LastBankSearch = FVector::ZeroVector;
    double BankAge = 1.;
    double FoamAge = .1;
    double ImpulseAge = 0.;
    int32 Impulses = 0;
    int32 PlungePulses = 0;
    int32 PlungeImpulses = 0;
    double PlungeAge = 0.;
    struct FReach
    {
        TWeakObjectPtr<AActor> Actor;
        FVector Datum = FVector::ZeroVector;
    };
    struct FSurface
    {
        TWeakObjectPtr<UMaterialInstanceDynamic> Material;
        FLinearColor Scattering;
        FLinearColor Absorption;
        float Roughness;
        float Strength;
        float Foam;
        float Flatness;
    };
    TArray<FReach> Reaches;
    TArray<FSurface> Surfaces;
    struct FImmersion
    {
        TWeakObjectPtr<UWaterBodyComponent> Body;
        TWeakObjectPtr<UMaterialInstanceDynamic> Lens;
        int32 Profile;
    };
    TArray<FImmersion> Immersions;
    TWeakObjectPtr<UDirectionalLightComponent> Sunlight;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> RefractedSun;
    float PreviousDisabledBrightness = 1.f;
    float SunAge = 0.f;
    float LastFines = -1.f;
    bool bRefracting = false;
    bool bSunBypass = false;
    void RegisterOptics(UWaterBodyComponent* Body);
    void PrepareSunlight();
    void ApplyExtinction(float Fines);
    void ObserveSunlight(float DeltaSeconds);
    void ReleaseSunlight();
    bool ObservationPoint(FMinimalViewInfo& Lens) const;
    struct FRainContacts;
    TSharedPtr<FRainContacts> Shower;
    void PrepareRain();
    void UpdateRainContacts(float DeltaSeconds);
    FRandomStream Random{70531};
    FVector LastPosition = FVector::ZeroVector;
    double StepDistance = 0;
    double SplashAge = .17;
    double WakeAge = 0;
    double WeatherAge = 0;
    TArray<TWeakObjectPtr<UTexture2D>> TerrainHeights;
    double RenewTerrainAt = 0.;
    bool bPendingTerrain = false;
    void RefreshTerrain();
    double LiftCm = 0;
    double DryingLineCm = 0.;
    int32 ActiveMarks = 0;
    FVector LastWeather = FVector(-1.);
    double NextAudit = 0.5;
    int32 Steps = 0;
    int32 StepImpulses = 0;
    bool bWading = false;
    bool bAudit = false;
#if !UE_BUILD_SHIPPING
    FVector LastStormSample = FVector(-1.);
    TWeakObjectPtr<ACameraActor> TestCamera;
    TWeakObjectPtr<ADistrictSwim> TestSwimmer;
    int32 CaptureStep = 0;
    int32 SwimStep = 0;
    bool bCapture = false;
    bool bTestSwimming = false;
    bool bTestedPlunge = false;
    TWeakObjectPtr<AActor> SpawnedStone;
    int32 BankCheck = 0;
    int32 BeforeSpawn = 0;
    void CheckBankSpawn(double Time);
    void MeasureFoam(int32& Visible, int32& Aligned, double& Worst) const;
    void CaptureFixture();
    void CaptureSprings(const FString& ZoneName) const;
    friend struct FValeRiverCheck;
    TSharedPtr<struct FValeRiverCheck> RiverCheck;
    bool bRiverCheck = false;
    bool bPlankwayCheck = false;
    bool bHidPlankwaySurface = false;
    int32 PlankwayCamera = 0;
    int32 PlankwayPhase = 0;
    double PlankwayElapsed = 0.;
    double PlankwayFrame = 0.;
    void TestPlankwayView();
    void RestorePlankwayView();
    double WakeMicros = 0.;
    void RunRiverCheck(float DeltaSeconds);
    struct FSunProbe
    {
        int32 Block = 0;
        int32 Frame = 0;
        TArray<float> Off, On;
        FVector Eye = FVector::ZeroVector;
        TWeakObjectPtr<AActor> Volume;
        bool bAligned = true;
    };
    TUniquePtr<FSunProbe> SunProbe;
    TOptional<bool> TestSunlight(APlayerController* PC, ACameraActor* View, bool bIsolated);
#endif

    void AddRing(FVector Point, const FWaterField& Field, double Scale, bool bSubmitImpulse = true,
        bool bSwash = false);
    void UpdatePlunges(const FVector& Point, double Dt);
    void DrawRings(float Dt);
    void Disturb(FVector Position, FVector Speed, float Radius);
    void UpdateBanks(const FVector& Point, double Dt);
    void LocateObstacles(const FVector& Point);
    void RefreshWetMarks(const TArray<FObstacle>& Sites);
    void DrawEddies();
    void TrackSurface(UMaterialInstanceDynamic* Material);
    void UpdateWeather();
    void Audit() const;
};
