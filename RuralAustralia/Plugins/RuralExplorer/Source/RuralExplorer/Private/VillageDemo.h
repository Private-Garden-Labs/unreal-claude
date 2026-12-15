#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RegionServices.h"
#include "VillageDemo.generated.h"

class UTextRenderComponent;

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
    static FString DiagnosticContext(APlayerController* PC);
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
        FString Name;
        TWeakObjectPtr<UTextRenderComponent> Street, Interior, Links, Tier;
        int32 Received=0;
        int32 Sent=0;
        int32 LastPeer=INDEX_NONE;
        bool Dirty=true;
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
    };
    TArray<FHouse> Houses;
    TArray<FRequest> Traffic;
    bool bEurope=false;
    float Refresh=0;
    FString Region;
    void Setup(bool bEU);
    void Dispatch(int32 From,int32 To,int32 Ordinal);
    void UpdateBoards();
    void Step(FRequest& Request,float Seconds);
    UTextRenderComponent* Label(FVector P,float Yaw,float Size,const FString& Line,FColor Ink);
    USkeletalMeshComponent* Character(bool Echo,bool Walking);
};
