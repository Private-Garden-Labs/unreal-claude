#pragma once

#include "CoreMinimal.h"

// Semantic destinations, resolved to actual path nodes by the current settlement.
// Home is individual. Do not serialize ordinals into map actor names.
enum class EValePlace : uint8 { Home, Field, Mill, Bank, Market, Crossing, Bridge, Fen, Frame };

// Transient cues for staging a shift, never permissions to alter inventory.
enum class EValeWork : uint8 { Rest, Bind, Sift, Sound, Carry, Grind, Sleep, Offer, Cut, ReturnRushes, Weave };

struct FValeResident
{
    FString Id, Name, Job, Home, Activity, LastMemory;
    EValePlace Place = EValePlace::Home;
    EValeWork Work = EValeWork::Rest;
    float SecondsLeft = 0.f;
    int32 Age = 0;
    int32 Meetings = 0;
    int32 Trust = 0;
    int32 LastHelpDay = 0;
};

// Event IDs are durable even when their records have left the short transcript.
// This projection is read-only. Only the life kernel advances the work.
struct FValeRushes
{
    int32 Tide=0, Trip=0, Stake=0, Cut=0, Rack=0, Ready=0, Screen=0, Saved=0;
    int32 Bed=0, Border=0, Bundles=0, Cured=0, Woven=0;
    bool bCanMark=false, bCollecting=false, bCarrying=false, bFinished=false;
};

struct FValeState
{
    int32 Day = 1, Seed = 0;
    float Hour = 8.f + 20.f / 60.f;
    float TemperatureC = 12.f;
    // Normalized signals. River is gauge stage, not world-space surface height.
    float Rain = 0.f, Wetness = 0.f, Fog = 0.f, Wind = 0.f, River = 0.f;
    float Cloud = 0.f, Daylight = 1.f;
    bool bFordClosed = false, bCarryingGrain = false, bConnected = false;
    bool bAwaitingReply = false;
    bool bMeetingQueued = false;
    // Derived from the miller's active commitment, never persisted separately.
    int32 MillDueMinute = INDEX_NONE;
    bool bFeedChoked = false;
    bool bBridgeLit = false, bBridgeFunded = false;
    // The first three numbers identify the permanent milestones in the event log.
    int32 BridgeRequested = 0, BridgeFunded = 0, BridgeOpened = 0, BridgeWork = 0;
    int32 Grain = 0, Flour = 0, MillStock = 0, Sold = 0;
    FValeRushes Rush;
    FString Season, LastEvent;
    // The current slice of an unprompted conversation. No scrollback,
    // prompts or credentials are part of the save or authority snapshot.
    FString MarketLine;
    int32 MarketTurn = INDEX_NONE, MarketSpeaker = INDEX_NONE, MarketListener = INDEX_NONE;
    bool bMarketWarden = false;
    TArray<FValeResident> People;
};

// A line that arrived from a resident's own mind on the local authority.
struct FValeWords
{
    int32 Person = INDEX_NONE;   // one index for everyone, see AValeWorld
    int32 Listener = INDEX_NONE; // set when the line was meant for a neighbour
    FString Line;
    FString Voice;               // "Claude" or "Codex"
    FString Wish;                // an agreed action for a neighbour, or empty
    bool bLast = true;
};

class AValeWorld;

// What people say aloud beyond the simulation. The last few words with each
// person stay in memory while the game runs. They never reach a save or a log.
struct FValeParley
{
    struct FTurn
    {
        FString Line, Voice;
        bool bVisitor = false;
    };
    static constexpr int32 Everyone = 7, Kept = 6;

    // The panel's view of a conversation. AValeWorld keeps the rest private.
    static const FValeParley& Of(const AValeWorld& World);
    static const class FValeLife& Life(const AValeWorld& World);
    // The same distance, facing and sight rules as choosing the nearest person.
    static bool InReach(const AValeWorld& World, int32 Person);
    const TArray<FTurn>& With(int32 Person) const;
    int32 Turns(int32 Person) const;

    void Remember(int32 Person, const FString& Line, const FString& Voice, bool bVisitor);
    void Utter(AValeWorld& World, int32 Person, const FString& Line, double Seconds);
    void Tick(AValeWorld& World);
    // The line now within earshot, with its speaker's name.
    FString Caption;

private:
    friend class AValeWorld;
    TArray<FTurn> Said[Everyone];
    int32 Total[Everyone] = {};
    int32 Attending = INDEX_NONE;

    // One exchange at a time between two people standing together.
    int32 Pair[2] = { INDEX_NONE, INDEX_NONE };
    TArray<FValeWords> Lines;
    int32 Next = 0, Rounds = 0;
    bool bAsked = false;
    double AskedAt = 0, NextLook = 0, NextTalk = 0, MindsFrom = 0, Patience = 12;

    static double Reach(const AValeWorld& World, int32 Person, double Limit);
    static bool Standing(const AValeWorld& World, int32 Person);
    static bool Settled(const AValeWorld& World, int32 Person);
    static double Saying(const FString& Line);
    static double Reading(const FString& Line);
    void Hear(AValeWorld& World, const FValeWords& Words);
    void Seek(AValeWorld& World, double Now);
    bool Begin(AValeWorld& World, int32 First, int32 Second, double Now);
    bool Script(AValeWorld& World);
    void Follow(AValeWorld& World, double Now);
    void End(AValeWorld& World, double Now);
#if !UE_BUILD_SHIPPING
    struct FReview
    {
        int32 Step = 0, Case = 0, Person = INDEX_NONE, Tries = 0, Heard = 0, Shot = 0;
        double Time = 0, Asked = 0;
        bool bFailed = false;
        FString Voices;
    } Look;
    void Review(AValeWorld& World, float Seconds);
#endif
};

// One instance per world, owned and advanced on the game thread. No service is
// required for local play. An opt-in authority can replace the predicted state.
class FValeLife final
{
public:
    FValeLife();
    ~FValeLife();
    FValeLife(const FValeLife&) = delete;
    FValeLife& operator=(const FValeLife&) = delete;

    // A region may supply its own seed for new local games. Restored saves
    // and connected authorities retain their original seed.
    void Start(int32 RegionSeed = INDEX_NONE);
    void Tick(float DeltaSeconds);
    void Stop();
    const FValeState& State() const { return Current; }
#if !UE_BUILD_SHIPPING
    // Skip real minutes only in an isolated weather review. The live world
    // still processes each intervening economic and hydrological step.
    bool ReviewUntil(int32 MinuteOfDay);
    // Keep the promised sack in the restart checkpoint while an in-memory
    // continuation observes its physical pickup, delivery and pour.
    bool ReviewMillShift();
    // Only the isolated -ValeMarket=1/2 observer can drive this clock.
    bool ReviewMarket(int32 Step, float SecondsBefore = 0.f);
    bool ReviewFen(int32 Step);
#endif
    // This fixed question reaches the same mill decision in standalone play
    // and on the optional local authority. It is not a free-form prompt.
    static constexpr const TCHAR* SampleQuestion = TEXT("What are you planning today?");
    bool CanDiscussMill(int32 Index) const;
    bool DiscussMill(int32 Index, FString& OutLine);

    // Call once per deliberate interaction, after the game's proximity check.
    // The local response is immediate. Optional follow-up lines include the speaker.
    FString Greet(int32 Index, const FString& PlayerWords = FString());
    bool TakeReply(FString& OutLine);
    // Only the explicit site action beside the warden calls this.
    FString MarkRushes();

    // A configured authority and explicit game opt-in are both necessary.
    // Asking a question must never silently accept or hand over goods.
    bool CanAsk() const;
    bool Ask(int32 Index, const FString& Words, FString& OutLine);

    // The two command line minds, when the authority offers them and the
    // player has opted in. Neighbours speak only through Chat. Overhear asks
    // two people who are standing together to talk to each other.
    bool HasMinds() const;
    bool Thinking() const;
    // The visitor has asked this person something and no answer has come yet.
    bool ThinkingOf(int32 Person) const;
    FString VoiceOf(int32 Person) const;
    bool Chat(int32 Person, const FString& Words);
    bool Overhear(int32 First, int32 Second);
    // More of the last overheard exchange may still arrive.
    bool Overhearing() const;
    // Stop listening. The two of them still remember what they said.
    void DropOverheard();
    bool TakeWords(FValeWords& Out);
    // Why a mind stayed quiet, in a few plain words. Empty when all is well.
    FString MindNotice() const;
#if !UE_BUILD_SHIPPING
    // Only -ValeMinds=1 with a private user folder may spend live questions.
    bool ReviewsMinds() const;
#endif

private:
    struct FSession;
    TUniquePtr<FSession> Session;
    FValeState Current;
};
