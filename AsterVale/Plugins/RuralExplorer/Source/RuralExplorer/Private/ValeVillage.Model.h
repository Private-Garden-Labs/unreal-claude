#pragma once

// The neighbours around the three working residents. Their day is a pure
// function of the shared clock, weather and river, so nothing here is saved
// and no schema changes. The game and the optional Python authority include
// this same file. Like the life kernel it has no Unreal types, clock, random
// source or model call.

namespace Weirfold::Village
{
    // Only facts any neighbour could see or hear for themselves.
    struct Scene
    {
        int Day = 1, Minute = 500;
        int Rain = 0;            // 0 to 1000
        int River = 380;         // gauge stage, 0 to 1000
        int Closed = 0;          // the low ford
        int Debris = 0;          // the mill feed is choked
        int BridgeOpened = 0;    // lamps lit on Bell Bridge
        int Flour = 0;
        bool Wet() const { return Rain >= 350; }
        bool Flood() const { return Closed != 0; }
    };

    // Semantic places. The game resolves each to a path node or a surveyed spot.
    enum class Spot { Home, Fold, Shore, Square, Well, Bridge, Loft, Barn, Lane, Awning, Limit };
    inline constexpr const char* Spots[] = {
        "home", "high pasture", "the Mere", "market square", "Bell Well", "Bell Bridge",
        "Salt Loft", "Thresher Barn", "Greenbank lane", "exchange roof"
    };
    static_assert(sizeof(Spots) / sizeof(*Spots) == int(Spot::Limit));

    enum class Deed { Sleep, Rest, Tend, Fish, Mend, Sell, Bake, Work, Draw, Watch, Eat, Shelter, Follow, Wait, Limit };

    struct Errand
    {
        int Until;
        Spot Where;
        Deed Work;
        const char* Task;
    };

    struct Neighbour
    {
        const char* Id;
        const char* Name;
        const char* Role;
        const char* Home;
        const char* Voice;
        const char* Goal;
        int Age;
        bool Echo;               // which of the two installed walking rigs
        Errand Day[9];
    };

    // Indices after the three kernel residents. People[0..2] stay with the kernel.
    enum : int { Shepherd, Fisher, Baker, Cooper, Count };

    // Leave time for the walk. The high pasture is about 320 m from the square
    // and the Mere about 250 m. A village minute is three real seconds by day.
    inline constexpr Neighbour Folk[] = {
        { "wren", "Wren Hale", "Shepherd", "Shepherds Rest",
          "Few words, quick eyes. Talks about people as if they were weather.",
          "Bring every ewe through to spring and sell enough cheese for salt.", 34, true, {
            { 345, Spot::Home, Deed::Sleep, "Sleeping" },
            { 375, Spot::Home, Deed::Rest, "Lighting the stove" },
            { 610, Spot::Fold, Deed::Tend, "Counting the ewes" },
            { 770, Spot::Square, Deed::Sell, "Bringing cheese down to the square" },
            { 830, Spot::Well, Deed::Draw, "Filling a flask for the climb" },
            { 1090, Spot::Fold, Deed::Tend, "Watching the high pasture" },
            { 1290, Spot::Home, Deed::Mend, "Mending a halter by the stove" },
            { 1440, Spot::Home, Deed::Sleep, "Sleeping" }
        }},
        { "osric", "Osric Vane", "Fisher", "Reed House",
          "Slow, exact, fond of a long story. Never hurries a sentence or a line.",
          "Keep the nets whole and learn what the Mere is hiding by the drowned road.", 61, false, {
            { 290, Spot::Home, Deed::Sleep, "Sleeping" },
            { 575, Spot::Shore, Deed::Fish, "Setting lines before the light" },
            { 790, Spot::Square, Deed::Sell, "Carrying the catch to the square" },
            { 865, Spot::Bridge, Deed::Watch, "Watching the water from Bell Bridge" },
            { 1110, Spot::Shore, Deed::Mend, "Mending nets by the Mere" },
            { 1260, Spot::Home, Deed::Rest, "Smoking the last of the perch" },
            { 1440, Spot::Home, Deed::Sleep, "Sleeping" }
        }},
        { "maud", "Maud Fenn", "Baker", "The Corn Exchange",
          "Brisk, generous, nosy. Remembers what everybody eats.",
          "Have bread on the stall before the first cart and nobody hungry after the last.", 47, true, {
            { 270, Spot::Home, Deed::Sleep, "Sleeping" },
            { 400, Spot::Home, Deed::Bake, "Firing the oven" },
            { 640, Spot::Square, Deed::Sell, "Setting out the morning loaves" },
            { 680, Spot::Well, Deed::Draw, "Drawing water for the dough" },
            { 910, Spot::Square, Deed::Sell, "Minding the bread stall" },
            { 1020, Spot::Lane, Deed::Tend, "Walking out to Greenbank for eggs" },
            { 1170, Spot::Square, Deed::Sell, "Selling the last of the bread" },
            { 1255, Spot::Home, Deed::Bake, "Setting tomorrow's dough" },
            { 1440, Spot::Home, Deed::Sleep, "Sleeping" }
        }},
        { "corin", "Corin Ashe", "Cooper", "Salt Loft",
          "Cheerful, restless. Judges everything by how well it is joined.",
          "Finish a barrel that holds water at the first try and see the bridge outlast him.", 28, false, {
            { 385, Spot::Home, Deed::Sleep, "Sleeping" },
            { 590, Spot::Loft, Deed::Work, "Planing staves" },
            { 700, Spot::Bridge, Deed::Mend, "Checking the planks on Bell Bridge" },
            { 785, Spot::Square, Deed::Eat, "Eating lunch in the square" },
            { 1035, Spot::Barn, Deed::Work, "Patching the doors at Thresher Barn" },
            { 1080, Spot::Well, Deed::Draw, "Washing off the sawdust" },
            { 1225, Spot::Square, Deed::Rest, "Sitting out the evening" },
            { 1310, Spot::Home, Deed::Rest, "Sharpening a drawknife" },
            { 1440, Spot::Home, Deed::Sleep, "Sleeping" }
        }}
    };
    static_assert(sizeof(Folk) / sizeof(*Folk) == Count);

    inline Errand Routine(int Who, int Minute)
    {
        for (const Errand& E : Folk[Who].Day)
            if (E.Until && Minute < E.Until) return E;
        return { 1440, Spot::Home, Deed::Rest, "Resting" };
    }

    // Weather moves people under a roof. The two workshops have eaves already.
    inline Errand Now(int Who, const Scene& S)
    {
        const Errand E = Routine(Who, S.Minute);
        if (!S.Wet() || E.Where == Spot::Home || E.Where == Spot::Loft || E.Where == Spot::Barn) return E;
        if (E.Where == Spot::Fold) return { E.Until, Spot::Home, Deed::Rest, "Waiting out the rain by the stove" };
        if (E.Where == Spot::Shore) return { E.Until, Spot::Home, Deed::Mend, "Drying nets out of the rain" };
        return { E.Until, Spot::Awning, Deed::Shelter, "Sheltering from the rain" };
    }

    // What a neighbour may agree to do in conversation. The game carries it
    // out for a short while. It never touches stores, saves or the river.
    enum class Wish { Continue, Wait, Follow, Square, Home, Limit };
    inline constexpr const char* Wishes[] = { "continue", "wait", "follow", "square", "home" };
    static_assert(sizeof(Wishes) / sizeof(*Wishes) == int(Wish::Limit));
    inline constexpr int WishMinutes = 40;

    inline bool MayWish(int Who, Wish What, const Scene& S)
    {
        if (Who < 0 || Who >= Count) return false;
        if (What == Wish::Continue) return true;
        const Errand E = Now(Who, S);
        if (E.Work == Deed::Sleep || S.Minute < 300 || S.Minute >= 1290) return false;
        if (What == Wish::Home) return E.Where != Spot::Home;
        if (What == Wish::Square) return !S.Wet() && E.Where != Spot::Square;
        return !S.Wet() && (What == Wish::Wait || What == Wish::Follow);
    }

    inline const char* Promise(Wish What)
    {
        return What == Wish::Wait ? "Waiting for you" : What == Wish::Follow ? "Walking with you" :
               What == Wish::Square ? "Heading for the square" : What == Wish::Home ? "Heading home" : "";
    }

    // The first thing a neighbour says. Local play needs no model.
    inline const char* Greeting(int Who, const Scene& S)
    {
        const Errand E = Now(Who, S);
        const bool Early = S.Minute < 540, Late = S.Minute >= 1080;
        switch (Who)
        {
            case Shepherd:
                if (S.Flood()) return "The ewes knew before the bell did. They went uphill at first light.";
                if (S.Wet()) return "Wool dries. Boots don't. Stand in here a minute.";
                if (E.Where == Spot::Fold) return Early ? "Mind the lambs. They haven't learnt to be afraid of anything yet."
                                                        : "Seventeen. I count them again every time a cloud goes over.";
                if (E.Where == Spot::Home) return "Come by the stove. It's a cold climb after dark.";
                return "It's loud down here. Up at the Rest you can hear one ewe chewing.";
            case Fisher:
                if (S.Flood()) return "Brown water. The perch will be sulking under the drowned road until it clears.";
                if (S.Wet()) return "Fish don't mind the rain. My knees do.";
                if (E.Where == Spot::Shore) return Early ? "Softly. There's a big one working along the reeds."
                                                         : "Every knot in this net is older than Corin, and holds better.";
                if (E.Where == Spot::Bridge) return "I like to see where the water has been before I trust where it's going.";
                if (E.Where == Spot::Home) return "Mind the smoke. It's perch tonight, and it was perch last night.";
                return "Fresh this morning. The small ones are sweeter, whatever Maud tells you.";
            case Baker:
                if (S.Flood()) return "Nobody crosses hungry. Take a heel of bread and go round by the bridge.";
                if (S.Wet()) return "In, in, before you drip on the crusts.";
                if (E.Where == Spot::Lane) return "Six eggs if the hens are kind. Iona swears it's the barley.";
                if (E.Where == Spot::Home) return Late ? "Hush, the dough's resting. So should you be." : "You're up early. The first tray's not out yet.";
                if (S.Flour < 3) return "Small loaves today. Tom's bins are nearly swept.";
                return Late ? "Last two loaves. They'll be bread pudding by morning, so take one."
                            : "You look like someone who skipped breakfast.";
            default:
                if (S.Debris) return "Half a tree in the mill feed. I could get three good staves out of that.";
                if (S.Flood()) return "Hear the bridge? That's not creaking. That's it working.";
                if (S.Wet()) return "Good weather for finding out which barrels leak.";
                if (E.Where == Spot::Loft) return "Run your thumb down this. If you can feel the join, I've done it wrong.";
                if (E.Where == Spot::Barn) return "Whoever hung this door hated the next man to open it.";
                if (E.Where == Spot::Bridge) return S.BridgeOpened ? "Nell's lamps look well. I only had to move one bracket."
                                                                    : "Third plank from the end. Step on it. Hear that? That's my morning.";
                return Late ? "Sit down. The square's best when nobody's selling anything."
                            : "I'm not idle. The glue's drying.";
        }
    }

    // The same four questions offered to every resident.
    inline const char* Answer(int Who, int Topic, const Scene& S)
    {
        const Errand E = Now(Who, S);
        if (Topic == 0)
            switch (Who)
            {
                case Shepherd: return E.Where == Spot::Square ?
                    "Cheese down, salt up. If I sell four rounds I needn't come again until the week's out." :
                    "I walk the wall, count heads and mend whatever they've leaned on. Then I do it the other way round.";
                case Fisher: return E.Work == Deed::Mend ?
                    "A net is mostly holes. My work is keeping them all the same size." :
                    "Lines before light, nets after noon. In between I carry fish to people who say they don't like fish.";
                case Baker: return E.Where == Spot::Lane ?
                    "Iona's hens lay better than she lets on. I bring the crusts and come home with the eggs." :
                    "Two bakes a day and one pair of hands. I know who's ill by which loaf is left.";
                default: return E.Where == Spot::Barn ?
                    "These doors have been patched by four people and I can tell you which of them was in a hurry." :
                    "Barrels, mostly. Then everything that isn't a barrel and has started to come apart.";
            }
        if (Topic == 1)
        {
            if (S.Flood())
                switch (Who)
                {
                    case Shepherd: return "From the high path you can see the ford's gone. Take Bell Bridge.";
                    case Fisher: return "The ford's under. I've seen a cart go in there, and I've seen where it came out.";
                    case Baker: return "Shut, and Nell will tell you so herself. Go round by the bridge and mind the wet boards.";
                    default: return "Stay off the ford. The bridge will hold. I've had my head under most of it.";
                }
            switch (Who)
            {
                case Shepherd: return "Low enough. When snow comes off the north ridge it'll be another matter.";
                case Fisher: return S.River >= 520 ? "Rising. Look at the foam line on the stones. It was a hand lower at breakfast."
                                                   : "Clear to the bottom. You could count the stones, if you had my sort of morning.";
                case Baker: return S.Wet() ? "Open, but I wouldn't dawdle with the sky like this." : "Dry shoes all the way, from what I hear.";
                default: return S.BridgeOpened ? "The ford's fine by day. After dark take the bridge. It's lit now."
                                               : "The ford's fine by day. The bridge wants lamps, if you ask me, and nobody has.";
            }
        }
        if (Topic == 2)
            switch (Who)
            {
                case Shepherd: return "I trade cheese for flour, so I hear about it when Tom's short.";
                case Fisher: return "People buy more fish when the flour's low. I try not to look pleased.";
                case Baker: return S.Flour < 3 ? "Low. I'm cutting the dough with barley and hoping nobody says so." :
                                   S.Flour >= 6 ? "Best they've been for weeks. I might risk a sweet loaf." :
                                                  "Enough for this week. I sleep better with two sacks more.";
                default: return S.Debris ? "The feed's jammed, so not a stone is turning. I offered Nell a saw." :
                                           "Ask Maud. If the crust's thick, there's plenty.";
            }
        switch (Who)
        {
            case Shepherd: return "I saw you on the road before you saw me. That counts, up here.";
            case Fisher: return "I've a poor memory for faces and a good one for footsteps. Yours are getting familiar.";
            case Baker: return "I never forget a customer. You I'm still working out.";
            default: return "You're the one who walks everywhere looking at things. Good. Somebody should.";
        }
    }

    // Short exchanges between two people who are standing together. The
    // speakers alternate, starting with A. Indices 0 to 2 are the kernel's
    // farmer, miller and warden. Neighbours follow in the order above.
    enum class Mood { Any, Fair, Wet, Flood, Dark };
    inline constexpr int First = 3;

    struct Talk
    {
        int A, B;
        Mood When;
        const char* Lines[4];
    };

    inline constexpr Talk Talks[] = {
        { First + Baker, First + Cooper, Mood::Fair, {
            "You've sawdust in your hair and you're leaning on my bread.",
            "It's oak. It'll give the crust some character.",
            "It'll give you a broom. Did you mend my peel?",
            "It's drying. Tomorrow. Before the first bake, I promise." }},
        { First + Baker, First + Cooper, Mood::Any, {
            "Try this one. I used Tom's finer grind.",
            "It's good. It's holding together better than the barn doors.",
            "That's the nicest thing you've said about my bread." }},
        { First + Baker, First + Fisher, Mood::Any, {
            "Perch again, Osric?",
            "Perch still, Maud. They haven't changed since yesterday.",
            "Two, then. And I'll put a loaf by for your walk home." }},
        { First + Fisher, First + Baker, Mood::Fair, {
            "I found a worked stone by the reeds this morning. Square as a loaf.",
            "From the old road?",
            "From something with a doorway. I put it back. It seemed to be using it." }},
        { First + Shepherd, First + Baker, Mood::Any, {
            "Four rounds. The big one's from the brown ewe.",
            "She's worth three of the others. What do you want for it?",
            "Salt. And whatever's still warm." }},
        { First + Shepherd, First + Cooper, Mood::Any, {
            "The gate at the Rest is dropping again.",
            "It's not the gate. It's your ewes. They lean.",
            "They'll be leaning tonight as well. Bring a longer hinge." }},
        { First + Fisher, First + Cooper, Mood::Any, {
            "That last barrel weeps at the third stave.",
            "It'll take up. Give it a day in the water.",
            "It's had four. I've been calling it a sieve and it answers." }},
        { First + Shepherd, First + Fisher, Mood::Any, {
            "Frost on the wall this morning. High up.",
            "The Mere was smoking at first light. Same news, different post.",
            "You'll want your thicker coat." }},
        { 1, First + Baker, Mood::Any, {
            "I've set a finer sack aside for you.",
            "You've been dressing the stones again.",
            "I had a quiet hour. Tell me if the crumb's any different.",
            "I'll bring you the heel. You always say you don't want it." }},
        { 0, First + Baker, Mood::Any, {
            "Nine eggs. The speckled one's gone broody.",
            "Leave her be. I'll manage with nine.",
            "Bring the basket back this time." }},
        { 0, First + Cooper, Mood::Any, {
            "The barn door sticks when it's damp.",
            "Then it's a good door. A bad one would let the damp in.",
            "It sticks with me on the wrong side of it, Corin." }},
        { 1, First + Cooper, Mood::Any, {
            "There's a knock in the pit wheel. One in every twelve.",
            "A loose cog. I'll cut you an apple wood one.",
            "Come and hear it first. It might only be complaining." }},
        { 2, First + Fisher, Mood::Flood, {
            "How high at your end?",
            "Over the second mooring ring. It's still coming.",
            "Then stay this side tonight. I'll not go looking for you in the dark." }},
        { 2, First + Fisher, Mood::Any, {
            "Anything odd in the Mere?",
            "The grebes have moved their nest up a foot.",
            "They're usually right. I'll look at the gauge before supper." }},
        { 2, First + Cooper, Mood::Any, {
            "Is that plank going to last?",
            "It'll outlast the pair of us, if you stop jumping on it.",
            "That's how I test it.",
            "That's how you broke the last one." }},
        { 0, First + Shepherd, Mood::Any, {
            "Your lot were on my stubble again.",
            "They like your cooking.",
            "They can have it once the seed's in. Not before." }},
        { 1, First + Fisher, Mood::Any, {
            "Your fish are in my wheel race, Osric.",
            "They're not mine until they're in the net.",
            "Then come and claim them before they learn to grind." }},
        { 2, First + Baker, Mood::Any, {
            "Have you eaten today, Nell?",
            "I had an apple by the ford.",
            "That's a no. Here. Sit down while you chew." }},
        { 2, First + Shepherd, Mood::Any, {
            "How's the snow on the ridge?",
            "Going grey at the edges. A warm week and you'll have it at your feet.",
            "Ring down if you see it move." }},
        { 0, First + Fisher, Mood::Any, {
            "Is it true there's an orchard under the Mere?",
            "Pears. On a still day you can see the rows.",
            "My grandmother used to say the tolls were paid in them." }},
        { 0, 1, Mood::Any, {
            "Is the seed bin dry?",
            "Dry as my supper. I turned it this morning.",
            "Then I'll stop asking. Until tomorrow." }},
        { 1, 2, Mood::Any, {
            "The feed's running clean today.",
            "It ought to. I had half an elder out of it.",
            "I'll owe you a loaf, then.",
            "You owe me four. I'm keeping count." }},
        { 0, 2, Mood::Any, {
            "The wagtails are back on the shingle.",
            "I saw. That's early.",
            "Early for them or early for us?" }}
    };
    inline constexpr int TalkCount = int(sizeof(Talks) / sizeof(*Talks));

    inline bool Suits(Mood When, const Scene& S)
    {
        return When == Mood::Any || (When == Mood::Flood && S.Flood()) ||
               (When == Mood::Wet && S.Wet()) || (When == Mood::Dark && (S.Minute < 360 || S.Minute >= 1170)) ||
               (When == Mood::Fair && !S.Wet() && !S.Flood());
    }

    // Choose from the exchanges this pair can have now. Turn is a running
    // count of conversations, so the same pair does not repeat itself at once.
    inline const Talk* Chatter(int A, int B, const Scene& S, int Turn)
    {
        int Fits = 0;
        for (const Talk& T : Talks)
            if (((T.A == A && T.B == B) || (T.A == B && T.B == A)) && Suits(T.When, S)) ++Fits;
        if (!Fits) return nullptr;
        int Pick = (Turn < 0 ? -(Turn + 1) : Turn) % Fits;
        for (const Talk& T : Talks)
            if (((T.A == A && T.B == B) || (T.A == B && T.B == A)) && Suits(T.When, S) && !Pick--) return &T;
        return nullptr;
    }
}
