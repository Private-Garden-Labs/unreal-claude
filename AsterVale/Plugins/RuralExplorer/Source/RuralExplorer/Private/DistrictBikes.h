#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BikeRider.h"
#include "DistrictBikes.generated.h"

class APlayerController;
class UStaticMeshComponent;
class UInputAction;
class UInputMappingContext;
class USkeletalMeshComponent;

// Three parked bicycles in the shared district. One local rider at a time.
UCLASS(Transient,NotBlueprintable)
class ADistrictBikes final : public AActor
{
    GENERATED_BODY()
public:
    ADistrictBikes();
    virtual void BeginPlay() override;
    virtual void Tick(float Seconds) override;
    bool Input(FKey Key,APlayerController* PC,USkeletalMeshComponent* Body);
    bool RideView(FMinimalViewInfo& View,bool FirstPerson) const;
    FText Hint(const APawn* Player) const;
    bool Riding() const { return MountIndex!=INDEX_NONE; }
    friend class FExplorerFeedback;
    void Stop();
    void Travel(int32 StopNumber);
private:
#if !UE_BUILD_SHIPPING
    friend class UExplorerViewport;
#endif
    struct FBike
    {
        FTransform Dock;
        int32 HomeStop=INDEX_NONE;
        TWeakObjectPtr<USceneComponent> Frame,Fork,Saddle;
        TWeakObjectPtr<UStaticMeshComponent> Stand,Rear,Front,Cranks,Pedals[2];
        double SaddleLift=0,Crank=.24,Wheel=0;
    };
    FBike Bikes[3];
    int32 Nearby(const APawn* Player) const;
    void Mount(int32 Index,APlayerController* PC,USkeletalMeshComponent* Body);
    void Place(FBike& Bike,double Angle);
    void Simulate(float Dt,float Drive,float Turn,float Lever);
    float BrakePressure=0;
    bool FitWheels(FVector& Base,const FVector& Direction,double& Pitch,const FCollisionQueryParams& Query) const;
    bool Advance(double Step);
    void ChooseFoot(int32 RequiredSide=0);
    enum class EStage : uint8 { Walking,Approach,Mounting,Riding,Braking,Dismounting };
    EStage Stage=EStage::Walking;
    FBikeTransfer Transfer;
    FTransform EdgePose;
    FRotator WalkLook;
    FVector OutsidePoint,OutsideNormal;
    double ApproachTime=0,Settled=0,BlockedUntil=0,RideHelpUntil=0;
    bool bRigActive=false;
    bool FindEdge(int32 Side);
    void Approach(float Dt);
    void TakeHold();
    void BeginExit();
    void MoveAcross(float Dt);
    void Follow();
    FCollisionQueryParams TraceParams() const;
    int32 MountIndex=INDEX_NONE;
    FVector Position=FVector::ZeroVector;
    double Heading=0,Slope=0,Lean=0,Steering=0,Speed=0,Effort=0,ReverseWait=0;
    // Ground contact stays fixed in world space while the bike tips and steers.
    FVector PlantPoint=FVector::ZeroVector;
    FVector PlantNormal=FVector::UpVector;
    int32 SupportSide=-1;
    double PlantPhase=0;
    double PlantWeight() const { return PlantPhase*PlantPhase*(3.-2.*PlantPhase); }
    double OrbitYaw=0,OrbitPitch=0,OrbitDelay=0,MountView=0;
    bool bSettingDown=false;
    bool bController=false;
    TWeakObjectPtr<ACharacter> Rider;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY(Transient) TSubclassOf<UAnimInstance> OriginalPostProcess;
    FTransform OriginalOffset;
    bool bAbsolutePosition=false,bAbsoluteRotation=false,bPostDisabled=false;
    UPROPERTY(Transient) TObjectPtr<UInputMappingContext> RidingContext;
    UPROPERTY(Transient) TArray<TObjectPtr<UInputAction>> Axes;
};
