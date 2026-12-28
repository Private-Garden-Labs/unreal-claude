#include "ValeLife.h"
#include "ValeLife.Model.h"

#include "Async/Async.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogValeLife, Log, All);

namespace ValeIO
{
    using FObject = TSharedPtr<FJsonObject>;
    using FValues = TArray<TSharedPtr<FJsonValue>>;
    constexpr int HistorySize = Weirfold::HistorySize, MaxQueued = 128, MaxBytes = 65536;

    static FString LastAuthority()
    {
        return FPaths::ProjectSavedDir() / TEXT("SaveGames/AsterVale-LastAuthority.txt");
    }

    static FObject Parse(const FString& Text)
    {
        FObject Value;
        if (Text.Len() > MaxBytes || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Value)) return {};
        return Value;
    }

    static FObject Read(const FString& Path)
    {
        FString Text;
        const int64 Size = IFileManager::Get().FileSize(*Path);
        if (Size <= 0 || Size > MaxBytes || !FFileHelper::LoadFileToString(Text, *Path)) return {};
        return Parse(Text);
    }

    static bool Encode(const FObject& Value, FString& Out)
    {
        return FJsonSerializer::Serialize(Value.ToSharedRef(),
            TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Out));
    }

    static bool Hex(const FString& Text, int Length)
    {
        if (Text.Len() != Length) return false;
        for (TCHAR C : Text) if (!FChar::IsHexDigit(C)) return false;
        return true;
    }

    static FString Key(const char* Prefix, const char* Field)
    {
        return *Prefix ? FString(UTF8_TO_TCHAR(Prefix)) + TEXT(".") + UTF8_TO_TCHAR(Field) : FString(UTF8_TO_TCHAR(Field));
    }

    static bool Integer(const TSharedPtr<FJsonValue>& Value, int& Out)
    {
        double V = 0;
        if (!Value || Value->Type != EJson::Number || !Value->TryGetNumber(V) || !FMath::IsFinite(V)
            || V < -Weirfold::MaxAge || V > Weirfold::MaxAge || double(int(V)) != V) return false;
        Out = int(V);
        return true;
    }

    static bool Header(const FObject& Root, const FString& WorldId, int Schema = Weirfold::Version)
    {
        int Version = 0;
        FString Identity;
        return Root && Integer(Root->TryGetField(TEXT("version")), Version) && Version == Schema
            && Root->TryGetStringField(TEXT("world"), Identity) && Identity == WorldId;
    }

    static bool Snapshot(const FObject& Root, Weirfold::World& Out, TArray<Weirfold::Event>& Log,
                         int Schema = Weirfold::Version)
    {
        const FObject* Fields = nullptr;
        const FValues* Rows = nullptr;
        if (!Root->TryGetObjectField(TEXT("state"), Fields) ||
            !Root->TryGetArrayField(TEXT("events"), Rows) || Rows->Num() > HistorySize) return false;
        Weirfold::World W;
        int Seen = 0;
        bool bValid = true;
        W.Fields([&](const char* Prefix, const char* Field, int& N, int, int)
        {
            if (Integer((*Fields)->TryGetField(Key(Prefix, Field)), N)) ++Seen;
            else bValid = false;
        }, Schema);
        if (!bValid || Seen != (*Fields)->Values.Num()) return false;
        TArray<Weirfold::Event> History;
        for (const auto& Row : *Rows)
        {
            const FValues* V = nullptr;
            if (!Row || !Row->TryGetArray(V) || V->Num() != 7) return false;
            Weirfold::Event E{};
            if (!Integer((*V)[0], E.Id) || !Integer((*V)[1], E.Second) || !Integer((*V)[2], E.Type) ||
                !Integer((*V)[3], E.Actor) || !Integer((*V)[4], E.Other) || !Integer((*V)[5], E.Cause) ||
                !Integer((*V)[6], E.Amount)) return false;
            History.Add(E);
        }
        if (!W.ValidTail(History.GetData(), History.Num(), Schema)) return false;
        Out = W;
        Log = MoveTemp(History);
        return true;
    }

    static void WriteSnapshot(const FObject& Root, Weirfold::World& W, const TArray<Weirfold::Event>& Log)
    {
        auto Values = MakeShared<FJsonObject>();
        W.Fields([&](const char* Prefix, const char* Field, int& N, int, int)
        {
            Values->SetNumberField(Key(Prefix, Field), N);
        });
        Root->SetObjectField(TEXT("state"), Values);
        FValues Rows;
        for (const auto& E : Log)
        {
            FValues V;
            for (int N : { E.Id, E.Second, E.Type, E.Actor, E.Other, E.Cause, E.Amount })
                V.Add(MakeShared<FJsonValueNumber>(N));
            Rows.Add(MakeShared<FJsonValueArray>(V));
        }
        Root->SetArrayField(TEXT("events"), Rows);
    }

#if !UE_BUILD_SHIPPING
    // Review commands can be launched directly, with no isolated user folder
    // or clock override. Never load a live link or save while running one.
    // Social chapters deliberately retain their separate ValeSeries checkpoint.
    static bool Review(const TCHAR* Args, int32* OutSeries = nullptr)
    {
        static constexpr const TCHAR* Modes[]{
            TEXT("ValeRiverCheck"), TEXT("ValeBicycle"), TEXT("ValeWeather"), TEXT("ValePaths"),
            TEXT("ValeHike"), TEXT("ValeView"), TEXT("ValeStory"), TEXT("ValeCheck"),
            TEXT("ValeProfile"), TEXT("ValeTour"), TEXT("ValeScenery"), TEXT("ValeAerial"),
            TEXT("ExplorerCheck"), TEXT("ValeHeritage"), TEXT("ValeBridge"), TEXT("ValeReaches"),
            TEXT("ValeMarket"), TEXT("ValeDrowned"), TEXT("ValeFlock"), TEXT("ValeSwifts"), TEXT("ValeFen"),
            TEXT("ValeShelter"), TEXT("ValeFootfalls"), TEXT("ValeListen"), TEXT("ValeLifeCheck"), TEXT("ValeBelfry"),
            TEXT("ValeWorkers"), TEXT("ValePressure"), TEXT("NoValePressure"), TEXT("ValePressureStudy"),
            TEXT("MeasureBoughs"), TEXT("SurveyGorge"), TEXT("DynamicLeafShadows"), TEXT("ValeChamber"),
            TEXT("Greywash"), TEXT("RoofAudit"), TEXT("ValeMiller"),
            TEXT("ValeHour"), TEXT("ValeDay"), TEXT("ValeSeed"), TEXT("ValeRain"),
            TEXT("ValeServerCheck"), TEXT("ValeAnswerCheck"), TEXT("ValeWaterAudit"), TEXT("ValeWaterCapture"),
            TEXT("ValeWaterSwimTest"), TEXT("ValeWaterSpawnTest"), TEXT("ValeWaterRunoffTest"),
            TEXT("ValeWaterPixels"), TEXT("ValeWaterWidth"), TEXT("ValeWaterHeight"),
            TEXT("ValeWaterMaskOffset"), TEXT("ValeSiltCheck"), TEXT("ValeSunBudget"),
            TEXT("ValeNoCaustics"), TEXT("ValeNoRainContacts")
        };
        if (OutSeries) *OutSeries = 0;
        int32 Series = 0;
        bool bNeedsSeries = false;
        FString Entry;
        while (*Args)
        {
            // FParse also accepts bare Key=Value pairs. An empty quoted
            // argument consumes input but returns false before later flags.
            if (!FParse::Token(Args, Entry, false)) continue;
            if (!Entry.RemoveFromStart(TEXT("--")) && !Entry.RemoveFromStart(TEXT("-")) &&
                !Entry.RemoveFromStart(TEXT("/")) && !Entry.StartsWith(TEXT("Vale"))) continue;
            int32 End;
            FString Value;
            if (Entry.FindChar(TEXT('='), End))
            {
                Value = Entry.Mid(End + 1);
                Entry.LeftInline(End, EAllowShrinking::No);
            }
            if (Entry.Equals(TEXT("ValeSeries"), ESearchCase::IgnoreCase))
            {
                // A missing, truncated or duplicate series must never fall back
                // to the live authority or an ordinary local save.
                if (Series || Value.IsEmpty() || Value.Len() > 10) return true;
                for (TCHAR Digit : Value)
                    if (Digit < '0' || Digit > '9') return true;
                const int64 Number = FCString::Atoi64(*Value);
                if (Number < 1 || Number > MAX_int32) return true;
                Series = int32(Number);
                continue;
            }
            if (Entry.Equals(TEXT("ValeSocial"), ESearchCase::IgnoreCase) ||
                Entry.Equals(TEXT("ValeConversationCheck"), ESearchCase::IgnoreCase))
            {
                bNeedsSeries = true;
                continue;
            }
            for (const TCHAR* Mode : Modes)
                if (Entry.Equals(Mode, ESearchCase::IgnoreCase)) return true;
        }
        if (OutSeries) *OutSeries = Series;
        return bNeedsSeries && !Series;
    }
#endif

    static FString CleanLine(const FString& Input, int32 Length)
    {
        FString Result;
        for (TCHAR C : Input)
        {
            if (Result.Len() >= Length) break;
            // Keep apostrophes, dashes and typographic quotes. Exclude line
            // separators, directional controls, invisible marks and surrogates.
            if (C >= 32 && C != '<' && C != '>' && !(C >= 127 && C <= 159) &&
                C != 0x00ad && C != 0x061c && C != 0xfeff &&
                !(C >= 0x200b && C <= 0x200f) && !(C >= 0x2028 && C <= 0x202e) &&
                !(C >= 0x2060 && C <= 0x206f) && !(C >= 0xd800 && C <= 0xdfff))
                Result.AppendChar(C);
        }
        return Result.TrimStartAndEnd();
    }
}

struct FValeLife::FSession
{
    struct FMeeting
    {
        FString Id;
        int Index;
        FString Words, LocalLine;
        bool bReason;
        // An empty intent is an older authority's button-only envelope.
        // Talk may create an offer, never accept or complete one.
        FString Intent;
        int Trip = 0;

        bool TalkOnly() const { return Intent == TEXT("talk") || !Words.IsEmpty(); }
    };

    Weirfold::World W;
    TArray<Weirfold::Event> History;
    TArray<FMeeting> Queue;
    FString Filename, WorldId = TEXT("offline"), Link, Token, WatchId, Reply;
    int Port = 0, WatchIndex = INDEX_NONE, TestRain = -1;
    double Fraction = 0, SaveIn = 30, SyncIn = .65;
    bool bFirstRequest = true, bSupportsIntent = true;
    bool bWritable = true, bRecovered = false, bConnected = false, bReason = false;
    bool bProvider = false, bPreset = false, bMiller = false;
    bool bAnswerCheck = false;
    FHttpRequestPtr Request;
    FString SentKind, SentId;
#if !UE_BUILD_SHIPPING
    int ProbeStep = INDEX_NONE;
    bool bMillProbe = false;
    bool bObserveMill = false;
    int MarketCase = 0;
    int FenCase = 0;
    bool bFenReady = false;
    double ProbeTime = 0;
#endif

    Weirfold::Sink Log()
    {
        return { &History, [](void* Context, const Weirfold::Event& E)
        {
            auto& Events = *static_cast<TArray<Weirfold::Event>*>(Context);
            if (Events.Num() == ValeIO::HistorySize) Events.RemoveAt(0, 1, EAllowShrinking::No);
            Events.Add(E);
        }};
    }

    ValeIO::FObject Envelope() const
    {
        auto Root = MakeShared<FJsonObject>();
        Root->SetStringField(TEXT("world"), WorldId);
        Root->SetNumberField(TEXT("version"), Weirfold::Version);
        return Root;
    }

    ValeIO::FObject Checkpoint()
    {
        const auto Root = Envelope();
        Root->SetNumberField(TEXT("updated"), double(FDateTime::UtcNow().ToUnixTimestamp()));
        ValeIO::WriteSnapshot(Root, W, History);
        ValeIO::FValues Pending;
        // Persist only idempotency keys, resident IDs and the original handoff
        // intent. Never save credentials, prompts, output or permission to call AI.
        for (const FMeeting& M : Queue)
        {
            // A modern anonymous marker can safely recreate the conversation
            // that made an offer. Older peers cannot distinguish it from trade.
            if (!M.Words.IsEmpty() && M.Intent.IsEmpty()) continue;
            auto Entry = MakeShared<FJsonObject>();
            Entry->SetStringField(TEXT("id"), M.Id);
            Entry->SetStringField(TEXT("person"), UTF8_TO_TCHAR(Weirfold::People[M.Index].Id));
            if (!M.Intent.IsEmpty()) Entry->SetStringField(TEXT("intent"), M.Intent);
            if (M.Trip) Entry->SetNumberField(TEXT("trip"), M.Trip);
            Pending.Add(MakeShared<FJsonValueObject>(Entry));
        }
        Root->SetArrayField(TEXT("outbox"), Pending);
        return Root;
    }

    // Only the encoded snapshot crosses threads. A foreground action or
    // shutdown must finish the older write before touching the same files.
    TFuture<bool> PendingSave;

    static bool WriteCheckpoint(const FString& Path, const FString& Text, bool bKeepBackup)
    {
        const FString Temp = Path + TEXT(".tmp"), Backup = Path + TEXT(".bak");
        auto& Files = IFileManager::Get();
        return FFileHelper::SaveStringToFile(Text, *Temp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)
            && (bKeepBackup || !Files.FileExists(*Path) || Files.Copy(*Backup, *Path) == COPY_OK)
            && Files.Move(*Path, *Temp, true);
    }

    bool Saved(bool bSuccess)
    {
        if (bSuccess) bRecovered = false;
        else UE_LOG(LogValeLife, Warning, TEXT("Weirfold save failed. Will retry at the next checkpoint."));
        return bSuccess;
    }

    void FinishAutosave()
    {
        if (!PendingSave.IsValid()) return;
        Saved(PendingSave.Get());
        PendingSave = {};
    }

    bool Save()
    {
        FinishAutosave();
        if (!bWritable) return false;
        SaveIn = 30;
        FString Text;
        return Saved(ValeIO::Encode(Checkpoint(), Text) && WriteCheckpoint(Filename, Text, bRecovered));
    }

    void TickAutosave(double Seconds)
    {
        SaveIn -= Seconds;
        if (PendingSave.IsValid() && !PendingSave.IsReady()) return;
        FinishAutosave();
        if (!bWritable || SaveIn > 0) return;
        SaveIn = 30;
        FString Text;
        if (!ValeIO::Encode(Checkpoint(), Text))
        {
            Saved(false);
            return;
        }
        PendingSave = Async(EAsyncExecution::ThreadPool,
            [Path = Filename, Data = MoveTemp(Text), bKeep = bRecovered]
            {
                return WriteCheckpoint(Path, Data, bKeep);
            });
    }

    bool Restore(const ValeIO::FObject& Root, int Schema = Weirfold::Version, int64 NowUTC = 0)
    {
        int64 SavedAt = 0;
        const ValeIO::FValues* Pending = nullptr;
        if (!ValeIO::Header(Root, WorldId, Schema) || !Root->TryGetNumberField(TEXT("updated"), SavedAt) || SavedAt <= 0 ||
            !Root->TryGetArrayField(TEXT("outbox"), Pending) || Pending->Num() > ValeIO::MaxQueued ||
            (Link.IsEmpty() && !Pending->IsEmpty())) return false;
        TArray<FMeeting> Entries;
        TSet<FString> Seen;
        for (const auto& Row : *Pending)
        {
            const ValeIO::FObject* Data = nullptr;
            FString Id, Person;
            if (!Row || !Row->TryGetObject(Data) || !(*Data)->TryGetStringField(TEXT("id"), Id) ||
                !(*Data)->TryGetStringField(TEXT("person"), Person) || !ValeIO::Hex(Id, 32) || Seen.Contains(Id)) return false;
            int Index = 0;
            while (Index < Weirfold::Count && Person != UTF8_TO_TCHAR(Weirfold::People[Index].Id)) ++Index;
            if (Index == Weirfold::Count || !Id.Equals(Id.ToLower(), ESearchCase::CaseSensitive)) return false;
            FString Intent;
            int Trip = 0;
            if ((*Data)->HasField(TEXT("intent")))
            {
                if (!(*Data)->TryGetStringField(TEXT("intent"), Intent)) return false;
                if (!Intent.Equals(Intent.ToLower(), ESearchCase::CaseSensitive)) return false;
                if (Intent == TEXT("protect"))
                {
                    if (Schema < 3 || Index != Weirfold::Warden || !ValeIO::Integer((*Data)->TryGetField(TEXT("trip")), Trip) ||
                        Trip < 1 || Trip > Weirfold::MaxAge) return false;
                }
                else if (Intent != TEXT("talk") && !(Intent == TEXT("take") && Index == Weirfold::Farmer)
                    && !(Intent == TEXT("leave") && Index == Weirfold::Miller)) return false;
            }
            if ((*Data)->Values.Num() != (Intent.IsEmpty() ? 2 : Trip ? 4 : 3)) return false;
            Seen.Add(Id);
            Entries.Add(FMeeting{ Id, Index, {}, {}, false, Intent, Trip });
        }
        if (!ValeIO::Snapshot(Root, W, History, Schema)) return false;
        Queue = MoveTemp(Entries);
        const int64 Resumed = NowUTC ? NowUTC : FDateTime::UtcNow().ToUnixTimestamp();
        const int Away = int(FMath::Clamp<int64>(Resumed - SavedAt, 0, Weirfold::MaxAwaySeconds));
        W.Advance(Away, Log());
        UE_LOG(LogValeLife, Display, TEXT("Weirfold restored day %d after %d s away. Meetings %d/%d/%d. Events %d."),
            W.Day(), Away, W.Locals[0].Meetings, W.Locals[1].Meetings, W.Locals[2].Meetings, W.Serial);
        return true;
    }

    void Load(const FString& LegacyStem)
    {
        auto& Files = IFileManager::Get();
        auto Exists = [&](const FString& Path)
        {
            return Files.FileExists(*Path) || Files.FileExists(*(Path + TEXT(".bak")));
        };
        // A newer pair always wins, even if unreadable. Never silently
        // roll back a player's progress or write over earlier generations.
        FString Source = Filename;
        int Schema = Weirfold::Version;
        if (!LegacyStem.IsEmpty() && !Exists(Source))
        {
            for (int V = Weirfold::PreviousVersion; V >= Weirfold::FirstVersion; --V)
            {
                const FString Legacy = LegacyStem + FString::Printf(TEXT("-v%d.json"), V);
                if (Exists(Legacy)) { Source = Legacy; Schema = V; break; }
            }
        }
        const auto Existing = ValeIO::Read(Source);
        int Detected = 0;
        if (Existing && ValeIO::Integer(Existing->TryGetField(TEXT("version")), Detected) && Detected != Schema)
        {
            UE_LOG(LogValeLife, Warning, TEXT("Unrecognized Weirfold save version. Leaving the original untouched."));
            bWritable = false;
            return;
        }
        if (!Restore(Existing, Schema))
        {
            if (Restore(ValeIO::Read(Source + TEXT(".bak")), Schema))
            {
                bRecovered = true;
                UE_LOG(LogValeLife, Warning, TEXT("Recovered the previous Weirfold checkpoint."));
            }
            else if (Exists(Source))
            {
                bWritable = false;
                UE_LOG(LogValeLife, Warning, TEXT("Could not read either Weirfold checkpoint. Playing without saving."));
                return;
            }
            else { Save(); return; }
        }
        if (Schema != Weirfold::Version && Save())
            UE_LOG(LogValeLife, Display, TEXT("Migrated Weirfold v%d to v%d. Original checkpoints retained."), Schema, Weirfold::Version);
    }

    // Step handles the errand on the first five-minute tick at or after
    // its deadline. Keep the work, store count and panel on the same tick.
    static int WorkTick(int Due)
    {
        const int T = Weirfold::MinutesAt(Due);
        return Due - Weirfold::SecondsAt(T) + Weirfold::SecondsAt(((T + 4) / 5) * 5);
    }

    void Present(FValeState& Out) const
    {
        const Weirfold::Climate Sky = W.Weather(TestRain);
        const TCHAR* Seasons[] = { TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter") };
        Out.Day = W.Day();
        Out.Seed = W.Seed;
        Out.Season = Seasons[W.Season()];
        Out.TemperatureC = Sky.TemperatureTenths * .1f;
        Out.Daylight = Sky.Daylight * .001f;
        Out.Fog = Sky.Fog * .001f;
        Out.Rain = Sky.Rain * .001f;
        Out.Cloud = Sky.Cloud * .001f;
        Out.Wind = Sky.Wind * .001f;
        Out.Wetness = W.Wetness * .001f;
        Out.River = W.River * .001f;
        Out.bFordClosed = W.Closed != 0;
        Out.bCarryingGrain = W.Cargo != 0;
        Out.bConnected = bConnected;
        Out.bMeetingQueued = !Queue.IsEmpty();
        Out.bAwaitingReply = bConnected && (!WatchId.IsEmpty() || Queue.ContainsByPredicate(
            [](const FMeeting& M){ return M.bReason; }));
        Out.Grain = W.Grain;
        Out.Flour = W.Flour;
        Out.MillStock = W.MillStock;
        const auto& Tom = W.Locals[Weirfold::Miller];
        Out.MillDueMinute = Tom.Errand == int(Weirfold::Plan::Grind) ?
            Weirfold::MinutesAt(WorkTick(Tom.Due)) : INDEX_NONE;
        Out.Sold = W.Sold;
        Out.bFeedChoked = W.Debris != 0;
        Out.bBridgeLit = W.Bridge.Opened != 0;
        Out.bBridgeFunded = W.Bridge.Funded != 0;
        Out.BridgeRequested = W.Bridge.Requested;
        Out.BridgeFunded = W.Bridge.Funded;
        Out.BridgeOpened = W.Bridge.Opened;
        Out.BridgeWork = W.Bridge.Minutes;
        const auto& F = W.Fen;
        auto& H = Out.Rush;
        H.Tide = F.Tide;
        H.Trip = F.Trip;
        H.Stake = F.Stake;
        H.Cut = F.Cut;
        H.Rack = F.Rack;
        H.Ready = F.Ready;
        H.Screen = F.Screen;
        H.Saved = F.Saved;
        H.Bed = F.Cut ? F.Bed : F.NextBed();
        H.Border = F.Border;
        H.Bundles = F.Bundles();
        H.Cured = F.Dry * 100 / Weirfold::Rushes::DryGoal;
        H.Woven = F.Minutes * 100 / Weirfold::Rushes::Work;
        H.bCollecting = F.Out();
        H.bCanMark = F.CanMark(W.Minute()) && bSupportsIntent;
        H.bCarrying = F.Carrying();
        H.bFinished = F.Finished();
        Out.LastEvent = UTF8_TO_TCHAR(Weirfold::Stories[W.Latest]);
        Out.People.SetNum(Weirfold::Count);
        for (int I = 0; I < Weirfold::Count; ++I)
        {
            const auto& Profile = Weirfold::People[I];
            const auto& Person = W.Locals[I];
            const auto Task = W.Task(I, TestRain);
            auto& R = Out.People[I];
            R.Id = UTF8_TO_TCHAR(Profile.Id);
            R.Name = UTF8_TO_TCHAR(Profile.Name);
            R.Job = UTF8_TO_TCHAR(Profile.Role);
            R.Age = Profile.Age;
            R.Home = UTF8_TO_TCHAR(Profile.Home);
            R.Activity = UTF8_TO_TCHAR(Task.Task);
            R.Place = static_cast<EValePlace>(Task.Where);
            // Project the same shift and deadline the kernel is using. The player
            // may arrive late, leave the hamlet, or reload part-way through a job.
            // None of these transient values enter a save, event or provider prompt.
            R.Work = EValeWork::Rest;
            R.SecondsLeft = 0.f;
            const int T = W.Minute();
            if (R.Place==EValePlace::Home && (T<Profile.Routine[0].Until || T>=1320))
                R.Work=EValeWork::Sleep;
            else if (R.Place==EValePlace::Fen)
                R.Work=I==Weirfold::Farmer?EValeWork::Cut:EValeWork::Sound;
            else if (R.Place==EValePlace::Frame)
                R.Work=F.Carrying()?EValeWork::ReturnRushes:EValeWork::Weave;
            else if (I==Weirfold::Farmer && R.Place==EValePlace::Field)
                R.Work=EValeWork::Bind;
            else if (I==Weirfold::Warden && (R.Place==EValePlace::Bank || R.Place==EValePlace::Crossing))
                R.Work=EValeWork::Sound;
            else if (R.Place==EValePlace::Mill && I!=Weirfold::Warden)
            {
                const bool bCarry=I==Weirfold::Farmer;
                const auto Plan=bCarry?Weirfold::Plan::Deliver:Weirfold::Plan::Grind;
                const bool bPromised=Person.Errand==int(Plan) ||
                    (bCarry && Person.Errand==int(Weirfold::Plan::Portage));
                const int Morning=bCarry?630:665, Afternoon=bCarry?885:930;
                const int Due=bPromised?WorkTick(Person.Due):
                    T<=Morning?W.After(Morning-T):T<=Afternoon?W.After(Afternoon-T):0;
                const bool bAvailable=bPromised?W.CanDo(I,Weirfold::Plan(Person.Errand)):
                    (W.CanDo(I,Plan) && (!bCarry || !W.Cargo));
                if (bAvailable && Due>W.Second && (bPromised || Due-W.Second<=165))
                {
                    R.Work=bCarry?EValeWork::Carry:EValeWork::Grind;
                    R.SecondsLeft=FMath::Max(0.f,float(Due-W.Second)-float(Fraction));
                }
                else if (!bCarry && W.MillStock && !W.Debris && !W.Closed)
                    R.Work=EValeWork::Sift;
            }
            R.Meetings = Person.Meetings;
            R.Trust = Person.Trust;
            R.LastHelpDay = Person.LastHelp;
            R.LastMemory = UTF8_TO_TCHAR(Weirfold::Stories[Person.Memory]);
        }
        Out.Hour = Hour();
        Out.MarketTurn = W.MarketTurn();
        Out.MarketSpeaker = Out.MarketListener = INDEX_NONE;
        Out.bMarketWarden = false;
        Out.MarketLine.Reset();
        if (Out.MarketTurn >= 0)
        {
            const auto Terms = W.Terms(TestRain);
            const auto Note = W.Overheard(Terms, Out.MarketTurn);
            if (Out.People.IsValidIndex(Note.Speaker) && Out.People.IsValidIndex(Note.Listener))
            {
                // The sample set beside Iona follows the same live terms
                // as the dialogue. It never grants or reserves an extra load.
                if (Terms.Result==Weirfold::Term::Sack)
                    Out.People[Weirfold::Farmer].Work=EValeWork::Offer;
                Out.MarketSpeaker = Note.Speaker;
                Out.MarketListener = Note.Listener;
                Out.bMarketWarden = Terms.WardenHere;
                Out.MarketLine = Out.People[Note.Speaker].Name + TEXT("    ") + UTF8_TO_TCHAR(Note.Words);
            }
        }
    }

    float Hour() const
    {
        const int M = W.Minute();
        const int Width = Weirfold::SecondsAt(M + 1) - Weirfold::SecondsAt(M);
        return float((M + (W.Second % Weirfold::DaySeconds - Weirfold::SecondsAt(M) + Fraction) / Width) / 60.);
    }

    bool ReadLink()
    {
        const auto Root = ValeIO::Read(Link);
        FString Identity, SessionToken;
        int LocalPort = 0;
        if (!Root || !Root->TryGetStringField(TEXT("world"), Identity) || !ValeIO::Hex(Identity, 32) ||
            !Root->TryGetStringField(TEXT("token"), SessionToken) || !ValeIO::Hex(SessionToken, 64) ||
            !Root->TryGetNumberField(TEXT("port"), LocalPort) || LocalPort < 1024 || LocalPort > 65535 ||
            !ValeIO::Header(Root, Identity) || (WorldId != TEXT("offline") && Identity != WorldId)) return false;
#if !UE_BUILD_SHIPPING
        bool bProbe = false;
        if ((ProbeStep != INDEX_NONE || bAnswerCheck || bMillProbe) &&
            (!Root->TryGetBoolField(TEXT("probe"), bProbe) || !bProbe)) return false;
#endif
        bool bIntent = false;
        if (Root->HasField(TEXT("intent")) && !Root->TryGetBoolField(TEXT("intent"), bIntent)) return false;
        // Never downgrade a pending conversation into an unguarded exchange.
        if (!bIntent && Queue.ContainsByPredicate([](const FMeeting& M){ return !M.Intent.IsEmpty(); })) return false;
        bool bPresetOnly = false;
        if (Root->HasField(TEXT("preset")) && !Root->TryGetBoolField(TEXT("preset"), bPresetOnly)) return false;
        bool bLocalMill = false;
        if (Root->HasField(TEXT("miller")) && !Root->TryGetBoolField(TEXT("miller"), bLocalMill)) return false;
        if (bLocalMill && !(bPresetOnly && bIntent)) return false;
#if !UE_BUILD_SHIPPING
        if (bMillProbe && !bLocalMill) return false;
#endif
        if (bAnswerCheck && (bLocalMill || !(bPresetOnly && bIntent))) return false;
        bMiller = bLocalMill;
        bPreset = bPresetOnly;
        bSupportsIntent = bIntent;
        WorldId = Identity;
        Token = SessionToken;
        Port = LocalPort;
        // A preset-only provider handles greetings, never free-form player text.
        bool bAvailable = false;
        bProvider = Root->TryGetBoolField(TEXT("reasoning"), bAvailable) && bAvailable;
        return true;
    }

    void Disconnect()
    {
        if (bConnected) UE_LOG(LogValeLife, Display, TEXT("Weirfold authority unavailable. Continuing locally."));
        bConnected = false;
        bProvider = false;
        // A later authority can acknowledge the same encounters, but never
        // receives the visitor's old text or an outstanding paid request.
        Queue.RemoveAll([](const FMeeting& M){ return !M.Words.IsEmpty() && M.Intent.IsEmpty(); });
        for (auto& Meeting : Queue)
        {
            Meeting.Words.Reset();
            Meeting.bReason = false;
        }
        WatchId.Reset();
        SyncIn = 10;
    }

    void Receive(const FHttpResponsePtr& Response)
    {
        if (!Response || Response->GetResponseCode() != 200 || Response->GetContent().Num() > ValeIO::MaxBytes)
            return Disconnect();
        Acknowledge(ValeIO::Parse(Response->GetContentAsString()));
    }

    void Acknowledge(const ValeIO::FObject& Root)
    {
        if (SentKind == TEXT("greet") && (Queue.IsEmpty() || Queue[0].Id != SentId)) return Disconnect();
        FString Id, Line;
        bool bPending = false;
        if (!ValeIO::Header(Root, WorldId) || !Root->TryGetStringField(TEXT("id"), Id) || Id != SentId ||
            !Root->TryGetStringField(TEXT("line"), Line) || !Root->TryGetBoolField(TEXT("pending"), bPending) ||
            !ValeIO::Snapshot(Root, W, History)) return Disconnect();
        if (!bConnected)
        {
            UE_LOG(LogValeLife, Display, TEXT("Weirfold authority online. Day %d, events %d."), W.Day(), W.Serial);
            if (bWritable)
            {
                FFileHelper::SaveStringToFile(WorldId, *ValeIO::LastAuthority(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
                SaveIn = 0;
            }
        }
        bConnected = true;
        if (SentKind == TEXT("greet") && !Queue.IsEmpty() && Id == Queue[0].Id)
        {
            const FMeeting& M = Queue[0];
            if (Queue.Num() == 1)
            {
                if (!M.LocalLine.IsEmpty() && !Line.IsEmpty() && Line != M.LocalLine)
                    SetReply(M.Index, Line);
                if (bPending && M.bReason)
                {
                    WatchId = Id;
                    WatchIndex = M.Index;
                }
            }
            Queue.RemoveAt(0);
            SaveIn = 0;
        }
        else if (SentKind == TEXT("watch") && Id == WatchId && !bPending)
        {
            if (!Line.IsEmpty()) SetReply(WatchIndex, Line);
            WatchId.Reset();
        }
        // Unacknowledged greetings remain visible while the authority catches up.
        for (const FMeeting& M : Queue)
        {
            if (M.Trip) W.Protect(M.Index, M.Trip, Log());
            else if (!M.TalkOnly() || !W.QuestionBlocked(M.Index)) W.Greet(M.Index, Log());
        }
        SyncIn = !Queue.IsEmpty() ? .1 : !WatchId.IsEmpty() ? .65 : 10.;
    }

    void SetReply(int Index, const FString& Line)
    {
        if (Index < 0 || Index >= Weirfold::Count) return;
        Reply = FString(UTF8_TO_TCHAR(Weirfold::People[Index].Name)) + TEXT("    ") + ValeIO::CleanLine(Line, 180);
    }

    void Sync(float Delta)
    {
        if (Link.IsEmpty()) return;
        if (Request)
        {
            if (!EHttpRequestStatus::IsFinished(Request->GetStatus())) return;
            Receive(Request->GetStatus() == EHttpRequestStatus::Succeeded ? Request->GetResponse() : nullptr);
            Request.Reset();
            return;
        }
        // Let startup PSOs and the network thread settle. Cold rendering
        // frames can consume a short HTTP timeout before the very first poll.
        SyncIn -= bFirstRequest ? FMath::Min(Delta, .1f) : Delta;
        if (SyncIn > 0) return;
        if (!bConnected && !ReadLink()) return Disconnect();
        auto Root = Envelope();
        SentKind = TEXT("sync");
        SentId.Reset();
        if (!Queue.IsEmpty())
        {
            const FMeeting& M = Queue[0];
            SentKind = TEXT("greet");
            SentId = M.Id;
            Root->SetStringField(TEXT("person"), UTF8_TO_TCHAR(Weirfold::People[M.Index].Id));
            if (!M.Intent.IsEmpty()) Root->SetStringField(TEXT("intent"), M.Intent);
            if (M.Trip) Root->SetNumberField(TEXT("trip"), M.Trip);
            Root->SetBoolField(TEXT("reason"), M.bReason);
            Root->SetStringField(TEXT("words"), M.bReason ? M.Words : FString());
        }
        else if (!WatchId.IsEmpty())
        {
            SentKind = TEXT("watch");
            SentId = WatchId;
        }
        Root->SetStringField(TEXT("kind"), SentKind);
        Root->SetStringField(TEXT("id"), SentId);
        FString Text;
        if (!ValeIO::Encode(Root, Text)) return Disconnect();
        Request = FHttpModule::Get().CreateRequest();
        Request->SetURL(FString::Printf(TEXT("http://127.0.0.1:%d/v1/vale"), Port));
        Request->SetVerb(TEXT("POST"));
        Request->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
        Request->SetHeader(TEXT("Authorization"), TEXT("Bearer ") + Token);
        Request->SetContentAsString(Text);
        Request->SetTimeout(bFirstRequest ? 8.f : 2.f);
        bFirstRequest = false;
        if (!Request->ProcessRequest())
        {
            Request.Reset();
            Disconnect();
        }
    }

#if !UE_BUILD_SHIPPING
    void Probe(FValeLife& Owner, float Delta)
    {
        if (ProbeStep == INDEX_NONE) return;
        ProbeTime += Delta;
        if (ProbeTime < 30)
        {
            if (!bConnected || Request || !Queue.IsEmpty()) return;
            if (ProbeStep < 3)
            {
                Owner.Greet(ProbeStep < 2 ? Weirfold::Farmer : Weirfold::Miller);
                ++ProbeStep;
                return;
            }
        }
        if (ProbeStep == 3 && Queue.IsEmpty() && bConnected && W.Locals[0].Meetings == 2 &&
            W.Locals[1].Meetings == 1 && W.Locals[0].LastHelp && W.MillStock == 3 && !W.Cargo)
        {
            UE_LOG(LogValeLife, Display, TEXT("ValeServer check PASS. Three acknowledged meetings, mill stock %d."), W.MillStock);
        }
        else
        {
            UE_LOG(LogValeLife, Error, TEXT("ValeServer check FAILED after %.1f s. Step %d."), ProbeTime, ProbeStep);
        }
        ProbeStep = INDEX_NONE;
        if (Request) Request->CancelRequest();
        Request.Reset();
        Link.Reset();
        Token.Reset();
        bConnected = false;
    }

    // Two fresh processes exercise the ordinary production serializer in an
    // isolated directory. The second launch is read-only and needs the first.
    bool BridgeCheck(int Chapter, int Series)
    {
        if (Series <= 0 || (Chapter != 1 && Chapter != 2)) return false;
        WorldId = FString::Printf(TEXT("Bell%d"), Series);
        Filename = FPaths::ProjectSavedDir() / TEXT("ValeChecks") / (WorldId + TEXT(".json"));
        if (Chapter == 1)
        {
            W.Greet(Weirfold::Farmer, Log());
            W.Greet(Weirfold::Farmer, Log());
            W.Greet(Weirfold::Miller, Log());
            W.Advance(Weirfold::SecondsAt(1085) - W.Second, Log());
            if (!W.Bridge.Funded || W.Bridge.Opened || W.Bridge.Spent ||
                W.Task(Weirfold::Warden).Where != Weirfold::Place::Bridge) return false;
            W.Advance(Weirfold::SecondsAt(1275) - W.Second, Log());
            if (!W.Bridge.Opened || !W.ValidTail(History.GetData(), History.Num())) return false;
            bWritable = true;
            const bool bSaved = Save();
            bWritable = false;
            if (!bSaved) return false;
        }
        else
        {
            const auto Document = ValeIO::Read(Filename);
            const ValeIO::FObject* Fields = nullptr;
            int Opened = 0;
            if (!Document || !Document->TryGetObjectField(TEXT("state"), Fields) ||
                !ValeIO::Integer((*Fields)->TryGetField(TEXT("bridge.opened")), Opened) ||
                !Opened || !Restore(Document) || W.Bridge.Opened != Opened || W.Bridge.Spent) return false;
            // Keep the visual check at night even if this follow-up launch
            // happens days later. Process the full interval on the test copy.
            if (W.Weather().Daylight > 0) W.Advance(W.After(1275 - W.Minute()) - W.Second, Log());
        }
        return W.Helped() && W.Bridge.Opened && W.Bridge.Minutes == Weirfold::Works::Duration &&
               W.Weather().Daylight == 0 && W.ValidTail(History.GetData(), History.Num());
    }

    // A real, isolated checkpoint after the mark. On the second launch the
    // catch-up interval ends at a fixed hour on the following day. It uses
    // the same restore, economy and weather as a player returning from a break.
    bool FenCheck(int Series)
    {
        if (Series<=0 || (FenCase!=1 && FenCase!=2)) return false;
        WorldId=FString::Printf(TEXT("Fen%d"), Series);
        Filename=FPaths::ProjectSavedDir() / TEXT("ValeChecks") / (WorldId+TEXT(".json"));
        if (FenCase==1)
        {
            W.Advance(2*Weirfold::DaySeconds+Weirfold::SecondsAt(1010)-W.Second,Log());
            return W.Fen.CanMark(W.Minute()) && W.ValidTail(History.GetData(),History.Num());
        }
        const auto Root=ValeIO::Read(Filename);
        const ValeIO::FObject* Fields=nullptr;
        int64 SavedAt=0;
        int Cut=0;
        if (!Root || !Root->TryGetObjectField(TEXT("state"),Fields) ||
            !Root->TryGetNumberField(TEXT("updated"),SavedAt) || SavedAt<=0 || SavedAt>MAX_int64-Weirfold::MaxAwaySeconds ||
            !ValeIO::Integer((*Fields)->TryGetField(TEXT("fen.cut")),Cut) || !Cut) return false;
        const int Away=Weirfold::DaySeconds+Weirfold::SecondsAt(1040)-Weirfold::SecondsAt(Weirfold::Rushes::CutTime);
        if (!Restore(Root,Weirfold::Version,SavedAt+Away)) return false;
        return W.Day()==4 && W.Minute()==1040 && W.Fen.Cut==Cut && W.Fen.Stake && W.Fen.Ready && W.Weaving() &&
               W.ValidTail(History.GetData(),History.Num());
    }

    static bool Check()
    {
        int32 Visit = 0;
        if (!ValeIO::Review(TEXT("-game -ValeView=2")) || !ValeIO::Review(TEXT("-ValeRiverCheck")) ||
            !ValeIO::Review(TEXT("-valestory=bridge")) || !ValeIO::Review(TEXT("/ExplorerCheck")) ||
            !ValeIO::Review(TEXT("-ValeHeritage")) || !ValeIO::Review(TEXT("-ValeBridge=2")) ||
            !ValeIO::Review(TEXT("-ValeFen=1 -ValeSeries=8")) ||
            !ValeIO::Review(TEXT("-game \"\" -ValeDrowned")) || !ValeIO::Review(TEXT("ValeView=2")) ||
            !ValeIO::Review(TEXT("--ValeDrowned")) || !ValeIO::Review(TEXT("-ValeFlock")) ||
            !ValeIO::Review(TEXT("-VALESWIFTS")) || !ValeIO::Review(TEXT("-ValeShelter=2")) ||
            !ValeIO::Review(TEXT("-ValeWaterAudit")) || !ValeIO::Review(TEXT("-ValeListen")) ||
            !ValeIO::Review(TEXT("-ValeNoRainContacts")) || !ValeIO::Review(TEXT("-ValeNoCaustics")) ||
            !ValeIO::Review(TEXT("-ValeServer -ValeSocial=2")) || !ValeIO::Review(TEXT("-ValeConversationCheck")) ||
            !ValeIO::Review(TEXT("-ValeAI -ValeAnswerCheck")) ||
            !ValeIO::Review(TEXT("-ValeMiller=1 -ValeServer")) ||
            !ValeIO::Review(TEXT("-ValeSeries=0")) || !ValeIO::Review(TEXT("-ValeSeries=-1")) ||
            !ValeIO::Review(TEXT("-ValeSeries=3x")) || !ValeIO::Review(TEXT("-ValeSeries=2147483648")) ||
            !ValeIO::Review(TEXT("-ValeSeries=6 -ValeSeries=7")) || !ValeIO::Review(TEXT("-ValeHour=nan")) ||
            ValeIO::Review(TEXT("-ValeSeries=17 -ValeSocial=1 -ValeConversationCheck"), &Visit) || Visit != 17 ||
            ValeIO::Review(TEXT("-ValeServer -ValeAI -ValeSeries=42"), &Visit) || Visit != 42 ||
            !ValeIO::Review(TEXT("-ValeSeries=9 -ValeView=2"), &Visit) || Visit != 0 ||
            ValeIO::Review(TEXT("-ValeServer -ValeAI -log=ValeCheck.log"), &Visit) || Visit != 0) return false;

        // A preset-only link in ordinary play can send an opted-in
        // greeting. It never accepts the visitor's private text.
        {
            FValeLife Limited;
            Limited.Session = MakeUnique<FSession>();
            auto& Fixed = *Limited.Session;
            Fixed.bWritable = false;
            Fixed.Link = TEXT("preset test");
            Fixed.bConnected = Fixed.bProvider = Fixed.bReason = Fixed.bPreset = true;
            Fixed.Present(Limited.Current);
            FString Denied;
            if (Limited.CanAsk() || Limited.Ask(2, FValeLife::SampleQuestion, Denied) ||
                Limited.Greet(2).IsEmpty() || Fixed.Queue.Num() != 1 || !Fixed.Queue[0].bReason ||
                !Fixed.Queue[0].Words.IsEmpty()) return false;
        }
        // Exercise the real consent and inventory gates without connecting,
        // writing a player save or ever advancing the HTTP request pump.
        FValeLife Trial;
        Trial.Session = MakeUnique<FSession>();
        auto& TextSession = *Trial.Session;
        TextSession.bWritable = false;
        TextSession.Link = TEXT("local test");
        TextSession.Present(Trial.Current);
        FString Answer;
        const FString Prompt = TEXT("Has the river come up?");
        TextSession.bConnected = true;
        TextSession.bProvider = true;
        if (Trial.Ask(2, Prompt, Answer)) return false;
        TextSession.bReason = true;
        TextSession.bProvider = false;
        if (Trial.Ask(2, Prompt, Answer)) return false;
        TextSession.bProvider = true;
        TextSession.bPreset = true;
        if (Trial.CanAsk() || Trial.Ask(2, Prompt, Answer)) return false;
        TextSession.bAnswerCheck = true;
        if (!Trial.CanAsk() || Trial.Ask(2, Prompt, Answer) ||
            Trial.Ask(0, FValeLife::SampleQuestion, Answer)) return false;
        TextSession.bPreset = TextSession.bAnswerCheck = false;
        const FString Punctuation = TEXT("I’ll read the gauge — ‘twice’.");
        if (ValeIO::CleanLine(Punctuation, 180) != Punctuation ||
            ValeIO::CleanLine(TEXT("A\u202eB\u200bC\u2066D"),180) != TEXT("ABCD")) return false;
        if (Trial.Ask(2, TEXT(" "), Answer) || Trial.Ask(2, TEXT("<tag>"), Answer) ||
            Trial.Ask(2, FString::ChrN(241,TEXT('A')), Answer)) return false;
        if (!Trial.Ask(0, Prompt, Answer) || Answer.IsEmpty() || !Trial.Current.bAwaitingReply ||
            TextSession.Queue.Num()!=1 || TextSession.Queue[0].Words != Prompt) return false;
        if (Trial.Ask(2, Prompt, Answer)) return false;
        FString Encoded;
        if (!ValeIO::Encode(TextSession.Checkpoint(), Encoded) || Encoded.Contains(Prompt) ||
            Encoded.Contains(TEXT("\"reason\"")) || Encoded.Contains(TEXT("\"words\""))) return false;
        TextSession.Disconnect();
        if (Trial.CanAsk() || TextSession.Queue.Num() != 1 || TextSession.Queue[0].bReason ||
            !TextSession.Queue[0].Words.IsEmpty() || TextSession.Queue[0].Intent != TEXT("talk")) return false;
        TextSession.bProvider = TextSession.bConnected = true;
        if (Trial.Ask(0, Prompt, Answer) || TextSession.W.Cargo || Answer.IsEmpty()) return false;
        Trial.Greet(0);
        auto Deferred = MoveTemp(TextSession.Queue);
        if (!TextSession.W.Cargo || Trial.Ask(1, Prompt, Answer) || !TextSession.W.Cargo) return false;
        TextSession.Queue = MoveTemp(Deferred);
        Trial.Greet(1);
        TextSession.Disconnect();
        if (TextSession.Queue.Num() != 3 || TextSession.Queue[1].Intent != TEXT("take") ||
            TextSession.Queue[2].Intent != TEXT("leave") || TextSession.W.MillStock != 3 ||
            !ValeIO::Encode(TextSession.Checkpoint(), Encoded)) return false;

        // A dropped request and a lost acknowledgement must both converge.
        // Feed the real reply parser one prefix at a time after a restart.
        FSession Reconnected, Authority;
        Reconnected.Link = TextSession.Link;
        Reconnected.bWritable = false;
        if (!Reconnected.Restore(ValeIO::Parse(Encoded)) || Reconnected.Queue.Num() != 3) return false;
        for (int I = 0; I < 3; ++I)
        {
            const auto& Next = Reconnected.Queue[0];
            if (Next.bReason || !Next.Words.IsEmpty()) return false;
            Authority.W.Greet(Next.Index, Authority.Log());
            auto Echo = Authority.Envelope();
            ValeIO::WriteSnapshot(Echo, Authority.W, Authority.History);
            Echo->SetStringField(TEXT("id"), Next.Id);
            Echo->SetStringField(TEXT("line"), TEXT(""));
            Echo->SetBoolField(TEXT("pending"), I == 0);
            Reconnected.SentKind = TEXT("greet");
            Reconnected.SentId = Next.Id;
            Reconnected.Acknowledge(Echo);
            if (!Reconnected.bConnected || !Reconnected.WatchId.IsEmpty() || Reconnected.Queue.Num() != 2 - I ||
                Reconnected.W.Locals[0].Meetings != 2 || Reconnected.W.Locals[1].Meetings != 1 ||
                Reconnected.W.Serial != 5 || Reconnected.W.MillStock != 3 || Reconnected.W.Cargo) return false;
            if (I == 0)
            {
                Reconnected.Acknowledge(Echo);
                if (Reconnected.bConnected || Reconnected.Queue.Num() != 2 || Reconnected.W.Serial != 5) return false;
            }
        }

        // A delayed sync can reveal an existing offer. Replaying a queued
        // hello over that offer must never pick the sack up automatically.
        FSession Stale, Earlier;
        Stale.bWritable = false;
        Stale.SentKind = TEXT("sync");
        Stale.Queue.Add(TextSession.Queue[0]);
        Earlier.W.Greet(0, Earlier.Log());
        auto Offer = Earlier.Envelope();
        ValeIO::WriteSnapshot(Offer, Earlier.W, Earlier.History);
        Offer->SetStringField(TEXT("id"), TEXT(""));
        Offer->SetStringField(TEXT("line"), TEXT(""));
        Offer->SetBoolField(TEXT("pending"), false);
        Stale.Acknowledge(Offer);
        if (!Stale.bConnected || Stale.W.Cargo || Stale.W.Serial != 1 || Stale.Queue.Num() != 1) return false;
        UE_LOG(LogValeLife, Display, TEXT("ValeLife replay PASS. Preserved three encounters and exactly one delivery."));

        FSession A, B;
        A.Filename = FPaths::ProjectSavedDir() / TEXT("Automation/ValeLife") / (FGuid::NewGuid().ToString() + TEXT(".json"));
        if (A.W.Task(0).Where != Weirfold::Place::Field || A.W.Closed) return false;
        A.W.Greet(0, A.Log());
        A.W.Greet(0, A.Log());
        if (!A.W.Cargo) return false;
        A.TickAutosave(30.);
        if (!A.PendingSave.IsValid()) return false;
        A.W.Greet(1, A.Log());
        const double Begin = FPlatformTime::Seconds();
        if (A.W.Cargo || !A.Save()) return false;
        const double Written = FPlatformTime::Seconds();
        const auto Document = ValeIO::Read(A.Filename);
        const bool bLoaded = B.Restore(Document);
        const double Loaded = FPlatformTime::Seconds();
        FSession BeforeDelivery;
        const FString Backup = A.Filename + TEXT(".bak");
        const bool bBackedUp = BeforeDelivery.Restore(ValeIO::Read(Backup));
        IFileManager::Get().Delete(*A.Filename);
        IFileManager::Get().Delete(*Backup);
        if (!bLoaded || B.W.Cargo || !bBackedUp || !BeforeDelivery.W.Cargo) return false;
        // A v1 save is exactly the original field set. A forged version,
        // truncated state or new event type must never gain migration access.
        FSession C;
        Document->SetNumberField(TEXT("version"), Weirfold::PreviousVersion);
        if (C.Restore(Document, Weirfold::PreviousVersion)) return false;
        const auto OldFields = Document->GetObjectField(TEXT("state"));
        auto RemoveProject = [&OldFields](const char* Prefix, const char* Field, int, int, int)
        {
            OldFields->RemoveField(ValeIO::Key(Prefix, Field));
        };
        A.W.Fen.Fields("fen", RemoveProject);
        if (C.Restore(Document) || !C.Restore(Document, Weirfold::PreviousVersion) ||
            C.W.Fen.Trip || C.W.MillStock != A.W.MillStock || C.W.Locals[0].Meetings != 2) return false;
        Document->SetNumberField(TEXT("version"), Weirfold::FirstVersion);
        if (C.Restore(Document, Weirfold::FirstVersion)) return false;
        A.W.Bridge.Fields("bridge", RemoveProject);
        if (C.Restore(Document) || !C.Restore(Document, Weirfold::FirstVersion) ||
            C.W.Bridge.Requested || C.W.MillStock != A.W.MillStock || C.W.Locals[0].Meetings != 2) return false;
        OldFields->RemoveField(TEXT("grain"));
        if (C.Restore(Document, Weirfold::FirstVersion)) return false;
        if (!bLoaded || B.W.Locals[0].Meetings != 2 || !B.W.Locals[1].LastHelp ||
            B.W.Propose(0, Weirfold::Plan::Grind, B.W.Locals[0].MeetingId, B.Log()) ||
            !B.W.Propose(1, Weirfold::Plan::Grind, B.W.Locals[1].MeetingId, B.Log())) return false;
        const int Flour = B.W.Flour;
        B.W.Advance(130, B.Log());
        if (B.W.Flour != Flour + 1) return false;
        B.W.Advance(Weirfold::SecondsAt(885) - B.W.Second, B.Log());
        if (!B.W.Closed || !B.W.Warning || !B.W.Delayed || B.W.Task(0).Where != Weirfold::Place::Home ||
            B.W.Task(2).Where != Weirfold::Place::Crossing) return false;
        const int Stock = B.W.MillStock;
        B.W.Advance(45, B.Log());
        if (B.W.Task(0).Where != Weirfold::Place::Mill || B.W.Task(1).Where != Weirfold::Place::Mill) return false;
        B.W.Advance(120, B.Log());
        if (B.W.Delayed || B.W.MillStock != Stock + 1) return false;
        B.W.Advance(Weirfold::SecondsAt(1100) - B.W.Second, B.Log());
        if (!B.W.Valid() || B.W.Closed || B.W.Debris || B.W.Bridge.Opened ||
            !B.W.Bridge.Funded || B.W.Task(Weirfold::Warden).Where != Weirfold::Place::Bridge) return false;
        B.W.Advance(Weirfold::SecondsAt(1120) - B.W.Second, B.Log());
        if (!B.W.Bridge.Opened || B.W.Bridge.Spent || !B.W.ValidTail(B.History.GetData(), B.History.Num())) return false;
        FSession Town;
        Town.W.Advance(Weirfold::DaySeconds + Weirfold::SecondsAt(1050) - Town.W.Second, Town.Log());
        if (!Town.W.Bridge.Opened || !Town.W.Bridge.Spent ||
            !Town.W.ValidTail(Town.History.GetData(), Town.History.Num())) return false;
        const double BeforeAway = FPlatformTime::Seconds();
        A.W.Advance(Weirfold::MaxAwaySeconds, A.Log());
        const double AfterAway = FPlatformTime::Seconds();
        UE_LOG(LogValeLife, Display, TEXT("ValeLife check timings. First save %.3f ms, load %.3f ms, 14 days away %.3f ms, %d events."),
            (Written - Begin) * 1000., (Loaded - Written) * 1000., (AfterAway - BeforeAway) * 1000., A.W.Serial);
        return A.W.Valid() && A.History.Num() == ValeIO::HistorySize;
    }
#endif
};

FValeLife::FValeLife() = default;
FValeLife::~FValeLife() { Stop(); }

void FValeLife::Start(int32 RegionSeed)
{
    if (Session) return;
    Session = MakeUnique<FSession>();
    auto& S = *Session;
    if (RegionSeed >= 0) S.W.Seed = Weirfold::Bound(RegionSeed, 0, Weirfold::MaxAge);
    const TCHAR* Args = FCommandLine::Get();
    int32 VisitSeries = 0;
#if !UE_BUILD_SHIPPING
    int32 MillChapter = 0;
    if (FParse::Value(Args, TEXT("ValeMiller="), MillChapter))
    {
        S.bWritable = false;
        int32 Series = 0;
        const bool bValid = FParse::Value(Args, TEXT("ValeSeries="), Series) && Series > 0 &&
            (MillChapter == 1 || MillChapter == 2) && !FParse::Param(Args, TEXT("ValeServer")) &&
            !FParse::Param(Args, TEXT("ValeServerCheck")) && !FParse::Param(Args, TEXT("ValeAnswerCheck"));
        if (bValid)
        {
            const FString Stem = FPaths::ProjectSavedDir() / TEXT("ValeChecks") /
                FString::Printf(TEXT("Miller%d"), Series);
            if (FParse::Param(Args, TEXT("ValeAI")))
            {
                S.bMillProbe = S.bReason = true;
                S.Link = Stem + TEXT(".link");
            }
            else
            {
                // Two isolated checkpoints. The second launch processes
                // exactly one game day away using the production loader.
                const FString First = Stem + TEXT("-1.json");
                S.Filename = Stem + FString::Printf(TEXT("-%d.json"), MillChapter);
                bool bFresh = !IFileManager::Get().FileExists(*S.Filename);
                if (bFresh && MillChapter == 2)
                {
                    const auto Root = ValeIO::Read(First);
                    int64 Then = 0;
                    bFresh = Root && Root->TryGetNumberField(TEXT("updated"), Then) && Then > 0 &&
                        Then < MAX_int64 - Weirfold::DaySeconds &&
                        S.Restore(Root, Weirfold::Version, Then + Weirfold::DaySeconds);
                }
                S.bWritable = bFresh;
                S.bObserveMill = bFresh && MillChapter == 1;
            }
        }
        if (!S.bWritable && !S.bMillProbe)
            UE_LOG(LogValeLife, Error, TEXT("Miller review requires a fresh, isolated series and a valid day."));
        S.Present(Current);
        return;
    }
    if (FParse::Value(Args, TEXT("ValeMarket="), S.MarketCase))
    {
        S.bWritable = false;
        if (S.MarketCase == 2)
        {
            S.W.Greet(Weirfold::Farmer, S.Log());
            S.W.Greet(Weirfold::Farmer, S.Log());
            S.W.Greet(Weirfold::Miller, S.Log());
        }
        S.W.Advance(Weirfold::SecondsAt(Weirfold::Market::Opens) - S.W.Second, S.Log());
        S.Present(Current);
        return;
    }
    if (FParse::Value(Args, TEXT("ValeFen="), S.FenCase))
    {
        int32 Series = 0;
        S.bWritable = false;
        S.bFenReady = FParse::Value(Args, TEXT("ValeSeries="), Series) && S.FenCheck(Series);
        S.Present(Current);
        if (!S.bFenReady)
        {
            UE_LOG(LogValeLife, Error, TEXT("ValeFen chapter %d could not verify the isolated series."), S.FenCase);
        }
        return;
    }
    int32 BridgeChapter = 0;
    if (FParse::Value(Args, TEXT("ValeBridge="), BridgeChapter))
    {
        int32 Series = 0;
        S.bWritable = false;
        const bool bPassed = FParse::Value(Args, TEXT("ValeSeries="), Series) && S.BridgeCheck(BridgeChapter, Series);
        S.Present(Current);
        if (bPassed)
        {
            UE_LOG(LogValeLife, Display, TEXT("ValeBridge chapter %d PASS. Request %d funded %d opened %d work %d."),
                BridgeChapter, Current.BridgeRequested, Current.BridgeFunded, Current.BridgeOpened, Current.BridgeWork);
        }
        else
        {
            UE_LOG(LogValeLife, Error, TEXT("ValeBridge chapter %d FAILED. Check the isolated series number."), BridgeChapter);
        }
        return;
    }
    const bool bCheck = FParse::Param(Args, TEXT("ValeLifeCheck"));
    if (bCheck)
    {
        if (FSession::Check())
        {
            UE_LOG(LogValeLife, Display, TEXT("ValeLife check PASS. Restored a delivery, validated errands, closed and reopened the ford."));
        }
        else
        {
            UE_LOG(LogValeLife, Error, TEXT("ValeLife check FAILED."));
        }
    }
    float Hour = 0, Rain = 0;
    int Seed = 0, Day = 1;
    const bool bDay = FParse::Value(Args, TEXT("ValeDay="), Day);
    const bool bTime = FParse::Value(Args, TEXT("ValeHour="), Hour) && FMath::IsFinite(Hour);
    const bool bRain = FParse::Value(Args, TEXT("ValeRain="), Rain) && FMath::IsFinite(Rain);
    const bool bSeed = FParse::Value(Args, TEXT("ValeSeed="), Seed);
    if (bCheck || bTime || bRain || bSeed || bDay || ValeIO::Review(Args, &VisitSeries))
    {
        S.bWritable = false;
        if (bSeed) S.W.Seed = Weirfold::Bound(Seed, 0, Weirfold::MaxAge);
        if (bRain) S.TestRain = FMath::RoundToInt(FMath::Clamp(Rain, 0.f, 1.f) * 1000.f);
        if (bTime || bDay)
        {
            const int Morning = (Weirfold::Bound(Day,1,112)-1)*Weirfold::DaySeconds;
            if (Morning>S.W.Second) S.W.Advance(Morning-S.W.Second,S.Log());
            const int T = Morning+(bTime ? Weirfold::SecondsAt(FMath::RoundToInt(FMath::Clamp(Hour, 0.f, 23.9833f) * 60))
                                        : Weirfold::StartSecond);
            if (T < S.W.Second) S.W.Second = T;
            else S.W.Advance(T - S.W.Second, S.Log(), S.TestRain);
        }
    }
    if (FParse::Param(Args, TEXT("ValeAnswerCheck")))
    {
        S.bWritable = false;
        if (FParse::Param(Args, TEXT("ValeAI")) && !FParse::Param(Args, TEXT("ValeServer")) &&
            !FParse::Param(Args, TEXT("ValeServerCheck")))
        {
            S.bAnswerCheck = S.bReason = true;
            S.Link = FPaths::ProjectSavedDir() / TEXT("ValeAnswerProbe.link");
        }
    }
    else if (FParse::Param(Args, TEXT("ValeServerCheck")))
    {
        S.bWritable = false;
        S.Link = FPaths::ProjectSavedDir() / TEXT("ValeProbe.link");
        S.ProbeStep = 0;
    }
#endif
    if (S.bWritable)
    {
        if (!VisitSeries && FParse::Param(Args, TEXT("ValeServer")))
        {
            S.Link = FPaths::ProjectSavedDir() / TEXT("Vale.link");
            if (!S.ReadLink())
            {
                FString Last;
                if (IFileManager::Get().FileSize(*ValeIO::LastAuthority()) == 32 &&
                    FFileHelper::LoadFileToString(Last, *ValeIO::LastAuthority()) && ValeIO::Hex(Last, 32))
                {
                    S.WorldId = Last;
                    UE_LOG(LogValeLife, Display, TEXT("Weirfold authority offline. Resuming its cached world."));
                }
                else
                {
                    S.Link.Reset();
                    UE_LOG(LogValeLife, Display, TEXT("No active Weirfold link. Using the local save for this session."));
                }
            }
            else S.bReason = FParse::Param(Args, TEXT("ValeAI"));
        }
        const FString Stem = FPaths::ProjectSavedDir() / TEXT("SaveGames") / (TEXT("AsterVale-") + S.WorldId);
        FString Legacy = Stem;
        S.Filename = Stem + FString::Printf(TEXT("-v%d.json"), Weirfold::Version);
#if !UE_BUILD_SHIPPING
        // Multi-process checks exercise the production serializer and catch-up
        // clock while keeping their trips out of the player's save directory.
        if (VisitSeries > 0)
        {
            Legacy.Reset();
            S.Filename = FPaths::ProjectSavedDir() / TEXT("ValeChecks") /
                FString::Printf(TEXT("Itinerary%d.json"), VisitSeries);
        }
#endif
        S.Load(Legacy);
    }
    S.Present(Current);
    UE_LOG(LogValeLife, Display, TEXT("Weirfold day %d at %.2f. Rain %.2f, river %.2f, ford %s. %d residents."),
        Current.Day, Current.Hour, Current.Rain, Current.River, Current.bFordClosed ? TEXT("closed") : TEXT("open"), Current.People.Num());
}

#if !UE_BUILD_SHIPPING
bool FValeLife::ReviewMarket(int32 Step, float SecondsBefore)
{
    using namespace Weirfold;
    if (!Session || Session->bWritable || Session->bConnected || Session->Request ||
        (Session->MarketCase != 1 && Session->MarketCase != 2) || Step < 0 || Step > Market::Turns + 1)
        return false;
    auto& S = *Session;
    auto& W = S.W;
    const bool bHelped = S.MarketCase == 2;
    const int Worker = bHelped ? Miller : Farmer;
    const int Begin = SecondsAt(Market::Opens), End = SecondsAt(Market::Closes);
    if (!FMath::IsFinite(SecondsBefore) || SecondsBefore<0.f || SecondsBefore>12.f ||
        (SecondsBefore>0.f && Step!=Market::Turns+1)) return false;
    const int Whole=FMath::CeilToInt(SecondsBefore);
    const int Target = Step <= Market::Turns ?
        Begin + (Step * (End - Begin) + Market::Turns - 1) / Market::Turns : SecondsAt(Market::Closes + 40)-Whole;
    if (Target < W.Second) return false;
    S.Fraction=Whole-SecondsBefore;
    const int Previous = W.Locals[Worker].Promised;
    W.Advance(Target - W.Second, S.Log());
    S.Present(Current);
    if (!W.ValidTail(S.History.GetData(), S.History.Num()) || W.Helped() != bHelped ||
        W.Cargo || W.Locals[Warden].Meetings || W.Locals[Farmer].Meetings != (bHelped ? 2 : 0) ||
        W.Locals[Miller].Meetings != (bHelped ? 1 : 0)) return false;
    if (Step < Market::Turns)
        return Current.MarketTurn == Step && !Current.MarketLine.IsEmpty() && W.Terms().Actor() == Worker;
    if (!Current.MarketLine.IsEmpty() || S.History.Num() < 2) return false;
    const auto& EventRow = S.History.Last();
    if (SecondsBefore>0.f)
        return Previous && W.Locals[Worker].Promised==Previous && W.Task(Worker).Where==Place::Mill &&
               FMath::Abs(Current.People[Worker].SecondsLeft-SecondsBefore)<.01f;
    if (Step == Market::Turns)
    {
        const auto& Talk = S.History.Last(1);
        return Talk.Type == int(Kind::Gather) && Talk.Amount == int(bHelped ? Term::Stones : Term::Sack) &&
               EventRow.Type == int(Kind::Plan) && EventRow.Cause == Talk.Id &&
               EventRow.Actor == Worker && W.Locals[Worker].Promised == EventRow.Id &&
               W.Task(Worker).Where == Place::Mill;
    }
    return Previous && EventRow.Cause == Previous && EventRow.Actor == Worker &&
           EventRow.Type == int(bHelped ? Kind::Grind : Kind::Delivery) && !W.Locals[Worker].Errand &&
           W.Grain == 4 && W.MillStock == (bHelped ? 2 : 3) && W.Flour == (bHelped ? 7 : 6);
}

bool FValeLife::ReviewFen(int32 Step)
{
    if (!Session || !Session->bFenReady || Session->bWritable) return false;
    auto& S=*Session;
    auto& W=S.W;
    auto Until=[&](int Day,int Minute)
    {
        const int T=(Day-1)*Weirfold::DaySeconds+Weirfold::SecondsAt(Minute);
        if (W.Second>T) return false;
        W.Advance(T-W.Second,S.Log());
        S.Present(Current);
        return W.ValidTail(S.History.GetData(),S.History.Num());
    };
    if (S.FenCase==1)
    {
        if (Step==1) return W.Fen.CanMark(W.Minute()) && W.Day()==3;
        if (!W.Fen.Stake || !W.Fen.Out()) return false;
        if (Step==2) return !Current.Rush.bCanMark && W.Fen.Bundles()==4;
        if (Step!=3 || !Until(3,Weirfold::Rushes::CutTime) || !W.Fen.Carrying()) return false;
        S.bWritable=true;
        const bool bSaved=S.Save();
        S.bWritable=false;
        return bSaved;
    }
    if (S.FenCase!=2 || !W.Fen.Stake) return false;
    if (Step==4) return W.Weaving() && W.Fen.Ready && !W.Fen.Screen;
    if (Step==5) return Until(4,Weirfold::Rushes::Install) && W.Fen.Finished() && W.Fen.Border==2;
    if (Step!=6 || !W.Fen.Screen || !Until(8,545) || !W.Fen.Saved) return false;
    const int Screen=W.Fen.Screen, Saved=W.Fen.Saved;
    UE_LOG(LogValeLife,Display,TEXT("VALE_FEN sheltered grain %d stock %d screen %d"),Saved,W.Grain,Screen);
    return Until(97,720) && W.Fen.Screen==Screen && W.Fen.Saved==Saved && !W.Fen.Cut && !W.Fen.Stake;
}

bool FValeLife::ReviewMillShift()
{
    if (!Session || !Session->bObserveMill || !Session->bWritable || !Session->Link.IsEmpty() ||
        Session->bConnected || Session->Request) return false;
    auto& S = *Session;
    const auto& Tom = S.W.Locals[Weirfold::Miller];
    if (Tom.Errand != int(Weirfold::Plan::Grind) || !Tom.Promised) return false;
    const int Remaining = FSession::WorkTick(Tom.Due) - S.W.Second;
    if (Remaining < 14 || !S.Save()) return false;
    S.bWritable = S.bObserveMill = false;
    S.W.Advance(Remaining - 14, S.Log());
    S.Fraction = 0.;
    S.Present(Current);
    return S.W.Valid() && Current.People[Weirfold::Miller].SecondsLeft == 14.f;
}

bool FValeLife::ReviewUntil(int32 MinuteOfDay)
{
    if (!Session || Session->bWritable || Session->bConnected || Session->Request ||
        !FParse::Param(FCommandLine::Get(),TEXT("ValeWeather")) || MinuteOfDay<0 || MinuteOfDay>=1440)
        return false;
    auto& S=*Session;
    const int Target=Weirfold::SecondsAt(MinuteOfDay);
    if (Target<S.W.Second) return false;
    S.TestRain=-1;
    S.W.Advance(Target-S.W.Second,S.Log());
    S.Present(Current);
    return S.W.Valid();
}
#endif

void FValeLife::Tick(float DeltaSeconds)
{
    if (!Session || !FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0) return;
#if !UE_BUILD_SHIPPING
    if (Session->MarketCase || Session->FenCase) return;
#endif
    auto& S = *Session;
    S.Fraction += FMath::Min(DeltaSeconds, 60.f);
    const int Seconds = int(S.Fraction);
    S.Fraction -= Seconds;
    if (Seconds) S.W.Advance(Seconds, S.Log(), S.TestRain);
    const bool bPolling = S.Request.IsValid();
    S.Sync(DeltaSeconds);
    if (Seconds || (bPolling && !S.Request) || S.bConnected != Current.bConnected) S.Present(Current);
    else
    {
        Current.Hour = S.Hour();
        for (auto& R : Current.People) if (R.SecondsLeft>0.f)
            R.SecondsLeft=FMath::Max(0.f,R.SecondsLeft-DeltaSeconds);
    }
#if !UE_BUILD_SHIPPING
    S.Probe(*this, DeltaSeconds);
#endif
    S.TickAutosave(DeltaSeconds);
}

void FValeLife::Stop()
{
    if (!Session) return;
    if (Session->Request) Session->Request->CancelRequest();
    Session->Save();
    Session.Reset();
}

bool FValeLife::CanDiscussMill(int32 Index) const
{
    if (!Session || Index != Weirfold::Miller || !Current.People.IsValidIndex(Index)) return false;
    const auto& S = *Session;
    if (S.Link.IsEmpty()) return S.WorldId == TEXT("offline");
    // An authority that drops out may still have the delivery queued.
    // Never make a separate local promise in one of its worlds.
    return S.bConnected && S.bReason && S.bProvider && S.bMiller && S.bPreset && S.bSupportsIntent;
}

bool FValeLife::DiscussMill(int32 Index, FString& OutLine)
{
    OutLine.Reset();
    if (!CanDiscussMill(Index)) return false;
    auto& S = *Session;
    if (!S.Queue.IsEmpty() || !S.WatchId.IsEmpty())
    {
        OutLine = TEXT("Give me a moment to note that down.");
        return false;
    }
    if (const char* Blocked = S.W.QuestionBlocked(Index, S.TestRain))
    {
        OutLine = UTF8_TO_TCHAR(Blocked);
        return false;
    }
    if (!S.Link.IsEmpty())
    {
        OutLine = Greet(Index, SampleQuestion);
        return !OutLine.IsEmpty();
    }

    // Keep the greeting and accepted proposal in one local checkpoint,
    // just as the server validates a proposal against the actual meeting.
    auto& W = S.W;
    W.Greet(Index, S.Log(), S.TestRain);
    const auto& Tom = W.Locals[Index];
    const auto Choice = Weirfold::DiscussMill(W.Debris != 0, W.Closed != 0, W.MillStock, W.Flour,
        Tom.LastHelp, W.Day(), Tom.Errand == int(Weirfold::Plan::Grind),
        W.CanPromise(Index, Weirfold::Plan::Grind));
    const bool bAccepted = W.Propose(Index, Choice.Action, Tom.MeetingId, S.Log());
    OutLine = bAccepted ? FString(UTF8_TO_TCHAR(Choice.Words)).Replace(TEXT("{flour}"), *FString::FromInt(W.Flour))
                        : FString(TEXT("Something's changed. Let me check the mill."));
    S.Present(Current);
    S.Save();
    return bAccepted;
}

bool FValeLife::CanAsk() const
{
    return Session && Session->bConnected && Session->bProvider && Session->bReason &&
           (!Session->bPreset || Session->bAnswerCheck);
}

bool FValeLife::Ask(int32 Index, const FString& Words, FString& OutLine)
{
    OutLine.Reset();
    if (!CanAsk() || !Current.People.IsValidIndex(Index)) return false;
    const auto& S = *Session;
    if (!S.Queue.IsEmpty() || !S.WatchId.IsEmpty())
    {
        OutLine = TEXT("Give me a moment to finish my thought.");
        return false;
    }
#if !UE_BUILD_SHIPPING
    if (S.bAnswerCheck && (Index != Weirfold::Warden || S.W.Locals[Index].Meetings ||
        !Words.Equals(SampleQuestion, ESearchCase::CaseSensitive))) return false;
#endif
    const FString Trimmed = Words.TrimStartAndEnd();
    if (Trimmed.IsEmpty() || ValeIO::CleanLine(Trimmed, 240) != Trimmed)
    {
        OutLine = TEXT("Use a single line of plain text, up to 240 characters.");
        return false;
    }
    if (const char* Blocked = S.W.QuestionBlocked(Index, S.TestRain))
    {
        OutLine = UTF8_TO_TCHAR(Blocked);
        return false;
    }
    OutLine = Greet(Index, Trimmed);
    return true;
}

FString FValeLife::Greet(int32 Index, const FString& PlayerWords)
{
    if (!Session || !Current.People.IsValidIndex(Index)) return {};
    auto& S = *Session;
#if !UE_BUILD_SHIPPING
    if (S.bAnswerCheck && (Index != Weirfold::Warden || S.W.Locals[Index].Meetings ||
        !PlayerWords.Equals(SampleQuestion, ESearchCase::CaseSensitive))) return {};
#endif
    if (S.Queue.Num() >= ValeIO::MaxQueued) return TEXT("Let's catch up a little later.");
    const int PreviousCargo = S.W.Cargo;
    const FString Local = UTF8_TO_TCHAR(S.W.Greet(Index, S.Log(), S.TestRain));
    if (!S.Link.IsEmpty())
    {
        S.WatchId.Reset();
        S.Reply.Reset();
        const bool bSend = S.bMiller ?
            (CanDiscussMill(Index) && PreviousCargo == S.W.Cargo &&
             PlayerWords.Equals(SampleQuestion, ESearchCase::CaseSensitive)) :
            (CanAsk() || (S.bConnected && S.bReason && S.bProvider && S.bPreset && PlayerWords.IsEmpty()));
        FString Intent;
        if (S.bSupportsIntent)
            Intent = PreviousCargo == S.W.Cargo ? TEXT("talk") : S.W.Cargo ? TEXT("take") : TEXT("leave");
        S.Queue.Add(FSession::FMeeting{ FGuid::NewGuid().ToString(EGuidFormats::DigitsLower), Index,
            bSend ? ValeIO::CleanLine(PlayerWords, 240) : FString(), Local, bSend, Intent });
        S.SyncIn = 0;
    }
    S.Present(Current);
    S.Save();
    return Local;
}

FString FValeLife::MarkRushes()
{
    if (!Session || !Current.Rush.bCanMark) return {};
    auto& S = *Session;
    if (S.Queue.Num() >= ValeIO::MaxQueued) return TEXT("Let's catch up a little later.");
    const int Trip = Current.Rush.Trip;
    const FString Local = UTF8_TO_TCHAR(S.W.Protect(Weirfold::Warden, Trip, S.Log()));
    if (!S.Link.IsEmpty() && S.W.Fen.Stake)
    {
        S.WatchId.Reset();
        S.Reply.Reset();
        S.Queue.Add(FSession::FMeeting{ FGuid::NewGuid().ToString(EGuidFormats::DigitsLower),
            Weirfold::Warden, {}, Local, false, TEXT("protect"), Trip });
        S.SyncIn = 0;
    }
    S.Present(Current);
    S.Save();
    return Local;
}

bool FValeLife::TakeReply(FString& OutLine)
{
    if (!Session || Session->Reply.IsEmpty()) return false;
    OutLine = MoveTemp(Session->Reply);
    Session->Reply.Reset();
    return true;
}
