#pragma once
#include "CoreMinimal.h"
#include "RegionServices.h"

// Stable indices are shared by the save, physical people, buildings and map.
namespace Wattle
{
    constexpr int32 RoutesPerStreet=UE_ARRAY_COUNT(RegionServices::Routes);
    constexpr int32 Couriers=RoutesPerStreet*2;
    constexpr int32 Residents=Couriers+2*RegionServices::Count;
    inline constexpr const TCHAR* District[]={TEXT("Redgum Yard"),TEXT("Bell Street")};
    inline constexpr const TCHAR* Shops[][RegionServices::Count]={
        {TEXT("SIGNAL BOX"),TEXT("THE ARGUS"),TEXT("WIRE ROOM"),TEXT("PARCELS"),
         TEXT("MOSS & CO"),TEXT("FRUIT SHED"),TEXT("GOODS SHED"),TEXT("ARCHIVES")},
        {TEXT("TOLL HOUSE"),TEXT("BELL PRESS"),TEXT("TELEGRAPH"),TEXT("POST SHOP"),
         TEXT("REPAIRS"),TEXT("GREENMARKET"),TEXT("STORES"),TEXT("LIBRARY")}
    };
    inline constexpr const TCHAR* Roles[]={
        TEXT("Signaller"),TEXT("Printer"),TEXT("Operator"),TEXT("Postmaster"),
        TEXT("Mechanic"),TEXT("Grower"),TEXT("Storekeeper"),TEXT("Archivist")
    };
    inline constexpr const TCHAR* Locals[]={
        TEXT("Nell"),TEXT("Jasper"),TEXT("Zoe"),TEXT("Oscar"),TEXT("Leila"),TEXT("Cal"),
        TEXT("Mina"),TEXT("Vincent"),TEXT("June"),
        TEXT("Wes"),TEXT("April"),TEXT("Dean"),TEXT("Josie"),TEXT("Ari"),TEXT("Mae"),
        TEXT("Hugo"),TEXT("Kit"),TEXT("Jack"),
        TEXT("Eli"),TEXT("Grant"),TEXT("Ruth"),TEXT("Adele"),TEXT("Blair"),TEXT("Tess"),TEXT("Ian"),TEXT("Vera"),
        TEXT("Frankie"),TEXT("Maggie"),TEXT("Glen"),TEXT("Jim"),TEXT("Harper"),TEXT("Ray"),TEXT("Lou"),TEXT("Annie")
    };
    static_assert(UE_ARRAY_COUNT(Locals)==Residents);
    inline int32 Street(int32 Id) {return Id<Couriers?Id/RoutesPerStreet:(Id-Couriers)/RegionServices::Count;}
    struct FLetter { int32 Street,Shop; const TCHAR* Item; const TCHAR* Reply; };
    // The local paper reconstructs the events of a flood from physical records.
    inline constexpr FLetter Story[]={
        {1,7,TEXT("Flood photograph"),TEXT("Vera's photo is dated a day too early. Ask the printer for the proof.")},
        {0,1,TEXT("Glass negative"),TEXT("The clock says 4.12. We held the edition all night. Try the wire book.")},
        {1,2,TEXT("Printer's proof"),TEXT("No fault on the line. The last signal came from a train shed with no power.")},
        {0,6,TEXT("Telegraph slip"),TEXT("We ran the telegraph off a bicycle dynamo. Every rider signed the ledger.")},
        {0,7,TEXT("Riders' ledger"),TEXT("Those names belong under the picture. Let's print them in tomorrow's paper.")},
        {1,1,TEXT("Corrected caption"),TEXT("Front page. Sixteen riders kept the valley connected through the flood.")}
    };
    inline int32 Target(int32 Chapter)
    {
        if(Chapter<0 || Chapter>=UE_ARRAY_COUNT(Story))return INDEX_NONE;
        return Story[Chapter].Street*RegionServices::Count+Story[Chapter].Shop;
    }
}
