#pragma once

// Aster Vale simulation kernel. Compiled into both the packaged client and the
// optional authority in Tools/Vale/Life. No engine objects, wall clock, I/O,
// floating-point state, ambient RNG or model calls participate in a transition.
namespace Weirfold
{
    static_assert(sizeof(int) == 4);
    constexpr int Version = 3;
    constexpr int PreviousVersion = 2;
    constexpr int FirstVersion = 1;
    constexpr int HistorySize = 32;
    constexpr int DaySeconds = 3120;
    constexpr int StartSecond = 780; // 08:20 on day one
    constexpr int MaxAge = 1500000000;
    constexpr int MaxAwaySeconds = 14 * 86400;
    constexpr int DefaultSeed = 41729;
    constexpr int Farmer = 0, Miller = 1, Warden = 2, Count = 3;
    constexpr int Environment = -1, Visitor = -2;

    inline int Bound(int N, int Low = 0, int High = 1000)
    {
        return N < Low ? Low : (N > High ? High : N);
    }

    // One real second per minute at night, three between 06:00 and 20:00.
    inline int SecondsAt(int Minute)
    {
        return Minute + 2 * Bound(Minute - 360, 0, 840);
    }

    inline int MinutesAt(int Seconds)
    {
        const int T = Seconds % DaySeconds;
        return T < 360 ? T : (T < 2880 ? 360 + (T - 360) / 3 : T - 1680);
    }

    inline unsigned Mix(unsigned V)
    {
        V ^= V >> 16;
        V *= 0x7feb352du;
        V ^= V >> 15;
        V *= 0x846ca68bu;
        return V ^ (V >> 16);
    }

    enum class Place { Home, Field, Mill, Bank, Market, Crossing, Bridge, Fen, Frame };
    struct Shift { int Until; Place Where; const char* Task; };
    struct Resident
    {
        const char* Id;
        const char* Name;
        const char* Role;
        const char* Home;
        const char* Voice;
        const char* Goal;
        int Age;
        Shift Routine[9];
    };

    // Stable identities are independent of meshes and streaming order.
    inline constexpr Resident People[] = {
        { "iona", "Iona Bell", "Farmer", "Greenbank Farm",
          "Observant, patient. Measures the year by birds and the grain.",
          "Keep seed dry and get the lower field's grain to Tom before high water.", 36, {
            { 350, Place::Home, "Sleeping" }, { 420, Place::Field, "Walking the furrows" },
            { 575, Place::Field, "Bundling sheaves" }, { 655, Place::Mill, "Delivering grain" },
            { 740, Place::Market, "Trading seed" }, { 850, Place::Field, "Turning the stubble" },
            { 905, Place::Mill, "Bringing the second load" }, { 1110, Place::Field, "Lifting the last sheaves" },
            { 1440, Place::Home, "Putting the farm to bed" }
        }},
        { "tom", "Tom Alder", "Miller", "Millers Row",
          "Dry wit. Counts in loaves and sacks. More comfortable listening.",
          "Keep the stones turning and put flour aside for winter.", 43, {
            { 360, Place::Home, "Sleeping" }, { 455, Place::Bank, "Checking the mill feed" },
            { 620, Place::Mill, "Dressing the stones" }, { 710, Place::Mill, "Grinding grain" },
            { 780, Place::Market, "Taking flour orders" }, { 965, Place::Mill, "Sifting flour" },
            { 1050, Place::Market, "Weighing out flour" }, { 1150, Place::Mill, "Sweeping the floor" },
            { 1440, Place::Home, "Resting" }
        }},
        { "nell", "Nell Reed", "River warden", "Toll House",
          "Direct, warm, alert to the colour and sound of the river.",
          "Keep people off the low ford when it floods, then clear the mill feed.", 29, {
            { 335, Place::Home, "Sleeping" }, { 440, Place::Crossing, "Reading the ford" },
            { 560, Place::Bank, "Checking the high-water marks" }, { 665, Place::Crossing, "Testing the shallows" },
            { 770, Place::Market, "Sharing river news" }, { 935, Place::Bank, "Walking the bank" },
            { 1030, Place::Mill, "Clearing the mill feed" }, { 1170, Place::Crossing, "Checking the last crossing" },
            { 1440, Place::Home, "Drying the day's gear" }
        }}
    };
    static_assert(sizeof(People) / sizeof(*People) == Count);

    inline Shift Routine(int Who, int Minute)
    {
        for (const Shift& S : People[Who].Routine) if (Minute < S.Until) return S;
        return { 0, Place::Home, "Resting" };
    }

    inline int Breeze(unsigned Seed, int Minute, int Period, int Range)
    {
        const unsigned I = unsigned(Minute / Period);
        const int A = int(Mix(Seed + I) % unsigned(Range));
        const int B = int(Mix(Seed + I + 1) % unsigned(Range));
        return A + (B - A) * (Minute % Period) / Period;
    }

    enum class Kind
    {
        Quiet, Rain, Flood, Warn, Reopen, Clear, Harvest, Delivery, Delayed,
        Grind, Supper, Sale, Greet, Carry, HandOver, Plan, Cancel, Inspect, Gather,
        Request, Portage,
        // Append only. Existing histories use the original numeric IDs.
        Commission, Volunteer, Barter, LightBridge, Relay, BridgeLoad,
        FenWalk, FenReturn, Refuge, RushCut, StandRushes, SunDry, Weave, Shelter, Limit
    };
    inline constexpr const char* Stories[] = {
        "", "Rain reached the headwaters.", "The low ford went under.",
        "Nell sent a high-water warning to the farm and mill.", "The low ford is open again.",
        "Nell cleared branches from the mill feed.", "Iona put grain into dry storage.",
        "A load of grain reached the mill.", "High water held up a delivery.",
        "Tom ground a sack of grain.", "The neighbours shared their supper.",
        "Tom traded flour at the square.", "A traveller stopped to talk.",
        "Iona entrusted a sack to the traveller.", "The traveller brought Iona's grain to Tom.",
        "A new errand was agreed.", "Conditions changed and the errand was called off.",
        "Nell checked the gauge.", "The neighbours exchanged news at the square.",
        "Tom asked Iona if she could carry a sack on foot.",
        "Iona took the traveller's example and brought one sack on foot.",
        "Tom asked Nell for permanent lamps on Bell Bridge.",
        "Remembering the traveller's help, Iona and Tom lent their lamps.",
        "Tom traded a measure of flour for four bridge lamps.",
        "Nell fitted four lanterns along Bell Bridge.",
        "Nell sent Iona straight to the lantern route before the cart left.",
        "Iona delivered grain on foot along the marked bridge.",
        "The water fell. Iona and Nell set out for Snipe Fen.",
        "The weather drove the rush cutters home.",
        "The traveller tied red wool around the nesting strip at Snipe Fen.",
        "Iona cut the rushes and left the far bed standing.",
        "Iona stood the bundles out to dry at Greenbank.",
        "The rushes dried in the wind at Greenbank.",
        "Iona wove a windbreak for the grain stack.",
        "The rush screen saved an extra sack from a poor harvest."
    };
    static_assert(sizeof(Stories) / sizeof(*Stories) == int(Kind::Limit));

    // The model can suggest one errand for its own character. Inventory transfers
    // involving a player always require the actual player's input.
    enum class Plan { Continue, Deliver, Grind, Survey, Visit, Portage, Limit };
    inline constexpr const char* Actions[] = { "continue", "deliver", "grind", "survey", "visit", "portage" };
    static_assert(sizeof(Actions) / sizeof(*Actions) == int(Plan::Limit));

    // The local client and the optional miller service see the same limited
    // facts. Neither spends grain here. Propose and Finish check permissions
    // again when the conversation ends and when the work comes due.
    struct MillOffer
    {
        const char* Words;
        Plan Action = Plan::Continue;
    };

    inline MillOffer DiscussMill(bool Jammed, bool Closed, int Stock, int Flour,
                                 int HelpDay, int Today, bool Grinding, bool MayGrind)
    {
        if (Jammed)
            return { "The feed's clogged. I'll keep the sacks dry until Nell clears it." };
        if (Closed)
            return { "See how high the water's running? I'm leaving the wheel still until it drops." };
        if (Grinding)
            return { "I've got a sack on the stones already. Give me a little while to finish it." };
        if (HelpDay && HelpDay < Today && Flour >= 6)
            return { "I remember your trip from the farm. We've got {flour} measures of flour put by now. I'll give the stones a rest." };
        if (!Stock)
            return { "There's nothing left in the hopper. Ask Iona at Greenbank if she can spare a sack." };
        if (MayGrind && (HelpDay || Flour < 6))
            return { HelpDay ? "I remember you carrying Iona's grain. Stay and hear the stones turn."
                             : "The flour bin's getting low. I'll start another sack.", Plan::Grind };
        if (HelpDay)
            return { "You gave us a hand with the grain. I haven't forgotten." };
        return { "I'm counting sacks. If I lose my place I'll have to start again." };
    };

    // Daily bargaining uses each speaker's own facts and what the other
    // speakers disclose. The agreed term is the amount on a Gather event.
    // Zero retains the original meaning of an ordinary, non-trading visit.
    enum class Term { Absent, Sack, Stones, Gauge, Seed, InTransit, Hold, Limit };
    inline constexpr const char* Decisions[] = {
        "", "Iona agreed to bring one dry sack to the mill.",
        "Tom agreed to turn a sack into flour before the afternoon grind.",
        "Nell offered to read the bank before anyone risked a cart.",
        "Iona kept the last seed back for the farm.",
        "Iona and Tom chose to wait for the traveller's sack.",
        "Tom declined another load for now."
    };
    static_assert(sizeof(Decisions) / sizeof(*Decisions) == int(Term::Limit));

    struct Market
    {
        static constexpr int Opens = 720, Closes = 735, Turns = 6;
        Term Result = Term::Absent;
        bool WardenHere = false, Warning = false, Known = false, Paid = false;
        bool Scarce = false, Urgent = false, Inspected = false, Damp = false;
        int Actor() const
        {
            return Result == Term::Sack ? Farmer : Result == Term::Stones ? Miller :
                   Result == Term::Gauge ? Warden : Environment;
        }
        Plan Work() const
        {
            return Result == Term::Sack ? Plan::Deliver : Result == Term::Stones ? Plan::Grind :
                   Result == Term::Gauge ? Plan::Survey : Plan::Continue;
        }
    };

    struct Remark
    {
        int Speaker = Environment, Listener = Environment;
        const char* Words = "";
    };

    inline int EventLimit(int Schema)
    {
        return int(Schema == FirstVersion ? Kind::Commission :
                   Schema == PreviousVersion ? Kind::FenWalk : Kind::Limit);
    }

    struct Event
    {
        int Id, Second, Type, Actor, Other, Cause, Amount;
        bool Valid(int Last, int Now, int Schema = Version) const
        {
            if (Type == int(Kind::Gather) && Amount &&
                (Schema == FirstVersion || Amount >= int(Term::Limit) || Actor != Farmer || Other != Miller ||
                 Second % DaySeconds != SecondsAt(Market::Closes))) return false;
            if (Type >= int(Kind::FenWalk))
            {
                if (!Cause || Second < 0 || Second > Now) return false;
                const int T = MinutesAt(Second);
                // Only a player marker can land between five-minute ticks.
                if (Type != int(Kind::Refuge) && (T % 5 || Second % DaySeconds != SecondsAt(T))) return false;
                switch (Kind(Type))
                {
                    case Kind::FenWalk:
                        if (Actor != Warden || Other != Farmer || T != 945 || Amount < 1 || Amount > 2) return false;
                        break;
                    case Kind::FenReturn:
                        if (Actor != Warden || Other != Farmer || T <= 945 || T > 1050 || Amount) return false;
                        break;
                    case Kind::Refuge:
                        if (Actor != Visitor || Other != Warden || T < 1005 || T >= 1050 || Amount != 1) return false;
                        break;
                    case Kind::RushCut: case Kind::StandRushes:
                        if (Actor != Farmer || (Amount != 4 && Amount != 6)) return false;
                        if (Type == int(Kind::RushCut) ? (Other != Warden || T != 1050) :
                                                        (Other != Environment || T != 1110)) return false;
                        break;
                    case Kind::SunDry:
                        if (Actor != Environment || Other != Farmer || Amount != 420) return false;
                        break;
                    case Kind::Weave:
                        if (Actor != Farmer || Other != Warden || T < 1035 || T > 1095 ||
                            Amount < 1 || Amount > 2) return false;
                        break;
                    case Kind::Shelter:
                        if (Actor != Farmer || Other != Miller || T != 540 || Amount != 1) return false;
                        break;
                    default: return false;
                }
            }
            return Id > 0 && Id <= Last && Second >= 0 && Second <= Now &&
                   Type > 0 && Type < EventLimit(Schema) &&
                   Actor >= Visitor && Actor < Count &&
                   Other >= Visitor && Other < Count && Cause >= 0 && Cause < Id &&
                   Amount >= 0 && Amount <= 1000;
        }
    };

    struct Sink
    {
        void* Context = nullptr;
        void (*Append)(void*, const Event&) = nullptr;
    };

    struct Person
    {
        int Meetings = 0, LastMet = -1, Trust = 0, LastHelp = 0;
        int Memory = 0, MeetingId = 0, Hunger = 120;
        int Errand = 0, Due = 0, Promised = 0;
        int Partner = -1, Rapport = 0;

        template <class Visit> void Fields(const char* Id, Visit& V)
        {
            V(Id, "met", Meetings, 0, MaxAge);
            V(Id, "last", LastMet, -1, MaxAge);
            V(Id, "trust", Trust, 0, 100);
            V(Id, "help", LastHelp, 0, MaxAge);
            V(Id, "memory", Memory, 0, int(Kind::Limit) - 1);
            V(Id, "meeting", MeetingId, 0, MaxAge);
            V(Id, "hunger", Hunger, 0, 1000);
            V(Id, "errand", Errand, 0, int(Plan::Limit) - 1);
            V(Id, "due", Due, 0, MaxAge);
            V(Id, "promised", Promised, 0, MaxAge);
            V(Id, "partner", Partner, -1, Count - 1);
            V(Id, "rapport", Rapport, 0, 100);
        }
    };

    // A public project retains its three source event IDs after they age out of
    // the local history window. Only one project is needed for this settlement.
    struct Works
    {
        static constexpr int Duration = 40;
        int Requested = 0, Funded = 0, Opened = 0, Minutes = 0, Spent = 0;

        template <class Visit> void Fields(const char* Id, Visit& V)
        {
            V(Id, "requested", Requested, 0, MaxAge);
            V(Id, "funded", Funded, 0, MaxAge);
            V(Id, "opened", Opened, 0, MaxAge);
            V(Id, "minutes", Minutes, 0, Duration);
            V(Id, "spent", Spent, 0, 1);
        }

        bool Valid(int Serial, bool Helped) const
        {
            if (Requested > Serial || Funded > Serial || Opened > Serial || Minutes % 5) return false;
            if (!Funded) return !Opened && !Minutes && !Spent;
            if (!Requested || Requested >= Funded || (!Spent && !Helped)) return false;
            return Opened ? Opened > Funded && Minutes == Duration : Minutes < Duration;
        }

        bool Matches(const Event& E) const
        {
            const Kind K = Kind(E.Type);
            if (E.Id == Requested)
                return K == Kind::Commission && E.Cause > 0 && E.Actor == Miller && E.Other == Warden && !E.Amount;
            if (E.Id == Funded)
                return K == (Spent ? Kind::Barter : Kind::Volunteer) && E.Amount == Spent &&
                       E.Cause == Requested && E.Actor == Miller && E.Other == Warden;
            if (E.Id == Opened)
                return K == Kind::LightBridge && E.Cause == Funded && E.Actor == Warden && E.Other == Farmer && E.Amount == 4;
            return K != Kind::Commission && K != Kind::Barter && K != Kind::Volunteer && K != Kind::LightBridge;
        }
    };

    // A cut belongs to one pair of beds for a whole agricultural year. The
    // woven screen and the sack it saved outlast the backing event window.
    struct Rushes
    {
        static constexpr int Leave = 945, Mark = 1005, CutTime = 1050, Return = 1110, Install = 1095;
        static constexpr int DryGoal = 420;
        int Tide = 0, Trip = 0, Start = 0, Stake = 0, Cut = 0, Rack = 0;
        static constexpr int Work = 45;
        int Dry = 0, Ready = 0, Minutes = 0, Bed = 0, Screen = 0, Border = 0, Saved = 0;

        template <class Visit> void Fields(const char* Id, Visit& V)
        {
            V(Id, "tide", Tide, 0, MaxAge);
            V(Id, "trip", Trip, 0, MaxAge);
            V(Id, "start", Start, 0, MaxAge);
            V(Id, "stake", Stake, 0, MaxAge);
            V(Id, "cut", Cut, 0, MaxAge);
            V(Id, "rack", Rack, 0, MaxAge);
            V(Id, "dry", Dry, 0, DryGoal);
            V(Id, "ready", Ready, 0, MaxAge);
            V(Id, "minutes", Minutes, 0, Work);
            V(Id, "bed", Bed, 0, 2);
            V(Id, "screen", Screen, 0, MaxAge);
            V(Id, "border", Border, 0, 2);
            V(Id, "saved", Saved, 0, MaxAge);
        }

        static int Year(int When) { return (When / DaySeconds + 16) / 112; }
        static int Date(int When) { return (When / DaySeconds + 16) % 112; }
        bool Out() const { return Trip && !Cut; }
        bool Carrying() const { return Cut && !Rack; }
        bool Finished() const { return Ready && Screen > Ready; }
        int Bundles() const { return Stake ? 4 : 6; }
        int NextBed() const { return Bed == 1 ? 2 : 1; }
        bool CanMark(int T) const { return Out() && !Stake && T >= Mark && T < CutTime; }

        void Spring()
        {
            Tide = Trip = Start = Stake = Cut = Rack = Dry = Ready = Minutes = 0;
        }

        bool Valid(int Serial, int Now, int Schema) const
        {
            if (Tide > Serial || Trip > Serial || Stake > Serial || Cut > Serial ||
                Rack > Serial || Ready > Serial || Screen > Serial || Saved > Serial) return false;
            if (Schema < Version && (Tide || Bed || Screen)) return false;
            if (Minutes % 5 || (!Ready && Minutes) || (Minutes == Work) != Finished()) return false;
            if ((!Cut && Bed && !Screen && !Year(Now)) || (Saved && Border != 2)) return false;
            if (!!Screen != !!Border || (Saved && (!Screen || Screen >= Saved)) ||
                (Screen && !Bed)) return false;
            if (!Tide)
                return !Trip && !Start && !Stake && !Cut && !Rack && !Dry && !Ready;
            if (Screen == Tide || (Stake && Stake <= Tide) || !!Trip != !!Start) return false;
            if (Stake && Trip && Stake > Trip && Now < Start + SecondsAt(Mark) - SecondsAt(Leave)) return false;
            if (Trip)
            {
                if (Tide >= Trip || Stake == Trip || Start > Now || Year(Start) != Year(Now) ||
                    Date(Start) >= 56 || Start % DaySeconds != SecondsAt(Leave)) return false;
                const int Time = Now - Start + SecondsAt(Leave);
                if (!!Cut != (Time >= SecondsAt(CutTime)) ||
                    !!Rack != (Time >= SecondsAt(Return))) return false;
                // Even at maximum drying rate, a stack cannot cure at once.
                if (Dry && Dry > ((Time - SecondsAt(Return)) / 5 + 1) * 6) return false;
            }
            if (!Cut) return !Rack && !Dry && !Ready && Screen < Tide;
            if (!Trip || !Bed || Cut <= Trip || Cut <= Stake || (Rack && Rack <= Cut) ||
                (!Rack && Dry) || !!Ready != (Dry == DryGoal) || (Ready && Ready <= Rack)) return false;
            return Screen < Tide || (Finished() && Border == (Stake ? 2 : 1));
        }

        bool Matches(const Event& E, int Now) const
        {
            const Kind K = Kind(E.Type);
            if (E.Id == Screen)
                return K == Kind::Weave && E.Actor == Farmer && E.Other == Warden && E.Amount == Border &&
                       E.Cause > 0 && (!Finished() || E.Cause == Ready);
            if (E.Id == Saved)
                return K == Kind::Shelter && E.Actor == Farmer && E.Other == Miller && E.Amount == 1 &&
                       E.Cause == Screen;
            if (E.Id == Tide) return K == Kind::Flood;
            if (Year(E.Second) != Year(Now))
                return E.Id != Trip && E.Id != Stake && E.Id != Cut && E.Id != Rack && E.Id != Ready;
            if (E.Id == Trip)
                return K == Kind::FenWalk && E.Actor == Warden && E.Other == Farmer &&
                       E.Second == Start && E.Cause == Tide && E.Amount == (Cut ? Bed : NextBed());
            if (E.Id == Stake)
                return K == Kind::Refuge && E.Actor == Visitor && E.Other == Warden &&
                       E.Cause == Tide && E.Amount == 1;
            if (E.Id == Cut)
                return K == Kind::RushCut && E.Actor == Farmer && E.Other == Warden &&
                       E.Cause == Trip && E.Amount == Bundles();
            if (E.Id == Rack)
                return K == Kind::StandRushes && E.Actor == Farmer && E.Other == Environment &&
                       E.Cause == Cut && E.Amount == Bundles();
            if (E.Id == Ready)
                return K == Kind::SunDry && E.Actor == Environment && E.Other == Farmer &&
                       E.Cause == Rack && E.Amount == DryGoal;
            if (K == Kind::FenWalk || K == Kind::FenReturn)
                return E.Actor == Warden && E.Other == Farmer && E.Cause > 0;
            return K != Kind::Refuge && K != Kind::RushCut && K != Kind::StandRushes &&
                   K != Kind::SunDry && K != Kind::Weave &&
                   (K != Kind::Shelter || E.Cause < Screen);
        }
    };

    struct Climate
    {
        int Rain, Cloud, Wind, Fog, Daylight, TemperatureTenths;
    };

    struct World
    {
        int Seed = DefaultSeed, Second = StartSecond;
        int Wetness = 420, Runoff = 120, River = 380, Closed = 0, Debris = 0;
        int Raining = 0, Storm = 0, Flood = 0, Warning = 0;
        int Grain = 3, MillStock = 2, Flour = 5, Sold = 0;
        int Cargo = 0, LastLoad = 0, OfferUntil = 0, Delayed = 0;
        int Serial = 0, Latest = 0;
        Person Locals[Count];
        Works Bridge;
        Rushes Fen;

        bool Helped() const { return Locals[Farmer].LastHelp && Locals[Miller].LastHelp; }

        // Named, range-checked fields are shared between the SQLite authority,
        // HTTP snapshots and local saves. Never persist raw struct bytes.
        template <class Visit> void Fields(Visit V, int Schema = Version)
        {
            V("", "seed", Seed, 0, MaxAge);
            V("", "second", Second, 0, MaxAge);
            V("", "wetness", Wetness, 0, 1000);
            V("", "runoff", Runoff, 0, 1000);
            V("", "river", River, 0, 1000);
            V("", "closed", Closed, 0, 1);
            V("", "debris", Debris, 0, 1);
            V("", "raining", Raining, 0, 1);
            V("", "storm", Storm, 0, MaxAge);
            V("", "flood", Flood, 0, MaxAge);
            V("", "warning", Warning, 0, MaxAge);
            V("", "grain", Grain, 0, 24);
            V("", "stock", MillStock, 0, 24);
            V("", "flour", Flour, 0, 48);
            V("", "sold", Sold, 0, MaxAge);
            V("", "cargo", Cargo, 0, MaxAge);
            V("", "load", LastLoad, 0, MaxAge);
            V("", "offer", OfferUntil, 0, MaxAge);
            V("", "delayed", Delayed, 0, MaxAge);
            V("", "serial", Serial, 0, MaxAge);
            V("", "latest", Latest, 0, int(Kind::Limit) - 1);
            for (int I = 0; I < Count; ++I) Locals[I].Fields(People[I].Id, V);
            if (Schema >= PreviousVersion) Bridge.Fields("bridge", V);
            if (Schema >= Version) Fen.Fields("fen", V);
        }

        bool Valid(int Schema = Version)
        {
            if (Schema < FirstVersion || Schema > Version) return false;
            const int Limit = EventLimit(Schema);
            bool Ok = true;
            Fields([&Ok](const char*, const char*, int N, int Low, int High)
            {
                Ok &= N >= Low && N <= High;
            });
            if (!Ok || !Bridge.Valid(Serial, Helped()) || Latest >= Limit ||
                (Schema == FirstVersion && Bridge.Requested) || !Fen.Valid(Serial, Second, Schema) ||
                Storm > Serial || Flood > Serial || Warning > Serial || Cargo > Serial ||
                LastLoad > Serial || Delayed > Serial || (Closed && !Flood) ||
                ((Serial == 0) != (Latest == 0))) return false;
            for (const Person& P : Locals)
            {
                if (P.LastMet > Second || P.MeetingId > Serial || P.Promised > Serial || P.Memory >= Limit ||
                    (P.Meetings == 0) != (P.LastMet == -1) ||
                    (P.Meetings == 0) != (P.MeetingId == 0) ||
                    (P.Errand == 0) != (P.Due == 0) ||
                    (P.Errand == 0) != (P.Promised == 0)) return false;
            }
            return true;
        }

        bool ValidTail(const Event* Rows, int Length, int Schema = Version)
        {
            if (!Valid(Schema) || Length != (Serial < HistorySize ? Serial : HistorySize)) return false;
            const int Offset = Serial - Length;
            for (int I = 0; I < Length; ++I)
            {
                const Event& E = Rows[I];
                if (!E.Valid(Serial, Second, Schema) || E.Id != Offset + I + 1 ||
                    (I && E.Second < Rows[I - 1].Second) || !Bridge.Matches(E) ||
                    !Fen.Matches(E, Second)) return false;
                if (E.Cause > Offset && E.Type >= int(Kind::FenWalk))
                {
                    constexpr Kind Sources[] = { Kind::Flood, Kind::FenWalk, Kind::Flood, Kind::FenWalk,
                                                  Kind::RushCut, Kind::StandRushes, Kind::SunDry, Kind::Weave };
                    static_assert(sizeof(Sources) / sizeof(*Sources) == int(Kind::Limit) - int(Kind::FenWalk));
                    const Event& Origin = Rows[E.Cause - Offset - 1];
                    if (Kind(Origin.Type) != Sources[E.Type - int(Kind::FenWalk)] ||
                        (E.Type == int(Kind::StandRushes) && E.Amount != Origin.Amount) ||
                        (E.Type == int(Kind::Shelter) && Origin.Amount != 2)) return false;
                }
                if (E.Id == Bridge.Requested && E.Cause > Offset &&
                    Rows[E.Cause - Offset - 1].Type != int(Kind::Delayed)) return false;
            }
            return !Length || Rows[Length - 1].Type == Latest;
        }

        int Day() const { return 1 + Second / DaySeconds; }
        int Minute() const { return MinutesAt(Second); }
        int Season() const { return ((Day() - 1 + 16) / 28) % 4; } // 112-day agricultural year
        int After(int Minutes) const
        {
            const int Then = Minute() + Minutes;
            return Bound((Day() - 1 + Then / 1440) * DaySeconds + SecondsAt(Then % 1440), 0, MaxAge);
        }

        Climate Weather(int TestRain = -1) const
        {
            const int T = Minute();
            const int Period = T / 480; // one possible passing front every eight hours
            const unsigned H = Mix(unsigned(Seed) + unsigned(3 * Day() + Period));
            const int Chance[] = { 45, 28, 62, 50 };
            const int Warmth[] = { 95, 155, 78, 20 };
            const bool First = Day() == 1;
            const int Onset = First ? 765 : Period * 480 + 35 + int((H >> 8) % 140);
            const int Duration = First ? 185 : 80 + int((H >> 16) % 205);
            const bool Active = First ? Period == 1 : int(H % 100) < Chance[Season()];
            const int Peak = First ? 930 : 390 + int((H >> 4) % 610);
            const int Ramp = Active ? Bound(Bound(T - Onset, 0, 25) * 40, 0, Bound(Onset + Duration - T, 0, 25) * 40) : 0;
            const int Rain = TestRain < 0 ? Peak * Ramp / 1000 : Bound(TestRain);
            const int Sun = Bound((T - 325) * 10, 0, Bound((1250 - T) * 10));
            // Interpolate across forecast boundaries. Cloud thickens ahead
            // of a front while gusts travel on a shorter timescale.
            const int When = (Day() - 1) * 1440 + T;
            const int Wind = Bound(90 + Breeze(unsigned(Seed), When, 23, 240) + Rain / 2);
            const int Front = Active ? Bound((T - Onset + 35) * 6, 0,
                Bound((Onset + Duration - T + 20) * 6, 0, 205)) : 0;
            const int Cloud = Bound(140 + Breeze(unsigned(Seed) ^ 0xc13au, When, 60, 200) + Rain * 3 / 5 + Front);
            const int Dawn = Bound(1000 - 5 * (T > 370 ? T - 370 : 370 - T));
            const int Temp = Warmth[Season()] + Sun / 13 - Rain / 25 - Dawn / 45;
            return { Rain, Cloud, Wind, Bound(35 + Wetness * Dawn / 800 + Rain / 4), Sun, Temp };
        }

        bool Round() const
        {
            const Person& P = Locals[Warden];
            return !Closed && !Debris && !P.Errand && P.Hunger <= 820 &&
                   Minute() >= 420 && Minute() < 1140;
        }

        // The duty reserves both neighbours for the actual walk. The
        // open trail takes roughly 44 game minutes at a normal walking pace.
        bool FenSafe(const Climate& Sky) const
        {
            return !Closed && !Debris && River < 570 && Sky.Rain < 350 &&
                   !Locals[Farmer].Errand && !Locals[Warden].Errand &&
                   Locals[Farmer].Hunger <= 820 && Locals[Warden].Hunger <= 820 &&
                   (!Bridge.Requested || Bridge.Opened);
        }

        bool Weaving() const
        {
            return Fen.Ready && !Fen.Finished() && Minute() >= 1020 && Minute() <= Rushes::Install &&
                   !Locals[Farmer].Errand && Locals[Farmer].Hunger <= 820 && !Closed;
        }

        bool FenDuty(int Who) const
        {
            return (Who == Farmer && (Fen.Out() || Fen.Carrying() || Weaving())) ||
                   (Who == Warden && Fen.Out());
        }

        const char* Protect(int Who, int Trip, Sink Log = {})
        {
            // The request names this exact trip. A delayed or retried
            // message cannot mark a future season or act as a greeting.
            if (Who != Warden || Trip != Fen.Trip || !Fen.CanMark(Minute()))
                return "It's too late to mark this cut. We'll keep the other bed standing.";
            Fen.Stake = Record(Log, Kind::Refuge, Visitor, Warden, Fen.Tide, 1);
            Locals[Farmer].Memory = int(Kind::Refuge);
            Locals[Warden].Trust = Bound(Locals[Warden].Trust + 1, 0, 100);
            Relate(Farmer, Warden);
            return "Tie the red wool here. We'll leave this strip for nesting and weave a narrower screen.";
        }

        void RushWork(const Climate& Sky, Sink Log)
        {
            const int T = Minute();
            if (!T && !Rushes::Date(Second)) Fen.Spring();
            if (!Fen.Tide && Flood && Season() < 2 && Closed)
                Fen.Tide = Flood;
            if (!Fen.Tide || Fen.Finished()) return;
            if (Fen.Out() && !FenSafe(Sky))
            {
                Record(Log, Kind::FenReturn, Warden, Farmer, Fen.Trip);
                Fen.Trip = Fen.Start = 0;
            }
            if (!Fen.Trip && T == Rushes::Leave && Season() < 2 && FenSafe(Sky) &&
                River <= 465 && Wetness < 750 && Sky.Rain < 55 && Sky.TemperatureTenths > 95 && !Cargo)
            {
                Fen.Start = Second;
                Fen.Trip = Record(Log, Kind::FenWalk, Warden, Farmer, Fen.Tide, Fen.NextBed());
            }
            if (Fen.Out() && T == Rushes::CutTime)
            {
                Fen.Bed = Fen.NextBed();
                Fen.Cut = Record(Log, Kind::RushCut, Farmer, Warden, Fen.Trip, Fen.Bundles());
                Relate(Farmer, Warden);
                Relate(Warden, Farmer);
            }
            if (Fen.Carrying() && T == Rushes::Return)
                Fen.Rack = Record(Log, Kind::StandRushes, Farmer, Environment, Fen.Cut, Fen.Bundles());
            if (!Fen.Rack) return;
            if (!Fen.Ready)
            {
                const int Air = Sky.Daylight > 550 && Sky.TemperatureTenths > 90 && Sky.Rain < 45 ?
                    (Wetness > 815 ? 1 : (Sky.Wind > 235 ? 6 : 4)) : 0;
                Fen.Dry = Bound(Fen.Dry + Air - Sky.Rain / 200, 0, Rushes::DryGoal);
                if (Fen.Dry == Rushes::DryGoal)
                    Fen.Ready = Record(Log, Kind::SunDry, Environment, Farmer, Fen.Rack, Fen.Dry);
            }
            if (Weaving() && T >= 1035 && Sky.Rain < 350) Fen.Minutes += 5;
            if (Fen.Minutes == Rushes::Work)
            {
                Fen.Border = Fen.Stake ? 2 : 1;
                Fen.Screen = Record(Log, Kind::Weave, Farmer, Warden, Fen.Ready, Fen.Border);
                Fen.Saved = 0;
            }
        }

        Shift Task(int Who, int TestRain = -1) const
        {
            const int T = Minute();
            const Person& P = Locals[Who];
            if (T >= 360 && T < 1140)
            {
                if (FenDuty(Who))
                {
                    if (Fen.Out())
                        return { 0, Place::Fen, Who == Farmer ? "Binding rushes at Snipe Fen" :
                                                               "Checking the nesting strip at Snipe Fen" };
                    return { 0, Place::Frame, Fen.Carrying() ? "Taking rushes to Greenbank" :
                                                               "Weaving a rush windbreak at Greenbank" };
                }
                if (Who == Warden && Closed) return { 0, Place::Crossing, "Turning people back from the ford" };
                if (Who == Warden && Debris) return { 0, Place::Mill, "Pulling branches from the mill feed" };
                if (P.Hunger > 820) return { 0, Place::Home, "Making a meal" };
                if (Who == Warden && Bridge.Funded && !Bridge.Opened && Round())
                    return { 0, Place::Bridge, "Fitting lamps on Bell Bridge" };
                if (Who == Miller && (Locals[Farmer].Errand == int(Plan::Portage) ||
                    (!P.Errand && Locals[Farmer].Errand == int(Plan::Deliver) && CanDo(Farmer, Plan::Deliver))))
                    return { 0, Place::Mill, "Waiting for Iona's delivery" };
                if (P.Errand && CanDo(Who, Plan(P.Errand)))
                {
                    if (P.Errand == int(Plan::Deliver)) return { 0, Place::Mill, "Bringing a promised load" };
                    if (P.Errand == int(Plan::Portage)) return { 0, Place::Mill, "Taking a sack along the high path" };
                    if (P.Errand == int(Plan::Grind)) return { 0, Place::Mill, "Grinding a promised sack" };
                    if (P.Errand == int(Plan::Survey)) return { 0, Place::Bank, "Taking a fresh reading" };
                    return { 0, Place::Market, "Meeting a neighbour" };
                }
                if (Who == Farmer && (Closed || Weather(TestRain).Rain >= 620))
                    return { 0, Place::Home, "Keeping the grain dry" };
                if (Who == Miller && (Closed || Debris)) return { 0, Place::Home, "Mending sacks while the mill is stopped" };
                if (Who == Miller && !MillStock) return { 0, Place::Market, "Looking for grain" };
                if (Who == Farmer && Season() == 3 && Routine(Who, T).Where == Place::Field)
                    return { 0, Place::Home, "Sorting winter stores" };
            }
            return Routine(Who, T);
        }

        int Record(Sink Log, Kind K, int Actor = Environment, int Other = Environment,
                   int Cause = 0, int Amount = 0)
        {
            Latest = int(K);
            if (Actor >= 0) Locals[Actor].Memory = Latest;
            if (Other >= 0) Locals[Other].Memory = Latest;
            if (Serial >= MaxAge) return Serial;
            Event E{ ++Serial, Second, Latest, Actor, Other, Cause, Amount };
            if (Log.Append) Log.Append(Log.Context, E);
            return E.Id;
        }

        void Relate(int A, int B)
        {
            Person& P = Locals[A];
            P.Rapport = P.Partner == B ? Bound(P.Rapport + 1, 0, 100) : 1;
            P.Partner = B;
        }

        // All mutations, including accepted model proposals, use these same rules.
        bool CanDo(int Who, Plan What) const
        {
            if (Who < 0 || Who >= Count) return false;
            if (What == Plan::Continue) return true;
            if (FenDuty(Who)) return false;
            if (Minute() < 360 || Minute() >= 1140 || Locals[Who].Hunger > 820) return false;
            if (Who == Warden && Bridge.Funded && !Bridge.Opened && Round()) return false;
            switch (What)
            {
                case Plan::Deliver:
                    return Who == Farmer && !Closed && Grain > 0 && MillStock < 24 &&
                           (Locals[Farmer].Errand != int(Plan::Deliver) ||
                            (Grain > SeedReserve() + int(OfferUntil > Second) && !Cargo));
                case Plan::Portage:
                {
                    const bool EnRoute = Locals[Farmer].Errand == int(Plan::Portage);
                    return Who == Farmer && Grain > 0 && MillStock < 24 && !Cargo &&
                           ((Bridge.Opened && EnRoute) ||
                            (Delayed > Flood && Helped() && (Closed || EnRoute)));
                }
                case Plan::Grind: return Who == Miller && !Closed && !Debris && MillStock > 0 && Flour < 48;
                case Plan::Survey: return Who == Warden && !Closed && !Debris;
                case Plan::Visit: return !Closed && (Who != Warden || !Debris);
                default: return false;
            }
        }

        bool CanPromise(int Who, Plan What) const
        {
            if (!CanDo(Who, What)) return false;
            if (What == Plan::Continue) return true;
            if (Locals[Who].Errand || Minute() > 1090) return false;
            if (What == Plan::Deliver && (Grain <= SeedReserve() + int(OfferUntil > Second) || Cargo)) return false;
            if (What != Plan::Visit) return true;
            // Choose a market visit only if another resident is expected.
            for (int I = 0; I < Count; ++I)
                if (I != Who && Routine(I, Minute() + 40).Where == Place::Market) return true;
            return false;
        }

        int SeedReserve() const { return Season() == 3 ? 3 : 2; }

        Market Terms(int TestRain = -1) const
        {
            Market M;
            const int T = Minute();
            if (T < Market::Opens || T > Market::Closes || Closed ||
                Task(Farmer, TestRain).Where != Place::Market ||
                Task(Miller, TestRain).Where != Place::Market) return M;

            // Iona knows her own field and honours outstanding handoffs.
            const Person& I = Locals[Farmer];
            const bool Spare = Grain > SeedReserve() + int(OfferUntil > Second);
            M.Scarce = !Spare;
            M.Damp = Wetness > 760 || Weather(TestRain).Rain >= 350;
            // Tom knows his own inventory and the neighbour he last traded
            // with. His preference changes after a successful introduction.
            const Person& A = Locals[Miller];
            M.Paid = A.LastHelp == Day() && I.LastHelp == Day();
            M.Known = (A.Partner == Farmer && A.Rapport >= 2 &&
                       I.Partner == Miller && I.Rapport >= 2) || Helped();
            M.Urgent = Flour <= 4;
            const bool NeedGrain = MillStock < 2 || (MillStock == 2 && Flour <= 6);
            const bool MoreFlour = Flour <= 6 && MillStock >= 3;
            // A private gauge reading matters only when Nell is present.
            M.WardenHere = Task(Warden, TestRain).Where == Place::Market;
            M.Inspected = M.WardenHere && Locals[Warden].Memory == int(Kind::Inspect);
            M.Warning = M.WardenHere && (River >= (M.Inspected ? 435 : 510) || M.Damp);

            // Match the bids. No single party can promise another's stock.
            // A promised errand or an exposed route can veto an agreement.
            if (Cargo) M.Result = Term::InTransit;
            else if (M.Warning && CanPromise(Warden, Plan::Survey)) M.Result = Term::Gauge;
            else if (CanPromise(Miller, Plan::Grind) &&
                     (M.Paid || M.Urgent || (MoreFlour && M.Known))) M.Result = Term::Stones;
            else if (!Spare) M.Result = Term::Seed;
            else if (!M.Damp && NeedGrain && CanPromise(Farmer, Plan::Deliver) &&
                     (Grain > SeedReserve() + 1 || M.Known || MillStock == 0)) M.Result = Term::Sack;
            else M.Result = Term::Hold;
            return M;
        }

        int MarketTurn() const
        {
            const int Age = Second % DaySeconds - SecondsAt(Market::Opens);
            const int Length = SecondsAt(Market::Closes) - SecondsAt(Market::Opens);
            return Age < 0 || Age >= Length ? -1 : Age * Market::Turns / Length;
        }

        Remark Overheard(const Market& M, int Turn) const
        {
            if (M.Result == Term::Absent || Turn < 0 || Turn >= Market::Turns) return {};
            const bool Another = (Mix(unsigned(Seed) + unsigned(Day())) & 1u) != 0;
            // Each reply responds to an offer, a reservation, or new evidence.
            // The terms are recomputed while they talk, so losing a helper,
            // changing the stores or receiving a warning can change the answer.
            if (Turn == 0)
                return { Miller, Farmer, M.Paid ? "Your blue sack came through, Iona. Where shall I put it in the queue?" :
                    M.Urgent ? "Four scoops to a loaf. At this rate we'll run short by supper." :
                    M.Result == Term::Hold ? "Do you still want me to take a load this afternoon?" :
                    MillStock <= 2 ? "I've nearly swept the bins bare, Iona. How much can you spare?" :
                    Another ? "I've a string of flour orders. How's the lower field?" :
                              "The stones are dressed. Shall I start another sack?" };
            if (Turn == 1)
                return { Farmer, Miller, M.Result == Term::InTransit ? "A walker has one of mine already. Blue thread round the middle." :
                    M.Paid ? "The walker saved me a journey. Grind that one first, will you?" :
                    M.Scarce ? "You'd have me sowing chaff in spring. The seed stays with me." :
                    M.Damp ? "The lower sheaves are wet through. I'd need the dry stack." :
                    M.Result == Term::Stones ? "Can you grind what you have before the afternoon run?" :
                    M.Known ? "One, if you'll put my name first on your slate this time." :
                              "One dry sack, perhaps. I won't send the cart twice for nothing." };
            if (Turn == 2)
            {
                if (M.WardenHere)
                    return { Warden, Farmer, M.Warning ? (M.Inspected ?
                        "I checked the staff myself. It's higher than I'd like." :
                        "Wait a bit. I want another look at the water before you set off.") :
                        M.Inspected ? "I've just read the staff. There's good clearance at the ford." :
                        Another ? "You can still see the white stones at the ford." :
                                  "If the ford goes under, use Bell Bridge. Even with a light load." };
                return { Miller, Farmer, "Nell's away. We'll have to judge the crossing for ourselves." };
            }
            if (Turn == 3)
                return { Miller, Farmer, M.Result == Term::InTransit ? "Then I'll keep a place for it beside the hopper." :
                    M.Result == Term::Gauge ? "A wet load costs me a day at the stones. I'll wait." :
                    M.Result == Term::Seed ? "No sense borrowing from next year's bread." :
                    M.Result == Term::Hold ? "Best keep it under cover for now. I won't take another load." :
                    M.Result == Term::Stones ? "One sack, then. I can make room for that." :
                    M.Known ? "Your mark goes at the top. One sack will see me through." :
                              "I'll take just one. Keep the rest of the cart at home." };
            if (Turn == 4)
                return { Farmer, M.Result == Term::Gauge ? Warden : Miller,
                    M.Result == Term::Gauge ? "Nell, will you take the reading from the mill bank?" :
                    M.Result == Term::Stones ? "Keep the bran for my hens. I'll leave you to it." :
                    M.Result == Term::Sack ? "Then I'll tie it up now. Meet me at the mill." :
                    M.Result == Term::InTransit ? "Good. Let me know when it gets there." :
                    M.Result == Term::Seed ? "I'll save you the first cut after harvest." :
                                            "Very well. I'll keep the bins shut." };
            if (M.Result == Term::Gauge)
                return { Warden, Farmer, "I'll go down to the bank now. No cart until I've checked." };
            if (M.Result == Term::Sack)
                return { Miller, Farmer, "One dry sack at the mill by one o'clock. Done." };
            if (M.Result == Term::Stones)
                return { Miller, Farmer, M.Paid ? "I'll grind the blue-stitched one now. Tell your walker thanks." :
                                                 "I'll start the wheel now. Fresh flour before one." };
            return { Miller, Farmer, M.Result == Term::InTransit ? "I'll watch for that blue stitch at the door." :
                                     M.Result == Term::Seed ? "Aye. A full field is worth the wait." :
                                     "We'll settle up another day." };
        }

        void Schedule(int Who, Plan What, int Partner, int Cause, Sink Log)
        {
            Person& P = Locals[Who];
            P.Errand = int(What);
            P.Due = After(40);
            P.Promised = Record(Log, Kind::Plan, Who, Partner, Cause, P.Errand);
        }

        bool Propose(int Who, Plan What, int Meeting, Sink Log)
        {
            if (!CanPromise(Who, What) || !Meeting || Locals[Who].MeetingId != Meeting ||
                Second - Locals[Who].LastMet > 60) return false;
            if (What == Plan::Continue) return true;
            Schedule(Who, What, Visitor, Meeting, Log);
            return true;
        }

        void Finish(int Who, Plan What, int Cause, Sink Log)
        {
            if (!CanDo(Who, What))
            {
                if (What == Plan::Deliver && Closed && Grain)
                {
                    Delayed = Record(Log, Kind::Delayed, Farmer, Miller, Warning ? Warning : Flood, Grain);
                    if (!Bridge.Requested)
                    {
                        Bridge.Requested = Record(Log, Kind::Commission, Miller, Warden, Delayed);
                        Relate(Miller, Warden);
                        Relate(Warden, Miller);
                    }
                }
                if (Cause) Record(Log, Kind::Cancel, Who, Environment, Cause, int(What));
                return;
            }
            switch (What)
            {
                case Plan::Deliver:
                case Plan::Portage:
                    --Grain;
                    ++MillStock;
                    LastLoad = Record(Log, What == Plan::Deliver ? Kind::Delivery :
                                      (Bridge.Opened ? Kind::BridgeLoad : Kind::Portage),
                                      Farmer, Miller, Cause ? Cause : Delayed, 1);
                    Delayed = 0;
                    Relate(Farmer, Miller);
                    Relate(Miller, Farmer);
                    break;
                case Plan::Grind:
                    --MillStock;
                    ++Flour;
                    Record(Log, Kind::Grind, Miller, Environment, Cause ? Cause : LastLoad, 1);
                    break;
                case Plan::Survey:
                    Record(Log, Kind::Inspect, Warden, Environment, Cause, River);
                    break;
                case Plan::Visit:
                {
                    int Friend = -1;
                    for (int I = 0; I < Count; ++I)
                        if (Who != I && Task(I).Where == Place::Market) { Friend = I; break; }
                    if (Friend >= 0)
                    {
                        Relate(Who, Friend);
                        Relate(Friend, Who);
                        Record(Log, Kind::Gather, Who, Friend, Cause);
                    }
                    else Record(Log, Kind::Cancel, Who, Environment, Cause, int(What));
                    break;
                }
                default: break;
            }
        }

        void Agree(Sink Log, int TestRain)
        {
            const Market M = Terms(TestRain);
            if (M.Result == Term::Absent)
            {
                if (!Closed && Task(Farmer, TestRain).Where == Place::Market)
                    Finish(Farmer, Plan::Visit, 0, Log);
                return;
            }
            const int Origin = M.Result == Term::InTransit ? Cargo :
                (M.Paid && Locals[Miller].MeetingId ? Locals[Miller].MeetingId : LastLoad);
            const int Meeting = Record(Log, Kind::Gather, Farmer, Miller, Origin, int(M.Result));
            Relate(Farmer, Miller);
            Relate(Miller, Farmer);
            if (M.Work() == Plan::Continue) return;
            const int Partner = M.Actor() == Farmer ? Miller : Farmer;
            if (M.Actor() == Warden)
            {
                Relate(Warden, Partner);
                Relate(Partner, Warden);
            }
            Schedule(M.Actor(), M.Work(), Partner, Meeting, Log);
        }

        void PublicWorks(Sink Log)
        {
            if (!Bridge.Requested || Bridge.Opened || !Round()) return;
            if (!Bridge.Funded)
            {
                // A visiting helper earns a contribution from both households.
                // Otherwise wait for actual trade and preserve the supper reserve.
                if (Helped() && !Cargo)
                    Bridge.Funded = Record(Log, Kind::Volunteer, Miller, Warden, Bridge.Requested);
                else if (Sold && Flour >= 5)
                {
                    --Flour;
                    Bridge.Spent = 1;
                    Bridge.Funded = Record(Log, Kind::Barter, Miller, Warden, Bridge.Requested, 1);
                }
                return;
            }
            // Flood response, errands, meals and sleep pause work without
            // losing the completed minutes or charging twice for materials.
            Bridge.Minutes += 5;
            if (Bridge.Minutes == Works::Duration)
            {
                Bridge.Opened = Record(Log, Kind::LightBridge, Warden, Farmer, Bridge.Funded, 4);
                Locals[Miller].Memory = int(Kind::LightBridge);
                Relate(Farmer, Warden);
                Relate(Warden, Farmer);
            }
        }

        void Dispatch(Sink Log)
        {
            // Reserve the marked route for normal delivery times. A provider
            // cannot propose dispatching arbitrary loads over an open bridge.
            const Person& P = Locals[Farmer];
            if (Bridge.Opened && Warning > Flood && Closed && !P.Errand && P.Hunger <= 820 &&
                Grain && MillStock < 24 && !Cargo)
            {
                const int Notice = Record(Log, Kind::Relay, Warden, Farmer, Warning);
                Schedule(Farmer, Plan::Portage, Miller, Notice, Log);
            }
            else Finish(Farmer, Plan::Deliver, 0, Log);
        }

        void Step(Sink Log, int TestRain)
        {
            // A five-minute catchment balance. Surface storage and headwater
            // runoff rise before the downstream gauge. Separate thresholds keep
            // a single crest from reopening and closing the ford repeatedly.
            const Climate Sky = Weather(TestRain);
            const int T = Minute();
            if (!Raining && Sky.Rain > 100)
            {
                Storm = Record(Log, Kind::Rain, Environment, Environment, 0, Sky.Rain);
                Raining = 1;
            }
            if (Sky.Rain < 20) Raining = 0;
            Wetness = Bound(Wetness + Sky.Rain / 30 - 1 - Sky.Daylight / 500 - (Season() == 1));
            Runoff += (Sky.Rain - Runoff) / 5;
            River += (Bound(180 + Wetness / 4 + Runoff * 4 / 5) - River) / 7;
            if (!Closed && River >= 675)
            {
                Closed = Debris = 1;
                Warning = 0;
                Flood = Record(Log, Kind::Flood, Warden, Environment, Storm, River);
            }
            else if (Closed && River <= 485)
            {
                Closed = 0;
                Record(Log, Kind::Reopen, Warden, Environment, Flood, River);
            }
            else if (Closed && !Warning)
            {
                Warning = Record(Log, Kind::Warn, Warden, Farmer, Flood);
                Locals[Miller].Memory = int(Kind::Warn);
                Relate(Farmer, Warden);
                Relate(Miller, Warden);
            }
            else if (!Closed && Debris && T >= 360 && T < 1140 && T % 60 == 0)
            {
                Debris = 0;
                Record(Log, Kind::Clear, Warden, Miller, Flood);
                Relate(Miller, Warden);
            }

            for (int I = 0; I < Count; ++I)
            {
                Person& P = Locals[I];
                P.Hunger = Bound(P.Hunger + (T < 360 || T >= 1140 ? 1 : 4));
                if (P.Hunger > 820 && T >= 360 && T < 1140 && T % 30 == 0)
                    P.Hunger = 300; // fall back to a meal from the kitchen garden
                if (P.Errand && P.Due <= Second)
                {
                    Finish(I, Plan(P.Errand), P.Promised, Log);
                    P.Errand = P.Due = P.Promised = 0;
                }
            }

            if (T == 540 && Season() != 3 && !Closed && Sky.Rain < 620)
            {
                const int Yield = Wetness > 80 && Wetness < 890 ? 3 : 1;
                const int Added = Bound(Yield, 0, 24 - Grain);
                if (Added) Record(Log, Kind::Harvest, Farmer, Environment, 0, Added);
                Grain += Added;
                // The thick wool selvedge sheds rain where the two sides
                // meet. Save at most one extra sack per visitor-assisted
                // screen, only if there is room in the granary.
                if (Yield == 1 && Wetness >= 890 && Grain < 24 && Fen.Border == 2 && !Fen.Saved)
                {
                    ++Grain;
                    Fen.Saved = Record(Log, Kind::Shelter, Farmer, Miller, Fen.Screen, 1);
                }
            }
            if (T == 630 || T == 885) Dispatch(Log);
            // A remembered player delivery changes the neighbours' choices.
            // Fifteen minutes after a blocked cart, Tom asks Iona to copy the
            // traveller's single-sack route. Recheck resources when she arrives.
            if ((T == 645 || T == 900) && CanPromise(Farmer, Plan::Portage))
            {
                const int Request = Record(Log, Kind::Request, Miller, Farmer, Delayed, 1);
                Schedule(Farmer, Plan::Portage, Miller, Request, Log);
            }
            if (T == 665 || T == 930) Finish(Miller, Plan::Grind, 0, Log);
            if (T == Market::Closes) Agree(Log, TestRain);
            if (T == 1010 && Flour > 6 && !Closed && MillStock)
            {
                --Flour;
                ++Sold;
                Record(Log, Kind::Sale, Miller, Environment, 0, 1);
            }
            PublicWorks(Log);
            RushWork(Sky, Log);
            if (T == 1110)
            {
                const int Used = Flour > 0;
                Flour -= Used;
                for (Person& P : Locals) P.Hunger = Used ? 0 : Bound(P.Hunger - 420);
                Record(Log, Kind::Supper, Environment, Environment, 0, Used);
            }
        }

        // Skip empty intervals even for multi-day catch-up. Advancing one second
        // at a time and advancing the entire absence produce the same history.
        void Advance(int Seconds, Sink Log = {}, int TestRain = -1)
        {
            const int Target = Second + Bound(Seconds, 0, Bound(MaxAge - Second, 0, MaxAwaySeconds));
            while (Second < Target)
            {
                const int Next = After(5 - Minute() % 5);
                if (Next > Target || Next <= Second) break;
                Second = Next;
                Step(Log, TestRain);
            }
            Second = Target;
        }

        // Check a question against the same rules as a greeting. A late
        // reply or stale visit must never transfer the visitor's inventory.
        const char* QuestionBlocked(int Who, int TestRain = -1) const
        {
            World Trial = *this;
            Trial.Greet(Who, {}, TestRain);
            if (Trial.Cargo == Cargo) return nullptr;
            return Cargo ? "Speak to me first with E or X to leave the grain here."
                         : "Speak to me first with E or X if you'd like to take the sack.";
        }

        const char* Greet(int Who, Sink Log = {}, int TestRain = -1)
        {
            if (Who < 0 || Who >= Count) return "";
            Person& P = Locals[Who];
            const bool NewDay = P.LastMet < 0 || P.LastMet / DaySeconds != Second / DaySeconds;
            const bool First = !P.Meetings;
            const bool Wet = Weather(TestRain).Rain > 400;
            P.Meetings = Bound(P.Meetings + 1, 0, MaxAge);
            P.Trust = Bound(P.Trust + int(NewDay), 0, 100);
            P.LastMet = Second;
            P.MeetingId = Record(Log, Kind::Greet, Who, Visitor, P.MeetingId, P.Trust);
            if (Who == Farmer)
            {
                if (Cargo) return "Tom will know my blue stitch on that sack. Take it straight to him.";
                if (Fen.Out()) return Fen.Stake ? "I saw your red wool. I'll stop the cut there." :
                    "Tell Nell if you want to leave the nesting strip. I'll be done by half past five.";
                if (Fen.Carrying()) return "Mind the long ends. These need to dry by the grain stack at Greenbank.";
                if (Weaving()) return Fen.Stake ? "A red edge to match your mark at the fen." :
                    "The tight rows go low, to keep the wind off the grain.";
                if (P.Errand == int(Plan::Portage))
                    return Bridge.Opened ? "Nell sent word. I'll take the lantern route to the mill." :
                                           "You gave me the idea. A sack at a time, on foot.";
                if (P.LastHelp && P.LastHelp == Day()) return "Tom says you got my grain through. I'll remember that.";
                if (Grain && Minute() >= 360 && Minute() < 1110)
                {
                    if (OfferUntil > Second)
                    {
                        --Grain;
                        OfferUntil = 0;
                        Cargo = Record(Log, Kind::Carry, Farmer, Visitor, P.MeetingId, 1);
                        return Closed ? "Thank you. Take the high path to Tom. The low ford's under." :
                                        "Thank you. That's a sack of my best grain for Tom, the miller.";
                    }
                    OfferUntil = After(30);
                    if (Closed) return "The cart can't cross today. Speak to me again to take a sack to Tom.";
                    return First ? "I'm Iona. Heading to the mill? Speak to me again to carry a sack to Tom." :
                                   "Good to see you again. Speak to me once more if you can take grain to Tom.";
                }
                if (Bridge.Opened) return "Even in rain I can see Nell's four lamps from the high road.";
                if (P.LastHelp) return "Good to see you. Tom still talks about the grain you brought him.";
                if (Closed || Wet) return "Listen to that rain on the straw. I'll keep the grain in until it passes.";
                return First ? "I'm Iona. These long fields belonged to my grandmother." :
                               "Back for a walk? The swallows have been low over the stubble.";
            }
            if (Who == Miller)
            {
                if (Cargo && MillStock < 24)
                {
                    ++MillStock;
                    LastLoad = Record(Log, Kind::HandOver, Visitor, Miller, Cargo, 1);
                    Cargo = 0;
                    for (int I = Farmer; I <= Miller; ++I)
                    {
                        Locals[I].Trust = Bound(Locals[I].Trust + 5, 0, 100);
                        Locals[I].LastHelp = Day();
                        Locals[I].Memory = int(Kind::HandOver);
                    }
                    return Closed || Debris ? "Iona's grain! I'll keep it dry until Nell gets the mill feed clear." :
                                               "I'd know Iona's stitching anywhere. You've brought us tomorrow's bread.";
                }
                if (Cargo) return "The store's full. Bring that sack back when the stones have turned.";
                if (Locals[Farmer].Errand == int(Plan::Portage))
                    return "Iona's trying your way round, a sack at a time. She'll meet me at the mill.";
                if (Bridge.Opened && !Bridge.Spent)
                    return "I remember your kindness. Iona and I gave Nell the lamps on Bell Bridge.";
                if (Bridge.Opened) return "That flour bought four lamps. Iona can cross Bell Bridge in the rain now.";
                if (Bridge.Requested && !Bridge.Funded)
                    return "I asked Nell to mark Bell Bridge. A hand with the grain would free up our lamps.";
                if (P.LastHelp) return "I remember you. You brought Iona's grain when I needed it.";
                if (Closed || Debris) return "No grinding until the branches are out. Nell's watching the water.";
                if (First) return "Tom Alder. I work the mill. If you see Iona, ask if she's a sack to spare.";
                if (!MillStock) return "Good to see you again. I've nothing left to grind until the next load.";
                return Flour > 6 ? "Back again? There's flour to spare today. I'll take it to the square." :
                                   "There's a different note in the stones when the grain is dry. Hear it?";
            }
            if (Fen.Out()) return Fen.Stake ? "The red wool marks your nesting strip. We'll cut round it." :
                "I'm keeping one bed standing. You can mark a second strip for the ducks before half past five.";
            if (Closed && Bridge.Opened) return "Low ford's under. Look for my four lamps on Bell Bridge.";
            if (Closed) return Warning ? "Stay off the low ford. I sent word to Iona and Tom. Take the high path." :
                                         "The ford's just gone under. I need to get word to Iona and Tom.";
            if (Debris) return "The ford's open again. Now to pull half a tree out of Tom's mill feed.";
            if (Bridge.Opened) return Bridge.Spent ? "Tom traded flour for those lamps. Count four on Bell Bridge." :
                "Because you helped with the grain, we had four lamps to spare for Bell Bridge.";
            if (Bridge.Funded) return "We have the lanterns. I'll hang them at both ends of Bell Bridge.";
            if (Bridge.Requested) return "Tom needs lamps at the bridge. Help him with Iona's grain, if you can.";
            if (River > 540 || Wet) return "There's rain on the ridge. The river down here is always late to hear it.";
            if (First) return "Nell Reed. I keep an eye on the ford. See that dark line? Last winter's water.";
            if (P.LastMet >= 0 && NewDay) return "There you are again. I kept an eye on the ford while you were away.";
            return Cargo ? "That looks like Iona's blue thread. Tom's the one you want." :
                           "Welcome back. Watch the little eddies just downstream of the stones.";
        }
    };
}
