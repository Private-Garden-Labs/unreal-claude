#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ValeSwifts.generated.h"

class AValeWorld;
class APlayerController;
class UCameraComponent;
class UPoseableMeshComponent;
class USoundBase;
class USplineComponent;
struct FValeState;

// Closed spline at the centre of one unobstructed feeding corridor.
// Distances use native cm. The shared observer controls when to instantiate
// a party. Individual birds have no Actor tick or collision proxy.
UCLASS(BlueprintType)
class AValeFlyway final : public AActor
{
    GENERATED_BODY()
public:
    AValeFlyway();
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Flyway")
    TObjectPtr<USplineComponent> Guide;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Flyway")
    FName Habitat;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Flyway",meta=(ClampMin="1",ClampMax="8"))
    int32 Birds=3;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Flyway",meta=(ClampMin="700",ClampMax="1460",Units="cm/s"))
    float Cruise=1000.f;
};

UCLASS(Transient)
class UValeSwifts final : public UObject
{
    GENERATED_BODY()
public:
    void Start(AValeWorld* InWorld);
    void Update(float Seconds,const FValeState& State,APlayerController* PC);
#if !UE_BUILD_SHIPPING
    bool Observe(APlayerController* PC,int32 Shot,int32 Step);
    int32 SurveySize() const { return Loops.Num()*4; }
#endif
private:
    struct FBeat
    {
        TWeakObjectPtr<AValeFlyway> Actor;
        float Length=0,NextCall=0,Migration=0;
        int32 First=0;
        int32 Reply=INDEX_NONE;
        FRandomStream Sequence;
    };
    struct FBird
    {
        TWeakObjectPtr<UPoseableMeshComponent> Mesh;
        float Distance=0,Speed=0,Tone=0,Time=0,Flap=0,Beat=0,Phase=0,Bank=0;
        float Lift=0,Shift=0;
        bool bActive=false;
        FVector Last=FVector::ZeroVector;
    };
    UPROPERTY(Transient)
    TArray<TObjectPtr<USoundBase>> Calls;
    TWeakObjectPtr<AValeWorld> Owner;
    TArray<FBeat> Loops;
    TArray<FBird> Flock;
    TArray<FTransform> Rest;
    int32 Bones[10]={};
    float Age=0;
    void Fly(const FBeat& Loop,FBird& A,int32 Index,float Dt,const FValeState& State,
             const FVector& Person,const FVector& Ear);
    void Pose(FBird& A,float Pitch,float Turn,float Sweep,float Air);
    static bool Foraging(const FValeState& State);
#if !UE_BUILD_SHIPPING
    TWeakObjectPtr<class ACameraActor> Lens;
    TArray<float> Samples;
    int32 Glides=0,Strokes=0,Trips=0,CallsHeard=0;
    int32 Closest=INDEX_NONE;
    float PeakBank=0,MinSpeed=1.e6f,MaxSpeed=0;
    double WorstSpacing=1.e6;
#endif
};
