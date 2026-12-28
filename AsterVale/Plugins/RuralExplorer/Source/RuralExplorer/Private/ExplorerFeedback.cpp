#include "ExplorerFeedback.h"

#include "DistrictBikes.h"
#include "Engine/LocalPlayer.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/IInputInterface.h"

#if PLATFORM_WINDOWS
#include "Async/Async.h"
#include "Windows/WindowsHWrapper.h"
#include "Windows/AllowWindowsPlatformTypes.h"
THIRD_PARTY_INCLUDES_START
#include "Microsoft/COMPointer.h"
#include "MicrosoftGameInput/v0/GameInput.h"
THIRD_PARTY_INCLUDES_END
#include "Windows/HideWindowsPlatformTypes.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogExplorerFeedback,Log,All);

// Keep Enhanced Input and the normal XInput event path. GameInput is only
// used for output on Windows controllers with independent impulse motors.
// The inbox ABI works without installing the optional GameInput redist.
class FExplorerImpulseMotors
{
#if PLATFORM_WINDOWS
    struct FBackend
    {
        HMODULE Library=nullptr;
        TComPtr<IGameInput> API;
        TComPtr<IGameInputDevice> Active;
        FBackend()
        {
            Library=LoadLibraryExW(L"GameInput.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
            if(!Library)return;
            auto Create=reinterpret_cast<decltype(&GameInputCreate)>(FPlatformProcess::GetDllExport(Library,TEXT("GameInputCreate")));
            if(Create && FAILED(Create(&API)))API.Reset();
        }
        void Clear()
        {
            if(Active)Active->SetRumbleState(nullptr);
            Active.Reset();
        }
        ~FBackend()
        {
            Clear();
            API.Reset();
            if(Library)FreeLibrary(Library);
        }
    };
    using FBackendPtr=TSharedPtr<FBackend,ESPMode::ThreadSafe>;
    // The Windows service may take several seconds to respond during startup.
    TFuture<FBackendPtr> Opening=Async(EAsyncExecution::ThreadPool,[](){return MakeShared<FBackend,ESPMode::ThreadSafe>().ToSharedPtr();});
    FBackendPtr Backend;
    bool bLogged=false;
#endif
public:
    bool Send(float Low, float High, float Brake, float Pedal)
    {
#if PLATFORM_WINDOWS
        if(!Backend && Opening.IsReady())Backend=Opening.Get();
        if(!Backend || !Backend->API)return false;
        if(Low+High+Brake+Pedal<=0)
        {
            Backend->Clear();
            return false;
        }
        TComPtr<IGameInputReading> Reading;
        if(FAILED(Backend->API->GetCurrentReading(GameInputKindGamepad,nullptr,&Reading)))
        {
            Backend->Clear();
            return false;
        }
        TComPtr<IGameInputDevice> Device;
        Reading->GetDevice(&Device);
        if(Device.Get()!=Backend->Active.Get())Backend->Clear();
        if(!Device)return false;
        const auto Motors=Device->GetDeviceInfo()->supportedRumbleMotors;
        if(!bLogged)
        {
            UE_LOG(LogExplorerFeedback,Display,TEXT("GameInput rumble channels mask %x"),static_cast<uint32>(Motors));
            bLogged=true;
        }
        if(!(Motors & (GameInputRumbleLeftTrigger | GameInputRumbleRightTrigger)))return false;
        Backend->Active=MoveTemp(Device);
        const GameInputRumbleParams Values{Low,High,Brake,Pedal};
        Backend->Active->SetRumbleState(&Values);
        return true;
#else
        return false;
#endif
    }
};

FExplorerFeedback::FExplorerFeedback()
{
    GConfig->GetInt(TEXT("RuralExplorer"),TEXT("Haptics"),Strength,GGameUserSettingsIni);
    Strength=FMath::Clamp(Strength,0,2);
}

void FExplorerFeedback::CycleStrength()
{
    Strength=(Strength+2)%3;
    GConfig->SetInt(TEXT("RuralExplorer"),TEXT("Haptics"),Strength,GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
    Stop();
    StatusUntil=FPlatformTime::Seconds()+2;
}

FText FExplorerFeedback::Status() const
{
    if(FPlatformTime::Seconds()>StatusUntil)return FText::GetEmpty();
    return FText::FromString(Strength==2?TEXT("Haptics   Full"):Strength?TEXT("Haptics   Light"):TEXT("Haptics   Off"));
}

void FExplorerFeedback::NewDevice(bool bIsGamepad)
{
    if(bGamepad && !bIsGamepad)Stop();
    bGamepad=bIsGamepad;
}

void FExplorerFeedback::Output(float Low,float High,float Brake,float Pedal,int32 Left,int32 Right)
{
    auto* PC=Controller.Get();
    auto* Port=FSlateApplication::IsInitialized()?FSlateApplication::Get().GetInputInterface():nullptr;
    const int32 Pad=PC && PC->GetLocalPlayer()?PC->GetLocalPlayer()->GetControllerId():0;
    auto Resistance=[&](EInputDeviceTriggerMask Side,int32 Value,int32& Last)
    {
        if(!Port || Value==Last)return;
        Last=Value;
        if(Value)
        {
            FInputDeviceTriggerFeedbackProperty Load;
            Load.AffectedTriggers=Side;
            Load.Position=Side==EInputDeviceTriggerMask::Left?36:55;
            Load.Strengh=Value;
            Port->SetDeviceProperty(Pad,&Load);
        }
        else
        {
            FInputDeviceTriggerResetProperty Reset;
            Reset.AffectedTriggers=Side;
            Port->SetDeviceProperty(Pad,&Reset);
        }
    };
    WiredTriggers.Update(Left,Right);
    Resistance(EInputDeviceTriggerMask::Left,Left,LeftLoad);
    Resistance(EInputDeviceTriggerMask::Right,Right,RightLoad);
    const bool bNative=Impulses && Impulses->Send(Low,High,Brake,Pedal);
    // Keep UE's regular force feedback mixer for two-motor controllers.
    // Short, renewable effects self-expire if a viewport disappears.
    auto Channel=[&](float Amplitude,bool Large,uint64& Handle)
    {
        if(!PC){Handle=0;return;}
        const bool Start=!bNative && Amplitude>.01f;
        if(!Start && !Handle)return;
        Handle=PC->PlayDynamicForceFeedback(Amplitude,.1f,Large,!Large,Large,!Large,
            Start?EDynamicForceFeedbackAction::Start:EDynamicForceFeedbackAction::Stop,Handle);
    };
    Channel(Low,true,LowHandle);
    Channel(High,false,HighHandle);
}

void FExplorerFeedback::Stop()
{
    if(!Controller.IsValid() && !LowHandle && !HighHandle && !LeftLoad && !RightLoad && !Impulses)return;
    Output(0,0,0,0,0,0);
    Controller.Reset();
    Thump=Click=SecondTap=FootPhase=Grade=FallSpeed=PrevSpeed=0;
    bRide=bRead=bGrounded=false;
}

void FExplorerFeedback::Tick(APlayerController* Player,float Seconds,const ADistrictBikes* Bikes,
                            bool bReading,const FString& Notice)
{
    if(!bGamepad || !Strength || !Player->bForceFeedbackEnabled){if(Controller.IsValid())Stop();return;}
    if(Controller.Get()!=Player){Stop();Controller=Player;}
    if(!Impulses)Impulses=MakeShared<FExplorerImpulseMotors>();
    const float Dt=FMath::Min(.08f,Seconds);
    Thump=FMath::Max(0.f,Thump-3.1f*Dt);
    Click=FMath::Max(0.f,Click-3.9f*Dt);
    if(SecondTap>0 && (SecondTap-=Dt)<=0)Click=.32f;
    if(LastNotice!=Notice)
    {
        LastNotice=Notice;
        if(!Notice.IsEmpty()){Click=.32f;SecondTap=.18f;}
    }
    if(bRead!=bReading){Click=.23f;bRead=bReading;}
    const bool Riding=Bikes && Bikes->Riding() && Bikes->bRigActive;
    if(Riding!=bRide)
    {
        bRide=Riding;
        Thump=.34f;
        PrevSpeed=FallSpeed=FootPhase=0;
        Grade=Riding?Bikes->Slope:0;
    }
    float Road=0,Brake=0,Pedal=0;
    int32 Left=0,Right=0;
    if(Riding)
    {
        const float Speed=FMath::Abs(Bikes->Speed);
        const float Fast=FMath::Clamp(Speed/1100.f,0.f,1.f);
        const float Uphill=FMath::Clamp(float(Bikes->Slope)/18.f,0.f,1.f);
        const float Cadence=FMath::Square(float(FMath::Sin(Bikes->Bikes[Bikes->MountIndex].Crank)));
        // The grade change comes from the two actual tyre contact traces.
        const float Edge=FMath::Min(.42f,float(FMath::Abs(Bikes->Slope-Grade))*.065f);
        Grade=Bikes->Slope;
        if(PrevSpeed-Speed>150)Thump=FMath::Min(.76f,PrevSpeed*.001f);
        PrevSpeed=Speed;
        Brake=Bikes->BrakePressure*FMath::Min(1.f,Fast*4)*(.16f+.33f*Fast);
        Pedal=Bikes->Effort*(.06f+Cadence*(.16f+.12f*Uphill));
        Road=Fast*(.045f+Edge)+.4f*Brake+.3f*Pedal;
        Left=32+16*FMath::RoundToInt(5*Fast);
        Right=24+16*FMath::RoundToInt(4*Uphill+2*(1-Fast));
    }
    else if(auto* Character=Cast<ACharacter>(Player->GetPawn()))
    {
        const FVector Velocity=Character->GetVelocity();
        const float Speed=Velocity.Size2D();
        const bool Ground=Character->GetCharacterMovement()->IsMovingOnGround();
        if(!Ground)FallSpeed=FMath::Max(FallSpeed,float(-Velocity.Z));
        else
        {
            if(!bGrounded && FallSpeed>170)Thump=FMath::Clamp(FallSpeed/990.f,.22f,.75f);
            FallSpeed=0;
            // Integrate distance for cadence so walking into a wall is silent.
            if(Speed<20)FootPhase=0;
            else FootPhase+=Speed*Dt/FMath::Clamp(54.f+.17f*Speed,65.f,178.f);
            if(FootPhase>=1){FootPhase-=1;Thump=FMath::Max(Thump,.09f+Speed*.00017f);}
        }
        bGrounded=Ground;
    }
    const float Scale=Strength==2?1.f:.46f;
    Output(FMath::Max(Thump,Road)*Scale,FMath::Max(Click,Thump*.71f+Road*.38f)*Scale,
           Brake*Scale,Pedal*Scale,FMath::RoundToInt(Left*Scale),FMath::RoundToInt(Right*Scale));
}
