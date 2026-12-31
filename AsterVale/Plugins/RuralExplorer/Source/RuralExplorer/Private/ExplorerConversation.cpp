#include "ExplorerViewport.h"
#include "ValeStyle.h"
#include "ValeWorld.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"

bool AValeWorld::CanAsk() const
{
    return Life.CanAsk();
}

bool AValeWorld::Ask(int32 Index, const FString& Words)
{
    if (Index != TalkPartner || !FValeParley::InReach(*this, Index)) return false;
    if (Life.HasMinds())
    {
        // The answer comes in the person's own voice. Leave their local line
        // unsaid, since it would sound like a reply to something else.
        FString Unsaid;
        if (!(Index >= FValeVillage::FirstPerson ? Life.Chat(Index, Words) : Life.Ask(Index, Words, Unsaid))) return false;
        Parley.Remember(Index, Words, FString(), true);
        Reply.Reset();
        Speaker = INDEX_NONE;
        return true;
    }
    if (!State().People.IsValidIndex(Index)) return false;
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

// The four topics for anyone in the valley. A neighbour's words come from
// the shared village model.
static FString Answer(const AValeWorld& World, int32 Person, int32 Choice)
{
    if (World.State().People.IsValidIndex(Person)) return Answer(World.State(), World.State().People[Person], Choice);
    const int32 Local = Person - FValeVillage::FirstPerson;
    if (Local < 0 || Local >= World.Neighbours().Num()) return {};
    return UTF8_TO_TCHAR(Weirfold::Village::Answer(Local, Choice, World.Neighbours().Scene()));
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
        FString Job, Home;
        if (Local->State().People.IsValidIndex(Index))
        {
            Job = Local->State().People[Index].Job;
            Home = Local->State().People[Index].Home;
        }
        else
        {
            const int32 Next = Index - FValeVillage::FirstPerson;
            Job = Local->Neighbours().At(Next).Job;
            Home = UTF8_TO_TCHAR(Weirfold::Village::Folk[Next].Home);
        }
        const FString Name = Local->PersonName(Index);
        const FString Details = Job.ToUpper() + TEXT("    ·    ") + Home.ToUpper();
        int32 Space;
        First = Name.FindChar(TEXT(' '), Space) ? Name.Left(Space) : Name;
        bHosted = Hosted();
        bMinds = bHosted && FValeParley::Life(*Local).HasMinds();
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
                        [ Label(Name, 33, Linen, "Light") ]
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                            [ SAssignNew(ActivityText, STextBlock).Text(FText::FromString(Local->PersonActivity(Index)))
                                .Font(Font(15)).ColorAndOpacity(Sage) ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(12, 0, 0, 0)
                            [ SAssignNew(VoiceText, STextBlock).Font(Font(12)).ColorAndOpacity(Alpha(Sage, .72f))
                                .Visibility(EVisibility::Collapsed) ]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 17, 0, 3)
                        [ Divider() ]
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SBox).MaxDesiredHeight(96)
                            [ SAssignNew(Past, SScrollBox).ScrollBarVisibility(EVisibility::Collapsed)
                                .Visibility(EVisibility::Collapsed) ]
                        ]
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
        // Coming back while they are still thinking picks up the same question.
        if (bMinds && FValeParley::Life(*Local).ThinkingOf(Index)) Wait();
        Recall();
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
        // Someone else may pass closer by. The conversation stays with the
        // person it began with until they are out of reach.
        if (!Valley.IsValid() || Index >= Valley->Folk() || !FValeParley::InReach(*Valley, Index))
        {
            Leave();
            return;
        }
        if (bWaiting) Progress(Now);
        const bool bNowHosted = Hosted();
        const bool bNowMinds = bNowHosted && FValeParley::Life(*Valley).HasMinds();
        if (bHosted != bNowHosted || bMinds != bNowMinds || bMill != Valley->CanDiscussMill(Index))
        {
            bHosted = bNowHosted;
            bMinds = bNowMinds;
            bMill = Valley->CanDiscussMill(Index);
            Mode();
            Recall();
        }
        const auto& State = Valley->State();
        const FString Activity = Valley->PersonActivity(Index);
        if (Activity != ActivityText->GetText().ToString())
            ActivityText->SetText(FText::FromString(Activity));
        if (FValeParley::Of(*Valley).Turns(Index) != Drawn) Recall();
        if (bExchange) return;
        if (bFollowReply)
        {
            ReadReply();
            // The first reply belongs to the resident. Keep it on screen
            // when no second line arrives or the visitor loses the link.
            if (!Greeting.IsEmpty() && !State.bAwaitingReply)
            {
                if ((!bHosted && !bMill) || Greeting.Equals(Line->GetText().ToString(), ESearchCase::CaseSensitive))
                    Tell(TEXT("Just a greeting this time. Try a question below."));
                Greeting.Reset();
            }
        }
        else
        {
            const FString Updated = Answer(*Valley, Index, Selected);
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

    // Type for the live review, or read back what the visitor can see.
    bool VerifyMind(const FString* Words, FString& OutLine, FString& OutVoice)
    {
        if (!bMinds || !Input || !Line || !Valley.IsValid()) return false;
        if (Words)
        {
            if (Busy()) return false;
            Input->SetText(FText::FromString(*Words));
            Submit();
            return bWaiting;
        }
        OutLine = Line->GetText().ToString();
        OutVoice = Spoke;
        return bExchange && !bWaiting && !Spoke.IsEmpty() && Line->GetCachedGeometry().GetLocalSize().X > 1. &&
            VoiceText->GetText().ToString().EndsWith(Spoke, ESearchCase::CaseSensitive);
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
    TSharedPtr<STextBlock> ActivityText, VoiceText, Line, FollowUpHint;
    TSharedPtr<SScrollBox> Past;
    // Spoke names the voice behind the answer now on show.
    FString Greeting, First, Spoke;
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
    // With minds, an exchange replaces the topic line until a topic is chosen.
    bool bMinds = false, bExchange = false, bWaiting = false;
    int32 Mark = 0, Drawn = INDEX_NONE;

    bool Hosted() const
    {
        const FValeLife& Life = FValeParley::Life(*Valley);
        if (Life.HasMinds()) return !Life.VoiceOf(Index).IsEmpty();
        return Index < FValeVillage::FirstPerson && Valley->CanAsk();
    }

    bool Busy() const
    {
        return bMinds ? bWaiting || FValeParley::Life(*Valley).ThinkingOf(Index) : Valley->State().bAwaitingReply;
    }

    void Tell(const FString& Note)
    {
        FollowUpHint->SetText(FText::FromString(Note));
        FollowUpHint->SetVisibility(Note.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible);
    }

    void Wait()
    {
        bFollowReply = bExchange = bWaiting = true;
        Greeting.Reset();
        Spoke.Reset();
        Mark = FValeParley::Of(*Valley).Turns(Index);
        Tell(FString());
        Progress(0.);
    }

    // Follow one typed question to its answer, or to an honest silence.
    void Progress(double Now)
    {
        const auto& Parley = FValeParley::Of(*Valley);
        const auto& Turns = Parley.With(Index);
        if (Parley.Turns(Index) != Mark && !Turns.IsEmpty() && !Turns.Last().bVisitor)
        {
            const bool bShown = bExchange;
            bWaiting = false;
            bFollowReply = bExchange = true;
            Spoke = Turns.Last().Voice;
            Line->SetColorAndOpacity(Linen);
            Line->SetText(FText::FromString(Turns.Last().Line));
            Tell(FString());
            Recall();
            // Ready for the next question without reaching for the mouse. Leave
            // the keys alone if the visitor has turned to a local topic.
            if (Input && bShown) FSlateApplication::Get().SetKeyboardFocus(Input);
        }
        else if (!FValeParley::Life(*Valley).ThinkingOf(Index))
        {
            bWaiting = false;
            if (bExchange)
            {
                Line->SetColorAndOpacity(Sage);
                Line->SetText(FText::FromString(First + TEXT(" lets the question pass.")));
            }
            Tell(FValeParley::Life(*Valley).MindNotice());
        }
        else if (bExchange)
        {
            FString Text = First + TEXT(" is thinking");
            for (int32 I = int32(Now * 1.7) % 4; I > 0; --I) Text += TEXT(" .");
            Line->SetColorAndOpacity(Sage);
            if (Text != Line->GetText().ToString()) Line->SetText(FText::FromString(Text));
        }
    }

    // The last few turns with this person, newest last, and whose voice it is.
    void Recall()
    {
        const auto& Parley = FValeParley::Of(*Valley);
        const auto& Turns = Parley.With(Index);
        Drawn = Parley.Turns(Index);
        const FString Voice = !bMinds ? FString() : bExchange && !Spoke.IsEmpty() ? Spoke : FValeParley::Life(*Valley).VoiceOf(Index);
        VoiceText->SetText(FText::FromString(TEXT("Voice   ") + Voice));
        VoiceText->SetVisibility(Voice.IsEmpty() ? EVisibility::Collapsed : EVisibility::Visible);
        int32 Last = Turns.Num();
        // The latest answer is already on show in large type.
        if (bExchange && !Spoke.IsEmpty() && Last && !Turns[Last-1].bVisitor) --Last;
        Past->ClearChildren();
        for (int32 I = FMath::Max(0, Last-4); I < Last; ++I)
        {
            const auto& Turn = Turns[I];
            Past->AddSlot().Padding(0, 8, 0, 0)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth()
                [ SNew(SBox).WidthOverride(62)[ Label(Turn.bVisitor ? FString(TEXT("You")) : First, 13, Turn.bVisitor ? Straw : Sage) ] ]
                + SHorizontalBox::Slot().FillWidth(1)
                [
                    SNew(STextBlock).Font(Font(13)).WrapTextAt(404).ColorAndOpacity(Alpha(Linen, .76f))
                        .Text(FText::FromString(Turn.Line))
                ]
            ];
        }
        Past->SetVisibility(bMinds && Last ? EVisibility::Visible : EVisibility::Collapsed);
        Past->ScrollToEnd();
    }

    FReply Leave()
    {
        if (Client.IsValid()) Client->CloseConversation();
        return FReply::Handled();
    }

    void Select(int32 Choice)
    {
        if (!Valley.IsValid() || Index >= Valley->Folk()) return;
        const bool bRecall = bExchange;
        bFollowReply = bExchange = false;
        Greeting.Reset();
        Spoke.Reset();
        FollowUpHint->SetVisibility(EVisibility::Collapsed);
        Selected = Choice;
        Line->SetColorAndOpacity(Linen);
        Line->SetText(FText::FromString(Answer(*Valley, Index, Choice)));
        if (bRecall) Recall();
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
        FString Notice = bPresetReview ?
            TEXT("This visit shares one preset question and Nell’s story with the server’s AI provider.") :
            TEXT("Sending counts as a greeting. Your words and the resident’s story go to the server’s AI provider.");
        if (bMinds)
        {
            // Name everyone who may read the words, including the stand-in.
            const FValeLife& Life = FValeParley::Life(*Valley);
            const FString Voice = Life.VoiceOf(Index);
            const FString Other = Voice == TEXT("Claude") ? TEXT("Codex") : TEXT("Claude");
            bool bOther = false;
            for (int32 I = 0; I < FValeParley::Everyone; ++I) bOther |= Life.VoiceOf(I) == Other;
            Notice = Index < FValeVillage::FirstPerson ? TEXT("Sending counts as a greeting. ") : TEXT("");
            Notice += FString::Printf(TEXT("Your words and %s’s story go to %s’s command line tool"), *First, *Voice);
            if (bOther) Notice += FString::Printf(TEXT(", or to %s if %s can’t answer"), *Other, *Voice);
            Notice += TEXT(".");
        }
        Options->SetContent(SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 11)
            [
                SNew(STextBlock).WrapTextAt(470).Font(Font(14)).ColorAndOpacity(Sage)
                    .Text(FText::FromString(Notice))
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
                            return !bPresetReview && Valley.IsValid() && !Busy() && Input &&
                                !Input->GetText().ToString().TrimStartAndEnd().IsEmpty();
                        })
                    [
                        SNew(SBorder).BorderImage(White()).BorderBackgroundColor(Straw).Padding(15, 11)
                        [
                            SNew(STextBlock).Font(Font(14, "Bold")).ColorAndOpacity(Pine)
                                .Text_Lambda([this]
                                {
                                    return FText::FromString(Valley.IsValid() && Busy() ? TEXT("Waiting…") :
                                        bPresetReview ? TEXT("Sent") : bMinds ? TEXT("Ask") : TEXT("Send to AI"));
                                })
                        ]
                    ]
                ]
            ]);
    }

    FReply Submit()
    {
        if (!Input || !Valley.IsValid() || !Hosted() || Busy()) return FReply::Handled();
        const FString Words = Input->GetText().ToString().TrimStartAndEnd();
        if (Words.IsEmpty()) return FReply::Handled();
        if (bMinds)
        {
            if (Valley->Ask(Index, Words))
            {
                Input->SetText(FText::GetEmpty());
                Wait();
                Recall();
            }
            else Tell(Valley->State().bMeetingQueued ? First + TEXT(" is still saying hello. Ask again in a moment.") :
                FString(TEXT("Use a single line of plain text, up to 240 characters.")));
            return FReply::Handled();
        }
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

// The panel on screen. The client holds it as a plain widget.
static TWeakPtr<SConversation> Open;

#if !UE_BUILD_SHIPPING
bool MindForCheck(const FString* Words, FString& OutLine, FString& OutVoice)
{
    const auto Active = Open.Pin();
    return Active && Active->VerifyMind(Words, OutLine, OutVoice);
}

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
    const int32 Index = Valley->NearbyPerson();
    auto* PC = GetWorld()->GetFirstPlayerController();
    if (Index == INDEX_NONE || !PC || !PC->GetPawn()) return false;
    ReleaseControls();
    PC->FlushPressedKeys();
    Valley->Visit(Index);
    const auto Panel = SNew(Explorer::Conversation::SConversation, this, Valley.Get(), Index);
    Explorer::Conversation::Open = Panel;
    Conversation = Panel;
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
