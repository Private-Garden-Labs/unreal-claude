#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ValeLife.h"
#include "ValeMeadow.h"
#include "ValeMillDrive.h"
#include "ValeShelter.h"
#include "ValeVillage.h"
#include "ValeHearths.h"
#include "ValeNature.h"
#include "ValeWorld.generated.h"

class APlayerController;
class ATargetPoint;
class UAnimSequence;
class USkeletalMeshComponent;
class AValeWaterInteractions;
class ADirectionalLight;
class ASkyLight;
class AExponentialHeightFog;
class UAudioComponent;
class USoundSubmix;
class UMaterialParameterCollection;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;

// Runtime bridge between persistent, semantic places and this map's tagged anchors.
// The simulation and player save stay independent of the authored graph and PCG tiles.
UCLASS(Transient, NotBlueprintable)
class AValeWorld final : public AActor
{
    GENERATED_BODY()
public:
    AValeWorld();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    static bool StopPose(UWorld* World, int32 Stop, FTransform& Pose, FString& Caption);
    static double SurveyMetres(UWorld* World);
    bool HasStop(int32 Number) const;
    void Travel(int32 Number);
    void Footsteps(float Dt,bool bOnFoot);
    bool Interact();
    void Visit(int32 Index) { TalkPartner=Index; }
    bool CanAsk() const;
    bool CanDiscussMill(int32 Index) const { return Life.CanDiscussMill(Index); }
    bool Ask(int32 Index,const FString& Words);
    FText Hint() const;
    const FString& Notice() const { return Reply; }
    const FValeState& State() const { return Life.State(); }
    int32 Nearby() const;
    FVector ResidentAt(int32 Index) const;

    // One index for everyone. 0 to 2 are the kernel's residents and the
    // neighbours follow from FValeVillage::FirstPerson.
    int32 Folk() const { return State().People.Num()+Village.Num(); }
    int32 NearbyPerson() const;
    FString PersonId(int32 Person) const;
    FString PersonName(int32 Person) const;
    FString PersonActivity(int32 Person) const;
    FVector PersonAt(int32 Person) const;
    const FValeVillage& Neighbours() const { return Village; }
    // Seconds since the bronze bell last struck.
    double SinceBell() const;

private:
    friend class FValeVillage;
    friend class FValeHearths;
    friend class FValeNature;
#if !UE_BUILD_SHIPPING
    friend class UExplorerViewport;
#endif
    struct FPlace
    {
        FVector Foot;
        TArray<FName> Links;
        bool bFord = false;
    };
    struct FWalker
    {
        TWeakObjectPtr<USkeletalMeshComponent> Mesh;
        TWeakObjectPtr<UAnimSequence> Walk, Rest;
        FName Node, Destination;
        TArray<FName> Route;
        float Stride = 0, Delay = 0;
        bool bMoving = false;
    };
    struct FBed
    {
        TWeakObjectPtr<UAudioComponent> Voice;
        FName Kind;
        float Gain;
    };
    FValeLife Life;
    UPROPERTY(Transient)
    TObjectPtr<class UValeFlock> Flock;
    UPROPERTY(Transient)
    TObjectPtr<class UValeSwifts> Swifts;
    TMap<FName,FPlace> Places;
    double Edge=0;
    void BindSurvey();
    TArray<FWalker> Walkers;
    TArray<FBed> Beds;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UAnimSequence>> Motions;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollection> Weather;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollection> Pressure;
    FValeMeadow Meadow;
    FValeShelter RainCover;
    UPROPERTY(Transient)
    TObjectPtr<class UTexture2D> StepSurvey;
    float Interval=0.f;
    double LastSpread=0.;
    double LastFootSpeed=0.;
    int32 Stance=0;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> Clouds;
    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> RainSheet;
    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> Stars;
    UPROPERTY(Transient)
    TObjectPtr<USoundSubmix> FaultReturn;
    float ChamberMix=0.f;
    float ShelterMix=0.f;
    void ListenToRoof(FVector Ear,float Seconds);
    void NightSky(float YearDay,float Daylight);
    TWeakObjectPtr<ADirectionalLight> Sun;
    TWeakObjectPtr<ADirectionalLight> Moon;
    TWeakObjectPtr<ASkyLight> Sky;
    TWeakObjectPtr<AExponentialHeightFog> Mist;
    TWeakObjectPtr<AValeWaterInteractions> Water;
    TArray<TWeakObjectPtr<AActor>> Wheels;
    TArray<TWeakObjectPtr<UStaticMeshComponent>> PitWheels;
    TArray<FValeMillDrive> Drives;
    TMap<FName,TWeakObjectPtr<AActor>> Signals;
    TArray<TWeakObjectPtr<AActor>> Arms,MillLoads,FarmLoads;
    TArray<TWeakObjectPtr<AActor>> BridgeLanterns;
    TArray<TWeakObjectPtr<class UPointLightComponent>> BridgeLights;
    int8 LanternState=-1;
    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> Tally;
    float RaiseGate=-1.f;
    FString LastAccount;
    void BindExchange(AActor* Prop);
    void UpdateExchange(float Dt);
    int32 Chimes=0, LastHour=INDEX_NONE;
    double StrikeTime=-100, NextStrike=0, LastPull=-100;
    TArray<TWeakObjectPtr<class UPointLightComponent>> Lamps;
    struct FWindowBounce
    {
        TWeakObjectPtr<UPointLightComponent> Light;
        float NoonCandela;
    };
    TArray<FWindowBounce> WindowBounces;
    TWeakObjectPtr<APlayerController> Player;
    FString Reply;
    double TalkUntil = 0;
    int32 Speaker = INDEX_NONE;
    int32 TalkPartner = INDEX_NONE;
    FString MarketCaption;
    FValeVillage Village;
    FValeHearths Hearths;
    FValeNature Nature;
    // Two people talking to each other within earshot of the visitor. The
    // talk code writes it. Movement reads it to turn and gesture.
    struct FOverheard
    {
        int32 Speaker = INDEX_NONE, Listener = INDEX_NONE;
        FString Line;
        double Until = 0.;
    } Overheard;
    void ListenIn(float Seconds);
    // Spoken words and the exchange in earshot. ValeTalk.cpp owns both.
    friend struct FValeParley;
    FValeParley Parley;
#if !UE_BUILD_SHIPPING
    struct FMarketObserver
    {
        int32 Case = INDEX_NONE, Step = 0;
        float Elapsed = 0.f;
        bool bCaptured = false;
        TWeakObjectPtr<AActor> OriginalView, Camera;
    } Observer;
    void WitnessMarket(float Seconds);
#endif
    float AtmosphereTimer = 0;
    FName SoundState;
    float BaseCoverage = 1.f;
    float BaseDensity = 1.f;
    bool bClosed = false;
    bool bStarted = false;
    void BindPeople();
    void MovePeople(float Seconds);
    void TouchMeadow(float Seconds);
    FName PlaceFor(int32 Index) const;
    TArray<FName> RouteTo(FName From, FName To) const;
    void BindEnvironment();
    void WeatherTick(float Seconds);
    void UpdateRain(float Seconds);
    void UpdateSound(float Seconds);
    FName NearbySignal() const;
    void TickSignals();
    void Ring(int32 Count);
    bool ReadSignal(FName Signal);
};
