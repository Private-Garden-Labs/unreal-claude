#include "ExplorerViewport.h"

#if !UE_BUILD_SHIPPING
#include "AgentHeadquarters.h"
#include "PostOfficeDemo.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "Misc/FileHelper.h"
#include "Widgets/SWidget.h"

namespace Explorer {void FillPromptForCheck(TSharedPtr<SWidget> Panel,const FString& Text);}

// Opt-in packaged regression, restricted to a deliberately marked sample repo.
void UExplorerViewport::CheckLiveAgents(APlayerController* PC)
{
    static int32 Step=0;
    static double First=FPlatformTime::Seconds(),Next=First+4;
    static FString Threads[3];
    const double Now=FPlatformTime::Seconds();
    if(Now<Next)return;
    auto Fail=[&]{
        UE_LOG(LogTemp,Error,TEXT("LiveAgentCheck failed at step %d"),Step);
        QuitGame();
    };
    if(Now>First+250 || !Office()){Fail();return;}
    auto* HQ=Office();
    const auto& P=HQ->Project();
    auto Key=[&](FKey K)
    {
        if(auto Panel=PausePanel)
        {
            FKeyEvent E(K,FModifierKeysState(),0,false,0,0);
            Panel->OnPreviewKeyDown(Panel->GetCachedGeometry(),E);
        }
        else InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,IE_Pressed,1,false,FPlatformTime::Cycles64()));
    };
    auto Shot=[&](){PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
    auto Safe=[&]{
        return P.Name==TEXT("Signal Board") && P.Folder.EndsWith(TEXT("/Projects/SignalBoard")) &&
            IFileManager::Get().FileExists(*(P.Folder/TEXT(".git/allow-live-check")));
    };
    static const TCHAR* Providers[]={TEXT("codex"),TEXT("claude"),TEXT("opencode")};
    const int32 I=Step>=20?(Step-20)%3:(Step-3)/4;
    if(Step==0)
    {
        if(!Safe() || HQ->Choices().Num()<2){Fail();return;}
        Key(EKeys::Escape);
    }
    else if(Step==1)Shot();
    else if(Step==2){Key(EKeys::Escape);VisitSession(1);}
    else if(Step<15)
    {
        switch((Step-3)%4)
        {
        case 0:
            Key(EKeys::Gamepad_LeftTrigger);
            if(!Reading.IsValid() || Reading->AgentId()!=I+1){Fail();return;}
            Key(EKeys::Gamepad_FaceButton_Bottom);
            if(!PausePanel){Fail();return;}
            break;
        case 1:
            if(!PausePanel || !Safe()){Fail();return;}
            Explorer::FillPromptForCheck(PausePanel,FString::Printf(
                TEXT("Create only %s.cjs in this folder with the single JavaScript line module.exports = '%s online'; using apply_patch if available, or a file edit tool. Do not execute code or change other files. Remember the word beacon%d and respond briefly."),
                Providers[I],Providers[I],I+1));
            Shot();break;
        case 2:
            Key(EKeys::Enter);
            if(PausePanel || !HQ->Find(I+1)->Bridge.Busy()){Fail();return;}
            break;
        case 3:
            Key(EKeys::Escape);
            if(I<2){Key(EKeys::E);Key(I==0?EKeys::One:EKeys::Three);}
            else Key(EKeys::Escape);
            break;
        }
    }
    else if(Step==15){Key(EKeys::P);}
    else if(Step==16)
    {
        if(!PausePanel || HQ->Current()!=1 || HQ->Roster().Num()!=1 || HQ->Find(1)->Bridge.Busy()){Fail();return;}
        Shot();
    }
    else if(Step==17){Key(EKeys::Gamepad_FaceButton_Top);}
    else if(Step==18)
    {
        if(!Safe() || HQ->Roster().Num()!=3){Fail();return;}
        Key(EKeys::Escape);
    }
    else if(Step==19 || Step==23)
    {
        for(const auto& Agent:HQ->Roster())if(Agent->Bridge.Busy())return;
        bool Success=true;
        for(int32 J=0;J<3;++J)
        {
            const auto& Run=HQ->Find(J+1)->Bridge;
            FString Source;
            const bool Wrote=FFileHelper::LoadFileToString(Source,*(P.Folder/(FString(Providers[J])+TEXT(".cjs")))) &&
                Source.Contains(FString(Providers[J])+TEXT(" online"));
            const bool Resumed=Step==19 || (Threads[J]==Run.SessionId && Run.Lines.Num() &&
                Run.Lines.Last().Contains(FString::Printf(TEXT("beacon%d"),J+1)));
            UE_LOG(LogTemp,Display,TEXT("LiveAgentCheck %s status %s wrote %d continuity %d tool lines %d"),
                Providers[J],*Run.State(),Wrote,Resumed,Run.Tools.Num());
            if(!Wrote || !Resumed || Run.State()!=TEXT("Done") || Run.SessionId.IsEmpty())Success=false;
            Threads[J]=Run.SessionId;
        }
        if(!Success){Fail();return;}
        if(Step==23)VisitSession(1);
    }
    else if(Step>=20 && Step<=22)
    {
        if(!Safe()){Fail();return;}
        PromptSession(I+1);
        Explorer::FillPromptForCheck(PausePanel,TEXT("Reply with only the word I asked you to remember. Do not read files, use tools, or edit anything."));
        Key(EKeys::Gamepad_FaceButton_Bottom);
    }
    else if(Step==24)Key(EKeys::LeftMouseButton);
    else if(Step==25)Shot();
    else if(Step==26){Key(EKeys::Escape);Key(EKeys::E);}
    else if(Step==27)Shot();
    else {UE_LOG(LogTemp,Display,TEXT("LiveAgentCheck PASSED"));QuitGame();return;}
    ++Step;
    Next=Now+.8;
}
#endif
