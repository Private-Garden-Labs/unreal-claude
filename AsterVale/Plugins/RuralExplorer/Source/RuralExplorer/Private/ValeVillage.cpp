#include "ValeVillage.h"
#include "ValeNeighbourMesh.h"
#include "ValeOutfit.h"
#include "ValeWorld.h"

#include "Animation/AnimSequence.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"

using Weirfold::Village::Deed;
using Weirfold::Village::Errand;
using Weirfold::Village::Wish;
using EWhere=Weirfold::Village::Spot;

namespace ValeTrails
{
// Metres on the survey, north then east then up. Every point hangs from an
// earlier one. The heights are a fallback for ground that has not streamed in.
struct FPoint
{
    const TCHAR* Name;
    const TCHAR* From;
    double X, Y, Z;
    bool bNarrow=false;
};
const FPoint Points[]={
    {TEXT("Fell0"),TEXT("Plaza"),34.,26.,10.01},
    {TEXT("Fell1"),TEXT("Fell0"),34.,34.,9.99},
    {TEXT("Fell2"),TEXT("Fell1"),35.,38.,9.81},
    {TEXT("Fell3"),TEXT("Fell2"),46.,51.,10.11},
    {TEXT("Fell4"),TEXT("Fell3"),65.,54.,12.12},
    {TEXT("Fell5"),TEXT("Fell4"),88.,43.,15.43},
    {TEXT("Fell6"),TEXT("Fell5"),106.,24.,14.90},
    {TEXT("Fell7"),TEXT("Fell6"),120.,45.,19.63},
    {TEXT("Fell8"),TEXT("Fell7"),117.,62.,22.74},
    {TEXT("Fell9"),TEXT("Fell8"),123.,70.,25.08},
    {TEXT("Fell10"),TEXT("Fell9"),136.,52.,30.68},
    {TEXT("Fell11"),TEXT("Fell10"),145.,27.,37.96},
    {TEXT("Fell12"),TEXT("Fell11"),155.,25.,40.96},
    {TEXT("Fell13"),TEXT("Fell12"),164.,49.,47.31},
    {TEXT("Fell14"),TEXT("Fell13"),177.,47.,49.92},
    {TEXT("Fell15"),TEXT("Fell14"),201.,21.,54.28},
    {TEXT("Fell16"),TEXT("Fell15"),206.,6.,55.57},
    {TEXT("Fell17"),TEXT("Fell16"),224.,-5.,57.24},
    {TEXT("Fell18"),TEXT("Fell17"),241.,7.,60.11},
    {TEXT("Fell19"),TEXT("Fell18"),259.,8.,62.99},
    {TEXT("Fell20"),TEXT("Fell19"),276.,-6.,64.20},
    {TEXT("Fell21"),TEXT("Fell20"),284.,-19.,64.71},
    {TEXT("Fell22"),TEXT("Fell21"),284.,-26.,64.91},
    {TEXT("Fell23"),TEXT("Fell22"),290.,-30.,64.96},
    {TEXT("Fell24"),TEXT("Fell23"),292.,-30.,64.99},
    {TEXT("Fell25"),TEXT("Fell24"),305.,-35.,62.40},
    {TEXT("Fell26"),TEXT("Fell25"),307.886,-31.85,62.47},
    {TEXT("Fell27"),TEXT("Fell26"),308.08,-29.65,62.68},
    {TEXT("FoldGate"),TEXT("Fell27"),308.15,-28.6,62.81},
    {TEXT("Mere0"),TEXT("Wade"),-41.,-38.,8.93},
    {TEXT("Mere1"),TEXT("Mere0"),-53.,-49.,8.86},
    {TEXT("Mere2"),TEXT("Mere1"),-62.,-60.,8.96},
    {TEXT("Mere3"),TEXT("Mere2"),-67.,-70.,8.76},
    {TEXT("Mere4"),TEXT("Mere3"),-74.,-69.,8.31,true},
    {TEXT("Mere5"),TEXT("Mere4"),-86.,-67.5,8.31,true},
    {TEXT("Mere6"),TEXT("Mere5"),-90.,-65.,8.03},
    {TEXT("Mere7"),TEXT("Mere6"),-107.,-69.,8.02},
    {TEXT("Mere8"),TEXT("Mere7"),-124.,-59.,7.24},
    {TEXT("Mere9"),TEXT("Mere8"),-141.,-53.,6.48},
    {TEXT("Mere10"),TEXT("Mere9"),-149.,-55.,6.21},
    {TEXT("Mere11"),TEXT("Mere10"),-157.,-64.,8.91},
    {TEXT("Quay0"),TEXT("Mere10"),-158.,-57.,5.88},
    {TEXT("Quay1"),TEXT("Quay0"),-171.257,-56.446,5.41},
    {TEXT("JettyEnd"),TEXT("Quay1"),-171.096,-55.3,5.51,true},
    {TEXT("JettyMid"),TEXT("JettyEnd"),-170.898,-51.915,5.51,true},
    {TEXT("NetRack"),TEXT("JettyMid"),-171.458,-51.896,5.51,true},
    {TEXT("JettyFar"),TEXT("JettyMid"),-170.723,-46.908,5.51,true},
    {TEXT("Lines"),TEXT("JettyFar"),-170.694,-43.207,5.51,true},
    {TEXT("StallWay"),TEXT("Awning"),44.2,27.3,10.00},
    {TEXT("StallFront"),TEXT("StallWay"),44.6,30.72,10.00},
    {TEXT("Bay"),TEXT("StallFront"),47.199,31.024,10.07,true},
    {TEXT("BreadWay"),TEXT("Bay"),47.401,29.538,10.07,true},
    {TEXT("BreadStall"),TEXT("BreadWay"),47.133,29.505,10.07,true},
    {TEXT("CheeseWay"),TEXT("Bay"),46.85,33.863,10.07,true},
    {TEXT("CheeseStall"),TEXT("CheeseWay"),46.622,33.835,10.07,true},
    {TEXT("EavesWest"),TEXT("Bay"),48.031,30.401,10.07,true},
    {TEXT("EavesEast"),TEXT("Bay"),47.855,31.83,10.07,true},
    {TEXT("SaltWay"),TEXT("StallFront"),44.85,32.6,10.00},
    {TEXT("SaltTurn"),TEXT("SaltWay"),44.35,33.55,10.00},
    {TEXT("SaltStand"),TEXT("SaltTurn"),43.439,33.198,10.00},
    {TEXT("Green0"),TEXT("SaltTurn"),43.9,36.,10.00},
    {TEXT("Green1"),TEXT("Green0"),43.6,37.8,9.95},
    {TEXT("Green2"),TEXT("Green1"),39.5,38.,9.87},
    {TEXT("BayBack"),TEXT("Bay"),49.73,31.335,10.00},
    {TEXT("BackLane"),TEXT("BayBack"),51.6,27.,10.01},
    {TEXT("LoftLane"),TEXT("BayBack"),54.,33.3,10.39},
    {TEXT("LoftFront"),TEXT("LoftLane"),55.497,37.146,10.40},
    {TEXT("LoftFloor"),TEXT("LoftFront"),57.512,38.357,10.54,true},
    {TEXT("LoftBench"),TEXT("LoftFloor"),57.924,37.671,10.54,true},
    {TEXT("LoftSide"),TEXT("LoftFront"),57.214,34.678,10.40},
    {TEXT("LoftCorner"),TEXT("LoftSide"),62.185,37.665,10.40},
    {TEXT("LoftBack"),TEXT("LoftCorner"),60.297,40.614,10.40},
    {TEXT("Row0"),TEXT("LoftLane"),59.5,33.7,10.40},
    {TEXT("Row1"),TEXT("Row0"),66.5,33.6,10.34},
    {TEXT("Row2"),TEXT("Row1"),70.6,32.,10.67},
    {TEXT("RowBack"),TEXT("Row2"),69.017,29.008,10.31},
    {TEXT("SeatWay"),TEXT("Awning"),40.7,25.6,10.00},
    {TEXT("WallSeat"),TEXT("SeatWay"),40.24,27.15,10.00},
    {TEXT("Well0"),TEXT("Awning"),40.95,26.9,10.00},
    {TEXT("Well1"),TEXT("Well0"),40.65,29.4,10.00},
    {TEXT("Well2"),TEXT("Well1"),38.95,32.1,10.00},
    {TEXT("WellCrank"),TEXT("Well2"),38.36,31.36,10.09},
    {TEXT("Path0"),TEXT("Well2"),37.,33.2,10.00},
    {TEXT("Parapet"),TEXT("Crown"),39.17,-2.3,10.02,true},
    {TEXT("Planks"),TEXT("Crown"),36.98,1.7,10.02,true},
    {TEXT("HenWay"),TEXT("Home0"),-20.1,-42.1,9.18},
    {TEXT("HenBox"),TEXT("HenWay"),-20.1,-43.22,9.18},
    {TEXT("Barn0"),TEXT("Fork"),-24.5,-39.8,9.16},
    {TEXT("Barn1"),TEXT("Barn0"),-30.9,-44.4,9.15},
    {TEXT("BarnDoor"),TEXT("Barn1"),-32.593,-46.486,9.15},
};

// These close three short loops. Each is far longer than the path the
// residents already take between the same places, so no route of theirs moves.
const TCHAR* const Joins[][2]={
    {TEXT("Green2"),TEXT("Fell2")}, {TEXT("BackLane"),TEXT("Yard")}, {TEXT("Path0"),TEXT("Fell1")}
};
constexpr double Pace=650.;   // no longer than this between ground samples

struct FStand
{
    int32 Who;
    EWhere Where;
    Deed Work;                // Limit for any
    const TCHAR* Node;
    float Yaw;
    bool bSeat=false, bHide=false, bBed=false;
};
const FStand Stands[]={
    {0,EWhere::Home,Deed::Sleep,TEXT("RestBed"),70,false,false,true},
    {0,EWhere::Home,Deed::Mend,TEXT("RestStool"),30,true},
    {0,EWhere::Home,Deed::Limit,TEXT("RestStove"),70},
    {0,EWhere::Fold,Deed::Limit,TEXT("FoldGate"),58},
    {0,EWhere::Square,Deed::Limit,TEXT("CheeseStall"),187},
    {0,EWhere::Awning,Deed::Limit,TEXT("CheeseStall"),187},
    {0,EWhere::Well,Deed::Limit,TEXT("WellCrank"),180},

    {1,EWhere::Home,Deed::Sleep,TEXT("ReedBed"),-107,false,false,true},
    {1,EWhere::Home,Deed::Mend,TEXT("ReedStool"),-147,true},
    {1,EWhere::Home,Deed::Limit,TEXT("ReedStove"),-107},
    {1,EWhere::Shore,Deed::Mend,TEXT("NetRack"),178},
    {1,EWhere::Shore,Deed::Limit,TEXT("Lines"),88},
    {1,EWhere::Square,Deed::Limit,TEXT("SaltStand"),-77},
    {1,EWhere::Bridge,Deed::Limit,TEXT("Parapet"),0},
    {1,EWhere::Awning,Deed::Limit,TEXT("EavesEast"),187},

    {2,EWhere::Home,Deed::Sleep,TEXT("RowBack"),30,false,true},
    {2,EWhere::Home,Deed::Limit,TEXT("BreadStall"),187},
    {2,EWhere::Square,Deed::Limit,TEXT("BreadStall"),187},
    {2,EWhere::Awning,Deed::Limit,TEXT("BreadStall"),187},
    {2,EWhere::Well,Deed::Limit,TEXT("WellCrank"),180},
    {2,EWhere::Lane,Deed::Limit,TEXT("HenBox"),-90},

    {3,EWhere::Home,Deed::Sleep,TEXT("LoftBack"),30,false,true},
    {3,EWhere::Home,Deed::Limit,TEXT("LoftBench"),-59},
    {3,EWhere::Loft,Deed::Limit,TEXT("LoftBench"),-59},
    {3,EWhere::Bridge,Deed::Limit,TEXT("Planks"),90},
    {3,EWhere::Square,Deed::Limit,TEXT("WallSeat"),-2,true},
    {3,EWhere::Barn,Deed::Limit,TEXT("BarnDoor"),-70},
    {3,EWhere::Well,Deed::Limit,TEXT("WellCrank"),180},
    {3,EWhere::Awning,Deed::Limit,TEXT("EavesWest"),187},
};

// Age shows a little in height and pace. Centimetres per second.
constexpr double Tall[]={.985,.955,.945,1.03};
constexpr double Pacing[]={142.,118.,128.,148.};
constexpr double Hurry=1.22;
constexpr double Near=6000.;       // ground traces and side steps inside this
constexpr double Loaded=14500.;    // the residents' own limit for full steps

FVector2D Flat(const FVector& V) { return FVector2D(V.X,V.Y); }
}

bool FValeVillage::Welcome()
{
    const TCHAR* Args=FCommandLine::Get();
    auto Has=[Args](const TCHAR* Key)
    {
        return FParse::Param(Args,Key) || FCString::Stristr(Args,*FString::Printf(TEXT("-%s="),Key));
    };
    if (Has(TEXT("ValeVillage"))) return true;
    // These reviews stage their own people and read exact hints, so nobody
    // else may walk through. Ordinary play, a local service, single views,
    // the story and the movement checks all keep their neighbours.
    static constexpr const TCHAR* Staged[]={
        TEXT("ValeMarket"),TEXT("ValeWorkers"),TEXT("ValeFen"),TEXT("ValeMiller"),TEXT("ValeSeries"),
        TEXT("ValeSocial"),TEXT("ValeBridge"),TEXT("ValeAnswerCheck"),TEXT("ValeServerCheck"),
        TEXT("ValeConversationCheck"),TEXT("ValeShelter"),TEXT("ValeTour"),
        TEXT("ExplorerCheck"),TEXT("ValeAerial"),TEXT("ValeReaches"),TEXT("ValeScenery"),TEXT("SurveyGorge"),
        TEXT("ValeChamber"),TEXT("ValePaths"),TEXT("ValeBicycle"),TEXT("ValeDrowned"),TEXT("ValeSwifts"),
        TEXT("ValeFlock"),TEXT("ValeBelfry"),TEXT("ValeHeritage"),TEXT("ValeWeather"),TEXT("ValeListen"),
        TEXT("ValeHike"),TEXT("ValeRiverCheck"),TEXT("ValeWaterAudit"),TEXT("ValeWaterCapture"),
        TEXT("ValeWaterSwimTest"),TEXT("ValeWaterSpawnTest"),TEXT("ValeWaterRunoffTest"),TEXT("ValeWaterPixels"),
        TEXT("ValeSiltCheck"),TEXT("ValeSunBudget"),TEXT("ValePressure"),TEXT("ValePressureStudy"),
        TEXT("RoofAudit"),TEXT("MeasureBoughs"),TEXT("DynamicLeafShadows"),TEXT("Greywash")
    };
    for (const TCHAR* Key:Staged)
        if (Has(Key)) return false;
    return true;
}

double FValeVillage::Now() const { return World->GetWorld()->GetTimeSeconds(); }

Weirfold::Village::Scene FValeVillage::Scene() const
{
    Weirfold::Village::Scene S;
    if (!World) return S;
#if !UE_BUILD_SHIPPING
    if (Review.bStaged) return Review.Scene;
#endif
    const FValeState& State=World->State();
    S.Day=State.Day;
    S.Minute=FMath::Clamp(FMath::FloorToInt(State.Hour*60.f+.01f),0,1439);
    S.Rain=FMath::RoundToInt(State.Rain*1000.f);
    S.River=FMath::RoundToInt(State.River*1000.f);
    S.Closed=State.bFordClosed;
    S.Debris=State.bFeedChoked;
    S.BridgeOpened=State.bBridgeLit;
    S.Flour=State.Flour;
    return S;
}

void FValeVillage::Pave()
{
    auto& Places=World->Places;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValePaving),false,World);
    if (World->Player.IsValid() && World->Player->GetPawn()) Query.AddIgnoredActor(World->Player->GetPawn());
    int32 Laid=0,Seen=0;
    auto Settle=[&](FVector P)
    {
        FHitResult Hit;
        ++Laid;
        // A hit far from the survey is a branch or a roof, never the path.
        if (World->GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,120),P-FVector(0,0,160),ECC_Pawn,Query) &&
            Hit.ImpactNormal.Z>.66 && FMath::Abs(Hit.ImpactPoint.Z-P.Z)<75.)
        {
            P.Z=Hit.ImpactPoint.Z;
            ++Seen;
        }
        return P;
    };
    auto Lay=[&](FName From,FName To,const FVector& End,bool bNarrow)
    {
        if (!ensureMsgf(Places.Contains(From),TEXT("Missing path %s"),*From.ToString())) return;
        const bool bJoin=Places.Contains(To);
        const FVector Start=Places[From].Foot;
        const int32 Parts=FMath::Max(1,FMath::CeilToInt(FVector::Dist2D(Start,End)/ValeTrails::Pace));
        FName Last=From;
        for (int32 I=1; I<=Parts; ++I)
        {
            const FName Next=I==Parts?To:FName(*FString::Printf(TEXT("%s_%s%d"),*From.ToString(),*To.ToString(),I));
            if (I<Parts || !bJoin)
            {
                World->Places.Add(Next).Foot=Settle(FMath::Lerp(Start,End,double(I)/Parts));
                if (bNarrow) Narrow.Add(Next);
            }
            Places[Last].Links.AddUnique(Next);
            Places[Next].Links.AddUnique(Last);
            Last=Next;
        }
    };
    for (const auto& P:ValeTrails::Points) Lay(P.From,P.Name,FVector(P.X,P.Y,P.Z)*100.,P.bNarrow);
    for (const auto& Pair:ValeTrails::Joins)
        if (Places.Contains(Pair[1])) Lay(Pair[0],Pair[1],Places[Pair[1]].Foot,false);
    UE_LOG(LogTemp,Display,TEXT("Vale neighbour paths %d, %d on loaded ground"),Laid,Seen);
}

bool FValeVillage::House(const TCHAR* Prefix,const TCHAR* Interior,const FVector& Site,FName From,FTransform& Bed)
{
    // Use the furnished room nearest its surveyed plot, as the residents do.
    FTransform Room;
    double Best=900.;
    for (TActorIterator<AStaticMeshActor> It(World->GetWorld()); It; ++It)
    {
        const auto* Kit=It->GetStaticMeshComponent();
        if (!Kit || !Kit->GetStaticMesh() || Kit->GetStaticMesh()->GetFName()!=FName(Interior)) continue;
        const double Gap=FVector::Dist2D(It->GetActorLocation(),Site);
        if (Gap>=Best) continue;
        Best=Gap;
        Room=It->GetActorTransform();
    }
    if (Best>=900. || !World->Places.Contains(From))
    {
        UE_LOG(LogTemp,Warning,TEXT("No furnished room for %s"),Prefix);
        return false;
    }
    auto Join=[&](const TCHAR* Last,const TCHAR* Name,const FVector& Point,bool bInside=true)
    {
        const FName To(*(FString(Prefix)+Name));
        const FName Before=Last?FName(*(FString(Prefix)+Last)):From;
        World->Places.Add(To).Foot=Room.TransformPosition(Point);
        World->Places[To].Links.Add(Before);
        World->Places[Before].Links.AddUnique(To);
        Narrow.Add(To);
        if (bInside) Rooms.Add(To);
    };
    // Both cabins share one fitted plan, half 3.2 by 4.2 metres.
    const FVector Mattress(156.,-313.4,102.5);
    Join(nullptr,TEXT("Porch"),FVector(-502.,0.,6.),false);
    Join(TEXT("Porch"),TEXT("Hall"),FVector(8.,0.,32.));
    Join(TEXT("Hall"),TEXT("Aisle"),FVector(8.,Mattress.Y+111.,32.));
    Join(TEXT("Aisle"),TEXT("Bed"),FVector(Mattress.X,Mattress.Y+111.,32.));
    Join(TEXT("Hall"),TEXT("Stove"),FVector(120.,0.,32.));
    Join(TEXT("Hall"),TEXT("Stool"),FVector(11.,146.7,32.));
    Bed=FTransform(Room.GetRotation(),Room.TransformPosition(Mattress));
    return true;
}

bool FValeVillage::Spawn(int32 Who,const FTransform* Bed)
{
    const auto& Self=Weirfold::Village::Folk[Who];
    FBody& B=Bodies[Who];
    auto* Model=LoadObject<USkeletalMesh>(nullptr,Self.Echo?
        TEXT("/Game/Characters/Echo/Meshes/SKM_Echo.SKM_Echo"):
        TEXT("/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero.SKM_TwinBlast_ActionHero"));
    B.Walk=LoadObject<UAnimSequence>(nullptr,Self.Echo?
        TEXT("/Game/Vale/People/Courier_Echo.Courier_Echo"):
        TEXT("/Game/Vale/People/Courier_TwinBlast_Loop.Courier_TwinBlast_Loop"));
    B.Rest=LoadObject<UAnimSequence>(nullptr,Self.Echo?
        TEXT("/Game/Vale/People/PO_Idle.PO_Idle"):
        TEXT("/Game/Vale/People/Session_Idle_TwinBlast.Session_Idle_TwinBlast"));
    if (!ensure(Model && B.Walk.IsValid() && B.Rest.IsValid())) return false;
    World->Motions.AddUnique(B.Walk.Get());
    World->Motions.AddUnique(B.Rest.Get());
    auto* Mesh=NewObject<UValeNeighbourMesh>(World);
    Mesh->SetupAttachment(World->GetRootComponent());
    Mesh->SetSkeletalMeshAsset(Model);
    Mesh->SetDisablePostProcessBlueprint(true);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    Mesh->bSuppressNotifyEventDispatch=true;
    Mesh->bDisableClothSimulation=true;
    Mesh->SetCullDistance(14000.f);
    Mesh->SetRelativeScale3D(FVector(ValeTrails::Tall[Who]));
    Mesh->RegisterComponent();
    if (Self.Echo)
    {
        auto* Hair=NewObject<USkeletalMeshComponent>(World);
        Hair->SetupAttachment(Mesh);
        Hair->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr,
            TEXT("/Game/Characters/Echo/Meshes/SKM_Echo_Hair.SKM_Echo_Hair")));
        Hair->SetDisablePostProcessBlueprint(true);
        Hair->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Hair->SetCullDistance(14000.f);
        Hair->RegisterComponent();
        Hair->SetLeaderPoseComponent(Mesh);
    }
    else
        for (const FName Extra:{FName("weapon_l"),FName("weapon_r"),FName("ult_root"),
                                FName("ult_weapon_l"),FName("ult_weapon_r"),FName("grenade")})
            if (Mesh->GetBoneIndex(Extra)!=INDEX_NONE) Mesh->HideBoneByName(Extra,PBO_None);
    ValeOutfit::ApplyNeighbour(Mesh,Who,Self.Echo);
    Mesh->Settle(Who,Self.Echo,Bed);
    Mesh->PlayAnimation(B.Rest.Get(),true);
    Mesh->SetPosition(B.Rest->GetPlayLength()*FMath::Frac(.618f*Who+.31f),false);
    B.Mesh=Mesh;
    return true;
}

void FValeVillage::Start(AValeWorld& InWorld)
{
    World=&InWorld;
#if !UE_BUILD_SHIPPING
    int32 Case=0;
    Review.bOn=FParse::Value(FCommandLine::Get(),TEXT("ValeVillage="),Case) && Case>0;
#endif
    if (!Welcome() || !World->Player.IsValid()) return;
    for (const TCHAR* Known:{TEXT("Plaza"),TEXT("Wade"),TEXT("Awning"),TEXT("Yard"),TEXT("Crown"),TEXT("Home0"),TEXT("Fork")})
        if (!ensureMsgf(World->Places.Contains(Known),TEXT("Missing anchor %s"),Known)) return;
    Pave();
    FTransform Beds[Weirfold::Village::Count];
    bool bHouse[Weirfold::Village::Count]={};
    bHouse[0]=House(TEXT("Rest"),TEXT("SM_WF_Shepherd_Interior"),FVector(29200.,-2400.,0.),TEXT("Fell23"),Beds[0]);
    bHouse[1]=House(TEXT("Reed"),TEXT("SM_WF_Cabin_Interior"),FVector(-16000.,-7100.,0.),TEXT("Mere11"),Beds[1]);

    // A companion may walk any path that is not inside somebody's room.
    auto Private=[this](FName Node)
    {
        if (Rooms.Contains(Node)) return true;
        const FString Key=Node.ToString();
        return Key.StartsWith(TEXT("Hall")) || Key.StartsWith(TEXT("Aisle")) || Key.StartsWith(TEXT("Hearth"));
    };
    for (const auto& Pair:World->Places)
        for (const FName Next:Pair.Value.Links)
            if (Pair.Key.LexicalLess(Next) && World->Places.Contains(Next) && !Private(Pair.Key) && !Private(Next))
                Edges.Emplace(Pair.Key,Next);

    Neighbours.SetNum(Weirfold::Village::Count);
    Bodies.SetNum(Weirfold::Village::Count);
    bFlooded=World->State().bFordClosed;
    const auto Present=Scene();
    for (int32 Who=0; Who<Neighbours.Num(); ++Who)
    {
        const auto& Self=Weirfold::Village::Folk[Who];
        FValeNeighbour& N=Neighbours[Who];
        N.Id=UTF8_TO_TCHAR(Self.Id);
        N.Name=UTF8_TO_TCHAR(Self.Name);
        N.Job=UTF8_TO_TCHAR(Self.Role);
        const Errand Task=Weirfold::Village::Now(Who,Present);
        N.Activity=UTF8_TO_TCHAR(Task.Task);
        N.bPresent=Spawn(Who,bHouse[Who]?&Beds[Who]:nullptr);
        if (!N.bPresent) continue;
        // A saved evening opens with everyone where the evening finds them.
        Place(Who,SpotFor(Who,Task));
        UE_LOG(LogTemp,Display,TEXT("Vale neighbour %s at %s (%s)"),*N.Name,
            UTF8_TO_TCHAR(Weirfold::Village::Spots[int32(Task.Where)]),*N.Foot.ToCompactString());
    }
}

void FValeVillage::Stop()
{
    for (FBody& B:Bodies)
        if (B.Mesh.IsValid()) B.Mesh->DestroyComponent();
    Neighbours.Reset();
    Bodies.Reset();
    Edges.Reset();
    Narrow.Reset();
    Rooms.Reset();
    World=nullptr;
}

FValeVillage::FSpot FValeVillage::SpotFor(int32 Who,const Errand& Task) const
{
    static const TArray<FName> Nodes=[]
    {
        TArray<FName> Names;
        for (const auto& S:ValeTrails::Stands) Names.Add(S.Node);
        return Names;
    }();
    FSpot Here;
    for (int32 I=0; I<UE_ARRAY_COUNT(ValeTrails::Stands); ++I)
    {
        const auto& S=ValeTrails::Stands[I];
        if (S.Who!=Who || S.Where!=Task.Where || (S.Work!=Deed::Limit && S.Work!=Task.Work)) continue;
        Here={Nodes[I],S.Yaw,S.bSeat,S.bHide,S.bBed};
        break;
    }
    if (!Here.Node.IsNone() && World->Places.Contains(Here.Node)) return Here;
    // No furnished room was found. Stand by the last piece of trail and
    // spend the night out of sight.
    static const FName Doorsteps[]={TEXT("Fell23"),TEXT("Mere11"),TEXT("RowBack"),TEXT("LoftBack")};
    return {Doorsteps[Who],70.f,false,Task.Work==Deed::Sleep,false};
}

void FValeVillage::Place(int32 Who,const FSpot& Spot)
{
    FBody& B=Bodies[Who];
    auto* Mesh=B.Mesh.Get();
    const auto* There=World->Places.Find(Spot.Node);
    if (!Mesh || !There) return;
    B.Spot=Spot;
    B.Node=B.Goal=Spot.Node;
    B.Route.Reset();
    B.Path=There->Foot;
    B.Floor=B.Ground=B.Path.Z;
    B.Shift=FVector2D::ZeroVector;
    B.bGrounded=B.bHeld=B.bTurned=false;
    B.Delay=B.Blocked=B.Pause=0.f;
    B.bHidden=Spot.bHide;
    Mesh->SetHiddenInGame(B.bHidden,true);
    Mesh->SetWorldLocationAndRotation(B.Path,FRotator(0.,Spot.Yaw-90.,0.));
    FValeNeighbour& N=Neighbours[Who];
    N.Foot=B.Path;
    N.bMoving=false;
    N.bIndoors=B.bHidden || Rooms.Contains(B.Node);
    N.bAsleep=B.bHidden || Spot.bBed;
}

FVector FValeVillage::FootOf(int32 Person) const
{
    if (Person==INDEX_NONE)
    {
        const APawn* Pawn=World->Player->GetPawn();
        return Pawn->GetActorLocation()-FVector(0,0,Pawn->GetSimpleCollisionHalfHeight());
    }
    return Person<FirstPerson?World->ResidentAt(Person):Neighbours[Person-FirstPerson].Foot;
}

FVector FValeVillage::HeadOf(int32 Person) const
{
    if (Person==INDEX_NONE) return World->Player->GetPawn()->GetPawnViewLocation();
    if (Person<FirstPerson) return FootOf(Person)+FVector(0,0,Person==1?166.:155.);
    const FBody& B=Bodies[Person-FirstPerson];
    const double Tall=B.Mesh.IsValid()?B.Mesh->HeadHeight():158.;
    return FootOf(Person)+FVector(0,0,Tall-(B.Spot.bSeat && B.Route.IsEmpty()?36.:0.));
}

bool FValeVillage::Moving(int32 Person,FVector2D& Heading) const
{
    if (Person==INDEX_NONE)
    {
        Heading=ValeTrails::Flat(World->Player->GetPawn()->GetVelocity());
        const double Speed=Heading.Size();
        if (Speed<40.) return false;
        Heading/=Speed;
        return true;
    }
    if (Person>=FirstPerson)
    {
        Heading=Bodies[Person-FirstPerson].Ahead;
        return Neighbours[Person-FirstPerson].bMoving;
    }
    if (!World->Walkers.IsValidIndex(Person) || !World->Walkers[Person].Mesh.IsValid()) return false;
    Heading=ValeTrails::Flat(World->Walkers[Person].Mesh->GetRightVector());
    return World->Walkers[Person].bMoving;
}

bool FValeVillage::Resting(int32 Person) const
{
    // Nobody to greet or to walk round.
    if (Person==INDEX_NONE) return false;
    if (Person>=FirstPerson)
    {
        const FValeNeighbour& N=Neighbours[Person-FirstPerson];
        return !N.bPresent || N.bAsleep || Bodies[Person-FirstPerson].bHidden;
    }
    if (!World->Walkers.IsValidIndex(Person) || !World->Walkers[Person].Mesh.IsValid()) return true;
    return CastChecked<UValeResidentMesh>(World->Walkers[Person].Mesh.Get())->Asleep();
}

bool FValeVillage::Observed(const FVector& Foot) const
{
    const auto* Camera=World->Player->PlayerCameraManager.Get();
    if (!Camera) return true;
    const FVector Eye=Camera->GetCameraLocation();
    const FVector Middle=Foot+FVector(0,0,95.);
    const FVector Toward=Middle-Eye;
    if (Toward.SizeSquared()>FMath::Square(9000.)) return false;
    if (Toward.SizeSquared()>FMath::Square(180.) &&
        Toward.GetSafeNormal().Dot(Camera->GetCameraRotation().Vector())<.42) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeUnseen),false,World);
    Query.AddIgnoredActor(World->Player->GetPawn());
    for (const double Height:{25.,95.,168.})
        if (!World->GetWorld()->LineTraceTestByChannel(Eye,Foot+FVector(0,0,Height),ECC_Visibility,Query)) return true;
    return false;
}

void FValeVillage::Seek(int32 Who,FName Node)
{
    FBody& B=Bodies[Who];
    if (B.Goal==Node) return;
    const FName Next=B.Route.IsEmpty()?NAME_None:B.Route[0];
    B.Goal=Node;
    B.Route=World->RouteTo(B.Node,Node);
    // Part way along a stretch, carry on if the new way goes there too.
    // Otherwise go back to the last junction before turning off.
    if ((B.Route.IsEmpty() || B.Route[0]!=Next) &&
        FVector::DistSquared2D(B.Path,World->Places[B.Node].Foot)>FMath::Square(4.)) B.Route.Insert(B.Node,0);
}

void FValeVillage::Pursue(int32 Who,float Dt)
{
    FBody& B=Bodies[Who];
    const FVector Visitor=FootOf(INDEX_NONE);
    const double Gap=FVector::Dist2D(Visitor,B.Path);
    B.bHeld=Gap<(B.bHeld?390.:250.);
    B.FollowDelay-=Dt;
    if (B.bHeld || B.FollowDelay>0.f) return;
    B.FollowDelay=.5f;
    double Best=TNumericLimits<double>::Max();
    FName From,To;
    for (const auto& Edge:Edges)
    {
        const auto& A=World->Places[Edge.Key];
        const auto& Z=World->Places[Edge.Value];
        if (bFlooded && (A.bFord || Z.bFord)) continue;
        const FVector Close=FMath::ClosestPointOnSegment(Visitor,A.Foot,Z.Foot);
        const double Far=FVector::DistSquared(Close,Visitor);
        if (Far>=Best) continue;
        Best=Far;
        From=Edge.Key;
        To=Edge.Value;
        B.Follow=Close;
    }
    if (From.IsNone()) return;
    TArray<FName> Way;
    if (B.Node==To) Way.Add(From);
    else
    {
        Way=World->RouteTo(B.Node,From);
        if (Way.IsEmpty() && B.Node!=From) return;
        // Come at the stretch from whichever end is reached first.
        if (Way.Num()<2 || Way.Last(1)!=To) Way.Add(To);
    }
    const FName Next=B.Route.IsEmpty()?NAME_None:B.Route[0];
    if (Way[0]!=Next && FVector::DistSquared2D(B.Path,World->Places[B.Node].Foot)>FMath::Square(4.)) Way.Insert(B.Node,0);
    B.Route=MoveTemp(Way);
    B.Goal=NAME_None;
}

void FValeVillage::Avoid(int32 Who,float Dt,double& Travel,bool& bWait)
{
    FBody& B=Bodies[Who];
    const FVector2D Right(-B.Ahead.Y,B.Ahead.X);
    const FVector2D Path=ValeTrails::Flat(B.Path);
    const bool bNarrow=Narrow.Contains(B.Node) || Narrow.Contains(B.Route[0]);
    const FVector End=B.Wish==Wish::Follow?B.Follow:World->Places[B.Route.Last()].Foot;
    const double Left=FVector2D::Distance(Path,ValeTrails::Flat(End));
    double Side=0.,Nearest=1.e9;
    bool bBlocked=false,bVisitor=false;
    for (int32 Person=INDEX_NONE; Person<Everyone; ++Person)
    {
        if (Person==FirstPerson+Who || Resting(Person)) continue;
        const FVector Foot=FootOf(Person);
        if (FMath::Abs(Foot.Z-B.Floor)>190.) continue;
        const FVector2D Offset=ValeTrails::Flat(Foot)-Path;
        const double Along=Offset.Dot(B.Ahead);
        const double Across=Offset.Dot(Right);
        if (Along<-25. || Along>190. || FMath::Abs(Across)>105.) continue;
        FVector2D Heading;
        const bool bSame=Moving(Person,Heading) && Heading.Dot(B.Ahead)>.6;
        if (bSame)
        {
            // Fall in behind somebody going the same way.
            if (Along>30. && Along<165. && FMath::Abs(Across)<55.) Travel*=.62;
            continue;
        }
        if (Along<Nearest && FMath::Abs(Across)<64.)
        {
            Nearest=Along;
            // Keep to your own right when it is a dead heat.
            Side=Across+(FMath::Abs(Across)<8.?1.:-FMath::Sign(Across))*64.;
        }
        const double Now=B.Shift.Dot(Right);
        if (Along>0. && Along<92. && FMath::Abs(Across-Now)<43.)
        {
            bBlocked=true;
            bVisitor|=Person==INDEX_NONE;
        }
    }
    // The last strides go to the exact spot, and a jetty has no verge.
    if (bNarrow || Left<120.) Side=0.;
    const FVector2D Want=Right*FMath::Clamp(Side,-56.,56.);
    const FVector2D Step=Want-B.Shift;
    const double Size=Step.Size();
    if (Size>.01) B.Shift+=Step*FMath::Min(1.,72.*Dt/Size);
    B.Pause-=Dt;
    if (bBlocked)
    {
        // Wait for a visitor in the way, then squeeze past. Never step into
        // somebody who is standing on the very spot.
        B.Blocked+=Dt;
        if (B.Blocked<(bVisitor?3.2f:1.3f) || Left<95.) B.Pause=.4f;
    }
    else B.Blocked=FMath::Max(0.f,B.Blocked-.5f*Dt);
    bWait=B.Pause>0.f;
}

void FValeVillage::Live(int32 Who,const Weirfold::Village::Scene& Present,float Seconds)
{
    FBody& B=Bodies[Who];
    FValeNeighbour& N=Neighbours[Who];
    auto* Mesh=B.Mesh.Get();
    if (!Mesh) { N.bPresent=false; return; }
    const FVector Visitor=FootOf(INDEX_NONE);
    const double Distance=FVector::Dist2D(Visitor,N.Foot);
    const bool bClose=Distance<ValeTrails::Loaded;
    B.Delay-=Seconds;
    if (!bClose && B.Delay>0.f) return;
    const float Dt=bClose?Seconds:FMath::Min(.8f,.4f-B.Delay);
    B.Delay=bClose?0.f:.4f;

    if (B.Wish!=Wish::Continue && (Present.Day*1440+Present.Minute>=B.WishEnds ||
        !Weirfold::Village::MayWish(Who,B.Wish,Present)))
    {
        B.Wish=Wish::Continue;
        B.Goal=NAME_None;
    }
    Errand Task=Weirfold::Village::Now(Who,Present);
    if (B.Wish==Wish::Square)
    {
        Task.Where=EWhere::Square;
        Task.Work=Who==Weirfold::Village::Cooper?Deed::Rest:Deed::Sell;
    }
    else if (B.Wish==Wish::Home)
    {
        Task.Where=EWhere::Home;
        Task.Work=Deed::Rest;
    }
    const bool bFollow=B.Wish==Wish::Follow,bStay=B.Wish==Wish::Wait;
    const char* Words=B.Wish==Wish::Continue?Task.Task:Weirfold::Village::Promise(B.Wish);
    if (Words!=B.Words)
    {
        B.Words=Words;
        N.Activity=UTF8_TO_TCHAR(Words);
    }

    const double Time=Now();
    const int32 Person=FirstPerson+Who;
    const FRegard Manner=Regard(Person);
    const bool bEngaged=Attended==Who && Distance<700.;
    const bool bSpeaking=Time<B.SpeakUntil || Manner.bSpeaking;
    const FSpot Here=SpotFor(Who,Task);
    const bool bSleep=Task.Work==Deed::Sleep;
    if (bFollow) Pursue(Who,Dt);
    else if (!bStay)
    {
        Seek(Who,Here.Node);
        B.Spot=Here;
    }
    const bool bThere=!bFollow && B.Route.IsEmpty() && B.Node==Here.Node;
    // The time they promised starts when they arrive. Some walks take longer.
    if (!bThere && (B.Wish==Wish::Square || B.Wish==Wish::Home))
        B.WishEnds=Present.Day*1440+Present.Minute+Weirfold::Village::WishMinutes;

    // Two homes have no closed room. Their owners go behind the wall, and
    // only leave the world or come back to it when nobody can see that spot.
    const bool bAway=bThere && Here.bHide && bSleep;
    if (bAway!=B.bHidden)
    {
        B.Sight-=Dt;
        if (B.Sight<=0.f)
        {
            B.Sight=.3f;
            if (!Observed(N.Foot))
            {
                B.bHidden=bAway;
                Mesh->SetHiddenInGame(bAway,true);
            }
        }
    }
    const bool bInRoom=Rooms.Contains(B.Node) && (B.Route.IsEmpty() || Rooms.Contains(B.Route[0]));
    N.bIndoors=B.bHidden || bInRoom;
    if (B.bHidden)
    {
        if (N.bMoving) Mesh->PlayAnimation(B.Rest.Get(),true);
        N.bAsleep=bSleep;
        N.bMoving=false;
        return;
    }

    // Movement. The body follows the path with a small step aside from it.
    // Rain ends a chat between neighbours, but not one with the visitor.
    const bool bFlee=Task.Work==Deed::Shelter && !bThere;
    bool bWalk=!bEngaged && (bFlee || (!bSpeaking && !Manner.bChat)) && !bStay && !Mesh->Rising() && !(bFollow && B.bHeld) &&
        !B.Route.IsEmpty();
    const bool bShort=bFollow && B.Route.Num()==1;
    if (bWalk && bShort && FVector::DistSquared2D(B.Path,B.Follow)<FMath::Square(6.)) bWalk=false;
    double Speed=ValeTrails::Pacing[Who];
    if (Present.Wet()) Speed*=ValeTrails::Hurry;
    else if (bFollow && Distance>620.) Speed*=1.25;
    double Travel=0.;
    const bool bTried=bWalk;
    if (bWalk)
    {
        Travel=Speed*Dt;
        const FVector Goal=bShort?B.Follow:World->Places[B.Route[0]].Foot;
        const FVector2D Toward=ValeTrails::Flat(Goal)-ValeTrails::Flat(B.Path);
        if (Toward.SizeSquared()>1.) B.Ahead=Toward.GetSafeNormal();
        bool bWait=false;
        if (Distance<ValeTrails::Near)
        {
            // Turn first, then stride out.
            Travel*=FMath::Clamp(1.25*ValeTrails::Flat(Mesh->GetRightVector()).Dot(B.Ahead),.14,1.);
            Avoid(Who,Dt,Travel,bWait);
        }
        else B.Shift=FVector2D::ZeroVector;
        bWalk=!bWait;
    }
    if (bWalk)
    {
        double Left=Travel;
        while (Left>0. && !B.Route.IsEmpty())
        {
            const bool bLast=bFollow && B.Route.Num()==1;
            const FVector Goal=bLast?B.Follow:World->Places[B.Route[0]].Foot;
            const double Gap=FVector::Dist2D(B.Path,Goal);
            if (Gap>Left+.5)
            {
                B.Path=FMath::Lerp(B.Path,Goal,Left/Gap);
                break;
            }
            B.Path=Goal;
            Left-=Gap;
            if (bLast) break;
            B.Node=B.Route[0];
            B.Route.RemoveAt(0);
        }
    }
    const float Rate=bWalk?Mesh->WalkRate(Travel/FMath::Max(Dt,.0001f)):1.f;
    if (bWalk!=N.bMoving)
    {
        Mesh->PlayAnimation(bWalk?B.Walk.Get():B.Rest.Get(),true);
        Mesh->SetPlayRate(Rate);
        B.Rate=Rate;
    }
    else if (FMath::Abs(Rate-B.Rate)>.03f)
    {
        Mesh->SetPlayRate(Rate);
        B.Rate=Rate;
    }
    N.bMoving=bWalk;

    // Trace the ground only for somebody close enough to be looked at.
    FVector P(B.Path.X+B.Shift.X,B.Path.Y+B.Shift.Y,B.Path.Z);
    FHitResult Hit;
    double Ground=B.Path.Z;
    if (Distance>ValeTrails::Near+1000.) B.bGrounded=false;
    else if (Distance<ValeTrails::Near && (bTried || !B.bGrounded))
    {
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeNeighbourFoot),false,World);
        Query.AddIgnoredActor(World->Player->GetPawn());
        if (World->GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,80),P-FVector(0,0,150),ECC_Pawn,Query) &&
            Hit.ImpactNormal.Z>.66) Ground=Hit.ImpactPoint.Z;
    }
    else if (!bTried && B.bGrounded) Ground=B.Ground;
    B.Ground=Ground;
    if (!B.bGrounded || Distance>ValeTrails::Near) B.Floor=Ground;
    else B.Floor=FMath::FInterpConstantTo(B.Floor,Ground,double(Dt),170.);
    B.bGrounded|=Hit.bBlockingHit;
    P.Z=B.Floor;
    N.Foot=P;
    if (bWalk || !Mesh->GetComponentLocation().Equals(P,.01)) Mesh->SetWorldLocation(P);

    // Look at people first, then at the bell. The body only turns when the
    // neck cannot, and goes back to the work afterwards.
    UValeNeighbourMesh::FConduct C;
    const FVector Eye=HeadOf(INDEX_NONE);
    const bool bMeet=Mesh->TurnToVisitor(Eye,bEngaged,Dt);
    if (Time<B.SpeakUntil) { C.Gaze=B.Listener+FVector(0,0,150.); C.bGaze=true; }
    else if (bEngaged) { C.Gaze=Eye; C.bGaze=true; }
    else if (Manner.bChat || Manner.bNod || Manner.bBell) { C.Gaze=Manner.Eye; C.bGaze=true; }
    else if (bMeet || (bFollow && !bWalk && Distance<900.)) { C.Gaze=Eye; C.bGaze=true; }

    const bool bAddress=bEngaged || bSpeaking || Manner.bChat;
    float Yaw=float(FMath::RadiansToDegrees(FMath::Atan2(B.Ahead.Y,B.Ahead.X)));
    if (!bWalk)
    {
        const float Stand=bThere?Here.Yaw:Mesh->GetComponentRotation().Yaw+90.f;
        Yaw=Stand;
        const bool bFace=(bAddress || (bFollow && B.bHeld)) && C.bGaze && !(bThere && (Here.bSeat || Here.bBed));
        if (bFace)
        {
            const float Toward=float((C.Gaze-P).Rotation().Yaw);
            if (FMath::Abs(FRotator::NormalizeAxis(Toward-Stand))>(bThere?42.f:18.f)) B.bTurned=true;
            if (B.bTurned) Yaw=Toward;
        }
        else B.bTurned=false;
    }
    else B.bTurned=false;
    const FRotator Before=Mesh->GetComponentRotation();
    const FRotator After=FMath::RInterpConstantTo(Before,FRotator(0.,Yaw-90.,0.),Dt,
        Who==Weirfold::Village::Fisher?122.f:158.f);
    if (!After.Equals(Before,.01)) Mesh->SetWorldRotation(After);

    C.Work=bStay && !bThere?Deed::Wait:bFollow?Deed::Follow:Task.Work;
    C.Where=Task.Where;
    C.Distance=Distance;
    C.bWalking=bWalk;
    C.bSpeaking=bSpeaking;
    C.bEngaged=bEngaged || Manner.bChat;
    C.bSeat=bThere && Here.bSeat;
    C.bInBed=bThere && Here.bBed && bSleep;
    C.bSettled=bThere && FMath::Abs(FRotator::NormalizeAxis(After.Yaw+90.-Here.Yaw))<17.;
    Mesh->Live(C,World->State(),Dt,bWalk?&Hit:nullptr);
    N.bAsleep=Mesh->Asleep() || C.bInBed;

    // A coat only needs its cloth solver within a few metres.
    const bool bDrape=Distance<(Mesh->bDisableClothSimulation?1250.:1600.) && !N.bAsleep;
    if (bDrape==bool(Mesh->bDisableClothSimulation))
    {
        Mesh->bDisableClothSimulation=!bDrape;
        if (bDrape) Mesh->ForceClothNextUpdateTeleportAndReset();
    }
    if (Distance<1400. && !N.bAsleep) ValeOutfit::AnimateNeighbour(Mesh,Who,Time,bSpeaking);
}

FValeVillage::FRegard FValeVillage::Regard(int32 Person) const
{
    FRegard R;
    if (!World || Neighbours.IsEmpty() || Person<0 || Person>=Everyone) return R;
    if (World->State().Rain>=.35f) R.Hurry=1.18f;
    const double Time=Now();
    const auto& Talk=World->Overheard;
    // Keep facing each other in the short silence before an answer.
    if ((Talk.Speaker==Person || Talk.Listener==Person) && Time<Talk.Until+26.)
    {
        const int32 Other=Talk.Speaker==Person?Talk.Listener:Talk.Speaker;
        if (Other>=0 && Other<Everyone && Other!=Person)
        {
            R.bChat=true;
            R.bSpeaking=Talk.Speaker==Person && Time<Talk.Until;
            R.bFresh=Talk.Until!=LineEnds;
            R.Eye=HeadOf(Other);
            return R;
        }
    }
    if (Time<Passing[Person].Until)
    {
        R.bNod=true;
        R.Eye=HeadOf(Passing[Person].Other);
        return R;
    }
    // Nobody turns on the same beat.
    const double Late=.3+.21*((Person*5)%7);
    if (Time-BellAt>Late && Time-BellAt<11. && Time-BellLast<3.6+Late)
    {
        const auto* Tower=World->Signals.Find(TEXT("Bell"));
        R.bBell=true;
        R.Eye=Tower && Tower->IsValid()?(*Tower)->GetActorLocation():FVector(3300.,-1360.,1930.);
    }
    return R;
}

void FValeVillage::Manners()
{
    const double Time=Now();
    const FVector Visitor=FootOf(INDEX_NONE);
    auto Busy=[&](int32 Person)
    {
        const auto& Talk=World->Overheard;
        if (Time<Passing[Person].Until || Talk.Speaker==Person || Talk.Listener==Person) return true;
        if (Person<FirstPerson) return World->TalkPartner==Person || World->Speaker==Person;
        return Attended==Person-FirstPerson || Time<Bodies[Person-FirstPerson].SpeakUntil;
    };
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeGreeting),false,World);
    Query.AddIgnoredActor(World->Player->GetPawn());
    for (int32 A=0; A<Everyone; ++A)
    {
        const FVector Foot=FootOf(A);
        if (FVector::DistSquared2D(Foot,Visitor)>FMath::Square(3200.) || Resting(A) || Busy(A)) continue;
        FVector2D One,Two;
        const bool bOne=Moving(A,One);
        for (int32 Z=A+1; Z<Everyone; ++Z)
        {
            const FVector Other=FootOf(Z);
            if (Time-Met[A][Z]<50. || FVector::DistSquared(Foot,Other)>FMath::Square(310.) || Resting(Z) || Busy(Z)) continue;
            const bool bTwo=Moving(Z,Two);
            if (!bOne && !bTwo) continue;
            // Not to somebody's back, and not through a wall.
            const FVector2D Between=ValeTrails::Flat(Other-Foot).GetSafeNormal();
            if ((bOne && One.Dot(Between)<-.1) || (bTwo && Two.Dot(Between)>.1)) continue;
            if (World->GetWorld()->LineTraceTestByChannel(HeadOf(A),HeadOf(Z),ECC_Visibility,Query)) continue;
            Met[A][Z]=Time;
            Passing[A]={Time+1.9,Z};
            Passing[Z]={Time+2.2,A};
            const bool bHand=(A*3+Z+FMath::FloorToInt(Time*.02))%3==0;
            if (A>=FirstPerson && Bodies[A-FirstPerson].Mesh.IsValid()) Bodies[A-FirstPerson].Mesh->Greet(bHand);
            if (Z>=FirstPerson && Bodies[Z-FirstPerson].Mesh.IsValid()) Bodies[Z-FirstPerson].Mesh->Greet(!bHand && Z%2==0);
            break;
        }
    }
    for (int32 Who=0; Who<Bodies.Num(); ++Who)
    {
        // Raise a hand to a visitor who has just come within a few paces.
        FBody& B=Bodies[Who];
        const int32 Person=FirstPerson+Who;
        const double Far=FVector::Dist2D(Neighbours[Who].Foot,Visitor);
        if (Far>1100. || !B.Mesh.IsValid()) continue;
        if (Far>450. || Time-B.Greeted<95. || Resting(Person) || Busy(Person) || !B.Mesh->SeesVisitor()) continue;
        const FVector2D Between=ValeTrails::Flat(Visitor-Neighbours[Who].Foot).GetSafeNormal();
        if (ValeTrails::Flat(B.Mesh->GetRightVector()).Dot(Between)<-.25) continue;
        B.Greeted=Time;
        Passing[Person]={Time+2.4,INDEX_NONE};
        B.Mesh->Greet(true);
    }
}

void FValeVillage::Update(float Seconds)
{
    if (!World || Neighbours.IsEmpty() || !World->Player.IsValid() || !World->Player->GetPawn()) return;
#if !UE_BUILD_SHIPPING
    if (Review.bOn) Witness(Seconds);
#endif
    const auto Present=Scene();
    if (bFlooded!=World->State().bFordClosed)
    {
        // The low ford opened or closed. Everybody thinks again.
        bFlooded=World->State().bFordClosed;
        for (FBody& B:Bodies)
        {
            B.Goal=NAME_None;
            B.FollowDelay=0.f;
        }
    }
    const double Struck=Now()-World->SinceBell();
    if (Struck>BellLast+.4)
    {
        if (Struck-BellLast>7.) BellAt=Struck;
        BellLast=Struck;
    }
    for (int32 Who=0; Who<Bodies.Num(); ++Who) Live(Who,Present,Seconds);
    MannersDelay-=Seconds;
    if (MannersDelay<=0.f)
    {
        MannersDelay=.2f;
        Manners();
    }
    LineEnds=World->Overheard.Until;
}

void FValeVillage::Attend(int32 Index) { Attended=Neighbours.IsValidIndex(Index)?Index:INDEX_NONE; }

void FValeVillage::Speak(int32 Index,const FVector& Toward,float Seconds)
{
    if (!Bodies.IsValidIndex(Index) || !Bodies[Index].Mesh.IsValid() || Neighbours[Index].bAsleep) return;
    FBody& B=Bodies[Index];
    B.SpeakUntil=Now()+FMath::Clamp(Seconds,0.f,20.f);
    B.Listener=Toward;
    B.Mesh->Address();
}

bool FValeVillage::Agree(int32 Index,Wish What)
{
    if (!Neighbours.IsValidIndex(Index) || !Neighbours[Index].bPresent || Neighbours[Index].bAsleep) return false;
    const auto Present=Scene();
    if (!Weirfold::Village::MayWish(Index,What,Present)) return false;
    FBody& B=Bodies[Index];
    if (What!=B.Wish)
    {
        B.Goal=NAME_None;
        B.FollowDelay=0.f;
        B.bHeld=false;
    }
    B.Wish=What;
    B.WishEnds=Present.Day*1440+Present.Minute+Weirfold::Village::WishMinutes;
    return true;
}
