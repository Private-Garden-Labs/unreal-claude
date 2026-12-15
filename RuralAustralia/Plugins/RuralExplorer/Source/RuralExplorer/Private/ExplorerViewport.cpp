#include "ExplorerViewport.h"
#include "PostOfficeDemo.h"
#include "AgentHeadquarters.h"
#include "VillageDemo.h"
#include "DistrictBikes.h"
#include "InputKeyEventArgs.h"

#include "Camera/CameraTypes.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Texture2D.h"
#if PLATFORM_WINDOWS
#include "DLSSLibrary.h"
#elif PLATFORM_MAC
#include "RuralMetalFX.h"
#endif
#include "Engine/Engine.h"

#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Modules/ModuleManager.h"
#include "Widgets/SWidget.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, RuralExplorer)
DEFINE_LOG_CATEGORY_STATIC(LogExplorer, Log, All);
namespace Explorer
{
    constexpr auto Section = TEXT("RuralExplorer");
#if PLATFORM_WINDOWS
    constexpr float Scales[] = {100.f, 50.f, 58.f, 66.667f, 100.f};
#endif
    constexpr const TCHAR* District=TEXT("RuralAustralia_Example_01");
    // Same order as GM_Sandbox.VisualOverrides_Soft. Eye heights are in cm.
    struct FPreset { const TCHAR* Path; FName BodyName; float EyeHeight; };
    const FPreset Presets[] = {
        {TEXT("/Game/Blueprints/RetargetedCharacters/BP_Twinblast.BP_Twinblast_C"),TEXT("TwinBlast"),176.f},
        {TEXT("/Game/MetaHumans/Kellan/BP_Kellan.BP_Kellan_C"),TEXT("Body"),163.f},
        {TEXT("/Game/Blueprints/RetargetedCharacters/BP_Echo.BP_Echo_C"),TEXT("EchoBody"),157.f}
    };
    TSharedRef<SWidget> MakeCounter(UExplorerViewport* Client);
    TSharedRef<SWidget> MakeAgentPanel(UExplorerViewport* Client);
    TSharedRef<SWidget> MakeAgentPrompt(UExplorerViewport* Client,int32 Id);
    TSharedRef<SWidget> MakeStationHint(UExplorerViewport* Client);
    TSharedRef<SWidget> MakePanel(UExplorerViewport* Client);
}

void UExplorerLocalPlayer::GetViewPoint(FMinimalViewInfo& View) const
{
    Super::GetViewPoint(View);
    const auto* Client = Cast<UExplorerViewport>(ViewportClient);
    const auto* PC = GetPlayerController(GetWorld());
    const auto* Character = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
    if (Client && Client->IsFirstPerson() && Character)
    {
        View.Rotation.Pitch = FMath::Max(-80.0, FRotator::NormalizeAxis(View.Rotation.Pitch));
        View.Location = Client->EyePosition(Character, View.Rotation);
        View.FOV = View.DesiredFOV = 104.f;
        View.Rotation.Roll = 0;
    }
    if(Client)Client->ReadingView(View);
}

void UExplorerViewport::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    if (!PC || !PC->GetPawn()) return;
    if (DemoWorld.Get()!=GetWorld())
    {
        Headquarters.Reset();
        Bikes.Reset();
        Reading.Reset();
        ReadingAvatar.Reset();
        DemoWorld = GetWorld();
        const FString Level=UGameplayStatics::GetCurrentLevelName(this);
        AtlasTexture=nullptr;
        if (Level==Explorer::District)
        {
            AtlasTexture=LoadObject<UTexture2D>(nullptr,TEXT("/Game/RuralMenu/T_Atlas0.T_Atlas0"));
            Headquarters=AAgentHeadquarters::Start(GetWorld());
            AVillageDemo::Start(GetWorld());
            if(Headquarters.IsValid())
                AVillageDemo::BindProject(GetWorld(),Headquarters->Project().Name,Headquarters->Project().Services);
            Bikes=GetWorld()->SpawnActor<ADistrictBikes>();
        }
    }
    if (!bReady)
    {
        bReady = true;
        GConfig->GetInt(Explorer::Section, TEXT("Character"), SelectedCharacter, GGameUserSettingsIni);
        SelectedCharacter = FMath::Clamp(SelectedCharacter, 0, 2);
        if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("DDCvar.VisualOverride")))
            CVar->Set(SelectedCharacter, ECVF_SetByConsole);
        GConfig->GetBool(Explorer::Section, TEXT("ShowFPS"), bShowCounter, GGameUserSettingsIni);
        AddViewportWidgetContent(Explorer::MakeStationHint(this), 100);
        FPSWidget = Explorer::MakeCounter(this);
        AddViewportWidgetContent(FPSWidget.ToSharedRef(), 1100);
        UE_LOG(LogExplorer, Display, TEXT("Startup character %d, FPS counter %d, limit %d"), SelectedCharacter, bShowCounter, FrameLimit());
#if PLATFORM_MAC
        RuralMetalFX::Initialize();
#elif PLATFORM_WINDOWS
        bHasDLSS = UDLSSLibrary::IsDLSSSupported();
        GConfig->GetInt(Explorer::Section, TEXT("DLSS"), DLSSMode, GGameUserSettingsIni);
        DLSSMode = bHasDLSS ? FMath::Clamp(DLSSMode, 0, 4) : 0;
        ApplyDLSS(false);
#endif
        DesktopSize = GEngine->GetGameUserSettings()->GetDesktopResolution();
        if (DesktopSize.X < 1 || DesktopSize.Y < 1) DesktopSize = Resolution();
        DisplayModes = Resolutions();
        PreferredSize = Resolution();
        UE_LOG(LogExplorer, Display, TEXT("Display type %d at %dx%d"), Display(), Resolution().X, Resolution().Y);
        for (auto Size : DisplayModes)
            UE_LOG(LogExplorer, Display, TEXT("Display choice %dx%d"), Size.X, Size.Y);
    }
    if(Headquarters.IsValid())Headquarters->Poll();
    SampleFPS();
    if (PlayerPawn.Get() != PC->GetPawn() || !Avatar.IsValid() ||
        (VisualSlot.IsValid() && VisualSlot->GetChildActor() != Avatar.Get()))
        UpdateAvatar(PC);
#if !UE_BUILD_SHIPPING
    static const bool bCheck = FParse::Param(FCommandLine::Get(),TEXT("ExplorerCheck"));
    if (bCheck) CheckExplorerInput(DeltaSeconds,PC);
    static const bool bVillageCheck=FParse::Param(FCommandLine::Get(),TEXT("VillageCheck")) || FParse::Param(FCommandLine::Get(),TEXT("DistrictCheck")) ||
        FParse::Param(FCommandLine::Get(),TEXT("DistrictWalk")) || FParse::Param(FCommandLine::Get(),TEXT("WorkspaceCheck")) ||
        FParse::Param(FCommandLine::Get(),TEXT("AgentCheck")) || FParse::Param(FCommandLine::Get(),TEXT("CourierCheck")) ||
        FParse::Param(FCommandLine::Get(),TEXT("BikeCheck"));
    if(bVillageCheck)CheckVillages(DeltaSeconds,PC);
    static const bool Live=FParse::Param(FCommandLine::Get(),TEXT("LiveAgentCheck"));
    if(Live)CheckLiveAgents(PC);
#endif
}

#if !UE_BUILD_SHIPPING
// Standalone regression test. Exercises the packaged viewport and player input stack.
void UExplorerViewport::CheckExplorerInput(float DeltaSeconds,APlayerController* PC)
{
    static float Time = 0;
    static int32 Step = 0;
    Time += DeltaSeconds;
    auto Key = [&](FKey K,EInputEvent E=IE_Pressed)
    {
        InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,E,
            E==IE_Released ? 0.f:1.f,false,FPlatformTime::Cycles64()));
    };
    auto Speed = [&]()
    {
        UE_LOG(LogExplorer,Display,TEXT("Gait on %s at step %d = %.1f cm/s"),
            *UGameplayStatics::GetCurrentLevelName(this),Step,PC->GetPawn()->GetVelocity().Size2D());
    };
    if(Time<1.6f)return;
    switch(Step)
    {
    case 0:
        if(Headquarters.IsValid())
        {
            PC->GetPawn()->SetActorLocationAndRotation(FVector(0,0,510),FRotator(0,-90,0),false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(0,-90,0));
        }
        break;
    case 1: Key(EKeys::W); break;
    case 2: Speed(); Key(EKeys::LeftShift); break;
    case 3: Speed(); Key(EKeys::LeftShift,IE_Released); break;
    case 4: Speed(); Key(EKeys::W,IE_Released); Key(EKeys::V); break;
    case 5: Key(EKeys::Escape); break;
    case 6: Key(EKeys::V); PC->ConsoleCommand(TEXT("Shot SHOWUI"),true); break;
    case 7: Key(EKeys::Escape); break;
    case 8: Key(EKeys::One); break;
    case 9:
        UE_LOG(LogExplorer,Display,TEXT("Key one reached %s, paused %d, first person %d"),
            *UGameplayStatics::GetCurrentLevelName(this),UGameplayStatics::IsGamePaused(this),bFirstPerson);
        if(UGameplayStatics::GetCurrentLevelName(this)!=Explorer::District ||
           !FParse::Param(FCommandLine::Get(),TEXT("PostOfficeCheck"))) QuitGame();
        break;
    default:return;
    }
    ++Step;
    Time=0;
}
#endif

void UExplorerViewport::UpdateAvatar(APlayerController* PC)
{
    PlayerPawn = PC->GetPawn();
    Avatar.Reset();
    Body.Reset();
    VisualSlot.Reset();
    TInlineComponentArray<UChildActorComponent*> Children(PC->GetPawn());
    for (auto* Child : Children)
    {
        if (Child->GetFName()!=TEXT("VisualOverride") || !Child->GetChildActor()) continue;
        VisualSlot = Child;
        // The sample's manager streams and attaches the original Blueprint
        // when DDCvar.VisualOverride changes. Only observe the finished swap.
        AActor* Visual = Child->GetChildActor();
        Avatar = Visual;
        for (int32 I = 0; I < UE_ARRAY_COUNT(Explorer::Presets); ++I)
            if (Visual->GetClass()->GetPathName() == Explorer::Presets[I].Path)
                ActiveCharacter = I;
        const auto& Preset = Explorer::Presets[ActiveCharacter];
        TInlineComponentArray<USkeletalMeshComponent*> Meshes(Visual);
        for (auto* Mesh : Meshes)
            if (Mesh->GetFName() == Preset.BodyName) Body = Mesh;
        UE_LOG(LogExplorer, Display, TEXT("Avatar %s, body %s, scale %.5f, first person %d"),
            *Visual->GetClass()->GetName(), *GetNameSafe(Body.Get()), Visual->GetActorScale3D().Z, bFirstPerson);
        break;
    }
    SetCameraVisibility(PC);
}

void UExplorerViewport::SetCameraVisibility(APlayerController* PC)
{
    for (auto Part : HiddenParts) PC->HiddenPrimitiveComponents.Remove(Part);
    HiddenParts.Reset();
    if (!Avatar.IsValid() || !Body.IsValid()) return;

    // Echo and Twinblast have a single skinned body. Kellan's face and
    // grooming are separate components. Never hide the torso or limbs.
    if (ActiveCharacter != 1)
    {
        if (bFirstPerson) Body->HideBoneByName(TEXT("head"), PBO_None);
        else if (Body->IsBoneHiddenByName(TEXT("head"))) Body->UnHideBoneByName(TEXT("head"));
    }
    if (!bFirstPerson) return;
    TInlineComponentArray<UPrimitiveComponent*> Parts(Avatar.Get());
    for (auto* Part : Parts)
    {
        const auto Name = Part->GetFName();
        if (Name == TEXT("Face") || Name == TEXT("EchoHair") ||
            Part->GetClass()->GetName().Contains(TEXT("GroomComponent")))
        {
            PC->HiddenPrimitiveComponents.AddUnique(Part);
            HiddenParts.Add(Part);
        }
    }
}

FVector UExplorerViewport::EyePosition(const ACharacter* Character, const FRotator& Look) const
{
    const float Half = Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const float Offset = Explorer::Presets[ActiveCharacter].EyeHeight - 188.f;
    const FVector Origin = Character->GetActorLocation();
    const FVector Forward = FRotator(0, Look.Yaw, 0).Vector();
    FVector Anchor = Origin + FVector::UpVector * (Half + Offset);
    // Lean forward progressively as the player looks down. Follow the
    // animated upper body on steep looks so the collar stays below the view.
    const double Lean = FMath::SmoothStep(22.0, 76.0, -Look.Pitch);
    if (Body.IsValid() && Body->DoesSocketExist(TEXT("neck_01")))
    {
        FVector Neck = Body->GetSocketLocation(TEXT("neck_01"));
        const FVector Delta = Neck - Anchor;
        Anchor += FVector(Delta.X, Delta.Y, 0).GetClampedToMaxSize(64.) * Lean;
        Anchor.Z += Lean * FMath::Clamp(Delta.Z + 17., -32., 12.);
    }
    const FVector Eye = Anchor + Forward * (15. + 22. * Lean);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ExplorerEyes), false, Character);
    if (Avatar.IsValid()) Query.AddIgnoredActor(Avatar.Get());
    FHitResult Hit;
    const FVector Start(Origin.X, Origin.Y, Anchor.Z);
    if (Character->GetWorld()->SweepSingleByChannel(Hit, Start, Eye, FQuat::Identity, ECC_Camera,
        FCollisionShape::MakeSphere(6.f), Query) && !Hit.bStartPenetrating)
        return Hit.Location;
    return Eye;
}

void UExplorerViewport::ExplorerCharacter(int32 Index)
{
    if ((Bikes.IsValid() && Bikes->Riding()) || !bReady || Index < 0 || Index >= UE_ARRAY_COUNT(Explorer::Presets) || SelectedCharacter == Index) return;
    SelectedCharacter = Index;
    if (auto* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("DDCvar.VisualOverride")))
        CVar->Set(Index, ECVF_SetByConsole);
    GConfig->SetInt(Explorer::Section, TEXT("Character"), Index, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

int32 UExplorerViewport::FrameLimit() const
{
    return FMath::RoundToInt(GEngine->GetGameUserSettings()->GetFrameRateLimit());
}

void UExplorerViewport::ExplorerLimit(int32 Frames)
{
    if (Frames != 0 && Frames != 30 && Frames != 60 && Frames != 120) return;
    auto* Settings = GEngine->GetGameUserSettings();
    Settings->SetFrameRateLimit(Frames);
    GEngine->SetMaxFPS(Frames);
    Settings->SaveSettings();
    UE_LOG(LogExplorer, Display, TEXT("Frame limit %d, engine %.1f"), Frames, GEngine->GetMaxFPS());
}

void UExplorerViewport::ExplorerCounter(int32 Enabled)
{
    bShowCounter = Enabled != 0;
    SampleStart = 0;
    GConfig->SetBool(Explorer::Section, TEXT("ShowFPS"), bShowCounter, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
    UE_LOG(LogExplorer, Display, TEXT("FPS counter %d"), bShowCounter);
}

void UExplorerViewport::SampleFPS()
{
    if (!bShowCounter) return;
    const double Now = FPlatformTime::Seconds();
    if (SampleStart == 0)
    {
        SampleStart = Now;
        FrameCount = 0;
        LatestFPS = FText::FromString(TEXT("... FPS"));
        return;
    }
    ++FrameCount;
    if (Now - SampleStart >= 0.4)
    {
        const int32 FPS = FMath::RoundToInt(FrameCount / (Now - SampleStart));
        LatestFPS = FText::FromString(FString::Printf(TEXT("%d FPS"), FPS));
        SampleStart = Now;
        FrameCount = 0;
    }
}

void UExplorerViewport::ExplorerCamera()
{
    EndReading();
    auto* PC = GetWorld()->GetFirstPlayerController();
    if (!PC || !PC->GetPawn()) return;
    bFirstPerson = !bFirstPerson;
    SetCameraVisibility(PC);
    if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    UE_LOG(LogExplorer, Display, TEXT("First person %d"), bFirstPerson);
}

FIntPoint UExplorerViewport::Resolution() const
{
    return GEngine->GetGameUserSettings()->GetScreenResolution();
}

TArray<FIntPoint> UExplorerViewport::Resolutions() const
{
    if (!DisplayModes.IsEmpty()) return DisplayModes;
    TArray<FIntPoint> Available, Choices;
    UKismetSystemLibrary::GetSupportedFullscreenResolutions(Available);
    FIntPoint Desktop = GEngine->GetGameUserSettings()->GetDesktopResolution();
    if (Desktop.X <= 0 || Desktop.Y <= 0) Desktop = Resolution();
    for (const auto& Size : {FIntPoint(1920,1080), FIntPoint(2560,1440), FIntPoint(3840,2160)})
        if (Size.X <= Desktop.X && Size.Y <= Desktop.Y && (Available.IsEmpty() || Available.Contains(Size)))
            Choices.AddUnique(Size);
    if (Desktop.X <= 1920 && Desktop.Y <= 1080 && Desktop.X > 1280 && Desktop.Y > 720)
        Choices.Insert(FIntPoint(1280,720), 0);
    Choices.AddUnique(Desktop);
    return Choices;
}

int32 UExplorerViewport::Display() const
{
    return static_cast<int32>(GEngine->GetGameUserSettings()->GetFullscreenMode());
}

bool UExplorerViewport::AllowsSize(FIntPoint Size) const
{
    if (Display() == EWindowMode::WindowedFullscreen) return Size == DesktopSize;
    if (Display() == EWindowMode::Windowed) return Size.X < DesktopSize.X && Size.Y < DesktopSize.Y;
    return DisplayModes.Contains(Size);
}

void UExplorerViewport::ExplorerResolution(int32 Width, int32 Height)
{
    const FIntPoint NewSize(Width, Height);
    if (!DisplayModes.Contains(NewSize) || !AllowsSize(NewSize)) return;
    PreferredSize = NewSize;
    ApplyDisplay(Display(), NewSize);
}

void UExplorerViewport::ExplorerDisplay(int32 ModeIndex)
{
    if (ModeIndex < 0 || ModeIndex > 2) return;
    FIntPoint Size = DisplayModes.Contains(PreferredSize) ? PreferredSize : DesktopSize;
    if (ModeIndex == EWindowMode::WindowedFullscreen) Size = DesktopSize;
    if (ModeIndex == EWindowMode::Windowed && (Size.X >= DesktopSize.X || Size.Y >= DesktopSize.Y))
    {
        Size = FIntPoint(DesktopSize.X * 3 / 4, DesktopSize.Y * 3 / 4);
        for (const auto& Candidate : DisplayModes)
            if (Candidate.X < DesktopSize.X && Candidate.Y < DesktopSize.Y) Size = Candidate;
    }
    ApplyDisplay(ModeIndex, Size);
}

void UExplorerViewport::ApplyDisplay(int32 Type, FIntPoint Size)
{
    auto* Settings = GEngine->GetGameUserSettings();
    Settings->SetScreenResolution(Size);
    Settings->SetFullscreenMode(static_cast<EWindowMode::Type>(Type));
    Settings->ApplyResolutionSettings(false);
    Settings->ConfirmVideoMode();
    Settings->SaveSettings();
#if PLATFORM_MAC
    RuralMetalFX::ApplyScale();
#else
    ApplyDLSS(false);
#endif
    UE_LOG(LogExplorer, Display, TEXT("Display type %d at %dx%d"), Type, Size.X, Size.Y);
}

void UExplorerViewport::ApplyDLSS(bool bSave)
{
#if PLATFORM_WINDOWS
    if (bHasDLSS) UDLSSLibrary::EnableDLSS(DLSSMode != 0);
    auto* Scale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
    Scale->Set(Explorer::Scales[DLSSMode], ECVF_SetByConsole);
    if (bSave)
    {
        GConfig->SetInt(Explorer::Section, TEXT("DLSS"), DLSSMode, GGameUserSettingsIni);
        GConfig->Flush(false, GGameUserSettingsIni);
    }
    UE_LOG(LogExplorer, Display, TEXT("DLSS choice %d, enabled %d, render scale %.3f"),
        DLSSMode, bHasDLSS && UDLSSLibrary::IsDLSSEnabled(), Scale->GetFloat());
#endif
}

void UExplorerViewport::ExplorerDLSS(int32 Choice)
{
    if (Choice < 0 || Choice > 4 || !bHasDLSS) return;
    DLSSMode = Choice;
    ApplyDLSS(true);
}

bool UExplorerViewport::ReadingView(FMinimalViewInfo& View) const
{
    if(Bikes.IsValid() && Bikes->RideView(View,bFirstPerson))return true;
    if(!Reading.IsValid() || !Viewport)return false;
    const auto Size=Viewport->GetSizeXY();
    Reading->ReadingView(View,double(Size.X)/FMath::Max(1,Size.Y));
    return true;
}

bool UExplorerViewport::BeginReading()
{
    auto* PC=GetWorld()?GetWorld()->GetFirstPlayerController():nullptr;
    bool Web=false;
    if(!Headquarters.IsValid())return false;
    auto* Session=Headquarters->Target(PC,Web);
    if(!Session)return false;
    Reading=Session;
    PC->FlushPressedKeys();
    PC->SetIgnoreLookInput(true);
    PC->SetIgnoreMoveInput(true);
    if(auto* Person=Cast<ACharacter>(PC->GetPawn()))
        Person->GetCharacterMovement()->StopMovementImmediately();
    if(Avatar.IsValid() && !PC->HiddenActors.Contains(Avatar.Get()))
    {
        ReadingAvatar=Avatar;
        PC->HiddenActors.Add(ReadingAvatar.Get());
    }
    Session->Read(true,Web);
    if(PC->PlayerCameraManager)PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    return true;
}

void UExplorerViewport::EndReading()
{
    if(!Reading.IsValid())return;
    Reading->Read(false);
    Reading.Reset();
    auto* PC=GetWorld()?GetWorld()->GetFirstPlayerController():nullptr;
    if(PC)
    {
        PC->SetIgnoreLookInput(false);
        PC->SetIgnoreMoveInput(false);
        if(ReadingAvatar.IsValid())PC->HiddenActors.Remove(ReadingAvatar.Get());
        if(PC->PlayerCameraManager)PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    ReadingAvatar.Reset();
}

FText UExplorerViewport::StationHint() const
{
    if(!Headquarters.IsValid() || PausePanel)return FText::GetEmpty();
    if(!Headquarters->Notice().IsEmpty())return FText::FromString(Headquarters->Notice());
    if(Reading.IsValid())return FText::FromString(TEXT("F / A   Message     /     Wheel   Scroll     /     Click   Unlock"));
    const auto* PC=GetWorld()?GetWorld()->GetFirstPlayerController():nullptr;
    if(!PC)return FText::GetEmpty();
    if(Bikes.IsValid())
    {
        const FText Route=Bikes->Hint(PC->GetPawn());
        if(!Route.IsEmpty())return Route;
    }
    if(!Headquarters->AtHeadquarters(PC->GetPawn()))return FText::GetEmpty();
    const FString Location=Headquarters->Floor()?FString::Printf(TEXT("B%d     /     1   Ground floor     /     "),Headquarters->Floor()):TEXT("");
    return FText::FromString(Location+TEXT("E / X   Agents     /     Click / LT   Focus     /     F   Message"));
}

AAgentHeadquarters* UExplorerViewport::Office() const
{
    return Headquarters.Get();
}

void UExplorerViewport::OpenAgents()
{
    auto* PC=GetWorld()?GetWorld()->GetFirstPlayerController():nullptr;
    if(PC && Headquarters.IsValid() && Headquarters->AtHeadquarters(PC->GetPawn()))
        OpenMenu(false,true);
}

void UExplorerViewport::ControlRoom()
{
    CloseMenu();
    if(Headquarters.IsValid())Headquarters->ControlRoom(GetWorld()->GetFirstPlayerController());
}

void UExplorerViewport::SelectProject(int32 Index)
{
    if(!Headquarters.IsValid())return;
    EndReading();
    Headquarters->Select(Index);
    if(PausePanel)OpenMenu(bMapExpanded);
}

void UExplorerViewport::CycleProject()
{
    if(Headquarters.IsValid())
        SelectProject((Headquarters->Current()+1)%Headquarters->Choices().Num());
}

void UExplorerViewport::PromptSession(int32 Id)
{
    if(Headquarters.IsValid() && Headquarters->Find(Id))OpenMenu(false,false,Id);
}

void UExplorerViewport::SpawnSession(int32 Provider)
{
    if(!Headquarters.IsValid() || Provider<0 || Provider>2)return;
    VisitSession(Headquarters->Recruit(static_cast<EAgentProvider>(Provider)));
}

void UExplorerViewport::VisitSession(int32 Id)
{
    CloseMenu();
    if(Headquarters.IsValid())Headquarters->Visit(Id,GetWorld()->GetFirstPlayerController());
}

void UExplorerViewport::DismissSession(int32 Id)
{
    CloseMenu();
    if(!Headquarters.IsValid())return;
    Headquarters->Dismiss(Id);
    if(Headquarters->Roster().IsEmpty() && Headquarters->Floor())ExplorerMap(1);
}

bool UExplorerViewport::InputAxis(const FInputKeyEventArgs& Args)
{
    // Slate emits both a scroll key and an axis pulse for each wheel notch.
    if(Reading.IsValid() && (Args.Key==EKeys::MouseWheelAxis || Args.Key==EKeys::MouseX || Args.Key==EKeys::MouseY))return true;
    return Super::InputAxis(Args);
}

bool UExplorerViewport::InputKey(const FInputKeyEventArgs& Args)
{
    if (Args.Event == IE_Pressed)
    {
        const FKey K=Args.Key;
        const bool Click=K==EKeys::LeftMouseButton || K==EKeys::Gamepad_LeftTrigger;
        if(!PausePanel && Headquarters.IsValid() && (!Bikes.IsValid() || !Bikes->Riding()) &&
           (K==EKeys::F || K==EKeys::Enter || K==EKeys::Gamepad_FaceButton_Bottom))
        {
            auto* PC=GetWorld()->GetFirstPlayerController();
            bool Web=false;
            auto* Station=Reading.IsValid()?Reading.Get():Headquarters->Target(PC,Web);
            if(Station && (Reading.IsValid() || K!=EKeys::Gamepad_FaceButton_Bottom))
            {
                PromptSession(Station->AgentId());
                return true;
            }
            const auto Context=AVillageDemo::DiagnosticContext(PC);
            if(!Context.IsEmpty())
            {
                auto* Existing=Headquarters->Roster().FindByPredicate([&](const auto& Agent){return Agent->Context==Context;});
                const int32 Id=Existing?(*Existing)->Id:Headquarters->Recruit(EAgentProvider::Codex);
                Headquarters->Find(Id)->Context=Context;
                PromptSession(Id);
                return true;
            }
        }
        if(Reading.IsValid())
        {
            if(K==EKeys::E || K==EKeys::Gamepad_FaceButton_Left){EndReading();OpenAgents();return true;}
            if(Click || K==EKeys::Escape || K==EKeys::Gamepad_FaceButton_Right){EndReading();return true;}
            if(K==EKeys::MouseScrollUp || K==EKeys::Gamepad_DPad_Up){Reading->Scroll(1);return true;}
            if(K==EKeys::MouseScrollDown || K==EKeys::Gamepad_DPad_Down){Reading->Scroll(-1);return true;}
            if(K==EKeys::SpaceBar || K==EKeys::C || K==EKeys::N)return true;
        }
        if(!PausePanel && !Reading.IsValid() && Bikes.IsValid())
            if(auto* PC=GetWorld()->GetFirstPlayerController())
                if(Bikes->Input(K,PC,Body.Get()))return true;
        if(!PausePanel && Click && BeginReading())return true;
        if(!PausePanel && (K==EKeys::E || K==EKeys::Gamepad_FaceButton_Left) && Headquarters.IsValid())
        {
            const auto* PC=GetWorld()->GetFirstPlayerController();
            if(PC && Headquarters->AtHeadquarters(PC->GetPawn())){OpenAgents();return true;}
        }
        if (K==EKeys::Gamepad_Special_Right || Args.Key == EKeys::Escape) { ExplorerMenu(); return true; }
        if (Args.Key == EKeys::One) { ExplorerMap(1); return true; }
        if (Args.Key == EKeys::Two) { ExplorerMap(2); return true; }
        if (Args.Key == EKeys::Three) { ExplorerMap(3); return true; }
        if ((K==EKeys::E || K==EKeys::Gamepad_FaceButton_Left) && !PausePanel && GetWorld() &&
            AVillageDemo::ToggleAgent(GetWorld()->GetFirstPlayerController())) return true;
        if (Args.Key == EKeys::M || Args.Key == EKeys::Gamepad_Special_Left) { QuickMap(); return true; }
        if (Args.Key == EKeys::N) { ExplorerCharacter((SelectedCharacter+1)%3); return true; }
        if (K==EKeys::V || (K==EKeys::Gamepad_FaceButton_Top && Bikes.IsValid() && Bikes->Riding())) { ExplorerCamera(); return true; }
#if PLATFORM_MAC
        if (Args.Key == EKeys::F6) { RuralMetalFX::Select(false); return true; }
        if (Args.Key == EKeys::F7) { RuralMetalFX::Select(true); return true; }
#else
        if (Args.Key == EKeys::F6) { ExplorerDLSS(2); return true; }
        if (Args.Key == EKeys::F7) { ExplorerDLSS(3); return true; }
        if (Args.Key == EKeys::F8) { ExplorerDLSS(4); return true; }
#endif
    }
    return Super::InputKey(Args);
}

void UExplorerViewport::ExplorerMenu()
{
    if (PausePanel) { CloseMenu(); return; }
    OpenMenu(false);
}

void UExplorerViewport::QuickMap()
{
    if (PausePanel && bMapExpanded) { CloseMenu(); return; }
    OpenMenu(true);
}

void UExplorerViewport::OpenMenu(bool bMap,bool bAgents,int32 PromptId)
{
    if(!PromptId)EndReading();
    if (PausePanel) RemoveViewportWidgetContent(PausePanel.ToSharedRef());
    bMapExpanded=bMap;
    APlayerController* PC = GetWorld()->GetFirstPlayerController();
    if (!PC || !PC->GetPawn()) return;
    PC->FlushPressedKeys();
    PC->SetPause(true);
    PausePanel = PromptId?Explorer::MakeAgentPrompt(this,PromptId):bAgents?Explorer::MakeAgentPanel(this):Explorer::MakePanel(this);
    AddViewportWidgetContent(PausePanel.ToSharedRef(), 1000);
    PC->SetShowMouseCursor(true);
    PC->SetInputMode(FInputModeUIOnly().SetWidgetToFocus(PausePanel).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
    UE_LOG(LogExplorer, Display, TEXT("Menu open, paused %d, atlas %d"), UGameplayStatics::IsGamePaused(this),bMapExpanded);
}

void UExplorerViewport::CloseMenu()
{
    if (!PausePanel) return;
    RemoveViewportWidgetContent(PausePanel.ToSharedRef());
    PausePanel.Reset();
    bMapExpanded=false;
    if (auto* PC = GetWorld()->GetFirstPlayerController())
    {
        PC->SetShowMouseCursor(false);
        PC->SetInputMode(FInputModeGameOnly().SetConsumeCaptureMouseDown(false));
        PC->SetPause(false);
    }
    UE_LOG(LogExplorer, Display, TEXT("Menu closed"));
}

void UExplorerViewport::ExplorerMap(int32 Number)
{
    if(!Headquarters.IsValid() || ((Number<1 || Number>3) && !AVillageDemo::IsService(Number)))return;
    EndReading();
    CloseMenu();
    if(Bikes.IsValid())Bikes->Travel(Number);
    Headquarters->ReturnToGround();
    AVillageDemo::Travel(GetWorld()->GetFirstPlayerController(),Number);
}

void UExplorerViewport::QuitGame()
{
    UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
}
