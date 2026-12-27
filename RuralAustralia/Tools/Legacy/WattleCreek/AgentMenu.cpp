#include "ExplorerViewport.h"
#include "AgentHeadquarters.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Text/STextBlock.h"

namespace Explorer
{
class SAgentMenu final : public SCompoundWidget
{
    TWeakObjectPtr<UExplorerViewport> Client;
    static constexpr int32 PageSize=6;
    int32 Page=0;
    int32 Selection=0;
    int32 Confirm=INDEX_NONE;
    int32 Rows=0;
    int32 Pages=1;
    const FLinearColor White{.95f,.97f,.96f},Muted{.52f,.59f,.61f},Green{.71f,1.f,.39f};
    const FLinearColor Warm{1,.42f,.23f},Blue{.26f,.70f,1.f};

    TSharedRef<STextBlock> Label(const FString& Line,int32 Size,FLinearColor Color,bool Bold=false)
    {
        return SNew(STextBlock).Text(FText::FromString(Line)).ColorAndOpacity(Color)
            .Font(FCoreStyle::GetDefaultFontStyle(Bold?"Bold":"Regular",Size));
    }

    TSharedRef<SWidget> Button(int32 Index,TSharedRef<SWidget> Content,TFunction<void()> Action,
        FLinearColor Base=FLinearColor(.025f,.035f,.043f))
    {
        static const FButtonStyle Style=FButtonStyle()
            .SetNormal(FSlateRoundedBoxBrush(FLinearColor::White,10.f))
            .SetHovered(FSlateRoundedBoxBrush(FLinearColor::White,10.f,Green,1.5f))
            .SetPressed(FSlateRoundedBoxBrush(FLinearColor(.64f,.68f,.70f),10.f))
            .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
        return SNew(SButton).ButtonStyle(&Style).ContentPadding(0).IsFocusable(false)
            .HAlign(HAlign_Fill).VAlign(VAlign_Center).Cursor(EMouseCursor::Hand)
            .ButtonColorAndOpacity_Lambda([this,Index,Base]{
                return Selection==Index?Base+FLinearColor(.055f,.084f,.08f,0):Base;})
            .OnClicked_Lambda([Action]{Action();return FReply::Handled();})[Content];
    }

    void Pick(int32 Index)
    {
        if(!Client.IsValid() || !Client->Office())return;
        if(Index<3){Client->SpawnSession(Index);return;}
        const auto& Roster=Client->Office()->Roster();
        const int32 Row=Page*PageSize+(Index-3)/2;
        if(!Roster.IsValidIndex(Row))return;
        const int32 Id=Roster[Row]->Id;
        if(Index%2==1){Client->VisitSession(Id);return;}
        if(Confirm==Id){Client->DismissSession(Id);return;}
        Selection=Index;
        Confirm=Id;
        Refresh();
    }

    void Flip(int32 Delta)
    {
        Page=FMath::Clamp(Page+Delta,0,Pages-1);
        Confirm=INDEX_NONE;
        Selection=3;
        Refresh();
    }

    TSharedRef<SWidget> Provider(int32 Index)
    {
        const bool Claude=Index==0;
        const FLinearColor Color=Claude?Warm:Index==1?Blue:FLinearColor(.69f,.57f,1.f);
        return Button(Index,SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth().Padding(15,0,12,0).VAlign(VAlign_Center)
            [Label(FString::FromInt(Index+1),21,Color,true)]
            +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
            [
                SNew(SVerticalBox)
                +SVerticalBox::Slot().AutoHeight()[Label(Claude?TEXT("Claude Code"):Index==1?TEXT("Codex"):TEXT("OpenCode"),19,White,true)]
                +SVerticalBox::Slot().AutoHeight().Padding(0,4,0,0)[Label(Claude?TEXT("Twinblast"):TEXT("Echo"),14,Color)]
            ]
            +SHorizontalBox::Slot().AutoWidth().Padding(0,0,15,0).VAlign(VAlign_Center)
            [Label(TEXT("+  Hire"),13,Color,true)],
            [this,Index]{Pick(Index);},Claude?FLinearColor(.113f,.045f,.030f):FLinearColor(.021f,.064f,.108f));
    }

    void Refresh()
    {
        if(!Client.IsValid() || !Client->Office())return;
        const auto& Agents=Client->Office()->Roster();
        Pages=FMath::Max(1,FMath::DivideAndRoundUp(Agents.Num(),PageSize));
        Rows=FMath::Clamp(Agents.Num()-Page*PageSize,0,PageSize);
        Selection=FMath::Min(Selection,Rows*2+2);
        auto List=SNew(SVerticalBox);
        for(int32 I=0;I<Rows;++I)
        {
            const int32 Row=I*2+3;
            const auto& Agent=Agents[Page*PageSize+I];
            const bool Asking=Confirm==Agent->Id;
            List->AddSlot().AutoHeight().Padding(0,0,0,7)
            [
                SNew(SBox).HeightOverride(52)
                [
                    SNew(SHorizontalBox)
                    +SHorizontalBox::Slot().FillWidth(1)
                    [
                        Button(Row,SNew(SHorizontalBox)
                        +SHorizontalBox::Slot().AutoWidth().Padding(19,0,12,0).VAlign(VAlign_Center)
                        [SNew(SBox).WidthOverride(112)[Label(Agent->Person(),15,White,true)]]
                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [SNew(SBox).WidthOverride(161)[Label(Agent->Name()+FString::Printf(TEXT("  #%d"),Agent->Id),14,Agent->Claude()?Warm:Agent->Provider==EAgentProvider::OpenCode?FLinearColor(.69f,.57f,1.f):Blue,true)]]
                        +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                        [Label(Agent->Context.IsEmpty()?Agent->Location():Agent->Context,15,White)]
                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [SNew(SBox).WidthOverride(115)[SNew(STextBlock).ColorAndOpacity(Muted)
                            .Font(FCoreStyle::GetDefaultFontStyle("Regular",14))
                            .Text_Lambda([Agent]{return FText::FromString(Agent->Bridge.State());})]]
                        +SHorizontalBox::Slot().AutoWidth().Padding(0,0,20,0).VAlign(VAlign_Center)
                        [Label(TEXT("Visit"),15,Green,true)],[this,Row]{Pick(Row);})
                    ]
                    +SHorizontalBox::Slot().AutoWidth().Padding(8,0,0,0)
                    [
                        SNew(SBox).WidthOverride(142)
                        [
                            Button(Row+1,SNew(SBox).HAlign(HAlign_Center)
                                [Label(Asking?TEXT("Confirm"):TEXT("Dismiss"),14,Asking?Warm:Muted,true)],
                                [this,Row]{Pick(Row+1);})
                        ]
                    ]
                ]
            ];
        }
        if(!Rows)List->AddSlot().AutoHeight().Padding(0,20)[Label(TEXT("Choose a provider to start a session."),16,Muted)];
        static const FSlateRoundedBoxBrush Panel(FLinearColor(.008f,.012f,.016f,.98f),21.f,FLinearColor(1,1,1,.15f),1.f);
        ChildSlot
        [
            SNew(SOverlay)
            +SOverlay::Slot()[SNew(SBackgroundBlur).BlurStrength(9.f)]
            +SOverlay::Slot()
            [
                SNew(SScaleBox).Stretch(EStretch::ScaleToFit).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [
                    SNew(SBox).WidthOverride(1420).HeightOverride(800).VAlign(VAlign_Center).HAlign(HAlign_Center)
                    [
                        SNew(SBox).WidthOverride(1090)
                        [
                            SNew(SBorder).BorderImage(&Panel).Padding(30)
                            [
                                SNew(SVerticalBox)
                                +SVerticalBox::Slot().AutoHeight()[Label(TEXT("WATTLE CREEK EXCHANGE     /     ")+Client->Office()->Project().Name.Left(35).ToUpper(),13,Green,true)]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,6,0,18)[Label(TEXT("Hire a colleague"),29,White,true)]
                                +SVerticalBox::Slot().AutoHeight()
                                [
                                    SNew(SBox).HeightOverride(103)
                                    [
                                        SNew(SHorizontalBox)
                                        +SHorizontalBox::Slot().FillWidth(1).Padding(0,0,7,0)[Provider(0)]
                                        +SHorizontalBox::Slot().FillWidth(1).Padding(3,0,3,0)[Provider(1)]
                                        +SHorizontalBox::Slot().FillWidth(1).Padding(7,0,0,0)[Provider(2)]
                                    ]
                                ]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,26,0,12)
                                [Label(FString::Printf(TEXT("ACTIVE SESSIONS    /    %d"),Agents.Num()),13,Muted,true)]
                                +SVerticalBox::Slot().AutoHeight()[List]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,16,0,0)
                                [
                                    SNew(SBox).HeightOverride(41)
                                    [
                                        SNew(SHorizontalBox)
                                        +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                                        [Label(TEXT("D-pad   Select     /     F or X   Message NPC"),14,Muted)]
                                        +SHorizontalBox::Slot().AutoWidth().Padding(0,0,16,0)
                                        [SNew(SBox).WidthOverride(195)[Button(-4,SNew(SBox).HAlign(HAlign_Center)
                                            [Label(TEXT("R   Control center"),15,Green,true)],[this]{if(Client.IsValid())Client->ControlRoom();})]]
                                        +SHorizontalBox::Slot().AutoWidth()
                                        [SNew(SBox).WidthOverride(54)[Button(-1,SNew(SBox).HAlign(HAlign_Center)[Label(TEXT("<"),15,White,true)],[this]{Flip(-1);})]]
                                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(14,0)
                                        [Label(FString::Printf(TEXT("%d / %d"),Page+1,Pages),14,White)]
                                        +SHorizontalBox::Slot().AutoWidth()
                                        [SNew(SBox).WidthOverride(54)[Button(-2,SNew(SBox).HAlign(HAlign_Center)[Label(TEXT(">"),15,White,true)],[this]{Flip(1);})]]
                                        +SHorizontalBox::Slot().AutoWidth().Padding(24,0,0,0)
                                        [SNew(SBox).WidthOverride(145)[Button(-3,SNew(SBox).HAlign(HAlign_Center)[Label(TEXT("Esc   Close"),14,White,true)],[this]{if(Client.IsValid())Client->ExplorerMenu();})]]
                                    ]
                                ]
                            ]
                        ]
                    ]
                ]
            ]
        ];
    }
public:
    SLATE_BEGIN_ARGS(SAgentMenu) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&,UExplorerViewport* Owner)
    {
        Client=Owner;
        Refresh();
    }
    virtual bool SupportsKeyboardFocus() const override { return true; }
    virtual FReply OnMouseWheel(const FGeometry&,const FPointerEvent& E) override
    {
        if(Pages>1)Flip(E.GetWheelDelta()<0?1:-1);
        return FReply::Handled();
    }
    virtual FReply OnPreviewKeyDown(const FGeometry&,const FKeyEvent& Event) override
    {
        if(!Client.IsValid())return FReply::Unhandled();
        const FKey K=Event.GetKey();
        if(K==EKeys::Down || K==EKeys::Gamepad_DPad_Down)
            Selection=Rows?FMath::Min(Rows*2+1,Selection<3?3:(Selection-3)/2*2+5):Selection;
        else if(K==EKeys::Up || K==EKeys::Gamepad_DPad_Up)
            Selection=Selection<5?0:Selection-2;
        else if(K==EKeys::Left || K==EKeys::Gamepad_DPad_Left)Selection=Selection<3?FMath::Max(0,Selection-1):Selection-(Selection%2==0);
        else if(K==EKeys::Right || K==EKeys::Gamepad_DPad_Right)Selection=Selection<3?FMath::Min(2,Selection+1):Selection+(Selection%2==1);
        else if(Event.IsRepeat())return FReply::Handled();
        else if(K==EKeys::One || K==EKeys::Two || K==EKeys::Three)Pick(K==EKeys::One?0:K==EKeys::Two?1:2);
        else if((K==EKeys::F || K==EKeys::Gamepad_FaceButton_Left) && Selection>=3)
        {
            const auto& Roster=Client->Office()->Roster();
            const int32 Row=Page*PageSize+(Selection-3)/2;
            if(Roster.IsValidIndex(Row))Client->PromptSession(Roster[Row]->Id);
        }
        else if(K==EKeys::PageUp || K==EKeys::Gamepad_LeftShoulder)Flip(-1);
        else if(K==EKeys::PageDown || K==EKeys::Gamepad_RightShoulder)Flip(1);
        else if(K==EKeys::Enter || K==EKeys::Gamepad_FaceButton_Bottom)Pick(Selection);
        else if(K==EKeys::Escape || K==EKeys::E || K==EKeys::Gamepad_FaceButton_Right)Client->ExplorerMenu();
        else if(K==EKeys::R || K==EKeys::Gamepad_FaceButton_Top)Client->ControlRoom();
        else if(K==EKeys::M)Client->QuickMap();
        return FReply::Handled();
    }
};

TSharedRef<SWidget> MakeAgentPanel(UExplorerViewport* Client)
{
    return SNew(SAgentMenu,Client);
}
}
