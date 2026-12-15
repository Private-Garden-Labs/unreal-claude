#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AgentBridge.h"
#include "AgentHeadquarters.generated.h"

class APostOfficeDemo;
class UTextRenderComponent;

enum class EAgentProvider : uint8 { ClaudeCode, Codex, OpenCode };

// The session lives independently of the visible station and its render targets.
struct FAgentSession
{
    int32 Id=0;
    int32 Slot=0;
    EAgentProvider Provider=EAgentProvider::Codex;
    double LastSeen=-1.;
    float Elapsed=0;
    int32 Cycle=0;
    float TerminalOffset=0;
    float BrowserOffset=0;
    bool Started=false;
    bool Demo=false;
    FString ProjectName, Context;
    FAgentBridge Bridge;
    static constexpr int32 Bays=10;
    int32 Floor() const { return Slot<2?0:1+Slot/Bays; }
    int32 Bay() const { return Slot%Bays; }
    bool Claude() const { return Provider==EAgentProvider::ClaudeCode; }
    FString Name() const { return Claude()?TEXT("Claude Code"):Provider==EAgentProvider::OpenCode?TEXT("OpenCode"):TEXT("Codex"); }
    FString Location() const;
};

UCLASS(Transient, NotBlueprintable)
class AAgentHeadquarters final : public AActor
{
    GENERATED_BODY()
public:
    AAgentHeadquarters();
    static AAgentHeadquarters* Start(UWorld* World);
    void BeginPlay() override;
    bool AtHeadquarters(const APawn* Player) const;
    APostOfficeDemo* Target(APlayerController* PC,bool& Web);
    int32 Recruit(EAgentProvider Provider);
    bool Visit(int32 Id,APlayerController* PC);
    void Dismiss(int32 Id);
    void ReturnToGround();
    void ControlRoom(APlayerController* PC);
    int32 Occupied() const { return Stations.Num(); }
    int32 Floor() const { return ActiveFloor; }
    const TArray<TSharedPtr<FAgentSession>>& Roster() const { return Project().Agents; }
    const FAgentProject& Project() const { return Projects[Active]; }
    const TArray<FAgentProject>& Choices() const { return Projects; }
    int32 Current() const { return Active; }
    void Select(int32 Index);
    void Poll();
    void EndPlay(const EEndPlayReason::Type Reason) override;
    bool Send(int32 Id,const FString& Prompt);
    FString Notice() const;
    TSharedPtr<FAgentSession> Find(int32 Id) const;
private:
    TArray<FAgentProject> Projects;
    int32 Active=0;
    TArray<FString> Notices;
    float Until=0;
    bool Preview=false;
    TWeakObjectPtr<UTextRenderComponent> ProjectLabel;
    TMap<int32,TWeakObjectPtr<APostOfficeDemo>> Stations;
    int32 ActiveFloor=0;
    FVector FloorOrigin() const;
    FTransform StationTransform(const FAgentSession& Session) const;
    void ShowFloor(int32 Level);
    void BuildFloor();
    UTextRenderComponent* Sign(FVector Position,float Size,const FString& Line,FColor Ink,float Yaw=0.f);
    TArray<TWeakObjectPtr<UTextRenderComponent>> FloorNumbers;
};
