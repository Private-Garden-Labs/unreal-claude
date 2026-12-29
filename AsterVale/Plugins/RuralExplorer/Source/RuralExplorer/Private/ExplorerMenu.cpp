#include "ExplorerViewport.h"
#if PLATFORM_MAC
#include "RuralMetalFX.h"
#endif
#include "ExplorerAtlas.h"
#include "ValeStyle.h"
#include "Rendering/DrawElements.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"

namespace Explorer
{
namespace ValeUI
{
enum class EPage { Pause, Settings, ConfirmQuit, Atlas };
enum class ETab { Graphics, Display, Exploration, Audio, Controls, Count };
enum class EField { Upscaler, RenderScale, Detail, Cap, Counter, DisplayMode, Resolution, Camera, Character, MiniMap, Size, Volume };

struct FOption
{
    EField Field;
    const TCHAR* Name;
    const TCHAR* Hint;
};

inline int32 Wrap(int32 Index, int32 Delta, int32 Count)
{
    return Count > 0 ? (Index + Delta + Count) % Count : 0;
}

// A wide, soft shadow behind the words leaves the view of the valley intact.
// Its stops use the same safe-area width as the type, including on ultrawide.
class SMenuShade : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SMenuShade) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&)
    {
        SetVisibility(EVisibility::HitTestInvisible);
    }
    void Show(EPage Page)
    {
        bFull = Page == EPage::Atlas;
        Target = Page == EPage::Settings ? .64f : .30f;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
    virtual void Tick(const FGeometry&, double, float Delta) override
    {
        if (Width == Target) return;
        Width = FMath::FInterpConstantTo(Width, Target, Delta, 2.8f);
        Invalidate(EInvalidateWidgetReason::Paint);
    }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FLinearColor Ink = Style.GetColorAndOpacityTint() * Pine;
        if (bFull)
        {
            FSlateDrawElement::MakeBox(Out, ++Layer, G.ToPaintGeometry(), White(), ESlateDrawEffect::None, Ink * Alpha(FLinearColor::White, .93f));
            return Layer;
        }
        const float W = FMath::Min(float(G.GetLocalSize().X), float(G.GetLocalSize().Y) * CanvasWidth / CanvasHeight);
        TArray<FSlateGradientStop> Stops;
        auto Stop = [&](float X, float AlphaValue) {
            Stops.Emplace(FVector2f(FMath::Min(X, 1.f) * W, 0), Alpha(Ink, Ink.A * AlphaValue));
        };
        Stop(0.f, .95f);
        Stop(Width * .65f, .88f);
        Stop(Width, .77f);
        Stop(Width + .15f, .37f);
        Stop(Width + .27f, .10f);
        Stop(Width + .36f, 0.f);
        FSlateDrawElement::MakeGradient(Out, ++Layer, G.ToPaintGeometry(), MoveTemp(Stops), Orient_Vertical);
        return Layer;
    }
private:
    bool bFull = false;
    float Width = .30f;
    float Target = .30f;
};

enum class EMark { Ridge, Left, Right, Plus, Minus };

// Vector strokes keep the small directional controls crisp without any
// additional cooked textures or dependence on a platform symbol font.
class SMark : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SMark) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&, EMark InMark)
    {
        Mark = InMark;
        SetVisibility(EVisibility::HitTestInvisible);
    }
    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return Mark == EMark::Ridge ? FVector2D(63, 32) : FVector2D(20, 20);
    }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const auto Tint = Style.GetColorAndOpacityTint();
        const auto Ink = Tint * (Mark == EMark::Ridge ? Straw : Style.GetForegroundColor());
        auto Stroke = [&](TArray<FVector2f> Points, float Weight = 1.8f) {
            FSlateDrawElement::MakeLines(Out, ++Layer, G.ToPaintGeometry(), MoveTemp(Points), ESlateDrawEffect::None, Ink, true, Weight);
        };
        switch (Mark)
        {
        case EMark::Ridge:
            FSlateDrawElement::MakeBox(Out, ++Layer, G.ToPaintGeometry(FVector2f(9,9), FSlateLayoutTransform(FVector2f(37,3))),
                Disc(), ESlateDrawEffect::None, Ink);
            Stroke({{2,24},{14,14},{18,16},{28,5},{34,14},{38,17},{44,15},{60,24}});
            Stroke({{13,24},{23,19},{28,13},{31,18},{38,21}}, 1.4f);
            Stroke({{25,25},{37,24},{48,24}}, 1.4f);
            Stroke({{19,29},{39,29}}, 1.4f);
            break;
        case EMark::Left:  Stroke({{13,4},{7,10},{13,16}}); break;
        case EMark::Right: Stroke({{7,4},{13,10},{7,16}}); break;
        case EMark::Plus:  Stroke({{10,3},{10,17}}); [[fallthrough]];
        case EMark::Minus: Stroke({{3,10},{17,10}}); break;
        }
        return Layer;
    }
private:
    EMark Mark = EMark::Ridge;
};

static TSharedRef<SWidget> Heading(const FString& Kicker, const FString& Title, int32 Points)
{
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()[ SNew(SMark, EMark::Ridge) ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(18,3,0,0)
            [ Label(Kicker, 11, Straw, "Medium", 270) ]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0,14,0,0)[ Label(Title, Points, Linen, "Light", -12) ];
}

static const FSliderStyle* VolumeStyle()
{
    static const FSlateRoundedBoxBrush Handle(FLinearColor::White, FVector2f(16, 16));
    static const FSlateRoundedBoxBrush Bar(FLinearColor::White);
    static const FSliderStyle Style = FSliderStyle().SetNormalBarImage(Bar).SetHoveredBarImage(Bar)
        .SetNormalThumbImage(Handle).SetHoveredThumbImage(Handle).SetBarThickness(3.f);
    return &Style;
}

static TSharedRef<SWidget> HintText(const TCHAR* Text)
{
    return SNew(STextBlock).Text(FText::FromString(Text)).Font(Font(14, "Medium"))
        .ColorAndOpacity(FSlateColor::UseForeground());
}

static TArray<FOption> OptionsFor(ETab Tab)
{
    switch (Tab)
    {
    case ETab::Graphics:
        return {
#if PLATFORM_MAC
            {EField::Upscaler, TEXT("Upscaling"), TEXT("F6   TSR        F7   MetalFX Temporal")},
            {EField::RenderScale, TEXT("Render scale"), TEXT("Higher values draw more detail at a higher GPU cost.")},
            {EField::Detail, TEXT("Visual quality"), TEXT("Balanced runs faster. Trees in the shade look darker.")},
#else
            {EField::Upscaler, TEXT("NVIDIA DLSS"), TEXT("F6   Balanced        F7   Quality        F8   DLAA")},
#endif
            {EField::Cap, TEXT("Frame rate limit"), TEXT("Choose a target frame rate or select Unlocked.")},
            {EField::Counter, TEXT("FPS counter"), TEXT("Show the current frame rate in the upper right.")}
        };
    case ETab::Display:
        return {
            {EField::DisplayMode, TEXT("Display mode"), TEXT("Borderless uses the desktop resolution.")},
            {EField::Resolution, TEXT("Resolution"), TEXT("Only sizes supported by this display mode are shown.")}
        };
    case ETab::Exploration:
        return {
            {EField::Camera, TEXT("Camera"), TEXT("Press V to change perspective while exploring.")},
            {EField::Character, TEXT("Character"), TEXT("Press M to cycle through the three characters.")},
            {EField::MiniMap, TEXT("Minimap"), TEXT("Press H to show or hide the minimap.")},
            {EField::Size, TEXT("Minimap size"), TEXT("The minimap faces north. The arrow follows your view.")}
        };
    case ETab::Audio:
        return {{EField::Volume, TEXT("Master volume"), TEXT("Adjust all game sounds together.")}};
    default:
        return {};
    }
}

#if PLATFORM_MAC
static constexpr float FieldsHeight = 421.f; // Graphics has a fifth row.
#else
static constexpr float FieldsHeight = 353.f;
#endif
static constexpr int32 Limits[] = {30, 60, 120, 0};
static constexpr float MapScales[] = {.8f, 1.f, 1.25f};
static int32 MapScaleIndex(float Scale) { return Scale < .9f ? 0 : Scale > 1.1f ? 2 : 1; }

static TArray<FIntPoint> AllowedSizes(const UExplorerViewport& Owner)
{
    return Owner.Resolutions().FilterByPredicate([&Owner](FIntPoint Size){ return Owner.AllowsSize(Size); });
}

static bool Adjustable(const UExplorerViewport& Owner, EField Field)
{
    switch (Field)
    {
    case EField::Upscaler:
#if PLATFORM_MAC
        return RuralMetalFX::Available();
#else
        return Owner.HasDLSS();
#endif
    case EField::Resolution: return AllowedSizes(Owner).Num() > 1;
    default: return true;
    }
}

static FString ValueFor(const UExplorerViewport& Owner, EField Field)
{
    const TCHAR* Characters[] = {TEXT("Twinblast"), TEXT("Kellan"), TEXT("Echo")};
    const TCHAR* Modes[] = {TEXT("Fullscreen"), TEXT("Borderless"), TEXT("Windowed")};
    const TCHAR* Sizes[] = {TEXT("Small"), TEXT("Standard"), TEXT("Large")};
    switch (Field)
    {
    case EField::Upscaler:
#if PLATFORM_MAC
        return RuralMetalFX::Active() ? TEXT("MetalFX Temporal") : TEXT("TSR");
    case EField::RenderScale:
    {
        const TCHAR* Scales[] = {TEXT("50%"), TEXT("58%"), TEXT("67%")};
        return Scales[FMath::Clamp(RuralMetalFX::ScaleIndex(), 0, 2)];
    }
#else
    {
        const TCHAR* Quality[] = {TEXT("Off"), TEXT("Performance"), TEXT("Balanced"), TEXT("Quality"), TEXT("DLAA")};
        return Owner.HasDLSS() ? Quality[FMath::Clamp(Owner.Mode(), 0, 4)] : TEXT("Unavailable");
    }
#endif
    case EField::Detail: return Owner.Detail() ? TEXT("High") : TEXT("Balanced");
    case EField::Cap: return Owner.FrameLimit() ? FString::Printf(TEXT("%d FPS"), Owner.FrameLimit()) : FString(TEXT("Unlocked"));
    case EField::Counter: return Owner.ShowCounter() ? TEXT("On") : TEXT("Off");
    case EField::DisplayMode: return Modes[FMath::Clamp(Owner.Display(), 0, 2)];
    case EField::Resolution:
    {
        const FIntPoint Res = Owner.Resolution();
        return FString::Printf(TEXT("%d \u00d7 %d"), Res.X, Res.Y);
    }
    case EField::Camera: return Owner.IsFirstPerson() ? TEXT("First person") : TEXT("Third person");
    case EField::Character: return Characters[FMath::Clamp(Owner.CharacterIndex(), 0, 2)];
    case EField::MiniMap: return Owner.MiniMapEnabled() ? TEXT("On") : TEXT("Off");
    case EField::Size: return Sizes[MapScaleIndex(Owner.MiniMapScale())];
    case EField::Volume: return FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Owner.MasterVolume() * 100.f));
    default: return {};
    }
}

static void Change(UExplorerViewport& Owner, EField Field, int32 Direction)
{
    if (!Adjustable(Owner, Field)) return;
    switch (Field)
    {
#if PLATFORM_MAC
    case EField::Upscaler: RuralMetalFX::Select(!RuralMetalFX::Active()); break;
    case EField::RenderScale: RuralMetalFX::SelectScale(Wrap(RuralMetalFX::ScaleIndex(), Direction, 3)); break;
#else
    case EField::Upscaler: Owner.ExplorerDLSS(Wrap(Owner.Mode(), Direction, 5)); break;
#endif
    case EField::Detail: Owner.ExplorerDetail(1 - Owner.Detail()); break;
    case EField::Cap:
    {
        const int32 Current = Owner.FrameLimit();
        int32 Index = 0;
        while (Index < UE_ARRAY_COUNT(Limits) && Current != Limits[Index]) ++Index;
        Owner.ExplorerLimit(Limits[Wrap(Index, Direction, UE_ARRAY_COUNT(Limits))]);
        break;
    }
    case EField::Counter: Owner.ExplorerCounter(Owner.ShowCounter() ? 0 : 1); break;
    case EField::DisplayMode: Owner.ExplorerDisplay(Wrap(Owner.Display(), Direction, 3)); break;
    case EField::Resolution:
    {
        const auto Sizes = AllowedSizes(Owner);
        int32 Index = Sizes.IndexOfByKey(Owner.Resolution());
        if (Index == INDEX_NONE) Index = Direction > 0 ? Sizes.Num() - 1 : 0;
        const FIntPoint Size = Sizes[Wrap(Index, Direction, Sizes.Num())];
        Owner.ExplorerResolution(Size.X, Size.Y);
        break;
    }
    case EField::Camera: Owner.ExplorerCamera(); break;
    case EField::Character: Owner.ExplorerCharacter(Wrap(Owner.CharacterIndex(), Direction, 3)); break;
    case EField::MiniMap: Owner.SetMiniMap(!Owner.MiniMapEnabled()); break;
    case EField::Size: Owner.SetMiniMapScale(MapScales[Wrap(MapScaleIndex(Owner.MiniMapScale()), Direction, 3)]); break;
    case EField::Volume: Owner.SetMasterVolume(FMath::Clamp(Owner.MasterVolume() + .05f * Direction, 0.f, 1.f)); break;
    default: break;
    }
}

class SExplorerMenu : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SExplorerMenu) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&, UExplorerViewport* Owner)
    {
        Client = Owner;
        const bool Expanded = Owner->MapExpanded();
        ChildSlot
        [
            SNew(SOverlay)
            + SOverlay::Slot()[ SAssignNew(Shade, SMenuShade) ]
            + SOverlay::Slot()[ Canvas(SAssignNew(Body, SBox), Expanded ? HAlign_Center : HAlign_Left) ]
        ];
        Show(Expanded ? EPage::Atlas : EPage::Pause);
        SetRenderOpacity(.2f);
    }

    virtual bool SupportsKeyboardFocus() const override { return true; }
    virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override
    {
        return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Mouse);
    }
    virtual FReply OnMouseMove(const FGeometry&, const FPointerEvent& Event) override
    {
        if (!Event.GetCursorDelta().IsNearlyZero()) bGamepad = false;
        return FReply::Unhandled();
    }
    virtual FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        if (!Client.IsValid()) return FReply::Unhandled();
        const FKey Key = Event.GetKey();
        bGamepad = Key.IsGamepadKey();
        const bool Up = Key == EKeys::Up || Key == EKeys::W || Key == EKeys::Gamepad_DPad_Up || Key == EKeys::Gamepad_LeftStick_Up;
        const bool Down = Key == EKeys::Down || Key == EKeys::S || Key == EKeys::Gamepad_DPad_Down || Key == EKeys::Gamepad_LeftStick_Down;
        const bool Left = Key == EKeys::Left || Key == EKeys::A || Key == EKeys::Gamepad_DPad_Left || Key == EKeys::Gamepad_LeftStick_Left;
        const bool Right = Key == EKeys::Right || Key == EKeys::D || Key == EKeys::Gamepad_DPad_Right || Key == EKeys::Gamepad_LeftStick_Right;
        if (Up || Down) Selected = Wrap(Selected, Down ? 1 : -1, Blend.Num());
        else if (Left || Right)
        {
            const int32 Dir = Right ? 1 : -1;
            if (Page == EPage::Settings && Options.IsValidIndex(Selected))
            {
                const auto Field = Options[Selected].Field;
                if (!Event.IsRepeat() || Field == EField::Volume) Change(*Client, Field, Dir);
            }
            else if (Atlas && !Event.IsRepeat()) Atlas->ZoomBy(Right ? 2. : .5);
        }
        else if (Event.IsRepeat()) return FReply::Handled();
        else if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right) Back();
        else if (Key == EKeys::Gamepad_Special_Right) Client->ExplorerMenu();
        else if (Key == EKeys::Enter || Key == EKeys::SpaceBar || Key == EKeys::Gamepad_FaceButton_Bottom) Activate(Selected);
        else if (Key == EKeys::Tab || Key == EKeys::Gamepad_Special_Left) Client->QuickMap();
        else if (Page == EPage::Settings && (Key == EKeys::Q || Key == EKeys::Gamepad_LeftShoulder)) SwitchTab(-1);
        else if (Page == EPage::Settings && (Key == EKeys::E || Key == EKeys::Gamepad_RightShoulder)) SwitchTab(1);
        else if (Atlas && (Key == EKeys::Add || Key == EKeys::Equals || Key == EKeys::Gamepad_RightShoulder)) Atlas->ZoomBy(2.);
        else if (Atlas && (Key == EKeys::Subtract || Key == EKeys::Hyphen || Key == EKeys::Gamepad_LeftShoulder)) Atlas->ZoomBy(.5);
        else if (Atlas && (Key == EKeys::Home || Key == EKeys::Gamepad_FaceButton_Left)) Atlas->ZoomBy(0.);
        else if (Key == EKeys::M || Key == EKeys::N) Change(*Client, EField::Character, 1);
        else if (Key == EKeys::H) Change(*Client, EField::MiniMap, 1);
        else if (Key == EKeys::V || Key == EKeys::Gamepad_FaceButton_Top) Client->ExplorerCamera();
#if PLATFORM_MAC
        else if (Key == EKeys::F6) RuralMetalFX::Select(false);
        else if (Key == EKeys::F7) RuralMetalFX::Select(true);
#else
        else if (Key == EKeys::F6) Client->ExplorerDLSS(2);
        else if (Key == EKeys::F7) Client->ExplorerDLSS(3);
        else if (Key == EKeys::F8) Client->ExplorerDLSS(4);
#endif
        else if (const int32 Number = UExplorerViewport::TravelKey(Key)) Client->ExplorerMap(Number);
        else return FReply::Unhandled();
        return FReply::Handled();
    }

    virtual void Tick(const FGeometry&, double, float Delta) override
    {
        // Slate time runs while gameplay is paused. Use a short ease-out on
        // entry, then settle without a continuing background animation.
        if (Opening < 1.f)
        {
            Opening = FMath::Min(1.f, Opening + Delta / .18f);
            SetRenderOpacity(1.f - .8f * FMath::Square(1.f - Opening));
        }
        if (Reveal < 1.f)
        {
            Reveal = FMath::Min(1.f, Reveal + Delta / .19f);
            const float Remaining = FMath::Square(1.f - Reveal);
            Body->SetRenderOpacity(1.f - .85f * Remaining);
            Body->SetRenderTransform(TOptional<FSlateRenderTransform>(FSlateRenderTransform(FVector2f(-12.f * Remaining, 0))));
        }
        for (int32 I = 0; I < Blend.Num(); ++I)
            Blend[I] = FMath::FInterpConstantTo(Blend[I], Selected == I ? 1.f : 0.f, Delta, 8.5f);
    }

#if !UE_BUILD_SHIPPING
    bool ZoomForCheck()
    {
        if (!Atlas) return false;
        const bool bValid=Atlas->CheckLayout();
        Atlas->ZoomBy(2.);
        return bValid;
    }
    bool ClickForCheck(int32 Key) { return Atlas && Atlas->ClickForCheck(Key); }
    bool DetailForCheck()
    {
        Tab = ETab::Graphics;
        Show(EPage::Settings);
        const int32 Row = Options.IndexOfByPredicate([](const FOption& Entry){ return Entry.Field == EField::Detail; });
        if (Row == INDEX_NONE) return false;
        Selected = Row;
        Activate(Row);
        return true;
    }
#endif
private:
    TWeakObjectPtr<UExplorerViewport> Client;
    TSharedPtr<SMenuShade> Shade;
    TSharedPtr<SBox> Body;
    TSharedPtr<SAtlas> Atlas;
    TSharedPtr<FSurvey> Survey;
    TArray<FOption> Options;
    TArray<float> Blend;
    EPage Page = EPage::Pause;
    ETab Tab = ETab::Graphics;
    int32 Selected = 0;
    float Opening = 0.f;
    float Reveal = 0.f;
    bool bGamepad = false;

    void Show(EPage Next, int32 First = 0)
    {
        if (!Client.IsValid()) return;
        Page = Next;
        Shade->Show(Page);
        Options.Reset();
        int32 Count = 3;
        if (Page == EPage::Atlas)
        {
            Survey = MakeShared<FSurvey>(Client.Get());
            SAssignNew(Atlas, SAtlas, Client.Get(), Survey.ToSharedRef());
            Count = Survey->Stops.Num();
        }
        else if (Page == EPage::Settings)
        {
            Options = OptionsFor(Tab);
            Count = Options.Num();
            if (Count > 1 && !Adjustable(*Client, Options[0].Field)) First = 1;
        }
        else if (Page == EPage::ConfirmQuit) Count = 2;
        Blend.Init(0.f, Count);
        Selected = First;
        if (Blend.IsValidIndex(First)) Blend[First] = 1.f;
        Reveal = 0.f;
        Body->SetRenderOpacity(.15f);
        if (Page == EPage::Atlas) Body->SetContent(MapPage());
        else if (Page == EPage::Settings) Body->SetContent(SettingsPage());
        else Body->SetContent(PausePage());
    }

    void SwitchTab(int32 Direction)
    {
        Tab = ETab(Wrap(int32(Tab), Direction, int32(ETab::Count)));
        Show(EPage::Settings);
    }

    void Back()
    {
        if (Page == EPage::Settings) Show(EPage::Pause, 1);
        else if (Page == EPage::ConfirmQuit) Show(EPage::Pause);
        else if (Client.IsValid()) Client->ExplorerMenu();
    }

    void Activate(int32 Index)
    {
        if (!Client.IsValid() || !Blend.IsValidIndex(Index)) return;
        switch (Page)
        {
        case EPage::Pause:
            if (Index == 0) Client->ExplorerMenu();
            else Show(Index == 1 ? EPage::Settings : EPage::ConfirmQuit);
            break;
        case EPage::ConfirmQuit:
            if (Index == 0) Back();
            else Client->QuitGame();
            break;
        case EPage::Settings:
            Change(*Client, Options[Index].Field, 1);
            break;
        case EPage::Atlas:
            Client->ExplorerMap(Survey->Stops[Index].Key);
            break;
        }
    }

    float Light(int32 Row) const { return Blend.IsValidIndex(Row) ? Blend[Row] : 0.f; }

    TSharedRef<SWidget> Button(TSharedRef<SWidget> Face, TFunction<void()> Action, int32 Row = INDEX_NONE)
    {
        return SNew(SButton).ButtonStyle(FlatButton()).IsFocusable(false).ContentPadding(0)
            .HAlign(HAlign_Fill).VAlign(VAlign_Fill).Cursor(EMouseCursor::Hand)
            .OnHovered_Lambda([this, Row]{ if (Blend.IsValidIndex(Row)) Selected = Row; })
            .OnClicked_Lambda([Action = MoveTemp(Action)]{ Action(); return FReply::Handled(); })[ Face ];
    }

    TSharedRef<SWidget> BackButton(const TCHAR* Caption)
    {
        return Button(
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ SNew(SMark, EMark::Left) ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(9,12,16,12)[ HintText(Caption) ],
            [this]{ Back(); });
    }

    TSharedRef<SWidget> Guide(const TCHAR* Keyboard, const TCHAR* Pad)
    {
        return SNew(STextBlock).ColorAndOpacity(Sage).Font(Font(12, "Regular", 15))
            .Text_Lambda([this, Keyboard, Pad]{ return FText::FromString(bGamepad ? Pad : Keyboard); });
    }

    TSharedRef<SWidget> PausePage()
    {
        const bool Confirm = Page == EPage::ConfirmQuit;
        const TCHAR* Items[] = {TEXT("Resume"), TEXT("Settings"), TEXT("Quit")};
        auto Choices = SNew(SVerticalBox);
        for (int32 I = 0; I < Blend.Num(); ++I)
        {
            const TCHAR* Caption = Confirm ? (I == 0 ? TEXT("Cancel") : TEXT("Quit to desktop")) : Items[I];
            auto Face = SNew(SBox).WidthOverride(342).HeightOverride(67).VAlign(VAlign_Center)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [
                    SNew(SBox).HeightOverride(2.f)
                    .WidthOverride_Lambda([this, I]{ return FOptionalSize(36.f * Light(I)); })
                    [
                        SNew(SImage).Image(White()).ColorAndOpacity_Lambda([this, I]{ return FSlateColor(Alpha(Straw, Light(I))); })
                    ]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                .Padding(TAttribute<FMargin>::CreateLambda([this, I]{ return FMargin(16.f * Light(I), 0.f, 0.f, 0.f); }))
                [
                    SNew(STextBlock).Text(FText::FromString(Caption)).Font(Font(23, "Regular"))
                    .ColorAndOpacity_Lambda([this, I]{ return FSlateColor(FMath::Lerp(Sage, Straw, Light(I))); })
                ]
            ];
            Choices->AddSlot().AutoHeight()[ Button(Face, [this, I]{ Activate(I); }, I) ];
        }
        return SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(144,0,0,18)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()
            [ Heading(Confirm ? TEXT("ASTER VALE") : TEXT("PAUSED"), Confirm ? TEXT("Leave the valley?") : TEXT("Aster Vale"), Confirm ? 39 : 55) ]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(2,56,0,0)[ Choices ]
        ];
    }

    TSharedRef<SWidget> VolumeControl()
    {
        const auto Ref = Client;
        // SetMasterVolume persists the preference. Commit once on release so
        // a long drag cannot trigger a file write on every mouse move.
        const auto Draft = MakeShared<TOptional<float>>();
        auto Volume = [Ref, Draft] { return Draft->Get(Ref.IsValid() ? Ref->MasterVolume() : 0.f); };
        return SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(3,0,14,0)
            [
                SNew(SSlider).Style(VolumeStyle()).IsFocusable(false).Value_Lambda(Volume)
                    .SliderBarColor(Alpha(Linen, .38f)).SliderHandleColor(Straw)
                    .StepSize(.01f).MouseUsesStep(true)
                    .OnValueChanged_Lambda([Draft](float Value){ *Draft = FMath::RoundToFloat(Value * 100.f) / 100.f; })
                    .OnMouseCaptureEnd_Lambda([Ref, Draft]{
                        if (Ref.IsValid() && Draft->IsSet()) Ref->SetMasterVolume(Draft->GetValue());
                        Draft->Reset();
                    })
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(SBox).WidthOverride(62).HAlign(HAlign_Right)
                [
                    SNew(STextBlock).ColorAndOpacity(Straw).Font(Font(16, "Medium"))
                        .Text_Lambda([Volume]{ return FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Volume() * 100.f))); })
                ]
            ];
    }

    TSharedRef<SWidget> Stepper(int32 I, int32 Direction)
    {
        const auto Field = Options[I].Field;
        return SNew(SBox).WidthOverride(56)
        [
            SNew(SBox).Visibility_Lambda([Ref = Client, Field]{
                return Ref.IsValid() && Adjustable(*Ref, Field) ? EVisibility::Visible : EVisibility::Hidden;
            })
            [
                Button(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)
                    [ SNew(SMark, Direction < 0 ? EMark::Left : EMark::Right) ],
                    [Ref = Client, Field, Direction]{ if (Ref.IsValid()) Change(*Ref, Field, Direction); }, I)
            ]
        ];
    }

    TSharedRef<SWidget> OptionRow(int32 I)
    {
        const auto Field = Options[I].Field;
        const auto Ref = Client;
        auto Current = SNew(SBox).WidthOverride(234);
        if (Field == EField::Volume) Current->SetContent(VolumeControl());
        else
        {
            Current->SetContent(Button(
                SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [
                    SNew(STextBlock).Font(Font(16, "Medium"))
                        .ColorAndOpacity_Lambda([this, I]{ return FSlateColor(FMath::Lerp(Linen, Straw, Light(I))); })
                        .Text_Lambda([Ref, Field]{ return Ref.IsValid() ? FText::FromString(ValueFor(*Ref, Field)) : FText::GetEmpty(); })
                ],
                [this, I]{ Activate(I); }, I));
            Current->SetEnabled(TAttribute<bool>::CreateLambda([Ref, Field]{ return Ref.IsValid() && Adjustable(*Ref, Field); }));
        }
        return SNew(SBox).HeightOverride(67)
        [
            SNew(SBorder).BorderImage(White()).Padding(0)
            .BorderBackgroundColor_Lambda([this, I]{ return FSlateColor(Alpha(Wash, Wash.A * Light(I))); })
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1)
                [
                    Button(SNew(SBox).VAlign(VAlign_Center).Padding(21,0,0,0)
                        [ Label(Options[I].Name, 16) ], [this, I]{ Activate(I); }, I)
                ]
                + SHorizontalBox::Slot().AutoWidth()[ Stepper(I, -1) ]
                + SHorizontalBox::Slot().AutoWidth()[ Current ]
                + SHorizontalBox::Slot().AutoWidth()[ Stepper(I, 1) ]
            ]
        ];
    }

    TSharedRef<SWidget> Controls() const
    {
        struct FBinding { const TCHAR* Action; const TCHAR* Keys; const TCHAR* Pad; };
        const FBinding Rows[] = {
            {TEXT("Walk"), TEXT("W A S D"), TEXT("Left stick")},
            {TEXT("Look"), TEXT("Mouse"), TEXT("Right stick")},
            {TEXT("Sprint"), TEXT("Hold Shift"), TEXT("Hold LB")},
            {TEXT("Jump"), TEXT("Space"), TEXT("A")},
            {TEXT("Crouch"), TEXT("C"), TEXT("B")},
            {TEXT("Observe"), TEXT("Hold right mouse"), TEXT("Hold RB")},
            {TEXT("Interact"), TEXT("E   ·   T to ask"), TEXT("X")},
            {TEXT("Dive / rise"), TEXT("C   ·   Space"), TEXT("LT   ·   RT")},
            {TEXT("Camera"), TEXT("V"), TEXT("Y")},
            {TEXT("Character"), TEXT("M or N"), TEXT("Settings")},
            {TEXT("Minimap"), TEXT("H"), TEXT("D-pad right")},
            {TEXT("Map"), TEXT("Tab"), TEXT("View")},
            {TEXT("Travel"), TEXT("1\u20138"), TEXT("Map")},
            {TEXT("Ride / stop"), TEXT("E   ·   Space"), TEXT("X   ·   LT")},
            {TEXT("Pedal / bell"), TEXT("W   ·   Q"), TEXT("RT   ·   RB")},
            {TEXT("Dismount"), TEXT("E"), TEXT("X")},
            {TEXT("Haptics"), TEXT("F9"), TEXT("")},
            {TEXT("Pause"), TEXT("Esc"), TEXT("Menu")}
        };
        auto Columns = SNew(SHorizontalBox);
        for (int32 Col = 0; Col < 2; ++Col)
        {
            auto Actions = SNew(SVerticalBox);
            Columns->AddSlot().FillWidth(1).Padding(Col ? 25 : 0,0,Col ? 0 : 25,0)[ Actions ];
            constexpr int32 Half=UE_ARRAY_COUNT(Rows)/2;
            static_assert(Half*2==UE_ARRAY_COUNT(Rows));
            for (int32 I = 0; I < Half; ++I)
            {
                const auto& Row = Rows[Col * Half + I];
                Actions->AddSlot().AutoHeight()
                [
                    SNew(SBox).HeightOverride(38).VAlign(VAlign_Center)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1)[ Label(Row.Action, 14) ]
                        + SHorizontalBox::Slot().AutoWidth()[ Label(Row.Keys, 13, Straw, "Medium") ]
                        + SHorizontalBox::Slot().AutoWidth().Padding(15,0,0,0)
                        [
                            SNew(SBox).WidthOverride(109).HAlign(HAlign_Right)[ Label(Row.Pad, 13, Sage) ]
                        ]
                    ]
                ];
            }
        }
        return Columns;
    }

    TSharedRef<SWidget> SettingsPage()
    {
        auto Tabs = SNew(SHorizontalBox);
        const TCHAR* Names[] = {TEXT("Graphics"), TEXT("Display"), TEXT("Exploration"), TEXT("Audio"), TEXT("Controls")};
        for (int32 I = 0; I < int32(ETab::Count); ++I)
        {
            const bool Active = int32(Tab) == I;
            Tabs->AddSlot().AutoWidth().Padding(0,0,43,0)
            [
                Button(SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0,13,0,14)
                    [
                        SNew(STextBlock).Text(FText::FromString(Names[I])).Font(Font(16, "Medium"))
                            .ColorAndOpacity(Active ? FSlateColor(Straw) : FSlateColor::UseForeground())
                    ]
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(SBox).HeightOverride(2)
                        [ SNew(SImage).Image(White()).ColorAndOpacity(Active ? Straw : FLinearColor::Transparent) ]
                    ],
                    [this, I]{ if (int32(Tab) != I) SwitchTab(I - int32(Tab)); })
            ];
        }
        auto Fields = SNew(SVerticalBox);
        if (Tab == ETab::Controls) Fields->AddSlot().AutoHeight()[ Controls() ];
        for (int32 I = 0; I < Options.Num(); ++I)
        {
            Fields->AddSlot().AutoHeight()[ OptionRow(I) ];
            Fields->AddSlot().AutoHeight()[ Divider() ];
        }
        if (!Options.IsEmpty())
        {
            Fields->AddSlot().AutoHeight().Padding(0,21,0,0)
            [
                SNew(STextBlock).Font(Font(13)).ColorAndOpacity(Sage)
                .Text_Lambda([this]{
                    if (!Client.IsValid() || !Options.IsValidIndex(Selected)) return FText::GetEmpty();
                    const auto& Entry = Options[Selected];
                    if (Entry.Field == EField::Upscaler && !Adjustable(*Client, Entry.Field))
                        return FText::FromString(TEXT("This display adapter does not support this upscaler."));
                    if (Entry.Field == EField::Resolution && !Adjustable(*Client, Entry.Field))
                        return FText::FromString(TEXT("Change display mode to choose a different resolution."));
                    return FText::FromString(Entry.Hint);
                })
            ];
        }
        return SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(137,0,0,0)
        [
            SNew(SBox).WidthOverride(847)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[ Heading(TEXT("ASTER VALE"), TEXT("Settings"), 40) ]
                + SVerticalBox::Slot().AutoHeight().Padding(0,33,0,0)[ Tabs ]
                + SVerticalBox::Slot().AutoHeight()[ Divider() ]
                + SVerticalBox::Slot().AutoHeight().Padding(0,25,0,0)
                [ SNew(SBox).HeightOverride(FieldsHeight)[ Fields ] ]
                + SVerticalBox::Slot().AutoHeight()[ Divider() ]
                + SVerticalBox::Slot().AutoHeight().Padding(0,12,0,0)
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth()[ BackButton(TEXT("Back")) ]
                    + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Right).VAlign(VAlign_Center)
                    [
                        Guide(TEXT("Q / E   Categories         Arrows   Navigate         Esc   Back"),
                              TEXT("LB / RB   Categories         D-pad   Navigate         B   Back"))
                    ]
                ]
            ]
        ];
    }

    TSharedRef<SWidget> MapPage()
    {
        auto Stops = SNew(SVerticalBox);
        for (int32 I = 0; I < Survey->Stops.Num(); ++I)
        {
            const FStop& Stop = Survey->Stops[I];
            Stops->AddSlot().AutoHeight()
            [
                Button(SNew(SBox).HeightOverride(53)
                [
                    SNew(SBorder).BorderImage(White()).Padding(15,0).VAlign(VAlign_Center)
                    .BorderBackgroundColor_Lambda([this, I]{ return FSlateColor(Alpha(Wash, Light(I) * Wash.A)); })
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0,0,22,0)
                        [ Label(FString::FromInt(Stop.Key), 13, Straw, "Medium") ]
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                        [
                            SNew(STextBlock).Text(FText::FromString(Stop.Name)).Font(Font(16))
                                .ColorAndOpacity_Lambda([this,I]{ return FSlateColor(FMath::Lerp(Linen, Straw, Light(I))); })
                        ]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Label(Stop.Distance, 13, Sage) ]
                    ]
                ], [this, I]{ Activate(I); }, I)
            ];
            Stops->AddSlot().AutoHeight()[ Divider() ];
        }
        auto Zoom = [this](EMark Icon, double Factor) {
            return Button(SNew(SBox).HeightOverride(48).WidthOverride(53).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [ SNew(SMark, Icon) ], [this, Factor]{ Atlas->ZoomBy(Factor); });
        };
        return SNew(SBox).Padding(77,67)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(SBorder).BorderImage(White()).BorderBackgroundColor(Rule).Padding(1)
                [ SNew(SBox).WidthOverride(764).HeightOverride(764)[ Atlas.ToSharedRef() ] ]
            ]
            + SHorizontalBox::Slot().FillWidth(1).Padding(78,0,24,0).VAlign(VAlign_Center)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[ Heading(TEXT("VALLEY MAP"), Survey->Name, 37) ]
                + SVerticalBox::Slot().AutoHeight().Padding(0,38,0,17)
                [ Label(TEXT("FAST TRAVEL"), 11, Sage, "Medium", 180) ]
                + SVerticalBox::Slot().AutoHeight()[ Divider() ]
                + SVerticalBox::Slot().AutoHeight()[ Stops ]
                + SVerticalBox::Slot().AutoHeight().Padding(0,23,0,0)
                [
                    Guide(TEXT("Drag to pan       Scroll to zoom       Enter to travel"),
                        TEXT("D-pad to select       LB / RB to zoom       A to travel"))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0,32,0,0)
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth()[ BackButton(TEXT("Close map")) ]
                    + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Right)
                    [
                        Button(SNew(SBox).Padding(14,0).VAlign(VAlign_Center)[ HintText(TEXT("Overview")) ],
                            [this]{ Atlas->ZoomBy(0.); })
                    ]
                    + SHorizontalBox::Slot().AutoWidth()[ Zoom(EMark::Minus, .5) ]
                    + SHorizontalBox::Slot().AutoWidth()[ Zoom(EMark::Plus, 2.) ]
                ]
            ]
        ];
    }
};
}

#if !UE_BUILD_SHIPPING
bool ZoomMapForCheck(TSharedPtr<SWidget> Panel)
{
    return Panel && StaticCastSharedPtr<ValeUI::SExplorerMenu>(Panel)->ZoomForCheck();
}
bool ClickMapForCheck(TSharedPtr<SWidget> Panel, int32 Key)
{
    return Panel && StaticCastSharedPtr<ValeUI::SExplorerMenu>(Panel)->ClickForCheck(Key);
}
bool ChangeDetailForCheck(TSharedPtr<SWidget> Panel)
{
    return Panel && StaticCastSharedPtr<ValeUI::SExplorerMenu>(Panel)->DetailForCheck();
}
#endif

TSharedRef<SWidget> MakeStationHint(UExplorerViewport* Client)
{
    using namespace ValeUI;
    const TWeakObjectPtr<UExplorerViewport> Ref(Client);
    return Canvas(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0,0,0,55)
        .Visibility_Lambda([Ref]{ return Ref.IsValid() && !Ref->StationHint().IsEmpty() ?
            EVisibility::HitTestInvisible : EVisibility::Collapsed; })
        [
            SNew(SBorder).BorderImage(CaptionBrush()).Padding(23,13)
            [
                SNew(STextBlock).ColorAndOpacity(Linen).Font(Font(15, "Medium"))
                .Justification(ETextJustify::Center).WrapTextAt(735.f)
                .Text_Lambda([Ref]{ return Ref.IsValid() ? Ref->StationHint() : FText::GetEmpty(); })
            ]
        ]);
}

TSharedRef<SWidget> MakeCounter(UExplorerViewport* Client)
{
    using namespace ValeUI;
    const TWeakObjectPtr<UExplorerViewport> Ref(Client);
    return Canvas(SNew(SBox).HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(23)
        .Visibility_Lambda([Ref]{ return Ref.IsValid() && Ref->ShowCounter() ?
            EVisibility::HitTestInvisible : EVisibility::Collapsed; })
        [
            SNew(SBorder).BorderImage(CaptionBrush()).Padding(13,6)
            [
                SNew(STextBlock).ColorAndOpacity(Linen).Font(Font(12, "Medium"))
                .Text_Lambda([Ref]{ return Ref.IsValid() ? Ref->CounterText() : FText::GetEmpty(); })
            ]
        ], HAlign_Right);
}

TSharedRef<SWidget> MakePanel(UExplorerViewport* Client)
{
    return SNew(ValeUI::SExplorerMenu, Client);
}
}
