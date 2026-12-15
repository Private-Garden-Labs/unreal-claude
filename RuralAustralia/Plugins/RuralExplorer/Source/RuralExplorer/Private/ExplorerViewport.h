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
    virtual bool InputAxis(const FInputKeyEventArgs& Args) override;
    virtual bool InputKey(const FInputKeyEventArgs& Args) override;
    UFUNCTION(Exec) void ExplorerMenu();
    UFUNCTION(Exec) void ExplorerCamera();
    UFUNCTION(Exec) void ExplorerDLSS(int32 Choice);
    UFUNCTION(Exec) void ExplorerResolution(int32 Width, int32 Height);
    UFUNCTION(Exec) void ExplorerDisplay(int32 ModeIndex);
    UFUNCTION(Exec) void ExplorerMap(int32 Number);

    UFUNCTION(Exec) void ExplorerCharacter(int32 Index);
    UFUNCTION(Exec) void ExplorerLimit(int32 Frames);
    UFUNCTION(Exec) void ExplorerCounter(int32 Enabled);

    int32 CharacterIndex() const { return SelectedCharacter; }
    int32 FrameLimit() const;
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
    void QuickMap();
    void OpenAgents();
    void ControlRoom();
    void SpawnSession(int32 Provider);
    void PromptSession(int32 Id);
    void SelectProject(int32 Index);
    void CycleProject();
    void VisitSession(int32 Id);
    void DismissSession(int32 Id);
    class AAgentHeadquarters* Office() const;
    bool MapExpanded() const { return bMapExpanded; }
    UTexture2D* Atlas() const { return AtlasTexture; }
private:
#if !UE_BUILD_SHIPPING
    void CheckExplorerInput(float DeltaSeconds, APlayerController* PC);
    void CheckLiveAgents(APlayerController* PC);
    void CheckVillages(float DeltaSeconds,APlayerController* PC);
#endif
    UPROPERTY(Transient)
    TObjectPtr<UTexture2D> AtlasTexture;
    bool bMapExpanded = false;
    void OpenMenu(bool bMap,bool bAgents=false,int32 PromptId=0);
    TWeakObjectPtr<UWorld> DemoWorld;
    TWeakObjectPtr<class AAgentHeadquarters> Headquarters;
    TWeakObjectPtr<class ADistrictBikes> Bikes;
    TWeakObjectPtr<class APostOfficeDemo> Reading;
    TWeakObjectPtr<AActor> ReadingAvatar;
    void EndReading();
    bool BeginReading();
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
    bool bFirstPerson = false;
    bool bReady = false;
    bool bHasDLSS = false;
    int32 DLSSMode = 2;
};
