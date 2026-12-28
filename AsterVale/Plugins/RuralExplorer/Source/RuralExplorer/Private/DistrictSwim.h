#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BikeRider.h"
#include "WaterField.h"
#include "DistrictSwim.generated.h"

class UInputMappingContext;
class UInputAction;
class UProceduralMeshComponent;
class UAudioComponent;
class AValeWaterInteractions;
struct FMinimalViewInfo;
struct FCollisionQueryParams;

UCLASS(Transient,NotBlueprintable)
class ADistrictSwim final : public AActor
{
    GENERATED_BODY()
public:
    ADistrictSwim();
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    void Watch(APlayerController* OwnerPC,USkeletalMeshComponent* Visual,bool Riding);
    bool Active() const { return Floating; }
    bool Framing() const;
    void Stop();
    void WaterView(FMinimalViewInfo& View,bool First) const;
    FText Hint() const;
private:
    friend class UExplorerViewport;
    friend struct FValeRiverCheck;
    UPROPERTY(Transient) TObjectPtr<UInputMappingContext> Context;
    UPROPERTY(Transient) TArray<TObjectPtr<UInputAction>> Axes;
    UPROPERTY(Transient) TSubclassOf<UAnimInstance> Previous;
    UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Wake;
    UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Shoal;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> Sound;
    TWeakObjectPtr<ACharacter> Player;
    TWeakObjectPtr<USkeletalMeshComponent> Body;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<AValeWaterInteractions> WaterInteraction;
    TArray<FTransform> Walk;
    FTransform Offset;
    FStroke Pose;
    bool AbsolutePosition=false,AbsoluteRotation=false,NoPost=false,Floating=false,Unavailable=false;
    bool Subsurface=false,AtShore=false,UsingPad=false;
    bool bAuditWater=false;
    double NextAudit=0.;
    double Standing=94,Heading=0,Age=0,Depth=0,Level=0,EntryDelay=0;
    FVector LastWater=FVector::ZeroVector;
    FVector Speed=FVector::ZeroVector;
    FVector Drift=FVector::ZeroVector;
    double Floor(FVector Point,double Stage) const;
    FCollisionQueryParams Trace() const;
    void Enter(const FWaterField& Field);
    bool Advance(double Dt,FVector Aim,double Vertical,bool Quick);
    void Follow();
    struct FParticle
    {
        FVector Point,Velocity;
        double Life,Span,Size;
        bool Bubble;
    };
    TArray<FParticle> Drops;
    FRandomStream Random{8844};
    double SprayTime=0;
    bool bUnderwaterSound=false;
    FVector School=FVector::ZeroVector;
    void Disturb(float Dt);
    void Fish(float Dt);
    void WaterSound(double PreviousCycle);
};
