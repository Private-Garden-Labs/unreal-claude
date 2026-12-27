#include "AgentHeadquarters.h"
#include "WattleCreek.h"
#include "PostOfficeDemo.h"
#include "VillageDemo.h"
#include "ExplorerViewport.h"
#include "WorkspaceMeshes.h"
#include "LandscapeProxy.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/TextRenderComponent.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

DEFINE_LOG_CATEGORY_STATIC(LogHeadquarters,Log,All);
namespace Headquarters
{
    static FVector At(double X,double Y,double Z){return {-Y,-X,Z};}
    static constexpr int32 Half=FAgentSession::Bays/2;
}

FString FAgentSession::Location() const
{
    if(!Floor())return Slot==0?TEXT("Ground floor    /    Main room"):TEXT("Ground floor    /    Left room");
    return FString::Printf(TEXT("Floor B%d    /    Station %02d"),Floor(),Bay()+1);
}

AAgentHeadquarters::AAgentHeadquarters()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Headquarters")));
}

AAgentHeadquarters* AAgentHeadquarters::Start(UWorld* World)
{
    for(TActorIterator<ATargetPoint> It(World);It;++It)
        if(It->ActorHasTag(TEXT("WattleCreek")))
        {
            const FVector P=It->GetActorLocation();
            ALandscapeProxy::AddExclusionBox(*It,FBox(P-FVector(1420,1040,450),P+FVector(1130,1040,450)));
            return World->SpawnActor<AAgentHeadquarters>(P,FRotator::ZeroRotator);
        }
    UE_LOG(LogHeadquarters,Error,TEXT("Missing headquarters marker"));
    return nullptr;
}

UTextRenderComponent* AAgentHeadquarters::Sign(FVector Position,float Size,const FString& Line,FColor Ink,float Yaw)
{
    auto* Label=NewObject<UTextRenderComponent>(this);
    Label->SetupAttachment(GetRootComponent());
    Label->SetRelativeLocationAndRotation(Position,FRotator(0,Yaw,0));
    Label->SetHorizontalAlignment(EHTA_Center);
    Label->SetVerticalAlignment(EVRTA_TextCenter);
    Label->SetTextRenderColor(Ink);
    Label->SetWorldSize(Size);
    Label->SetText(FText::FromString(Line));
    Label->SetCastShadow(false);
    Label->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Label->RegisterComponent();
    return Label;
}

void AAgentHeadquarters::BeginPlay()
{
    Super::BeginPlay();
    using namespace Headquarters;
    Sign(At(0,-391,365),28,TEXT("WATTLE CREEK EXCHANGE"),FColor(113,28,12));
    ProjectLabel=Sign(At(-605,389,337),24,TEXT("AGENT SETUP"),FColor(255,244,197));
    Sign(At(268,393,432),28,TEXT("STAFF   /   ENQUIRIES"),FColor(255,244,197));
    for(int32 Face : {-1,1})
    {
        const float Front=-1150+23*Face;
        const float Yaw=Face==1 ? 180.f:0.f;
        const FColor Ivory(255,239,197);
        Sign(At(-803,Front,284),30,Face==1 ? TEXT("<   REDGUM YARD    2"):TEXT("2    REDGUM YARD   >"),Ivory,Yaw);
        Sign(At(-803,Front,214),30,Face==1 ? TEXT("3    BELL STREET   >"):TEXT("<   BELL STREET    3"),Ivory,Yaw);
        Sign(At(-803,Front,144),26,TEXT("1    THE EXCHANGE"),Ivory,Yaw);
    }

    Projects=FAgentProject::Load();
    FString Saved;
    GConfig->GetString(TEXT("RuralExplorer"),TEXT("ProjectFolder"),Saved,GGameUserSettingsIni);
    int32 Initial=Projects.IndexOfByPredicate([&](const auto& P){return P.Folder==Saved;});
#if !UE_BUILD_SHIPPING
    for(const TCHAR* Check : {TEXT("WorkspaceCheck"),TEXT("PostOfficeCheck"),TEXT("AgentCheck")})
        Preview|=FParse::Param(FCommandLine::Get(),Check);
#endif
    Preview|=FParse::Param(FCommandLine::Get(),TEXT("OfficePreview"));
    Recall();
    Active=INDEX_NONE;
    Select(FMath::Max(0,Initial));
}

FVector AAgentHeadquarters::FloorOrigin() const
{
    return GetActorLocation()+FVector(-600,0,-1700);
}

void AAgentHeadquarters::BuildFloor()
{
    using namespace Headquarters;
    const FVector Origin=FloorOrigin()-GetActorLocation();
    for(const TCHAR* Material:{TEXT("wood_floor_worn"),TEXT("large_sandstone_blocks"),TEXT("rough_wood"),TEXT("flat"),TEXT("lit")})
        WorkspaceMeshes::Section(this,TEXT("ControlFloor"),Material,Origin);
    for(int32 X:{-2040,-1020,0,1020,2040})
        for(int32 Y:{-421,0,421})
            WorkspaceMeshes::Light(this,Origin+At(X,Y,383),Y?2250:860,Y?744:525,Y!=0);
    const FColor Cream(255,235,184);
    for(int32 S:{1,-1})
    {
        FloorNumbers.Add(Sign(Origin+At(2490*S,0,358),22,TEXT(""),Cream,S*90.f));
        for(int32 I=0;I<Half;++I)
            Sign(Origin+At((I-Half/2)*1020,867*S,474),31,
                FString::Printf(TEXT("STATION   %02d"),I+1+(S>0?0:Half)),Cream,S>0?0:180);
    }
}

FTransform AAgentHeadquarters::StationTransform(const FAgentSession& Session) const
{
    using namespace Headquarters;
    if(!ActiveFloor)return GetActorTransform();
    const int32 Bay=Session.Bay();
    const int32 Side=Bay<Half?1:-1;
    return FTransform(FRotator(0,Side>0?0:180,0),FloorOrigin()+At((Bay%Half-Half/2)*1020,Side*800,0));
}

bool AAgentHeadquarters::AtHeadquarters(const APawn* Player) const
{
    if(!Player)return false;
    const FVector P=Player->GetActorLocation()-(ActiveFloor?FloorOrigin():GetActorLocation());
    if(ActiveFloor)return FMath::Abs(P.X)<950 && FMath::Abs(P.Y)<2580 && P.Z>0 && P.Z<568;
    return P.X<-5 && P.X>-1270 && FMath::Abs(P.Y)<890 && P.Z>0 && P.Z<380;
}

TSharedPtr<FAgentSession> AAgentHeadquarters::Find(int32 Id) const
{
    for(const auto& Session:Roster())if(Session->Id==Id)return Session;
    return nullptr;
}

int32 AAgentHeadquarters::Recruit(EAgentProvider Provider)
{
    TSet<int32> Taken;
    for(const auto& Session:Roster())if(Session->Resident==INDEX_NONE)Taken.Add(Session->Slot);
    int32 Slot=0;
    while(Taken.Contains(Slot))++Slot;
    auto Agent=MakeShared<FAgentSession>();
    Agent->Slot=Slot;
    Agent->Id=Projects[Active].NextId++;
    Agent->Provider=Provider;
    Agent->Started=Agent->Id!=1;
    Agent->ProjectName=Project().Name;
    Agent->Demo=Preview;
    Projects[Active].Agents.Add(Agent);
    UE_LOG(LogHeadquarters,Display,TEXT("Created %s #%d at %s"),*Agent->Name(),Agent->Id,*Agent->Location());
    return Agent->Id;
}

// Only the current floor needs skins and world-space render targets. Session
// clocks, provider identity and both scroll positions survive floor switches.
void AAgentHeadquarters::ShowFloor(int32 Level)
{
    if(Level && FloorNumbers.IsEmpty())BuildFloor();
    if(ActiveFloor!=Level)
    {
        for(auto& Pair:Stations)if(Pair.Value.IsValid())Pair.Value->Destroy();
        Stations.Reset();
        ActiveFloor=Level;
        for(auto Number:FloorNumbers)if(Number.IsValid())
            Number->SetText(FText::FromString(FString::Printf(TEXT("CONTROL CENTER   B%d     /     1   HQ"),Level)));
    }
    for(const auto& Agent:Roster())
    {
        if(Agent->Resident!=INDEX_NONE)continue;
        // The two lobby sessions move into stations 1 and 2 when visiting B1.
        const bool Here=Level ? Agent->Slot/FAgentSession::Bays+1==Level : Agent->Floor()==0;
        if(!Here || Stations.Contains(Agent->Id))continue;
        const FTransform Placement=StationTransform(*Agent);
        auto* Station=GetWorld()->SpawnActorDeferred<APostOfficeDemo>(APostOfficeDemo::StaticClass(),Placement,this);
        if(!ensure(Station))continue;
        Station->Configure(Agent,Level!=0);
        Station->FinishSpawning(Placement);
        Stations.Add(Agent->Id,Station);
    }
}

bool AAgentHeadquarters::Visit(int32 Id,APlayerController* PC)
{
    using namespace Headquarters;
    auto Agent=Find(Id);
    auto* Player=PC?Cast<ACharacter>(PC->GetPawn()):nullptr;
    if(!Agent || !Player)return false;
    if(Agent->Resident!=INDEX_NONE)
    {
        ReturnToGround();
        return AVillageDemo::VisitResident(PC,Agent->Resident);
    }
    ShowFloor(Agent->Floor());
    const FTransform Frame=StationTransform(*Agent);
    // Approach the left screen from beside the stove, with a clear view past the flue.
    const FVector Point=Agent->Floor()?At(-259,-694,105):Agent->Slot==0?At(-10,540,103):At(-585,780,103);
    const double Yaw=Agent->Floor()?Frame.Rotator().Yaw+180:Agent->Slot==0?175.5:
        (At(-749,1198,164)-Point).Rotation().Yaw;
    Player->GetCharacterMovement()->StopMovementImmediately();
    Player->SetActorLocationAndRotation(Frame.TransformPosition(Point),FRotator(0,Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
    PC->SetControlRotation(FRotator(0,Yaw,0));
    if(PC->PlayerCameraManager)PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    UE_LOG(LogHeadquarters,Display,TEXT("Visiting %s #%d on floor %d, %d rendered"),*Agent->Name(),Id,ActiveFloor,Stations.Num());
    return true;
}

void AAgentHeadquarters::ReturnToGround()
{
    if(ActiveFloor)ShowFloor(0);
}

void AAgentHeadquarters::ControlRoom(APlayerController* PC)
{
    auto* Player=PC?Cast<ACharacter>(PC->GetPawn()):nullptr;
    if(!Player)return;
    ShowFloor(1);
    Player->GetCharacterMovement()->StopMovementImmediately();
    Player->SetActorLocationAndRotation(FloorOrigin()+FVector(0,2180,105),FRotator(0,-90,0),false,nullptr,ETeleportType::TeleportPhysics);
    PC->SetControlRotation(FRotator(2,-90,0));
    if(PC->PlayerCameraManager)PC->PlayerCameraManager->SetGameCameraCutThisFrame();
}

void AAgentHeadquarters::Dismiss(int32 Id)
{
    if(auto* Actor=Stations.Find(Id))
    {
        if(Actor->IsValid())(*Actor)->Destroy();
        Stations.Remove(Id);
    }
    if(auto Agent=Find(Id))Agent->Bridge.Stop();
    Projects[Active].Agents.RemoveAll([Id](const auto& Session){return Session->Id==Id;});
    Remember();
    UE_LOG(LogHeadquarters,Display,TEXT("Dismissed session %d"),Id);
}

APostOfficeDemo* AAgentHeadquarters::Target(APlayerController* PC,bool& Web)
{
    if(!PC || !AtHeadquarters(PC->GetPawn()))return nullptr;
    auto* LocalPlayer=Cast<UExplorerLocalPlayer>(PC->GetLocalPlayer());
    if(!LocalPlayer)return nullptr;
    FMinimalViewInfo View;
    LocalPlayer->GetViewPoint(View);
    FVector Eye;
    FRotator Rotation;
    PC->GetPawn()->GetActorEyesViewPoint(Eye,Rotation);
    FCollisionQueryParams Trace(SCENE_QUERY_STAT(GlassRead),false,PC->GetPawn());
    for(const auto& Pair:Stations)if(Pair.Value.IsValid())Trace.AddIgnoredActor(Pair.Value.Get());
    double Distance=1750;
    APostOfficeDemo* Best=nullptr;
    for(const auto& Pair:Stations)
        if(auto* Station=Pair.Value.Get())
            if(Station->HitPane(View,Eye,Trace,Distance,Web))Best=Station;
    if(!Best)
    {
        // Aiming at the person beside the glass is also a valid close-range lock.
        double Score=.935;
        for(const auto& Pair:Stations)
            if(auto* Station=Pair.Value.Get())
            {
                const FVector To=Station->Face()-View.Location;
                const double Alignment=View.Rotation.Vector().Dot(To.GetSafeNormal());
                if(FVector::Distance(Station->Face(),Eye)<490 && Alignment>Score &&
                   !GetWorld()->LineTraceTestByChannel(Eye,Station->Face(),ECC_Visibility,Trace))
                {
                    Best=Station;
                    Web=false;
                    Score=Alignment;
                }
            }
    }
    return Best;
}

void AAgentHeadquarters::Select(int32 Index)
{
    if(!Projects.IsValidIndex(Index) || Active==Index)return;
    for(auto& Pair:Stations)if(Pair.Value.IsValid())Pair.Value->Destroy();
    Stations.Reset();
    if(Active!=INDEX_NONE)
    {
        GConfig->SetString(TEXT("RuralExplorer"),TEXT("ProjectFolder"),*Projects[Index].Folder,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
    Active=Index;
    if(ProjectLabel.IsValid())ProjectLabel->SetText(FText::FromString(Project().Name.Left(22).ToUpper()));
    if(Project().NextId==1)Recruit(EAgentProvider::Codex);
    ShowFloor(ActiveFloor);
    AVillageDemo::BindProject(GetWorld(),Project().Name,Project().Services);
    UE_LOG(LogHeadquarters,Display,TEXT("Active project %d, %d agents"),Index,Roster().Num());
}

bool AAgentHeadquarters::Send(int32 Id,const FString& Prompt)
{
    auto Agent=Find(Id);
    if(!Agent || Agent->Bridge.Busy() || Prompt.TrimStartAndEnd().IsEmpty())return false;
    Agent->Demo=false;
    Agent->TerminalOffset=Agent->BrowserOffset=0;
    FString Task=Prompt;
    if(Agent->Resident!=INDEX_NONE)
    {
        const FString Situation=AVillageDemo::Situation(GetWorld(),Agent->Resident);
        Task=FString::Printf(TEXT("Fictional town context, no live telemetry. You are %s, %s in %s, Wattle Creek. %s ")
            TEXT("You have met this player %d times and finished %d requests. %s\nPlayer request:\n%s"),
            *Agent->Person(),*Agent->Job(),Wattle::District[Wattle::Street(Agent->Resident)],*Situation,
            Agent->Encounters,Agent->Completed,Chapter>=0?TEXT("The player is helping the local archive."):TEXT(""),*Prompt);
    }
    return Agent->Bridge.Start(Project(),Agent->Name(),Task);
}

void AAgentHeadquarters::Poll()
{
    const float Now=GetWorld()->GetTimeSeconds();
    if(Notices.Num() && Now>Until){Notices.RemoveAt(0);Until=Now+4;}
    for(auto& Workspace:Projects)
        for(auto& Agent:Workspace.Agents)
            if(Agent->Bridge.Poll())
            {
                Agent->LastResult=Agent->Bridge.State();
                if(Agent->LastResult==TEXT("Done"))
                {
                    ++Agent->Completed;
                    if(Agent->Resident>=0 && Agent->Resident<Wattle::Couriers)
                        Agent->NextStop=AVillageDemo::ParseStop(Agent->Bridge.LastMessage);
                }
                Remember();
                if(Notices.IsEmpty())Until=FMath::Max(Now,float(ConversationUntil))+5;
                Notices.Add(FString::Printf(TEXT("%s    /    %s   ·   %s    /    %s"),*Workspace.Name,*Agent->Person(),*Agent->Name(),*Agent->Bridge.State()));
                UE_LOG(LogHeadquarters,Display,TEXT("Agent #%d completed with status %s"),Agent->Id,*Agent->Bridge.State());
            }
}

FString AAgentHeadquarters::Notice() const
{
    if(GetWorld()->GetTimeSeconds()<ConversationUntil)return ConversationLine;
    return Notices.IsEmpty()?FString():Notices[0];
}

void AAgentHeadquarters::EndPlay(const EEndPlayReason::Type Reason)
{
    Remember();
    for(auto& Workspace:Projects)
        for(auto& Agent:Workspace.Agents)Agent->Bridge.Stop();
    Super::EndPlay(Reason);
}
