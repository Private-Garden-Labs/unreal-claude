#pragma once

#include "CoreMinimal.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "ExplorerViewport.generated.h"

UCLASS()
class UExplorerLocalPlayer : public ULocalPlayer
{
    GENERATED_BODY()
public:
    virtual void GetViewPoint(FMinimalViewInfo& View) const override;
};

UCLASS()
class UExplorerViewport : public UGameViewportClient
{
    GENERATED_BODY()
public:
    virtual void Tick(float DeltaSeconds) override;
    virtual void LostFocus(FViewport* InViewport) override;
    virtual void DetachViewportClient() override;
    virtual bool InputAxis(const FInputKeyEventArgs& Args) override;
    virtual bool InputKey(const FInputKeyEventArgs& Args) override;
    UFUNCTION(Exec) void ExplorerMenu();
    UFUNCTION(Exec) void ExplorerCamera();
    UFUNCTION(Exec) void ExplorerDLSS(int32 Choice);
    UFUNCTION(Exec) void ExplorerResolution(int32 Width, int32 Height);
    UFUNCTION(Exec) void ExplorerDisplay(int32 ModeIndex);
    UFUNCTION(Exec) void ExplorerMap(int32 Number);
    static int32 TravelKey(FKey Key);
    bool ShowMiniMap() const { return bMiniMap && !PausePanel && AtlasTexture!=nullptr; }

    UFUNCTION(Exec) void ExplorerCharacter(int32 Index);
    UFUNCTION(Exec) void ExplorerLimit(int32 Frames);
    UFUNCTION(Exec) void ExplorerCounter(int32 Enabled);
    UFUNCTION(Exec) void ExplorerDetail(int32 Choice);

    int32 CharacterIndex() const { return SelectedCharacter; }
    int32 FrameLimit() const;
    int32 Detail() const;
    bool ShowCounter() const { return bShowCounter; }
    FText CounterText() const { return LatestFPS; }
    FVector EyePosition(const ACharacter* Character, const FRotator& Look) const;
    bool IsFirstPerson() const { return bFirstPerson; }
    int32 Mode() const { return DLSSMode; }
    FIntPoint Resolution() const;
    TArray<FIntPoint> Resolutions() const;
    bool HasDLSS() const { return bHasDLSS; }
    int32 Display() const;
    bool AllowsSize(FIntPoint Size) const;
    void QuitGame();
    bool ReadingView(FMinimalViewInfo& View) const;
    FText StationHint() const;
    bool OpenConversation();
    void CloseConversation();
    bool Conversing() const { return Conversation.IsValid(); }
#if !UE_BUILD_SHIPPING
    bool CheckConversation();
#endif
    void QuickMap();
    bool MiniMapEnabled() const { return bMiniMap; }
    void SetMiniMap(bool bEnabled);
    float MiniMapScale() const { return InsetScale; }
    void SetMiniMapScale(float Scale);
    float MasterVolume() const { return Volume; }
    void SetMasterVolume(float InVolume);
    bool MapExpanded() const { return bMapExpanded; }
    UTexture2D* Atlas() const { return AtlasTexture; }
private:
#if !UE_BUILD_SHIPPING
    void CheckVale(float DeltaSeconds,APlayerController* PC);
    TOptional<FTransform> SurveyCamera;
    float SurveyFOV=77.f;
#endif
    UPROPERTY(Transient)
    TObjectPtr<UTexture2D> AtlasTexture;
    bool bMapExpanded = false;
    bool bMiniMap=true;
    float InsetScale=1.f;
    float Volume=1.f;
    TSharedPtr<class FExplorerFeedback> Feedback;
    bool bObserve=false;
    float Observe=0;
    TWeakObjectPtr<class AValeWorld> Valley;
    void ReleaseControls();
    void OpenMenu(bool bMap);
    TWeakObjectPtr<UWorld> DemoWorld;
    TWeakObjectPtr<class ADistrictBikes> Bikes;
    TWeakObjectPtr<class ADistrictSwim> Swimming;
    TArray<FIntPoint> DisplayModes;
    FIntPoint DesktopSize = FIntPoint::ZeroValue;
    FIntPoint PreferredSize = FIntPoint::ZeroValue;
    void SampleFPS();
    void ApplyDisplay(int32 Type, FIntPoint Size);
    void CloseMenu();
    void ApplyDLSS(bool bSave);
    void UpdateAvatar(APlayerController* PC);
    void SetCameraVisibility(APlayerController* PC);
    TSharedPtr<SWidget> PausePanel;
    TSharedPtr<SWidget> Conversation;
    TSharedPtr<SWidget> FPSWidget;
    FText LatestFPS;
    double SampleStart = 0;
    int32 FrameCount = 0;
    int32 SelectedCharacter = 0;
    int32 ActiveCharacter = 0;
    bool bShowCounter = false;
    TWeakObjectPtr<class USkeletalMeshComponent> Body;
    TWeakObjectPtr<class UChildActorComponent> VisualSlot;
    TArray<TWeakObjectPtr<class UPrimitiveComponent>> HiddenParts;
    TWeakObjectPtr<AActor> Avatar;
    TWeakObjectPtr<APawn> PlayerPawn;
#if PLATFORM_MAC
    TOptional<uint64> FirstMotion;
#endif
    bool bFirstPerson = false;
    bool bReady = false;
    bool bHasDLSS = false;
    int32 DLSSMode = 2;
};
