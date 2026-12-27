#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RegionServices.h"
#include "VillageDemo.generated.h"

class UTextRenderComponent;
class AAgentHeadquarters;

// Region-local simulation. Coordinates and entrances mirror Tools/PostOffice/villages.py.
UCLASS(Transient, NotBlueprintable)
class AVillageDemo final : public AActor
{
    GENERATED_BODY()
public:
    AVillageDemo();
    static void Start(UWorld* World);
    static constexpr int32 ServiceCount=RegionServices::Count;
    static constexpr int32 FirstUS=10;
    static constexpr int32 FirstEU=FirstUS+ServiceCount;
    static bool IsService(int32 Key) { return Key>=FirstUS && Key<FirstEU+ServiceCount; }
    static bool ServicePose(UWorld* World,int32 Key,FVector& Position,FRotator& Look,FVector& Roof,FString& Name);
    static bool DestinationPose(UWorld* World,int32 Destination,FVector& Position,FRotator& Look);
    static bool Travel(APlayerController* PC,int32 Destination);
    static void BindProject(UWorld* World,const FString& Name,const TArray<FString>& Services);
    static int32 Talk(APlayerController* PC,AAgentHeadquarters* HQ);
    static bool Interact(APlayerController* PC,AAgentHeadquarters* HQ);
    static FString Hint(const APawn* Player,const AAgentHeadquarters* HQ);
    static FString Situation(UWorld* World,int32 Resident);
    static bool VisitResident(APlayerController* PC,int32 Resident);
    static int32 ParseStop(const FString& Reply);
    static void Bell(const APawn* Player);
    static bool ToggleAgent(APlayerController* PC);
    void Tick(float DeltaSeconds) override;

private:
#if !UE_BUILD_SHIPPING
    friend class UExplorerViewport;
#endif
    struct FHouse
    {
        FVector Door;
        FVector Inward;
        FString Name,ServiceLine,ServiceLinks;
        TWeakObjectPtr<UTextRenderComponent> Street, Interior, Links, Tier;
        int32 Received=0;
        int32 Sent=0;
        int32 LastPeer=INDEX_NONE;
        double DeliveredAt=0;
        bool Dirty=true;
        bool Diagnostic=false;
        TWeakObjectPtr<UTextRenderComponent> Counter;
        TWeakObjectPtr<UTextRenderComponent> Prompt;
        TWeakObjectPtr<UTextRenderComponent> Report;
        TWeakObjectPtr<USkeletalMeshComponent> Agent;
    };
    struct FRequest
    {
        TWeakObjectPtr<USkeletalMeshComponent> Courier;
        TArray<FVector> Path;
        int32 Next=1;
        int32 From=0;
        int32 To=0;
        float Speed=165;
        float Wait=0;
        float FootOffset=0;
        int32 Local=0, Runs=0;
        float Chat=0, Yield=0, Alert=0;
        bool Idle=false;
        FVector Offset=FVector::ZeroVector;
        TWeakObjectPtr<class UAnimSequence> Walk;
        TWeakObjectPtr<class UAnimSequence> Rest;
    };
    TArray<FHouse> Houses;
    TArray<FRequest> Traffic;
    UPROPERTY(Transient)
    TArray<TObjectPtr<class UAnimSequence>> Motions;
    UPROPERTY(Transient)
    TObjectPtr<class USoundBase> CourierStep;
    UPROPERTY(Transient)
    TObjectPtr<class USoundAttenuation> StepRange;
    TWeakObjectPtr<AAgentHeadquarters> Office;
    int32 Inside(const APawn* Player) const;
    int32 Nearby(const APawn* Player) const;
    void Plan(FRequest& Trip);
    int32 Choose(FRequest& Trip);
    void Pose(FRequest& Trip,bool Idle);
    void Attend(int32 Index);
    bool bEurope=false;
    float Refresh=0;
    FString Region;
    void Setup(bool bEU);
    void Dispatch(int32 From,int32 To,int32 Ordinal);
    void UpdateBoards();
    void PlayCourierStep(USkeletalMeshComponent* Model) const;
    void Step(FRequest& Request,float Seconds);
    UTextRenderComponent* Label(FVector P,float Yaw,float Size,const FString& Line,FColor Ink);
    USkeletalMeshComponent* Character(bool Echo,bool Walking,int32 Local);
};
