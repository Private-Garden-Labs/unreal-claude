#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "ValeFlock.generated.h"

class AValeWorld;
class UPoseableMeshComponent;
class USoundBase;
class APlayerController;
class FValeMeadow;
struct FValeState;

// Only the local, visible pose is transient. A group belongs to an authored
// hill. Its territory, age structure and seasonal movement are seeded from
// the valley clock, including after a long absence.
UCLASS(Transient)
class UValeFlock final : public UObject
{
    GENERATED_BODY()
public:
    void Start(AValeWorld* InWorld);
    void Update(float Seconds,const FValeState& State,APlayerController* PC);
    void Contacts(FValeMeadow& Meadow) const;
#if !UE_BUILD_SHIPPING
    bool Observe(APlayerController* PC,int32 Shot,int32 Step);
#endif
private:
    struct FPasture
    {
        FName Name;
        FVector Centre;
        FVector2D Radius;
        int32 Count=0,Answer=INDEX_NONE;
        float QuietUntil=0,AnswerAt=0;
    };
    struct FHoof
    {
        FVector Contact=FVector::ZeroVector;
        bool bPlanted=false;
    };
    struct FAnimal
    {
        TWeakObjectPtr<UPoseableMeshComponent> Mesh;
        int32 Home=0,Mother=INDEX_NONE;
        FRandomStream Random;
        FVector Position=FVector::ZeroVector;
        FVector Normal=FVector::UpVector;
        FVector2D Goal=FVector2D::ZeroVector;
        FHoof Feet[4];
        float Scale=1,Heading=0,Speed=0,Gait=0,Phase=0,Tone=0;
        float Browse=0,Look=0,Attention=0,Alarm=0,Delay=0,Elapsed=0,Stride=0;
        float GroundTime=0,FinishCall=0,BeginCall=0;
        bool bSeeking=false;
    };
    UPROPERTY(Transient)
    TArray<TObjectPtr<USoundBase>> Calls;
    TWeakObjectPtr<AValeWorld> Owner;
    TArray<FPasture> Hills;
    TArray<FAnimal> Flock;
    TArray<FTransform> Rest;
    TMap<FName,int32> Named;
    int32 Legs[4][5]={};
    float Age=0;
    bool Floor(const FVector& Desired,double& Z,FVector* Normal=nullptr) const;
    void Steer(int32 Index,float Dt,const FValeState& State,const FVector& Player,float PlayerSpeed);
    void Place(FAnimal& Animal,float Dt,bool bClose);
    void ExchangeCalls(const FValeState& State,const FVector& Ear);
    // Everybody on foot except the shepherd, refreshed once per update. Stays
    // empty while the valley has no neighbours, so the review is unchanged.
    TArray<FVector,TInlineAllocator<8>> Company;
    FVector Shepherd=FVector::ZeroVector;
    float Bell=BIG_NUMBER;
    bool bLived=false;
    void Listen();
#if !UE_BUILD_SHIPPING
    TWeakObjectPtr<class ACameraActor> Lens;
    int32 AnimalsSeen=0,NumberMoving=0,Alarmed=0,Browsing=0,Planted=0;
    int32 Bleats=0,Responses=0;
    double WorstSlip=0.;
    TArray<float> Samples;
#endif
};
