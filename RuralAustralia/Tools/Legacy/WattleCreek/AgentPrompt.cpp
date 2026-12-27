#include "ExplorerViewport.h"
#include "AgentHeadquarters.h"
#include "WattleCreek.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace Explorer
{
class SAgentPrompt final : public SCompoundWidget
{
    TWeakObjectPtr<UExplorerViewport> Client;
    TSharedPtr<FAgentSession> Agent;
    TSharedPtr<SEditableTextBox> Field;
    bool Inspect=false;
    int32 Suggestion=-1;
    const FLinearColor White{.95f,.97f,.96f},Muted{.60f,.69f,.70f},Green{.71f,1.f,.39f};

    TSharedRef<STextBlock> Label(FString Line,int32 Size,FLinearColor Color,bool Strong=false)
    {
        return SNew(STextBlock).ColorAndOpacity(Color).Text(FText::FromString(Line))
            .Font(FCoreStyle::GetDefaultFontStyle(Strong?"Bold":"Regular",Size));
    }

    void Close()
    {
        if(Client.IsValid())Client->ExplorerMenu();
    }
    void Submit()
    {
        if(!Client.IsValid() || !Client->Office())return;
        if(Inspect)Agent->Bridge.Stop();
        else
        {
            const FString Prompt=Field->GetText().ToString().TrimStartAndEnd();
            if(Prompt.IsEmpty())return;
            Client->Office()->Send(Agent->Id,Prompt);
        }
        Close();
    }
    void Suggest(int32 Direction)
    {
        static const TCHAR* Choices[]={
            TEXT("Summarize this project and suggest the next step. Do not edit files."),
            TEXT("Review the current changes for bugs. Do not edit files."),
            TEXT("Explain how to test the current project. Do not edit files.")};
        constexpr int32 Count=UE_ARRAY_COUNT(Choices);
        Suggestion=(Suggestion<0?(Direction<0?Count-1:0):(Suggestion+Direction+Count)%Count);
        Field->SetText(FText::FromString(Suggestion==0 && Agent->Resident>=0 && Agent->Resident<Wattle::Couriers?
            TEXT("Pick your next delivery based on local demand. Tell me why in one sentence, then give your route code. No tools or file edits."):
            Choices[Suggestion]));
    }
public:
    SLATE_BEGIN_ARGS(SAgentPrompt) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&,UExplorerViewport* Owner,int32 Id)
    {
        Client=Owner;
        Agent=Owner->Office()->Find(Id);
        Inspect=Agent->Bridge.Busy();
        const auto& Project=Owner->Office()->Project();
        const FString Model=Agent->Provider==EAgentProvider::OpenCode && !Project.OpenCodeModel.IsEmpty()?
            TEXT("    /    ")+Project.OpenCodeModel:FString();
        const FString Summary=FString::Printf(TEXT("%s    /    %s    /    %s"),*Agent->Person(),*Agent->Name(),*Project.Name.Left(24));
        const FString Memory=FString::Printf(TEXT("%s    ·    Meetings  %d    ·    Completed  %d%s%s"),
            *Agent->Job(),Agent->Encounters,Agent->Completed,Agent->Bridge.SessionId.IsEmpty()?TEXT(""):TEXT("    ·    Linked session"),
            Agent->LastResult.IsEmpty()?TEXT(""):*FString(TEXT("    ·    Last turn ")+Agent->LastResult));
        static const FSlateRoundedBoxBrush Panel(FLinearColor(.008f,.012f,.016f,.98f),21.f,FLinearColor(1,1,1,.15f),1.f);
        static const FButtonStyle Style=FButtonStyle()
            .SetNormal(FSlateRoundedBoxBrush(FLinearColor::White,10.f))
            .SetHovered(FSlateRoundedBoxBrush(FLinearColor(.85f,.95f,.95f),10.f,Green,2.f))
            .SetPressed(FSlateRoundedBoxBrush(FLinearColor(.55f,.65f,.65f),10.f));
        const auto& History=Agent->Bridge.Lines;
        auto Log=SNew(SVerticalBox);
        for(int32 I=FMath::Max(0,History.Num()-6);I<History.Num();++I)
            Log->AddSlot().AutoHeight().Padding(0,1)[Label(History[I],15,Muted)];
        ChildSlot
        [
            SNew(SOverlay)
            +SOverlay::Slot()[SNew(SBackgroundBlur).BlurStrength(6)]
            +SOverlay::Slot()
            [
                SNew(SScaleBox).Stretch(EStretch::ScaleToFit).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [
                    SNew(SBox).WidthOverride(1440).HeightOverride(810).VAlign(VAlign_Center).HAlign(HAlign_Center)
                    [
                        SNew(SBox).WidthOverride(1020)
                        [
                            SNew(SBorder).BorderImage(&Panel).Padding(36)
                            [
                                SNew(SVerticalBox)
                                +SVerticalBox::Slot().AutoHeight()[Label(TEXT("LOCAL CLI    /    ")+Agent->Bridge.State().ToUpper()+Model,14,Green,true)]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,7,0,6)[Label(Summary,27,White,true)]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,0,0,9)[Label(Memory,15,Muted)]
                                +SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(Project.Folder)).WrapTextAt(930).ColorAndOpacity(Muted).Font(FCoreStyle::GetDefaultFontStyle("Regular",14))]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,8,0,10)[Label(Agent->Context,16,Green)]
                                +SVerticalBox::Slot().AutoHeight()[Log]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,16,0,12)
                                [
                                    SNew(SBox).HeightOverride(62).Visibility(Inspect?EVisibility::Collapsed:EVisibility::Visible)
                                    [
                                        SAssignNew(Field,SEditableTextBox).HintText(FText::FromString(TEXT("Describe a task for this agent")))
                                        .Font(FCoreStyle::GetDefaultFontStyle("Regular",17)).Padding(FMargin(14,12))
                                        .OnTextCommitted_Lambda([this](const FText&,ETextCommit::Type How){if(How==ETextCommit::OnEnter)Submit();})
                                    ]
                                ]
                                +SVerticalBox::Slot().AutoHeight()
                                [Label(Inspect?TEXT("Stopping a turn leaves any edits already made in place."):
                                    TEXT("Sending uses your CLI account and can share project content with the provider and edit files."),14,Muted)]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,24,0,0)
                                [
                                    SNew(SBox).HeightOverride(52)
                                    [
                                        SNew(SHorizontalBox)
                                        +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                                        [Label(Inspect?TEXT("B   Back"):TEXT("LB / RB   Suggested tasks       A   Send"),14,Muted)]
                                        +SHorizontalBox::Slot().AutoWidth().Padding(0,0,12,0)
                                        [SNew(SBox).WidthOverride(160)[SNew(SButton).ButtonStyle(&Style).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                            .ButtonColorAndOpacity(FLinearColor(.075f,.096f,.11f)).OnClicked_Lambda([this]{Close();return FReply::Handled();})
                                            [Label(TEXT("Esc   Back"),15,White,true)]]]
                                        +SHorizontalBox::Slot().AutoWidth()
                                        [SNew(SBox).WidthOverride(212)[SNew(SButton).ButtonStyle(&Style).HAlign(HAlign_Center).VAlign(VAlign_Center)
                                            .ButtonColorAndOpacity(Inspect?FLinearColor(1,.42f,.23f):Green)
                                            .OnClicked_Lambda([this]{Submit();return FReply::Handled();})
                                            [Label(Inspect?TEXT("X   Stop turn"):TEXT("Enter   Send"),16,FLinearColor::Black,true)]]]
                                    ]
                                ]
                            ]
                        ]
                    ]
                ]
            ]
        ];
    }
    bool SupportsKeyboardFocus() const override {return true;}
    FReply OnFocusReceived(const FGeometry&,const FFocusEvent&) override
    {
        if(Inspect)return FReply::Handled();
        return FReply::Handled().SetUserFocus(Field.ToSharedRef(),EFocusCause::SetDirectly);
    }
    FReply OnPreviewKeyDown(const FGeometry&,const FKeyEvent& Event) override
    {
        const auto Key=Event.GetKey();
        if(Key==EKeys::Escape || Key==EKeys::Gamepad_FaceButton_Right)Close();
        else if(!Inspect && (Key==EKeys::Gamepad_RightShoulder || Key==EKeys::Gamepad_LeftShoulder))Suggest(Key==EKeys::Gamepad_RightShoulder?1:-1);
        else if(!Inspect && (Key==EKeys::Enter || Key==EKeys::Gamepad_FaceButton_Bottom))Submit();
        else if(Inspect && Key==EKeys::Gamepad_FaceButton_Left)Submit();
        else return FReply::Unhandled();
        return FReply::Handled();
    }
#if !UE_BUILD_SHIPPING
    void FillForCheck(const FString& Text){Field->SetText(FText::FromString(Text));}
#endif
};

TSharedRef<SWidget> MakeAgentPrompt(UExplorerViewport* Client,int32 Id)
{
    return SNew(SAgentPrompt,Client,Id);
}
#if !UE_BUILD_SHIPPING
void FillPromptForCheck(TSharedPtr<SWidget> Panel,const FString& Text)
{
    StaticCastSharedPtr<SAgentPrompt>(Panel)->FillForCheck(Text);
}
#endif
}
