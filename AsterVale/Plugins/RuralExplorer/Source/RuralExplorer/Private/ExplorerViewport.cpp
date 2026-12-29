#include "ExplorerViewport.h"
#include "ExplorerFeedback.h"
#include "ValeWorld.h"
#include "AudioDevice.h"
#include "DistrictBikes.h"
#include "DistrictSwim.h"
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
#include "Scalability.h"

#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Modules/ModuleManager.h"
#include "Widgets/SWidget.h"
#include "Widgets/SWindow.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, RuralExplorer)
DEFINE_LOG_CATEGORY_STATIC(LogExplorer, Log, All);
namespace Explorer
{
    constexpr auto Section = TEXT("RuralExplorer");
#if PLATFORM_WINDOWS
    constexpr float Scales[] = {100.f, 50.f, 58.f, 66.667f, 100.f};
#endif
    constexpr const TCHAR* Region=TEXT("L_AsterVale");
    static bool IsRegion(const UObject* Object)
    {
        const auto Name=UGameplayStatics::GetCurrentLevelName(Object);
#if !UE_BUILD_SHIPPING
        if (Name==TEXT("L_LowWaterStudy") && FParse::Param(FCommandLine::Get(),TEXT("ValeReaches"))) return true;
#endif
        return Name==Region;
    }
    // Same order as GM_Sandbox.VisualOverrides_Soft. Eye heights are in cm.
    struct FPreset { const TCHAR* Path; FName BodyName; float EyeHeight; };
    const FPreset Presets[] = {
        {TEXT("/Game/Blueprints/RetargetedCharacters/BP_Twinblast.BP_Twinblast_C"),TEXT("TwinBlast"),176.f},
        {TEXT("/Game/MetaHumans/Kellan/BP_Kellan.BP_Kellan_C"),TEXT("Body"),163.f},
        {TEXT("/Game/Blueprints/RetargetedCharacters/BP_Echo.BP_Echo_C"),TEXT("EchoBody"),157.f}
    };
    TSharedRef<SWidget> MakeCounter(UExplorerViewport* Client);
    TSharedRef<SWidget> MakeStationHint(UExplorerViewport* Client);
    TSharedRef<SWidget> MakeMiniMap(UExplorerViewport* Client);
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
    else if (Client && Character && PC->GetViewTarget()==Character &&
             Explorer::IsRegion(Character))
    {
        // Keep the sample camera rig and its shoulder side. Extend its clear
        // boom for exploration. In tight interiors it retains its close frame.
        const FVector Desired=View.Location-View.Rotation.Vector()*123.+FVector(0,0,31.);
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(ValeBoom),false,Character);
        if (Character->GetWorld()->SweepSingleByChannel(Hit,View.Location,Desired,FQuat::Identity,
                ECC_Camera,FCollisionShape::MakeSphere(13.f),Params))
            View.Location=FMath::Lerp(View.Location,Desired,FMath::Max(0.f,Hit.Time-.035f));
        else View.Location=Desired;
    }
    if(Client)Client->ReadingView(View);
}

void UExplorerViewport::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    if (!PC || !PC->GetPawn()) { ReleaseControls(); return; }
    if(!Feedback)Feedback=MakeShared<FExplorerFeedback>();
    if (DemoWorld.Get()!=GetWorld())
    {
        CloseConversation();
        Valley.Reset();
        Bikes.Reset();
        Swimming.Reset();
        DemoWorld = GetWorld();
        AtlasTexture=nullptr;
        if (Explorer::IsRegion(this))
        {
            AtlasTexture=LoadObject<UTexture2D>(nullptr,TEXT("/Game/Vale/Travel/T_AsterSurvey.T_AsterSurvey"));
            Valley=GetWorld()->SpawnActor<AValeWorld>();
            Bikes=GetWorld()->SpawnActor<ADistrictBikes>();
            Swimming=GetWorld()->SpawnActor<ADistrictSwim>();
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
        GConfig->GetBool(Explorer::Section, TEXT("MiniMap"), bMiniMap, GGameUserSettingsIni);
        GConfig->GetFloat(Explorer::Section, TEXT("MiniMapScale"), InsetScale, GGameUserSettingsIni);
        GConfig->GetFloat(Explorer::Section, TEXT("MasterVolume"), Volume, GGameUserSettingsIni);
        InsetScale=FMath::Clamp(InsetScale,.8f,1.25f);
        Volume=FMath::Clamp(Volume,0.f,1.f);
        if(FAudioDeviceHandle Audio=GetWorld()->GetAudioDevice())Audio->SetTransientPrimaryVolume(Volume);
        AddViewportWidgetContent(Explorer::MakeStationHint(this), 100);
        AddViewportWidgetContent(Explorer::MakeMiniMap(this), 98);
        FPSWidget = Explorer::MakeCounter(this);
        AddViewportWidgetContent(FPSWidget.ToSharedRef(), 1100);
        UE_LOG(LogExplorer, Display, TEXT("Startup character %d, FPS counter %d, limit %d"), SelectedCharacter, bShowCounter, FrameLimit());
        if (const TSharedPtr<SWindow> GameWindow=GetWindow())
        {
            UE_LOG(LogExplorer, Display, TEXT("Game window title [%s]"), *GameWindow->GetTitle().ToString().TrimStartAndEnd());
        }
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
    if(PausePanel || !Viewport || !Viewport->HasFocus())ReleaseControls();
    else
    {
        Feedback->Tick(PC, DeltaSeconds, Bikes.Get(), false, Valley.IsValid()?Valley->Notice():FString());
        Observe=FMath::FInterpConstantTo(Observe,bObserve && (!Bikes.IsValid() || !Bikes->Riding())?1.f:0.f,
                                         DeltaSeconds,3.8f);
    }
    SampleFPS();
    if (PlayerPawn.Get() != PC->GetPawn() || !Avatar.IsValid() ||
        (VisualSlot.IsValid() && VisualSlot->GetChildActor() != Avatar.Get()))
        UpdateAvatar(PC);
    if(Swimming.IsValid())Swimming->Watch(PC,Body.Get(),Bikes.IsValid() && Bikes->Riding());
    if(Valley.IsValid()) Valley->Footsteps(DeltaSeconds,!PausePanel && (!Bikes.IsValid() || !Bikes->Riding())
        && (!Swimming.IsValid() || !Swimming->Active()));
#if !UE_BUILD_SHIPPING
    CheckVale(DeltaSeconds,PC);
#endif
}

void UExplorerViewport::SetMiniMap(bool bEnabled)
{
    bMiniMap=bEnabled;
    GConfig->SetBool(Explorer::Section,TEXT("MiniMap"),bMiniMap,GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
}

void UExplorerViewport::SetMiniMapScale(float Scale)
{
    InsetScale=FMath::Clamp(Scale,.8f,1.25f);
    GConfig->SetFloat(Explorer::Section,TEXT("MiniMapScale"),InsetScale,GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
}

void UExplorerViewport::SetMasterVolume(float InVolume)
{
    Volume=FMath::Clamp(InVolume,0.f,1.f);
    if(FAudioDeviceHandle Audio=GetWorld()->GetAudioDevice())Audio->SetTransientPrimaryVolume(Volume);
    GConfig->SetFloat(Explorer::Section,TEXT("MasterVolume"),Volume,GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
}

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
        const FName Head(TEXT("head"));
        if (Body->IsBoneHiddenByName(Head)!=bFirstPerson)
        {
            if (bFirstPerson) Body->HideBoneByName(Head, PBO_None);
            else Body->UnHideBoneByName(Head);
            // A paused world has no animation tick to swap the editable
            // bone visibility buffer. Evaluate this pose without advancing
            // the sample's animation time, including on the way back out.
            if (UGameplayStatics::IsGamePaused(this))
            {
                Body->RefreshBoneTransforms();
                Body->MarkRenderDynamicDataDirty();
            }
        }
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
    if(Swimming.IsValid() && Swimming->Active())return;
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

int32 UExplorerViewport::Detail() const
{
    const auto Levels = Scalability::GetQualityLevels();
    return FMath::Min3(Levels.GlobalIlluminationQuality, Levels.ReflectionQuality, Levels.ShadowQuality) >= 3 ? 1 : 0;
}

void UExplorerViewport::ExplorerDetail(int32 Choice)
{
    if (Choice != 0 && Choice != 1) return;
    // These three groups cost the most GPU time. Leave the others alone.
    const int32 Level = Choice ? 3 : 2;
    auto* Settings = GEngine->GetGameUserSettings();
    Settings->SetGlobalIlluminationQuality(Level);
    Settings->SetReflectionQuality(Level);
    Settings->SetShadowQuality(Level);
    auto Levels = Scalability::GetQualityLevels();
    Levels.SetGlobalIlluminationQuality(Level);
    Levels.SetReflectionQuality(Level);
    Levels.SetShadowQuality(Level);
    Scalability::SetQualityLevels(Levels);
    Settings->SaveSettings();
    UE_LOG(LogExplorer, Display, TEXT("Visual quality %d, level %d"), Detail(), Level);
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
#if !UE_BUILD_SHIPPING
    if(SurveyCamera.IsSet())
    {
        View.Location=SurveyCamera->GetTranslation();
        View.Rotation=SurveyCamera->Rotator();
        View.FOV=View.DesiredFOV=SurveyFOV;
        return true;
    }
#endif
    if(Swimming.IsValid() && Swimming->Framing())
    {
        Swimming->WaterView(View,bFirstPerson);
        return true;
    }
    const bool Ride=Bikes.IsValid() && Bikes->RideView(View,bFirstPerson);
    if(Ride)return true;
    if(Observe>0)
    {
        // Change the lens without pushing the camera through a wall.
        View.FOV=View.DesiredFOV=View.FOV*FMath::Lerp(1.f,.67f,FMath::SmoothStep(0.f,1.f,Observe));
        return true;
    }
    return false;
}

FText UExplorerViewport::StationHint() const
{
    if(PausePanel || Conversing())return FText::GetEmpty();
    if(Feedback && !Feedback->Status().IsEmpty())return Feedback->Status();
    const auto* PC=GetWorld()?GetWorld()->GetFirstPlayerController():nullptr;
    if(!PC)return FText::GetEmpty();
    if(Swimming.IsValid() && Swimming->Active())return Swimming->Hint();
    if(Bikes.IsValid())
    {
        const FText Route=Bikes->Hint(PC->GetPawn());
        if(Bikes->Riding() || !Route.IsEmpty())return Route;
    }
    return Valley.IsValid()?Valley->Hint():FText::GetEmpty();
}

bool UExplorerViewport::InputAxis(const FInputKeyEventArgs& Args)
{
#if PLATFORM_MAC
    // The engine's Mac cursor starts at (0,0). Its first captured movement is the
    // pointer's distance from the screen corner, which turns the camera to the ground.
    if(Args.Key==EKeys::MouseX || Args.Key==EKeys::MouseY)
    {
        if(!FirstMotion.IsSet())FirstMotion=GFrameCounter;
        if(FirstMotion.GetValue()==GFrameCounter)return true;
    }
#endif
    if(Feedback && Args.Key.IsGamepadKey() && FMath::Abs(Args.AmountDepressed)>.22f)Feedback->NewDevice(true);
    return Super::InputAxis(Args);
}

bool UExplorerViewport::InputKey(const FInputKeyEventArgs& Args)
{
    if(Conversing())return true;
    if(Feedback && Args.Event==IE_Pressed)Feedback->NewDevice(Args.Key.IsGamepadKey());
    if(!PausePanel && (Args.Key==EKeys::RightMouseButton || Args.Key==EKeys::Gamepad_RightShoulder) &&
       (!Bikes.IsValid() || !Bikes->Riding()))
    {
        bObserve=Args.Event!=IE_Released;
        return true;
    }
    if(Args.Event==IE_Released && (Args.Key==EKeys::RightMouseButton || Args.Key==EKeys::Gamepad_RightShoulder))bObserve=false;
    if (Args.Event == IE_Pressed)
    {
        const FKey K=Args.Key;
        if(K==EKeys::F9 && Feedback){Feedback->CycleStrength();return true;}
        if(!PausePanel && (!Swimming.IsValid() || !Swimming->Active()))
        {
            if(Bikes.IsValid())
                if(auto* PC=GetWorld()->GetFirstPlayerController())
                    if(Bikes->Input(K,PC,Body.Get()))return true;
            if(K==EKeys::T && (!Bikes.IsValid() || !Bikes->Riding()) && OpenConversation())return true;
            if(Valley.IsValid() && (K==EKeys::E || K==EKeys::Gamepad_FaceButton_Left)
                && Valley->Interact())return true;
        }
        if (K==EKeys::Gamepad_Special_Right || Args.Key == EKeys::Escape) { ExplorerMenu(); return true; }
        if (const int32 Number=TravelKey(K)) { ExplorerMap(Number); return true; }
        if (!PausePanel && (K==EKeys::H || K==EKeys::Gamepad_DPad_Right))
        {
            SetMiniMap(!bMiniMap);
            return true;
        }
        if (K==EKeys::Tab || K==EKeys::Gamepad_Special_Left) { QuickMap(); return true; }
        if (K==EKeys::M || K==EKeys::N) { ExplorerCharacter((SelectedCharacter+1)%3); return true; }
        if (K==EKeys::V || K==EKeys::Gamepad_FaceButton_Top) { ExplorerCamera(); return true; }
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

void UExplorerViewport::OpenMenu(bool bMap)
{
    CloseConversation();
    ReleaseControls();
    if (PausePanel) RemoveViewportWidgetContent(PausePanel.ToSharedRef());
    bMapExpanded=bMap;
    APlayerController* PC = GetWorld()->GetFirstPlayerController();
    if (!PC || !PC->GetPawn()) return;
    PC->FlushPressedKeys();
    PC->SetPause(true);
    PausePanel = Explorer::MakePanel(this);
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

int32 UExplorerViewport::TravelKey(FKey Key)
{
    static const FKey Stops[]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight};
    for(int32 I=0;I<UE_ARRAY_COUNT(Stops);++I)if(Key==Stops[I])return I+1;
    return 0;
}

void UExplorerViewport::ExplorerMap(int32 Number)
{
    ReleaseControls();
    if(!Valley.IsValid() || !Valley->HasStop(Number))return;
    CloseMenu();
    if(Swimming.IsValid())Swimming->Stop();
    if(Bikes.IsValid())Bikes->Travel(Number);
    Valley->Travel(Number);
}

void UExplorerViewport::QuitGame()
{
    ReleaseControls();
    UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
}

void UExplorerViewport::ReleaseControls()
{
    bObserve=false;
    Observe=0;
    if(Feedback)Feedback->Stop();
}

void UExplorerViewport::LostFocus(FViewport* InViewport)
{
    ReleaseControls();
    Super::LostFocus(InViewport);
}

void UExplorerViewport::DetachViewportClient()
{
    CloseConversation();
    ReleaseControls();
    Super::DetachViewportClient();
}
