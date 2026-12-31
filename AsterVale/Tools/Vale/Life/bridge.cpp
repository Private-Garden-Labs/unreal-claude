// Narrow C ABI for Python's ctypes. Unreal includes the same model directly.
// No Unreal, stdlib object layout, JSON parser or Python headers cross the ABI.
#include "../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeLife.Model.h"
#include "../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeVillage.Model.h"

#ifdef _WIN32
#define VALE_API extern "C" __declspec(dllexport)
#else
#define VALE_API extern "C" __attribute__((visibility("default")))
#endif

using namespace Weirfold;
using Field = void(*)(const char*, const char*, int, int, int);
using Emit = void(*)(int, int, int, int, int, int, int);

VALE_API int fields(Field F)
{
    World W;
    W.Fields(F);
    return Version;
}

VALE_API int first_fields(Field F)
{
    World W;
    W.Fields(F, FirstVersion);
    return FirstVersion;
}

VALE_API int previous_fields(Field F)
{
    World W;
    W.Fields(F, PreviousVersion);
    return PreviousVersion;
}

VALE_API const char* profile(int I, int Key)
{
    if (I < 0 || I >= Count) return nullptr;
    const Resident& P = People[I];
    const char* Values[] = { P.Id, P.Name, P.Role, P.Home, P.Voice, P.Goal };
    return Key >= 0 && Key < 6 ? Values[Key] : nullptr;
}

VALE_API const char* action(int Index)
{
    return Index >= 0 && Index < int(Plan::Limit) ? Actions[Index] : nullptr;
}

// The returned string is an immutable template. Only the local flour
// count can be substituted by the caller.
VALE_API const char* discuss_mill(int Debris, int Closed, int Stock, int Flour, int HelpDay,
                                  int Today, int Grinding, int MayGrind, int* Choice)
{
    if (!Choice) return nullptr;
    const auto Reply = DiscussMill(Debris != 0, Closed != 0, Stock, Flour, HelpDay, Today,
                                   Grinding != 0, MayGrind != 0);
    *Choice = int(Reply.Action);
    return Reply.Words;
}

VALE_API const char* story(int Index)
{
    return Index >= 0 && Index < int(Kind::Limit) ? Stories[Index] : nullptr;
}

VALE_API const char* decision(int Index)
{
    return Index >= 0 && Index < int(Term::Limit) ? Decisions[Index] : nullptr;
}

static bool Load(World& W, const int* Data, int Length, int Schema = Version)
{
    int I = 0;
    W.Fields([&](const char*, const char*, int& Value, int, int)
    {
        if (I < Length) Value = Data[I];
        ++I;
    }, Schema);
    return I == Length && W.Valid(Schema);
}

// Save import reads v1 and v2. Live commands always use current fields.
// Validate IDs, event meanings and chronology before applying elapsed time.
VALE_API int checkpoint(int Schema, const int* Data, int Length, const int* Rows, int CountRows)
{
    if (CountRows < 0 || CountRows > HistorySize) return 0;
    World W;
    if (!Load(W, Data, Length, Schema)) return 0;
    Event Events[HistorySize]{};
    for (int I = 0; I < CountRows; ++I, Rows += 7)
        Events[I] = { Rows[0], Rows[1], Rows[2], Rows[3], Rows[4], Rows[5], Rows[6] };
    return W.ValidTail(Events, CountRows, Schema);
}

// Authority upgrades have the whole ledger. Check each older entry against
// the same schema and retained bridge event IDs as the native save reader.
VALE_API int archived(int Schema, const int* Data, int Length, const int* Row)
{
    World W;
    if (!Load(W, Data, Length, Schema)) return 0;
    Event E{ Row[0], Row[1], Row[2], Row[3], Row[4], Row[5], Row[6] };
    return E.Valid(W.Serial, W.Second, Schema) && W.Bridge.Matches(E);
}

VALE_API const char* describe(const int* Data, int Length, int Who, int* Values)
{
    World W;
    if (!Load(W, Data, Length) || Who < 0 || Who >= Count) return nullptr;
    const Shift S = W.Task(Who);
    const Climate C = W.Weather();
    Values[0] = W.Day();
    Values[1] = W.Minute();
    Values[2] = int(S.Where);
    Values[3] = C.Rain;
    Values[4] = C.TemperatureTenths;
    Values[5] = People[Who].Age;
    Values[6] = 0;
    for (int I = 0; I < int(Plan::Limit); ++I)
        if (W.CanPromise(Who, Plan(I))) Values[6] |= 1 << I;
    return S.Task;
}

// Render a decision from the same observation as the game. Reading it
// cannot change the event log, spend a provider token or initiate trade.
VALE_API const char* market(const int* Data, int Length, int* Values)
{
    World W;
    if (!Load(W, Data, Length)) return nullptr;
    const Market M = W.Terms();
    const int Turn = W.MarketTurn();
    const Remark R = W.Overheard(M, Turn);
    Values[0] = Turn;
    Values[1] = R.Speaker;
    Values[2] = R.Listener;
    Values[3] = int(M.Result);
    Values[4] = int(M.Work());
    Values[5] = M.Actor();
    return R.Words;
}

// Who = -1 advances time only. Plan -1 is a greeting, -2 a typed question,
// -3 an explicit visitor marker with Meeting set to the observed trip ID.
// An invalid or expired proposal leaves the latest clock and inventory intact.
VALE_API const char* change(int* Data, int Length, int Seconds, int Who, int Proposal,
                            int Meeting, Emit Append)
{
    World W;
    if (!Load(W, Data, Length) || Seconds < 0 || Seconds > MaxAwaySeconds ||
        Who < -1 || Who >= Count || Proposal < -3 || Proposal >= int(Plan::Limit) ||
        (Proposal == -3 && (Who != Warden || Meeting <= 0 || Meeting > MaxAge)) ||
        (Who == -1 && Proposal != -1)) return nullptr;
    Sink Log{ &Append, [](void* Context, const Event& E)
    {
        (*static_cast<Emit*>(Context))(E.Id, E.Second, E.Type, E.Actor, E.Other, E.Cause, E.Amount);
    }};
    W.Advance(Seconds, Log);
    const char* Result = "";
    if (Who >= 0)
    {
        if (Proposal == -3) Result = W.Protect(Who, Meeting, Log);
        else if (Proposal == -2)
        {
            const char* Blocked = W.QuestionBlocked(Who);
            Result = Blocked ? Blocked : W.Greet(Who, Log);
        }
        else if (Proposal == -1) Result = W.Greet(Who, Log);
        else if (!W.Propose(Who, Plan(Proposal), Meeting, Log)) Result = "rejected";
    }
    int I = 0;
    W.Fields([&](const char*, const char*, int Value, int, int) { Data[I++] = Value; });
    return Result;
}

// The neighbours keep no saved state. Their day follows from eight plain facts,
// in the order of Village::Scene, so none of these calls needs a snapshot.
VALE_API const char* neighbour(int I, int Key)
{
    if (I < 0 || I >= Village::Count) return nullptr;
    const Village::Neighbour& P = Village::Folk[I];
    const char* Values[] = { P.Id, P.Name, P.Role, P.Home, P.Voice, P.Goal };
    return Key >= 0 && Key < 6 ? Values[Key] : nullptr;
}

VALE_API int neighbour_age(int I)
{
    return I >= 0 && I < Village::Count ? Village::Folk[I].Age : 0;
}

VALE_API const char* wish(int Index)
{
    return Index >= 0 && Index < int(Village::Wish::Limit) ? Village::Wishes[Index] : nullptr;
}

VALE_API const char* spot(int Index)
{
    return Index >= 0 && Index < int(Village::Spot::Limit) ? Village::Spots[Index] : nullptr;
}

VALE_API int deeds() { return int(Village::Deed::Limit); }
VALE_API int wish_minutes() { return Village::WishMinutes; }

VALE_API int season(int Day)
{
    World W;
    W.Second = Bound(Day - 1, 0, MaxAge / DaySeconds) * DaySeconds;
    return W.Season();
}

// The errand and the wishes this person may agree to in this scene.
VALE_API const char* errand(const int* Facts, int Who, int* Values)
{
    if (!Facts || !Values || Who < 0 || Who >= Village::Count || Facts[1] < 0 || Facts[1] >= 1440) return nullptr;
    const Village::Scene S{ Facts[0], Facts[1], Facts[2], Facts[3], Facts[4], Facts[5], Facts[6], Facts[7] };
    const Village::Errand E = Village::Now(Who, S);
    Values[0] = E.Until;
    Values[1] = int(E.Where);
    Values[2] = int(E.Work);
    Values[3] = 0;
    for (int I = 0; I < int(Village::Wish::Limit); ++I)
        if (Village::MayWish(Who, Village::Wish(I), S)) Values[3] |= 1 << I;
    return E.Task;
}
