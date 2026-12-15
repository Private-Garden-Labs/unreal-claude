#include "ExplorerViewport.h"
#if PLATFORM_MAC
#include "RuralMetalFX.h"
#endif
#include "AgentHeadquarters.h"
#include "ExplorerAtlas.h"
#include "Widgets/Layout/SSpacer.h"

#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/Texture2D.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace Explorer
{
static const FLinearColor Ink(0.008f,0.012f,0.016f,0.965f);
static const FLinearColor Accent(0.70f,0.94f,0.40f);
static const FLinearColor Light(0.96f,0.97f,0.95f);
static const FLinearColor Muted(0.52f,0.57f,0.58f);
static const FLinearColor Track(0.026f,0.032f,0.040f);
static const FLinearColor Selected(0.096f,0.133f,0.133f);
static const FSlateRoundedBoxBrush PanelBrush(Ink,23.f,FLinearColor(1,1,1,0.12f),1.f);
static const FSlateRoundedBoxBrush TrackBrush(Track,12.f);
static const FSlateRoundedBoxBrush KeyBrush(FLinearColor(0,0,0,0.69f),7.f);
static const FSlateRoundedBoxBrush Capsule(Accent,9.f);

static TSharedRef<STextBlock> Label(const FString& Text, int32 Points, FLinearColor Color, bool Bold = false)
{
    return SNew(STextBlock).Text(FText::FromString(Text)).ColorAndOpacity(Color)
        .Font(FCoreStyle::GetDefaultFontStyle(Bold ? "Bold" : "Regular", Points));
}

class SExplorerMenu : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SExplorerMenu) {}
    SLATE_END_ARGS()

    virtual bool SupportsKeyboardFocus() const override { return true; }
    virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override
    {
        return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Mouse);
    }
    virtual FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Key) override
    {
        if (!Client.IsValid()) return FReply::Unhandled();
        const FKey K = Key.GetKey();
        if (Key.IsRepeat()) return FReply::Handled();
        if (K == EKeys::Escape || K == EKeys::Gamepad_FaceButton_Right || K==EKeys::Gamepad_Special_Right) Client->ExplorerMenu();
        else if (K == EKeys::M || K == EKeys::Gamepad_Special_Left) Client->QuickMap();
        else if (K == EKeys::P || K == EKeys::Gamepad_FaceButton_Top) Client->CycleProject();
        else if (Atlas->Navigate(K)) return FReply::Handled();
        else if (K == EKeys::Add || K == EKeys::Equals || K == EKeys::Gamepad_RightShoulder) Atlas->ZoomBy(2);
        else if (K == EKeys::Subtract || K == EKeys::Hyphen || K == EKeys::Gamepad_LeftShoulder) Atlas->ZoomBy(.5);
        else if (K == EKeys::N) Client->ExplorerCharacter((Client->CharacterIndex()+1)%3);
        else if (K == EKeys::V) Client->ExplorerCamera();
#if PLATFORM_MAC
        else if (K == EKeys::F6) RuralMetalFX::Select(false);
        else if (K == EKeys::F7) RuralMetalFX::Select(true);
#else
        else if (K == EKeys::F6) Client->ExplorerDLSS(2);
        else if (K == EKeys::F7) Client->ExplorerDLSS(3);
        else if (K == EKeys::F8) Client->ExplorerDLSS(4);
#endif
        else if (K == EKeys::One) Client->ExplorerMap(1);
        else if (K == EKeys::Two) Client->ExplorerMap(2);
        else if (K == EKeys::Three) Client->ExplorerMap(3);
        else return FReply::Unhandled();
        return FReply::Handled();
    }


    TSharedRef<SWidget> Choice(FString Text, TFunction<void()> Action, TFunction<bool()> Active, bool Primary=false)
    {
        static const FButtonStyle Style = FButtonStyle()
            .SetNormal(FSlateRoundedBoxBrush(FLinearColor::White,9.f))
            .SetHovered(FSlateRoundedBoxBrush(FLinearColor::White,9.f,Accent,1.5f))
            .SetPressed(FSlateRoundedBoxBrush(FLinearColor(0.72f,0.72f,0.72f),9.f))
            .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
        return SNew(SButton).ButtonStyle(&Style).HAlign(HAlign_Center).VAlign(VAlign_Center)
            .ContentPadding(0).Cursor(EMouseCursor::Hand)
            .ButtonColorAndOpacity_Lambda([Active,Primary] {
                return Primary ? Accent : (Active() ? Selected : Track);
            })
            .OnClicked_Lambda([Action] { Action(); return FReply::Handled(); })
            [
                SNew(STextBlock).Text(FText::FromString(Text))
                .Font(FCoreStyle::GetDefaultFontStyle("Bold",14))
                .ColorAndOpacity_Lambda([Active,Primary] { return FSlateColor(Primary ? Ink : Active() ? Accent : Muted); })
            ];
    }

    void Construct(const FArguments&, UExplorerViewport* Owner)
    {
        Client = Owner;
        const auto Ref = Client;
        Survey=MakeShared<FSurvey>(Owner);
        SAssignNew(Atlas,SAtlas,Owner,Survey.ToSharedRef());
        const auto Thin=FCoreStyle::Get().GetBrush("WhiteBrush");
        auto Travel=SNew(SVerticalBox);
        const bool Expanded=Owner->MapExpanded();
        constexpr int32 Columns=1;
        for(int32 I=0;I<Survey->Stops.Num();I+=Columns)
        {
            auto Line=SNew(SHorizontalBox);
            Travel->AddSlot().AutoHeight().Padding(0,0,0,Expanded?10:6)[Line];
            for(int32 N=0;N<Columns;++N)
            {
                const auto& Stop=Survey->Stops[I+N];
                const FString Text=FString::Printf(TEXT("%d    %s    /    %s"),Stop.Key,*Stop.Name,*Stop.Distance);
                Line->AddSlot().FillWidth(1).Padding(0,0,N==Columns-1?0:8,0)
                [
                    SNew(SBox).HeightOverride(Expanded?60:43)
                    [
                        Choice(Text,[Ref,K=Stop.Key]{ if(Ref.IsValid())Ref->ExplorerMap(K); },
                            [Here=Stop.Distance==TEXT("Here")]{return Here;})
                    ]
                ];
            }
        }
        const auto Heading=TEXT("FAST TRAVEL     /     DIRECT DISTANCE");
        if(Expanded)
        {
            const TWeakPtr<SAtlas> Chart=Atlas;
            const auto Zoom=[Chart](double Factor){if(auto P=Chart.Pin())P->ZoomBy(Factor);};
            ChildSlot
            [
                SNew(SOverlay)
                +SOverlay::Slot()[SNew(SBackgroundBlur).BlurStrength(7.f)]
                +SOverlay::Slot()
                [
                    SNew(SBorder).BorderImage(Thin).BorderBackgroundColor(FLinearColor(0.003f,0.006f,0.009f,0.58f)).Padding(0)
                    [
                        SNew(SScaleBox).Stretch(EStretch::ScaleToFit).HAlign(HAlign_Center).VAlign(VAlign_Center)
                        [
                            SNew(SBox).WidthOverride(1500).HeightOverride(844).HAlign(HAlign_Center).VAlign(VAlign_Center)
                            [
                                SNew(SBorder).BorderImage(&PanelBrush).Padding(24)
                                [
                                    SNew(SHorizontalBox)
                                    +SHorizontalBox::Slot().AutoWidth()
                                    [ SNew(SBox).WidthOverride(734).HeightOverride(734)[Atlas.ToSharedRef()] ]
                                    +SHorizontalBox::Slot().AutoWidth().Padding(32,12,10,12)
                                    [
                                        SNew(SBox).WidthOverride(380)
                                        [
                                            SNew(SVerticalBox)
                                            +SVerticalBox::Slot().AutoHeight()[Label(TEXT("M A P    /    F A S T    T R A V E L"),12,Accent,true)]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,12,0,7)[Label(Survey->Name,27,Light,true)]
                                            +SVerticalBox::Slot().AutoHeight()[Label(TEXT("Click a name to travel to its entrance."),14,Muted)]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,36,0,12)[Label(Heading,12,Muted,true)]
                                            +SVerticalBox::Slot().AutoHeight()[Travel]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,12,0,0)
                                            [Label(TEXT("Tab   /   Switch regions"),13,Muted)]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,6,0,0)
                                            [Label(TEXT("Left or right to select     Enter to travel"),13,Muted)]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,6,0,0)
                                            [Label(TEXT("Hover a service to trace requests"),13,Muted)]
                                            +SVerticalBox::Slot().FillHeight(1)[SNew(SSpacer)]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,0,0,12)[Label(TEXT("Scroll to zoom    /    Drag to pan"),14,Muted)]
                                            +SVerticalBox::Slot().AutoHeight()
                                            [
                                                SNew(SBox).HeightOverride(48)
                                                [
                                                    SNew(SHorizontalBox)
                                                    +SHorizontalBox::Slot().FillWidth(1)
                                                    [Choice(TEXT("-"),[Zoom]{Zoom(.5);},[]{return false;})]
                                                    +SHorizontalBox::Slot().FillWidth(2.4f).Padding(6,0)
                                                    [Choice(TEXT("Overview"),[Zoom]{Zoom(0);},[]{return false;})]
                                                    +SHorizontalBox::Slot().FillWidth(1)
                                                    [Choice(TEXT("+"),[Zoom]{Zoom(2);},[]{return false;})]
                                                ]
                                            ]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,22,0,0)
                                            [
                                                SNew(SBox).HeightOverride(54)
                                                [Choice(TEXT("Resume    /    M or Esc"),[Ref]{if(Ref.IsValid())Ref->ExplorerMenu();},[]{return true;},true)]
                                            ]
                                        ]
                                    ]
                                ]
                            ]
                        ]
                    ]
                ]
            ];
            return;
        }
        auto Options = SNew(SVerticalBox);
        auto Row = [Options](const FString& Caption, const TCHAR* Key = nullptr) {
            auto Strip = SNew(SHorizontalBox);
            Options->AddSlot().AutoHeight().Padding(0,0,0,7)
            [
                SNew(SHorizontalBox)
                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(Caption,16,Light,true)]
                +SHorizontalBox::Slot().FillWidth(1).Padding(12,0,0,0).VAlign(VAlign_Center).HAlign(HAlign_Left)
                [
                    SNew(SBorder).BorderImage(&TrackBrush).Padding(FMargin(10,3))
                    .Visibility(Key ? EVisibility::Visible : EVisibility::Hidden)
                    [Label(Key ? Key : TEXT(""),12,Muted,true)]
                ]
                +SHorizontalBox::Slot().AutoWidth()
                [
                    SNew(SBox).WidthOverride(610).HeightOverride(41)
                    [SNew(SBorder).BorderImage(&TrackBrush).Padding(4)[Strip]]
                ]
            ];
            return Strip;
        };
        if(const auto* HQ=Owner->Office())
        {
            auto Projects=Row(TEXT("Project"),TEXT("P / Y"));
            const int32 First=HQ->Current()/3*3;
            for(int32 I=First;I<FMath::Min(First+3,HQ->Choices().Num());++I)
                Projects->AddSlot().FillWidth(1)[Choice(HQ->Choices()[I].Name.Left(20),
                    [Ref,I]{if(Ref.IsValid())Ref->SelectProject(I);},
                    [Ref,I]{return Ref.IsValid() && Ref->Office() && Ref->Office()->Current()==I;})];
            if(HQ->Choices().Num()>3)
                Projects->AddSlot().FillWidth(.45f)[Choice(TEXT("More"),
                    [Ref,First]{
                        if(Ref.IsValid() && Ref->Office())
                            Ref->SelectProject(First+3<Ref->Office()->Choices().Num()?First+3:0);
                    },[]{return false;})];
        }
        auto Characters = Row(TEXT("Character"),TEXT("N"));
        const TCHAR* PresetNames[] = {TEXT("Twinblast"), TEXT("Kellan"), TEXT("Echo")};
        for (int32 I=0; I<3; ++I)
        {
            Characters->AddSlot().FillWidth(1)
            [
                Choice(PresetNames[I], [Ref,I]{ if (Ref.IsValid()) Ref->ExplorerCharacter(I); },
                    [Ref,I]{ return Ref.IsValid() && Ref->CharacterIndex()==I; })
            ];
        }
        auto Cameras = Row(TEXT("Camera"),TEXT("V"));
        for (int32 I=0; I<2; ++I)
        {
            const bool First = I==1;
            Cameras->AddSlot().FillWidth(1)
            [
                Choice(First ? TEXT("First person") : TEXT("Third person"),
                    [Ref,First] { if (Ref.IsValid() && Ref->IsFirstPerson()!=First) Ref->ExplorerCamera(); },
                    [Ref,First] { return Ref.IsValid() && Ref->IsFirstPerson()==First; })
            ];
        }
        auto DisplayRow = Row(TEXT("Display mode"));
        const TCHAR* DisplayLabels[] = {TEXT("Fullscreen"), TEXT("Borderless"), TEXT("Windowed")};
        for (int32 I : {2,1,0})
        {
            DisplayRow->AddSlot().FillWidth(1)
            [
                Choice(DisplayLabels[I], [Ref,I]{ if (Ref.IsValid()) Ref->ExplorerDisplay(I); },
                    [Ref,I]{ return Ref.IsValid() && Ref->Display()==I; })
            ];
        }
        auto Sizes = Row(TEXT("Resolution"));
        for (const FIntPoint Size : Owner->Resolutions())
        {
            const FString Title = FString::Printf(TEXT("%d \u00d7 %d"), Size.X, Size.Y);
            Sizes->AddSlot().FillWidth(1)
            [
                SNew(SBox).Visibility_Lambda([Ref,Size] {
                    return Ref.IsValid() && Ref->AllowsSize(Size) ? EVisibility::Visible : EVisibility::Collapsed;
                })
                [
                    Choice(Title,[Ref,Size]{ if (Ref.IsValid()) Ref->ExplorerResolution(Size.X,Size.Y); },
                        [Ref,Size]{ return Ref.IsValid() && Ref->Resolution()==Size; })
                ]
            ];
        }
#if PLATFORM_MAC
        auto Modes = Row(TEXT("Upscaler"));
        Modes->AddSlot().FillWidth(1)
        [
            Choice(TEXT("TSR   /   F6"), []{ RuralMetalFX::Select(false); }, []{ return !RuralMetalFX::Active(); })
        ];
        if (RuralMetalFX::Available())
            Modes->AddSlot().FillWidth(1)
            [
                Choice(TEXT("MetalFX Temporal   /   F7"), []{ RuralMetalFX::Select(true); }, []{ return RuralMetalFX::Active(); })
            ];
        auto Scales = Row(TEXT("Render scale"));
        const TCHAR* ScaleNames[] = { TEXT("50%"), TEXT("58%"), TEXT("67%") };
        for (int32 I=0; I<3; ++I)
            Scales->AddSlot().FillWidth(1)
            [
                Choice(ScaleNames[I], [I]{ RuralMetalFX::SelectScale(I); }, [I]{ return RuralMetalFX::ScaleIndex()==I; })
            ];
#else
        auto Modes = Row(Owner->HasDLSS() ? TEXT("NVIDIA DLSS") : TEXT("DLSS unavailable"));
        const TCHAR* Titles[] = {TEXT("Off"), TEXT("Performance"), TEXT("Balanced"), TEXT("Quality"), TEXT("DLAA")};
        const float Widths[] = {0.64f,1.38f,1.18f,0.98f,0.83f};
        for (int32 I=0; I<(Owner->HasDLSS()?5:1); ++I)
        {
            Modes->AddSlot().FillWidth(Widths[I])
            [
                Choice(Titles[I],[Ref,I]{ if (Ref.IsValid()) Ref->ExplorerDLSS(I); },
                    [Ref,I]{ return Ref.IsValid() && Ref->Mode()==I; })
            ];
        }

#endif
        auto Caps = Row(TEXT("FPS limit"));
        for (int32 Frames : {30,60,120,0})
        {
            Caps->AddSlot().FillWidth(1)
            [
                Choice(Frames ? FString::FromInt(Frames) : FString(TEXT("Unlocked")),
                    [Ref,Frames]{ if (Ref.IsValid()) Ref->ExplorerLimit(Frames); },
                    [Ref,Frames]{ return Ref.IsValid() && Ref->FrameLimit()==Frames; })
            ];
        }
        auto Counter = Row(TEXT("Show FPS"));
        for (bool Enabled : {false,true})
        {
            Counter->AddSlot().FillWidth(1)
            [
                Choice(Enabled ? TEXT("On") : TEXT("Off"),
                    [Ref,Enabled]{ if (Ref.IsValid()) Ref->ExplorerCounter(Enabled); },
                    [Ref,Enabled]{ return Ref.IsValid() && Ref->ShowCounter()==Enabled; })
            ];
        }
        const auto* White = FCoreStyle::Get().GetBrush("WhiteBrush");
        ChildSlot
        [
            SNew(SOverlay)
            +SOverlay::Slot()[SNew(SBackgroundBlur).BlurStrength(7.f)]
            +SOverlay::Slot()
            [
                SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(0.003f,0.006f,0.009f,0.52f)).Padding(0)
                [
                    SNew(SScaleBox).Stretch(EStretch::ScaleToFit).HAlign(HAlign_Center).VAlign(VAlign_Center)
                    [
                        SNew(SBox).WidthOverride(1570).HeightOverride(882).HAlign(HAlign_Center).VAlign(VAlign_Center)
                        [
                            SNew(SBox).WidthOverride(1424)
                            [
                                SNew(SBorder).BorderImage(&PanelBrush).Padding(FMargin(35,21))
                                [
                                    SNew(SVerticalBox)
                                    +SVerticalBox::Slot().AutoHeight()
                                    [
                                        SNew(SHorizontalBox)
                                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                        [ SNew(SBox).WidthOverride(6).HeightOverride(31)[SNew(SImage).Image(&Capsule)] ]
                                        +SHorizontalBox::Slot().AutoWidth().Padding(6,0,17,0).VAlign(VAlign_Center)
                                        [ SNew(SBox).WidthOverride(6).HeightOverride(31)[SNew(SImage).Image(&Capsule)] ]
                                        +SHorizontalBox::Slot().FillWidth(1)[Label(TEXT("Paused"),32,Light,true)]
                                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                                        [ Label(TEXT("R U R A L    A U S T R A L I A"),12,Muted,true) ]
                                    ]
                                    +SVerticalBox::Slot().AutoHeight().Padding(0,8,0,6)[Label(TEXT("DISTRICT MAP"),12,Muted,true)]
                                    +SVerticalBox::Slot().AutoHeight().Padding(0,17,0,0)
                                    [
                                        SNew(SHorizontalBox)
                                        +SHorizontalBox::Slot().AutoWidth()
                                        [
                                            SNew(SVerticalBox)
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,0,0,9)
                                            [
                                                SNew(SHorizontalBox)
                                                +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                                                [Label(Survey->Name,20,Light,true)]
                                                +SHorizontalBox::Slot().AutoWidth()
                                                [
                                                    SNew(SBox).WidthOverride(172).HeightOverride(36)
                                                    [Choice(TEXT("Expand map    M"),[Ref]{if(Ref.IsValid())Ref->QuickMap();},[]{return true;})]
                                                ]
                                            ]
                                            +SVerticalBox::Slot().AutoHeight()
                                            [SNew(SBox).WidthOverride(468).HeightOverride(468)[Atlas.ToSharedRef()]]
                                        ]
                                        +SHorizontalBox::Slot().FillWidth(1).Padding(32,0,0,0)
                                        [
                                            SNew(SVerticalBox)
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,4,0,10)[Label(TEXT("FAST TRAVEL    /    SELECT A REGION ON THE MAP TO SEE ITS SERVERS"),12,Muted,true)]
                                            +SVerticalBox::Slot().AutoHeight()[Travel]
                                            +SVerticalBox::Slot().AutoHeight().Padding(0,9,0,13)
                                            [ SNew(SBox).HeightOverride(1)[SNew(SImage).Image(White).ColorAndOpacity(Selected)] ]
                                            +SVerticalBox::Slot().AutoHeight()[Options]
                                        ]
                                    ]
                                    +SVerticalBox::Slot().AutoHeight().Padding(0,10,0,17)
                                    [ SNew(SBox).HeightOverride(1)[SNew(SImage).Image(White).ColorAndOpacity(Selected)] ]
                                    +SVerticalBox::Slot().AutoHeight()
                                    [
                                        SNew(SHorizontalBox)
                                        +SHorizontalBox::Slot().AutoWidth()
                                        [ SNew(SBox).WidthOverride(184).HeightOverride(53)[Choice(TEXT("Quit to desktop"),
                                            [Ref]{ if (Ref.IsValid()) Ref->QuitGame(); }, []{return false;})] ]
                                        +SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(0,0,22,0)
                                        [ Label(TEXT("Preferences save automatically"),13,Muted) ]
                                        +SHorizontalBox::Slot().AutoWidth()
                                        [ SNew(SBox).WidthOverride(214).HeightOverride(53)[Choice(TEXT("Resume   /   Esc"),
                                            [Ref]{ if (Ref.IsValid()) Ref->ExplorerMenu(); }, []{return true;}, true)] ]
                                    ]
                                ]
                            ]
                        ]
                    ]
                ]
            ]
        ];
    }
#if !UE_BUILD_SHIPPING
    bool ClickForCheck(int32 Key){return Atlas->ClickForCheck(Key);}
#endif
private:
    TSharedPtr<SAtlas> Atlas;
    TSharedPtr<FSurvey> Survey;
    TWeakObjectPtr<UExplorerViewport> Client;
};

#if !UE_BUILD_SHIPPING
bool ClickMapForCheck(TSharedPtr<SWidget> Panel,int32 Key)
{
    return Panel && StaticCastSharedPtr<SExplorerMenu>(Panel)->ClickForCheck(Key);
}
#endif

TSharedRef<SWidget> MakeStationHint(UExplorerViewport* Client)
{
    const TWeakObjectPtr<UExplorerViewport> Ref(Client);
    static const FSlateRoundedBoxBrush Sight(Light,4.f,Ink,1.5f);
    return SNew(SOverlay)
        .Visibility_Lambda([Ref]{return Ref.IsValid() && !Ref->StationHint().IsEmpty() ?
            EVisibility::HitTestInvisible:EVisibility::Collapsed;})
        +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(8).HeightOverride(8)[SNew(SImage).Image(&Sight)]
        ]
        +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0,0,0,29)
        [
            SNew(SBorder).BorderImage(&KeyBrush).Padding(FMargin(18,9))
            [
                SNew(STextBlock).ColorAndOpacity(Light).Font(FCoreStyle::GetDefaultFontStyle("Bold",14))
                .Text_Lambda([Ref]{return Ref.IsValid()?Ref->StationHint():FText::GetEmpty();})
            ]
        ];
}

TSharedRef<SWidget> MakeCounter(UExplorerViewport* Client)
{
    const TWeakObjectPtr<UExplorerViewport> Ref(Client);
    return SNew(SBox).HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(18)
        .Visibility_Lambda([Ref]{ return Ref.IsValid() && Ref->ShowCounter() ?
            EVisibility::HitTestInvisible : EVisibility::Collapsed; })
        [
            SNew(SBorder).BorderImage(&KeyBrush).Padding(FMargin(13,7))
            [
                SNew(STextBlock).ColorAndOpacity(Accent).Font(FCoreStyle::GetDefaultFontStyle("Bold",15))
                .Text_Lambda([Ref]{ return Ref.IsValid() ? Ref->CounterText() : FText::GetEmpty(); })
            ]
        ];
}

TSharedRef<SWidget> MakePanel(UExplorerViewport* Client)
{
    return SNew(SExplorerMenu, Client);
}
}
