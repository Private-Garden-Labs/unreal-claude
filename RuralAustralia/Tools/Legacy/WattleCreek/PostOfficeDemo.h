#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StationPerformance.h"
#include "PostOfficeDemo.generated.h"

class SStationPane;
class UWidgetComponent;
class UPoseableMeshComponent;

// A coding session with its own avatar and two readable glass displays.
UCLASS(Transient, NotBlueprintable)
class APostOfficeDemo final : public AActor
{
    GENERATED_BODY()
public:
    APostOfficeDemo();
    void Configure(TSharedPtr<struct FAgentSession> InSession,bool InHall) { Session=InSession; bHall=InHall; }
    bool HitPane(const FMinimalViewInfo& View,FVector Eye,const FCollisionQueryParams& Trace,double& Best,bool& Web) const;
    int32 AgentId() const;
    FVector Face() const;
    void Read(bool Active,bool Web=false);
    void Scroll(int32 Steps);
    void ReadingView(FMinimalViewInfo& View,double Aspect) const;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
private:
    void Animate(float Look, float Lift, float Seconds);
    UWidgetComponent* Pane(bool Browser, TSharedPtr<SStationPane>& Content);
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Idle;
    UPROPERTY() TObjectPtr<UPoseableMeshComponent> Body;
    UPROPERTY() TObjectPtr<UWidgetComponent> Transcript;
    UPROPERTY() TObjectPtr<UWidgetComponent> Preview;
    UPROPERTY() TObjectPtr<UWidgetComponent> Handheld;
    FString PadState;
    FVector LastVisitor=FVector(-1,0,0);
    FStationPerformance Performance;
    void UpdateWorker(float Dt,float Look,float Lift);
    TSharedPtr<struct FAgentSession> Session;
    bool bHall=false;
    bool bCompact=false;
    bool bReading=false;
    bool bReadingWeb=false;
    FVector ScreenPosition(bool Web,float Spread=1.f) const;
    float PanelScale() const { return bCompact ? .1375f:.25f; }
    TSharedPtr<SStationPane> TerminalView;
    TSharedPtr<SStationPane> BrowserView;
    float Elapsed = 0.f;
    float LastDraw = -1.f;
    int32 Cycle = 0;
    bool bStarted = false;
    bool bBrowser = false;
#if !UE_BUILD_SHIPPING
    void CheckTour(float DeltaSeconds);
    double TourTime = 0;
    int32 Step = 0;
    bool bTour = false;
    bool bExchangeCheck = false;
    int32 InitialEncounters = 0;
    void CheckExchange(float Dt);
#endif
};
