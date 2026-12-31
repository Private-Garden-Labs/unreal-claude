#include "ValeWorld.h"
#include "ValeFlock.h"
#include "ValeSwifts.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

AValeWorld::AValeWorld()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Watershed")));
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PostPhysics;
}

void AValeWorld::BeginPlay()
{
    Super::BeginPlay();
    Player = GetWorld()->GetFirstPlayerController();
    if (!Player.IsValid()) return;

    for (TActorIterator<ATargetPoint> It(GetWorld()); It; ++It)
    {
        FName Node;
        FPlace Place;
        Place.Foot = It->GetActorLocation();
        for (const FName Tag : It->Tags)
        {
            FString Key = Tag.ToString();
            if (Key.RemoveFromStart(TEXT("Vale.Node."))) Node = *Key;
            else if (Key.RemoveFromStart(TEXT("Vale.Link."))) Place.Links.AddUnique(FName(*Key));
            else if (Tag == TEXT("Vale.Ford")) Place.bFord = true;
        }
        if (!Node.IsNone() && ensureMsgf(!Places.Contains(Node),TEXT("Duplicate anchor %s"),*Node.ToString()))
            Places.Add(Node, MoveTemp(Place));
    }
    BindSurvey();
    Life.Start(41729);
    bStarted = true;
    bClosed = State().bFordClosed;
    BindPeople();
    Village.Start(*this);
    BindEnvironment();
    Hearths.Start(*this,Lamps);
    UE_LOG(LogTemp,Display,TEXT("VALE_FITTINGS drives %d pit wheels %d roof pitches %d"),
        Drives.Num(),PitWheels.Num(),RainCover.Panels());
    WeatherTick(0.f);
    Flock=NewObject<UValeFlock>(this);
    Flock->Start(this);
    Pressure=Meadow.Start(*GetWorld());
    Swifts=NewObject<UValeSwifts>(this);
    Swifts->Start(this);
    Nature.Start(*this);
    UE_LOG(LogTemp, Display, TEXT("Aster Vale day %d at %.2fh, %d residents, %d links, stage %.3f, rain %.2f"),
        State().Day,State().Hour,Walkers.Num(),Places.Num(),State().River,State().Rain);
}

double AValeWorld::SurveyMetres(UWorld* World)
{
    if (World)
        for (TActorIterator<ATargetPoint> It(World); It; ++It)
            if (It->ActorHasTag(TEXT("Vale.SurveyCorner")))
                return It->GetActorLocation().X*.02;
    return 1008.;
}

void AValeWorld::BindSurvey()
{
    // The distant mountain apron has no collision. Keep swimmers, walkers
    // and bikes on the active square even where the outlet leaves the map.
    Edge=SurveyMetres(GetWorld())*50.-450.;
    for (const int32 Axis : {0,1})
    for (const int32 Sign : {-1,1})
    {
        FVector Centre(0.,0.,0.);
        Centre[Axis]=Sign*(Edge+150.);
        FVector Extent(Edge+400.,Edge+400.,80000.);
        Extent[Axis]=150.;
        auto* Limit=NewObject<UBoxComponent>(this);
        Limit->SetupAttachment(GetRootComponent());
        Limit->InitBoxExtent(Extent);
        Limit->SetRelativeLocation(Centre);
        Limit->SetCanEverAffectNavigation(false);
        Limit->SetGenerateOverlapEvents(false);
        Limit->SetCollisionObjectType(ECC_WorldStatic);
        Limit->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Limit->SetCollisionResponseToAllChannels(ECR_Ignore);
        Limit->SetCollisionResponseToChannel(ECC_Pawn,ECR_Block);
        Limit->SetCollisionResponseToChannel(ECC_Vehicle,ECR_Block);
        Limit->SetCollisionResponseToChannel(ECC_Camera,ECR_Block);
        Limit->RegisterComponent();
    }
}

void AValeWorld::EndPlay(const EEndPlayReason::Type Reason)
{
    for (auto& Drive : Drives) Drive.Stop();
    for (auto& Pit : PitWheels)
        if (Pit.IsValid()) Pit->DestroyComponent();
    Nature.Stop();
    Hearths.Stop();
    Village.Stop();
    Meadow.Stop();
    if (bStarted) Life.Stop();
    bStarted = false;
    Super::EndPlay(Reason);
}

void AValeWorld::Tick(float Seconds)
{
    Super::Tick(Seconds);
    if (!bStarted || !Player.IsValid() || !Player->GetPawn())
    {
        Meadow.Clear();
        return;
    }
#if !UE_BUILD_SHIPPING
    // Keep sun angle and weather fixed across paired GPU measurements.
    static int32 LayerSite=0;
    static const bool bLayers=FParse::Value(FCommandLine::Get(),TEXT("ValeShelter="),LayerSite);
    if (!bLayers)
#endif
    {
        Life.Tick(Seconds);
    }
    if (GetWorld()->GetTimeSeconds() > TalkUntil) { Reply.Reset(); Speaker = INDEX_NONE; }
    FString Response;
    if (Life.TakeReply(Response))
    {
        Reply = MoveTemp(Response);
        TalkUntil = GetWorld()->GetTimeSeconds() + 8;
    }
    TickSignals();
    ListenIn(Seconds);
    MovePeople(Seconds);
    Village.Update(Seconds);
    WeatherTick(Seconds);
    if (Flock) Flock->Update(Seconds,State(),Player.Get());
    if (Pressure) TouchMeadow(Seconds);
    if (Swifts) Swifts->Update(Seconds,State(),Player.Get());
    Nature.Update(Seconds);
}

bool AValeWorld::StopPose(UWorld* World, int32 Stop, FTransform& Pose, FString& Caption)
{
    if (!World || Stop < 1 || Stop > 8) return false;
    const FName ID(*FString::Printf(TEXT("Vale.Stop.%d"), Stop));
    for (TActorIterator<ATargetPoint> It(World); It; ++It)
    {
        if (!It->ActorHasTag(ID)) continue;
        Pose = It->GetActorTransform();
        for (FName Tag : It->Tags)
        {
            FString Text = Tag.ToString();
            if (Text.RemoveFromStart(TEXT("Vale.Caption.")))
            {
                Caption = MoveTemp(Text);
                return true;
            }
        }
    }
    return false;
}

bool AValeWorld::HasStop(int32 Number) const
{
    FTransform Pose;
    FString Label;
    return StopPose(GetWorld(), Number, Pose, Label);
}

void AValeWorld::Travel(int32 Number)
{
    if (!Player.IsValid()) return;
    auto* Person = Cast<ACharacter>(Player->GetPawn());
    FString Caption;
    FTransform Pose;
    if (!Person || !StopPose(GetWorld(),Number,Pose,Caption)) return;
    auto* Move = Person->GetCharacterMovement();
    Move->StopMovementImmediately();
    Player->FlushPressedKeys();
    const FRotator Look = Pose.Rotator();
    const FVector Origin = Pose.GetLocation() + FVector(0,0,Person->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+5.);
    if (!Person->TeleportTo(Origin,FRotator(0,Look.Yaw,0),false,false))
    {
        UE_LOG(LogTemp, Warning,TEXT("Vale arrival blocked at %s"),*Caption);
        return;
    }
    Move->SetMovementMode(MOVE_Falling);
    Player->SetControlRotation(Look);
    if (Player->PlayerCameraManager) Player->PlayerCameraManager->SetGameCameraCutThisFrame();
    Reply.Reset();
    Speaker = INDEX_NONE;
    UE_LOG(LogTemp,Display,TEXT("Vale arrival %d %s at %s"),Number,*Caption,*Origin.ToCompactString());
}
