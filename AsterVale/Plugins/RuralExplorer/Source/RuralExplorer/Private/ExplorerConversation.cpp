#include "ExplorerViewport.h"
#include "ValeStyle.h"
#include "ValeWorld.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SBoxPanel.h"

bool AValeWorld::CanAsk() const
{
    return Life.CanAsk();
}

bool AValeWorld::Ask(int32 Index, const FString& Words)
{
    if (Index != TalkPartner || Index != Nearby() || !State().People.IsValidIndex(Index)) return false;
    FString Line;
    const bool bSent = CanDiscussMill(Index) &&
        Words.Equals(FValeLife::SampleQuestion, ESearchCase::CaseSensitive) ?
        Life.DiscussMill(Index, Line) : Life.Ask(Index, Words, Line);
    if (!Line.IsEmpty())
    {
        Reply = State().People[Index].Name + TEXT("    ") + Line;
        Speaker = Index;
        TalkUntil = GetWorld()->GetTimeSeconds() + 7.;
    }
    return bSent;
}

namespace Explorer::Conversation
{
using namespace ValeUI;

static const TCHAR* const Topics[] = {
    TEXT("What keeps you busy here?"), TEXT("How is the crossing?"),
    TEXT("How are the grain stores?"), TEXT("Have we met before?")
};

// Reading a topic has no side effects. These lines only use what this
// resident might know through their own trade, meetings and river warnings.
static FString Answer(const FValeState& World, const FValeResident& Who, int32 Choice)
{
    const bool Farm = Who.Id == TEXT("iona");
    const bool Mill = Who.Id == TEXT("tom");
    if (Choice == 0)
    {
        const auto& R=World.Rush;
        if (Who.Place == EValePlace::Fen)
        {
            if (Farm)
                return R.Stake ? TEXT("Four bundles will do. I'll use a little of your red wool to bind the edge.")
                               : TEXT("I take one bed each year. Tell Nell if you want the middle strip left for the birds.");
            if (R.Stake) return TEXT("There's your mark. Once we leave, watch for the birds slipping back into those stems.");
            return R.bCanMark ? TEXT("See that little cup of straw? Tie some wool with me before half past five and we'll spare the strip.")
                              : TEXT("I check the rushes for nests. Come back at a quarter to five to mark a strip with me.");
        }
        if (Who.Place == EValePlace::Frame)
        {
            if (R.bCarrying) return TEXT("These go on the rail at Greenbank. They need a day of sun and a bit of wind.");
            if (World.Rain>=.35f) return TEXT("The knots slip in the wet. I'll wait for the rain to pass.");
            return R.Stake ? TEXT("See the red diamonds? I learnt that binding at my loom. A narrower screen needs a tight edge.")
                           : TEXT("Six bundles. I'll stitch the wide edge in green, then bend it over the grain.");
        }
        if (Who.Place == EValePlace::Home)
        {
            if (World.Hour>=19.f)
            {
                if (Farm) return TEXT("That little doll above my pillow is the last sheaf of the harvest. My mother showed me how to plait her.");
                if (Mill) return TEXT("I've a letter to answer. I keep it tucked behind the brass reading glasses over my bed.");
                return TEXT("I whittled that duck above my bed from a piece of alder. I copied the drakes at Snipe Fen.");
            }
            if (Farm && (World.bFordClosed || World.Rain > .35f))
                return TEXT("The grain's under cover. While we wait, I can finish the red border on my loom at Greenbank.");
            if (Mill && (World.bFeedChoked || World.bFordClosed))
                return TEXT("While the stones stand idle I mend sacks. I can feel the loose stitches even by candlelight.");
            if (Farm)
                return TEXT("See the diamonds on my loom at Greenbank? My grandmother taught me the pattern. I've another row to finish.");
            if (Mill)
                return TEXT("There's a cut loaf on my table at Millers Row. I always bake the first flour myself. Look how fine the crumb is.");
            return TEXT("I mark the two ways across in red on my chart at the Toll House. The dividers span the ford and Bell Bridge.");
        }
        if (Who.Place == EValePlace::Market && World.MarketTurn >= 0)
        {
            if (Farm)
                return World.bCarryingGrain ? TEXT("Tom and I are counting sacks. Don't let us count yours twice.")
                                             : TEXT("Tom and I are settling the next grind. I need enough seed left in the barn for spring.");
            if (Mill) return TEXT("Iona and I are weighing up one last run. Fresh grain or a turn of the stones. It depends what she can spare.");
            return TEXT("I came to give them my reading. If it's rising fast, I want that cart left here.");
        }
        if (World.Hour >= 6.f && World.Hour < 9.f && !World.bFordClosed && !World.bFeedChoked && World.Rain < .35f)
        {
            if (Farm && Who.Place == EValePlace::Field)
                return TEXT("I bind the sheaves with a weaver's knot. You can see where I learnt it, at the loom inside Greenbank.");
            if (Mill && Who.Place == EValePlace::Mill && World.MillStock)
                return TEXT("I'm dressing the stones for a finer flour. Have a look at the crumb in the cut loaf on my table at Millers Row.");
            if (!Farm && !Mill && Who.Place == EValePlace::Bank)
                return TEXT("I'm checking the high-water marks. Both ways across are drawn in red on my chart at the Toll House.");
        }
        if (Farm)
        {
            if (R.Rack && !R.bFinished)
            {
                if (R.Ready) return TEXT("The rushes are dry. I'll make a start at Greenbank after five if the weather holds.");
                return World.Rain>=.2f ? TEXT("Every shower puts me back. Feel the rushes on the rail at Greenbank. Still damp.")
                                       : TEXT("I stood the bundles at Greenbank. When the tops turn gold I'll weave them over the grain.");
            }
            if (World.bFordClosed) return TEXT("I've put the grain under cover. Even a small load is a long walk round by the high bridge.");
            if (World.Rain > .35f) return TEXT("Feel the husks after a shower. If they cling to your fingers, it's too soon to put them in a sack.");
            if (Who.Place == EValePlace::Market) return TEXT("I'm trading seed today. I keep a little of last year's crop in case the new seed takes poorly.");
            if (Who.Place == EValePlace::Mill) return TEXT("Tom takes the grain. I take a good look at his flour. You can learn a lot about a field from a loaf.");
            return TEXT("My grandmother used to walk the long furrows at Greenbank. I do the same, checking where the birds have been.");
        }
        if (Mill)
        {
            if (World.bFeedChoked || World.bFordClosed) return TEXT("The stones are idle. I've a pile of torn sacks to mend while Nell sees to the river.");
            if (!World.MillStock) return TEXT("I'm looking for grain. A wheel can turn all day without putting bread on the table.");
            if (Who.Place == EValePlace::Market) return TEXT("I take flour orders here. The trick is remembering who asked for a finer grind.");
            return TEXT("Listen to the stones at the Threadmill. A little grit changes the note long before you can see it in the flour.");
        }
        if (World.bFeedChoked) return TEXT("The river has packed the mill feed with branches. Tom can't grind until I've seen to them.");
        if (R.Tide && !R.Cut && World.BridgeOpened && !World.bFordClosed &&
            (World.Season==TEXT("Spring") || World.Season==TEXT("Summer")))
            return R.Stake ? TEXT("Your red wool is still on the peg. We'll try Snipe Fen again on a clear afternoon.")
                           : TEXT("If the water stays low we'll walk to Snipe Fen. Meet me there at a quarter to five.");
        return TEXT("I read the dark lines on the stones, then I walk up to the ford. The river tells a different story at each bend.");
    }
    if (Choice == 1)
    {
        if (World.BridgeOpened)
        {
            if (World.bFordClosed)
            {
                if (Farm) return TEXT("The ford's under. I can still carry a sack on foot. Nell's four lamps mark the way over Bell Bridge.");
                if (Mill) return TEXT("The ford's under. Take Bell Bridge. Look for the two pairs of lamps high above the current.");
                return TEXT("The ford's under water. Follow the high path to Bell Bridge. I put two lamps at each end.");
            }
            if (World.bFeedChoked) return TEXT("The ford's open. Branches still choke the wheel race. Cross at the four lamps on Bell Bridge.");
            if (Farm) return TEXT("The ford's open to carts. After dark I'll take the long way by the lamps on Bell Bridge.");
            if (Mill) return TEXT("The ford's open. Come back at dusk and look for four lamps on Bell Bridge. One for each corner.");
            if (World.Daylight < .24f) return TEXT("The ford's open, but I took a lamp to each corner of Bell Bridge for nights like this. Follow the light.");
            return TEXT("The ford's open. I put four lamps on Bell Bridge, two on each bank. Pass by at dusk and you'll see them burning.");
        }
        if (World.BridgeFunded && !Farm && !Mill)
        {
            if (World.bFordClosed) return TEXT("Stay off the low ford. I've four lamps for Bell Bridge. They'll have to wait until the water drops.");
            if (World.bFeedChoked) return TEXT("The ford's open. I have the lamps for Bell Bridge, but the mill feed needs clearing first.");
            return World.BridgeWork ? TEXT("The ford's open. I've made a start on the fittings. Bell Bridge will have a lamp at each corner.")
                                    : TEXT("The ford's open. I've four lamps ready for Bell Bridge. I'll start when I can spare the time.");
        }
        if (World.BridgeRequested && !World.BridgeFunded && !Farm)
        {
            if (World.bFordClosed)
                return Mill ? TEXT("The ford's under. I asked Nell for lamps on Bell Bridge. A hand with the grain could free up ours.")
                            : TEXT("The low ford's under. Take Bell Bridge. Tom wants it lit at night. We're looking for lamps to spare.");
            return Mill ? TEXT("The ford's open again. If we sell enough flour, I'll trade a measure for lamps on Bell Bridge.")
                        : TEXT("The ford's open for now. Tom wants four lamps on Bell Bridge. He could use a hand with the grain.");
        }
        if (World.bFordClosed)
        {
            if (Farm) return TEXT("No cart's getting through the low ford today. The high bridge is the way across.");
            if (Mill) return TEXT("The low ford's under. Take the high path, even if it means I wait another hour for my grain.");
            return TEXT("The ford is under water. Stay on the high path and cross at the bridge.");
        }
        if (World.bFeedChoked) return TEXT("The low ford has opened again. The mill feed is still choked with branches.");
        if (World.River > .54f || World.Rain > .4f)
            return Farm ? TEXT("The ford's open for now. I keep a weather eye on the ridge before I load the cart.")
                        : TEXT("The ford's still open. Keep an eye on the gauge. Rain on the ridge takes time to reach us.");
        if (Farm) return TEXT("The low ford's open. Follow the lane past the fields and listen for the water over the stones.");
        if (Mill) return TEXT("The low ford is open. The bridge is a longer walk, but it does keep the flour dry.");
        if (World.Hour>=6.f && World.Hour<10.f)
            return TEXT("The ford's open. Go 250 yards upstream from the old spruce crossing above Greywood. I fill my jug at the spring under the rockfall.");
        return TEXT("The low ford is open. See the eddies behind those stones? I use them to judge a change in the current.");
    }
    if (Choice == 2)
    {
        if (World.bCarryingGrain) return Mill ? TEXT("That's Iona's blue stitch. Speak to me with the sack and I'll check the store.")
            : TEXT("Tom will recognise the blue thread on your sack. Look for him at the Threadmill or the square.");
        if (World.Rush.Saved)
        {
            if (Farm) return FString::Printf(TEXT("I've %d %s at Greenbank. Your red binding kept one extra sack dry in the rain."),
                World.Grain, World.Grain==1 ? TEXT("sack") : TEXT("sacks"));
            if (Mill) return FString::Printf(TEXT("The mill holds %d of grain and %d of flour. Iona saved an extra sack under your red edge."),
                World.MillStock, World.Flour);
            return TEXT("We spared a nesting strip and Iona still saved a sack. Look for red diamonds over the grain at Greenbank.");
        }
        if (Farm)
        {
            if (!World.Grain) return TEXT("There's nothing left in my store. The next load will have to come from the fields.");
            if (World.Rush.Screen)
                return FString::Printf(TEXT("I've %d %s under the rushes at Greenbank. %s"),World.Grain,
                    World.Grain==1 ? TEXT("sack") : TEXT("sacks"),World.Rush.Border==2 ?
                    TEXT("I tied the edge with your red wool.") : TEXT("Look for the wide edge stitched in green."));
            if (World.Grain == 1) return TEXT("One sack left in my store. I mark mine with blue thread so Tom can tell them apart.");
            return FString::Printf(TEXT("I've %d sacks in the dry at Greenbank. Every one has my blue stitching round the neck."), World.Grain);
        }
        if (Mill)
        {
            if (!World.MillStock) return TEXT("I've run through the last sack. Ask Iona at Greenbank if there's any grain to spare.");
            return FString::Printf(TEXT("I've %d %s of grain in the mill and %d of flour set aside. I count them twice before supper."),
                World.MillStock, World.MillStock == 1 ? TEXT("sack") : TEXT("sacks"), World.Flour);
        }
        return World.bFordClosed ? TEXT("Iona's cart has to wait until the ford opens. A person on foot can still take a sack by the bridge.")
                                 : TEXT("I watch for Iona's cart on the crossing. If you want an exact count, ask Tom at the mill.");
    }
    if (!Who.Meetings)
    {
        if (Farm) return TEXT("I don't think so. Iona Bell, from Greenbank. My family has worked those fields for years.");
        if (Mill) return TEXT("I think I'd remember. Tom Alder. Look for the cap when you come by the mill.");
        return TEXT("First time, I think. I'm Nell Reed. If the water comes up, look for me at the crossing.");
    }
    if (Who.LastHelpDay > 0 && (Farm || Mill))
    {
        if (Who.LastHelpDay == World.Day)
            return Farm ? TEXT("You got my sack to Tom today. I'll sleep better for knowing it's in the dry.")
                        : TEXT("You brought me Iona's grain today. I'd know that blue thread in the dark.");
        return Farm ? TEXT("You once carried my grain to the mill. I still put the same blue loop through every sack.")
                    : TEXT("You brought that sack from Greenbank. Iona heard about it before I'd even shaken the dust off.");
    }
    if (Who.Trust >= 5 && (Farm || Mill))
        return Farm ? TEXT("I'd know you anywhere. It's a comfort to see a familiar face when the fields need tending.")
                    : TEXT("I'd remember you even through a cloud of flour. You're a familiar face at the mill now.");
    if (World.bCarryingGrain && Farm) return TEXT("Of course. You're carrying my grain. The little loop in the blue thread is how I knew.");
    if (Who.Meetings == 1) return TEXT("Once before. I remember you stopping to speak to me.");
    return Farm ? TEXT("We've spoken a few times. Next time you pass Greenbank, look for the swallows above the furrows.")
                : Mill ? TEXT("We've spoken before. I'm better with faces than I am with names.")
                       : TEXT("We have. I look out for familiar faces when I'm making my rounds.");
}

static const FSlateBrush* Panel()
{
    static const FSlateRoundedBoxBrush Surface(Alpha(Pine, .963f), 12.f);
    return &Surface;
}

static const FEditableTextBoxStyle* Field()
{
    static const FEditableTextBoxStyle Style = FEditableTextBoxStyle()
        .SetBackgroundImageNormal(FSlateRoundedBoxBrush(Alpha(Linen, .89f), 5.f))
        .SetBackgroundImageHovered(FSlateRoundedBoxBrush(Linen, 5.f))
        .SetBackgroundImageFocused(FSlateRoundedBoxBrush(Linen, 5.f))
        .SetTextStyle(FCoreStyle::Get().GetWidgetStyle<FTextBlockStyle>("NormalText"));
    return &Style;
}

class SConversation final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SConversation) {}
    SLATE_END_ARGS()

    void Construct(const FArguments&, UExplorerViewport* Owner, AValeWorld* Local, int32 Partner)
    {
        Client = Owner;
        Valley = Local;
        Index = Partner;
        const auto& Who = Local->State().People[Index];
        const FString Details = Who.Job.ToUpper() + TEXT("    ·    ") + Who.Home.ToUpper();
        bHosted = Local->CanAsk();
        bMill = Local->CanDiscussMill(Index);
#if !UE_BUILD_SHIPPING
        bPresetReview = FParse::Param(FCommandLine::Get(),TEXT("ValeAnswerCheck"));
#endif
        auto Rows = SNew(SVerticalBox);
        for (int32 I=0; I<UE_ARRAY_COUNT(Topics); ++I)
            Rows->AddSlot().AutoHeight().Padding(0, 1)[ Topic(I) ];
        ChildSlot
        [
            Canvas(SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(56, 20)
            [
                SNew(SBox).WidthOverride(538)
                [
                    SNew(SBorder).BorderImage(Panel()).Padding(FMargin(32, 27, 32, 26))
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                            [ Label(Details, 12, Straw, "Bold", 72) ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(SButton).ButtonStyle(FlatButton()).IsFocusable(false)
                                .OnClicked(this, &SConversation::Leave)
                                [ SNew(STextBlock).Text(FText::FromString(TEXT("Esc   Close"))).Font(Font(13))
                                    .ColorAndOpacity(FSlateColor::UseForeground()) ]
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 3)
                        [ Label(Who.Name, 33, Linen, "Light") ]
                        + SVerticalBox::Slot().AutoHeight()
                        [ SAssignNew(ActivityText, STextBlock).Text(FText::FromString(Who.Activity)).Font(Font(15)).ColorAndOpacity(Sage) ]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 17, 0, 3)
                        [ Divider() ]
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SBox).MinDesiredHeight(134).VAlign(VAlign_Center).Padding(FMargin(0, 12, 0, 15))
                            [
                                SAssignNew(Line, STextBlock).Font(Font(18)).WrapTextAt(468)
                                .LineHeightPercentage(1.09f).ColorAndOpacity(Linen)
                            ]
                        ]
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SAssignNew(FollowUpHint, STextBlock).Visibility(EVisibility::Collapsed)
                                .Font(Font(14)).ColorAndOpacity(Sage).WrapTextAt(468)
                                .Margin(FMargin(0, 0, 0, 12))
                                .Text(FText::FromString(TEXT("Just a greeting this time. Try a question below.")))
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 9)
                        [ Label(TEXT("LOCAL TOPICS"), 12, Sage, "Bold", 110) ]
                        + SVerticalBox::Slot().AutoHeight()[ Rows ]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 16, 0, 14)
                        [ Divider() ]
                        + SVerticalBox::Slot().AutoHeight()
                        [ SAssignNew(Options, SBox) ]
                    ]
                ]
            ], HAlign_Left)
        ];
        Select(0);
        Mode();
        SetRenderOpacity(.2f);
    }

    virtual bool SupportsKeyboardFocus() const override { return true; }

    virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override
    {
        return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Mouse);
    }

    virtual FReply OnPreviewKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        const FKey Key = Event.GetKey();
        if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
            return Event.IsRepeat() ? FReply::Handled() : Leave();
        const bool bTyping = Input && Input->HasKeyboardFocus();
        if (Key == EKeys::Tab && Input)
        {
            if (bTyping) return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Navigation);
            return FReply::Handled().SetUserFocus(Input.ToSharedRef(), EFocusCause::Navigation);
        }
        // While editing, even number keys, WASD and text shortcuts belong to the editor.
        if (bTyping) return FReply::Unhandled();
        if (bMill && (Key == EKeys::Enter || Key == EKeys::Gamepad_FaceButton_Bottom))
            return Event.IsRepeat() ? FReply::Handled() : AskMill();
        const bool Up = Key == EKeys::Up || Key == EKeys::W || Key == EKeys::Gamepad_DPad_Up;
        const bool Down = Key == EKeys::Down || Key == EKeys::S || Key == EKeys::Gamepad_DPad_Down;
        constexpr int32 Count = UE_ARRAY_COUNT(Topics);
        if (Up || Down) Select((Selected + (Up ? Count-1 : 1)) % Count);
        else
        {
            static const FKey Numbers[]{EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four};
            for (int32 I=0; I<Count; ++I)
                if (Key == Numbers[I]) Select(I);
        }
        return FReply::Handled();
    }

    virtual void Tick(const FGeometry& Geometry, const double Now, const float Seconds) override
    {
        SCompoundWidget::Tick(Geometry, Now, Seconds);
        Age += Seconds;
        if (Age < .35f) SetRenderOpacity(FMath::Clamp(.2f + Age*6.4f, .2f, 1.f));
        if (Now < NextCheck) return;
        NextCheck = Now + .125;
        if (!Valley.IsValid() || Valley->Nearby() != Index || !Valley->State().People.IsValidIndex(Index))
        {
            Leave();
            return;
        }
        if (bHosted != Valley->CanAsk() || bMill != Valley->CanDiscussMill(Index))
        {
            bHosted = Valley->CanAsk();
            bMill = Valley->CanDiscussMill(Index);
            Mode();
        }
        const auto& State = Valley->State();
        const auto& Who = State.People[Index];
        if (Who.Activity != ActivityText->GetText().ToString())
            ActivityText->SetText(FText::FromString(Who.Activity));
        if (bFollowReply)
        {
            ReadReply();
            // The first reply belongs to the resident. Keep it on screen
            // when no second line arrives or the visitor loses the link.
            if (!Greeting.IsEmpty() && !State.bAwaitingReply)
            {
                if ((!bHosted && !bMill) || Greeting.Equals(Line->GetText().ToString(), ESearchCase::CaseSensitive))
                    FollowUpHint->SetVisibility(EVisibility::Visible);
                Greeting.Reset();
            }
        }
        else
        {
            const FString Updated = Answer(State, Who, Selected);
            if (Updated != Line->GetText().ToString()) Line->SetText(FText::FromString(Updated));
        }
    }

#if !UE_BUILD_SHIPPING
    bool VerifyMill(bool bSend, FString& OutLine)
    {
        if (!bMill || bHosted || Input || !Line || !Valley.IsValid() ||
            !Valley->CanDiscussMill(Index) || Index != Valley->Nearby()) return false;
        if (bSend)
        {
            if (bFollowReply || Valley->State().bAwaitingReply) return false;
            OnPreviewKeyDown(FGeometry(), FKeyEvent(EKeys::Enter, FModifierKeysState(), 0, false, 0, 0));
        }
        OutLine = Line->GetText().ToString();
        return bFollowReply && !OutLine.IsEmpty() && (bSend ||
            (Line->GetCachedGeometry().GetLocalSize().X > 1. &&
             Valley->Notice().Equals(Valley->State().People[Index].Name + TEXT("    ") + OutLine,
                                     ESearchCase::CaseSensitive)));
    }

    bool VerifyAnswer(bool bSend, FString& OutLine)
    {
        if (!bPresetReview || !bHosted || !Input || !Line || !Valley.IsValid() ||
            Index!=2 || Valley->Nearby()!=Index || !Valley->CanAsk()) return false;
        if (bSend)
        {
            if (bFollowReply || Valley->State().bAwaitingReply) return false;
            Input->SetText(FText::FromString(FValeLife::SampleQuestion));
            Submit();
            if (!Valley->State().bAwaitingReply) return false;
        }
        // Read the displayed text after the normal Slate tick. Do not copy
        // the HTTP result into the widget from the test.
        OutLine=Line->GetText().ToString();
        return bFollowReply && !OutLine.IsEmpty() &&
            (bSend || (Line->GetCachedGeometry().GetLocalSize().X>1. &&
                Valley->Notice().Equals(Valley->State().People[Index].Name+TEXT("    ")+OutLine,
                                         ESearchCase::CaseSensitive)));
    }

    bool VerifyLocal()
    {
        if (bHosted || Input || !Valley.IsValid()) return false;
        int32 Desired = 0;
        for (const FKey& Key : {EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four})
        {
            OnPreviewKeyDown(FGeometry(), FKeyEvent(Key, FModifierKeysState(), 0, false, 0, 0));
            const FValeState& State = Valley->State();
            const FString Expected = Answer(State, State.People[Index], Desired);
            if (Selected != Desired || Expected.IsEmpty() || Line->GetText().ToString() != Expected) return false;
            ++Desired;
        }
        // Verify changed conditions using a private copy. Don't advance the
        // live clock, start a meeting, or modify anything in the test series.
        FValeState Visit = Valley->State();
        Visit.Hour = 8.33f;
        Visit.Rain = 0.f;
        Visit.bFordClosed = Visit.bFeedChoked = false;
        Visit.MillStock = 2;
        for (auto& Who : Visit.People)
        {
            Who.Place = EValePlace::Home;
            const TCHAR* Clue = Who.Id == TEXT("iona") ? TEXT("loom") :
                Who.Id == TEXT("tom") ? TEXT("loaf") : TEXT("chart");
            if (!Answer(Visit, Who, 0).Contains(Clue)) return false;
            FValeState Late=Visit;
            Late.Hour=20.f;
            const TCHAR* Keepsake=Who.Id==TEXT("iona")?TEXT("doll"):Who.Id==TEXT("tom")?TEXT("reading glasses"):TEXT("duck");
            if (!Answer(Late,Who,0).Contains(Keepsake)) return false;
            if (Who.Id==TEXT("nell"))
            {
                FValeState Bank=Visit;
                Bank.BridgeRequested=Bank.BridgeFunded=Bank.BridgeOpened=0;
                Bank.River=.38f;
                if (!Answer(Bank,Who,1).Contains(TEXT("Greywood"))) return false;
                FValeResident Warden=Who;
                Warden.Place=EValePlace::Fen;
                Bank.Rush.bCanMark=true;
                if (!Answer(Bank,Warden,0).Contains(TEXT("half past five"))) return false;
                Bank.Rush.Stake=4;
                if (!Answer(Bank,Warden,0).Contains(TEXT("your mark"))) return false;
            }
            Visit.BridgeRequested = 4;
            Visit.BridgeOpened = Visit.BridgeFunded = Visit.BridgeWork = 0;
            const FString Asked = Answer(Visit, Who, 1);
            Visit.BridgeFunded = 6;
            Visit.BridgeWork = 5;
            const FString Underway = Answer(Visit, Who, 1);
            Visit.BridgeOpened = 7;
            Visit.BridgeWork = 40;
            const FString Open = Answer(Visit, Who, 1);
            Visit.bFordClosed = true;
            const FString Flood = Answer(Visit, Who, 1);
            Visit.bFordClosed = false;
            if (Open == Flood || !Open.Contains(TEXT("Bell Bridge")) || !Flood.Contains(TEXT("ford")) ||
                (Who.Id == TEXT("nell") && (Asked == Underway || Underway == Open))) return false;
        }
        OnPreviewKeyDown(FGeometry(), FKeyEvent(EKeys::Escape, FModifierKeysState(), 0, false, 0, 0));
        return true;
    }
#endif

private:
    TWeakObjectPtr<UExplorerViewport> Client;
    TWeakObjectPtr<AValeWorld> Valley;
    TSharedPtr<STextBlock> ActivityText, Line, FollowUpHint;
    FString Greeting;
    TSharedPtr<SBox> Options;
    TSharedPtr<SEditableTextBox> Input;
    int32 Index = INDEX_NONE;
    int32 Selected = 0;
    float Age = 0;
    double NextCheck = 0;
    bool bHosted = false;
    bool bMill = false;
    bool bFollowReply = false;
    bool bPresetReview = false;

    FReply Leave()
    {
        if (Client.IsValid()) Client->CloseConversation();
        return FReply::Handled();
    }

    void Select(int32 Choice)
    {
        if (!Valley.IsValid() || !Valley->State().People.IsValidIndex(Index)) return;
        bFollowReply = false;
        Greeting.Reset();
        FollowUpHint->SetVisibility(EVisibility::Collapsed);
        Selected = Choice;
        const auto& State = Valley->State();
        Line->SetText(FText::FromString(Answer(State, State.People[Index], Choice)));
    }

    TSharedRef<SWidget> Topic(int32 I)
    {
        auto Accent = [this, I]{ return I == Selected && !bFollowReply; };
        return SNew(SButton).ButtonStyle(FlatButton()).IsFocusable(false).ContentPadding(0)
            .OnClicked_Lambda([this, I]
            {
                Select(I);
                return FReply::Handled().SetUserFocus(SharedThis(this), EFocusCause::Mouse);
            })
            [
                SNew(SBorder).BorderImage(White()).Padding(12, 10)
                    .BorderBackgroundColor_Lambda([Accent]{ return Accent() ? Wash : FLinearColor::Transparent; })
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [ SNew(SBox).WidthOverride(32)[ Label(FString::FromInt(I+1), 14, Straw, "Bold") ] ]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                    [
                        SNew(STextBlock).Text(FText::FromString(Topics[I])).Font(Font(16))
                            .ColorAndOpacity_Lambda([Accent]
                            { return Accent() ? FSlateColor(Linen) : FSlateColor::UseForeground(); })
                    ]
                ]
            ];
    }

    FReply AskMill()
    {
        if (!Valley.IsValid() || !Valley->CanDiscussMill(Index) || Valley->State().bAwaitingReply)
            return FReply::Handled();
        const bool bSent = Valley->Ask(Index, FValeLife::SampleQuestion);
        bFollowReply = true;
        FollowUpHint->SetVisibility(EVisibility::Collapsed);
        ReadReply();
        Greeting = bSent && Valley->State().bAwaitingReply ? Line->GetText().ToString() : FString();
        return FReply::Handled();
    }

    TSharedRef<SWidget> MillQuestion()
    {
        return SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
            [
                SNew(STextBlock).Font(Font(14)).ColorAndOpacity(Sage).WrapTextAt(468)
                .Text_Lambda([this]
                {
                    if (!Valley.IsValid()) return FText::GetEmpty();
                    const auto& S = Valley->State();
                    if (S.bAwaitingReply) return FText::FromString(TEXT("Tom is weighing up the day's work…"));
                    if (S.bMeetingQueued) return FText::FromString(TEXT("Tom is noting the delivery."));
                    if (S.bCarryingGrain) return FText::FromString(TEXT("Close with Esc, then press E to leave Iona's sack first."));
                    if (S.MillDueMinute != INDEX_NONE)
                        return FText::FromString(FString::Printf(TEXT("One sack on the stones    ·    Due by %02d:%02d"),
                            S.MillDueMinute / 60, S.MillDueMinute % 60));
                    if (bFollowReply || S.bFeedChoked || S.bFordClosed || !S.MillStock)
                        return FText::FromString(FString::Printf(TEXT("In store    ·    %d %s of grain    ·    %d %s of flour"),
                            S.MillStock, S.MillStock == 1 ? TEXT("sack") : TEXT("sacks"),
                            S.Flour, S.Flour == 1 ? TEXT("measure") : TEXT("measures")));
                    return FText::FromString(TEXT("Tom may put a sack on the stones if you ask."));
                })
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SButton).ButtonStyle(FlatButton()).IsFocusable(false).ContentPadding(0)
                .IsEnabled_Lambda([this]{ return Valley.IsValid() && !Valley->State().bAwaitingReply &&
                    !Valley->State().bMeetingQueued; })
                .OnClicked(this, &SConversation::AskMill)
                [
                    SNew(SBorder).BorderImage(White()).BorderBackgroundColor(Wash).Padding(12, 11)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                        [ Label(TEXT("What are your plans for the mill?"), 16, Linen) ]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [ Label(TEXT("ENTER"), 12, Straw, "Bold") ]
                    ]
                ]
            ];
    }

    void Mode()
    {
        if (!bHosted)
        {
            const bool bWasTyping = Input && Input->HasKeyboardFocus();
            Input.Reset();
            if (bMill) Options->SetContent(MillQuestion());
            else Options->SetContent(Label(TEXT("Choose a topic with 1–4 or the arrow keys."), 14, Sage));
            if (bWasTyping) FSlateApplication::Get().SetKeyboardFocus(SharedThis(this));
            return;
        }
        Options->SetContent(SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 11)
            [
                SNew(STextBlock).WrapTextAt(470).Font(Font(14)).ColorAndOpacity(Sage)
                    .Text(FText::FromString(bPresetReview ?
                        TEXT("This visit shares one preset question and Nell’s story with the server’s AI provider.") :
                        TEXT("Sending counts as a greeting. Your words and the resident’s story go to the server’s AI provider.")))
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1)
                [
                    SAssignNew(Input, SEditableTextBox).Style(Field()).Font(Font(15)).IsReadOnly(bPresetReview)
                        .ForegroundColor(Pine).FocusedForegroundColor(Pine).Padding(FMargin(12, 10))
                        .HintText(FText::FromString(TEXT("Tab to write a question"))).MaximumLength(240)
                        .ClearKeyboardFocusOnCommit(false).SelectAllTextOnCommit(false)
                        .OnTextCommitted_Lambda([this](const FText&, ETextCommit::Type How)
                        {
                            if (How == ETextCommit::OnEnter) Submit();
                        })
                ]
                + SHorizontalBox::Slot().AutoWidth().Padding(10, 0, 0, 0)
                [
                    SNew(SButton).ButtonStyle(FlatButton()).IsFocusable(false).ContentPadding(0)
                        .OnClicked(this, &SConversation::Submit)
                        .IsEnabled_Lambda([this]
                        {
                            return !bPresetReview && Valley.IsValid() && !Valley->State().bAwaitingReply && Input &&
                                !Input->GetText().ToString().TrimStartAndEnd().IsEmpty();
                        })
                    [
                        SNew(SBorder).BorderImage(White()).BorderBackgroundColor(Straw).Padding(15, 11)
                        [
                            SNew(STextBlock).Font(Font(14, "Bold")).ColorAndOpacity(Pine)
                                .Text_Lambda([this]
                                {
                                    return FText::FromString(Valley.IsValid() && Valley->State().bAwaitingReply
                                        ? TEXT("Waiting…") : bPresetReview ? TEXT("Sent") : TEXT("Send to AI"));
                                })
                        ]
                    ]
                ]
            ]);
    }

    FReply Submit()
    {
        if (!Input || !Valley.IsValid() || !Valley->CanAsk() || Valley->State().bAwaitingReply)
            return FReply::Handled();
        const FString Words = Input->GetText().ToString().TrimStartAndEnd();
        if (Words.IsEmpty()) return FReply::Handled();
        const bool bSent = Valley->Ask(Index, Words);
        if (bSent && !bPresetReview) Input->SetText(FText::GetEmpty());
        bFollowReply = true;
        ReadReply();
        FollowUpHint->SetVisibility(EVisibility::Collapsed);
        Greeting = bSent ? Line->GetText().ToString() : FString();
        return FReply::Handled();
    }

    void ReadReply()
    {
        if (!Valley.IsValid() || !Valley->State().People.IsValidIndex(Index)) return;
        const FString& Notice = Valley->Notice();
        const FString Prefix = Valley->State().People[Index].Name + TEXT("    ");
        if (Notice.StartsWith(Prefix))
        {
            const FString Text = Notice.Mid(Prefix.Len());
            if (Text != Line->GetText().ToString()) Line->SetText(FText::FromString(Text));
        }
    }
};

#if !UE_BUILD_SHIPPING
bool MillForCheck(TSharedPtr<SWidget> Active, bool bSend, FString& OutLine)
{
    return Active && StaticCastSharedPtr<SConversation>(Active)->VerifyMill(bSend,OutLine);
}

bool AnswerForCheck(TSharedPtr<SWidget> Active, bool bSend, FString& OutLine)
{
    return Active && StaticCastSharedPtr<SConversation>(Active)->VerifyAnswer(bSend,OutLine);
}
#endif
}

bool UExplorerViewport::OpenConversation()
{
    if (Conversation || PausePanel || !Valley.IsValid() || !GetWorld()) return false;
    const int32 Index = Valley->Nearby();
    auto* PC = GetWorld()->GetFirstPlayerController();
    if (!Valley->State().People.IsValidIndex(Index) || !PC || !PC->GetPawn()) return false;
    ReleaseControls();
    PC->FlushPressedKeys();
    Valley->Visit(Index);
    Conversation = SNew(Explorer::Conversation::SConversation, this, Valley.Get(), Index);
    AddViewportWidgetContent(Conversation.ToSharedRef(), 950);
    PC->SetShowMouseCursor(true);
    PC->SetInputMode(FInputModeUIOnly().SetWidgetToFocus(Conversation)
        .SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
    return true;
}

void UExplorerViewport::CloseConversation()
{
    if (!Conversation) return;
    if (Valley.IsValid()) Valley->Visit(INDEX_NONE);
    RemoveViewportWidgetContent(Conversation.ToSharedRef());
    Conversation.Reset();
    if (auto* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
    {
        PC->FlushPressedKeys();
        PC->SetShowMouseCursor(false);
        PC->SetInputMode(FInputModeGameOnly().SetConsumeCaptureMouseDown(false));
    }
}

#if !UE_BUILD_SHIPPING
bool UExplorerViewport::CheckConversation()
{
    if (!Valley.IsValid() || Valley->CanAsk() || !OpenConversation()) return false;
    const int32 Id = Valley->Nearby();
    const auto Before = Valley->State();
    const auto Widget = StaticCastSharedPtr<Explorer::Conversation::SConversation>(Conversation);
    const bool bWorked = Before.People.IsValidIndex(Id) && Widget->VerifyLocal() && !Conversation;
    CloseConversation();
    const auto& After = Valley->State();
    return bWorked && After.People.IsValidIndex(Id) && Before.People[Id].Meetings == After.People[Id].Meetings &&
        Before.Grain == After.Grain && Before.MillStock == After.MillStock && Before.bCarryingGrain == After.bCarryingGrain;
}
#endif
