#include "ValeWorld.h"
#include "ValeOutfit.h"
#include "ValeResidentMesh.h"
#include "ValeResidentFenLayout.inl"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"

#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

#if !UE_BUILD_SHIPPING
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "ValeLedger.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "UnrealClient.h"
#endif

namespace ValeResidents
{
static FName Bedside(int32 I)
{
    static const FName Keys[]={TEXT("Hearth0"),TEXT("Hearth1"),TEXT("Hearth2")};
    return I>=0 && I<3?Keys[I]:NAME_None;
}

// A shallow triangle leaves the lane and the entrance to the exchange open.
// Use the same positions on a mid-day load and after an ordinary walk.
static FVector Landing(FName Place,int32 Index)
{
    if (Place==TEXT("Market"))
    {
        static constexpr double X[]={-23.,-24.,81.};
        static constexpr double Y[]={-119.,117.,-3.};
        if (Index>=0 && Index<3) return FVector(X[Index],Y[Index],0.);
    }
    if (Place==Bedside(Index) || Place==TEXT("RushA") || Place==TEXT("RushNest") ||
        Place==TEXT("RushB") || Place==TEXT("RushFrame")) return FVector::ZeroVector;
    return FVector((Index-1)*74.,Index==1?-50.:26.,0.);
}

// Tint only exposed channels on the resident's own material instances.
// The avatar presets and their shared materials stay unchanged.
static void DressLocal(USkeletalMeshComponent* Model,int32 Local)
{
    static const FColor Hair[]={
        {71,40,28},{150,98,57},{42,31,26},{132,119,107},{89,48,38},{176,156,114},{64,53,43}
    };
    static const FColor Cloth[]={
        {48,75,82},{142,78,50},{88,98,56},{191,159,115},{62,71,100},{86,66,54},{92,108,119}
    };
    const FLinearColor Dye=FLinearColor::FromSRGBColor(Cloth[(Local*5+2)%UE_ARRAY_COUNT(Cloth)]);
    const FLinearColor HairColor=FLinearColor::FromSRGBColor(Hair[(Local*3+1)%UE_ARRAY_COUNT(Hair)]);
    for(int32 I=0;I<Model->GetNumMaterials();++I)
    {
        const auto* Material=Model->GetMaterial(I);
        if(!Material)continue;
        const FString Name=Material->GetName();
        const bool HairSlot=Name.Contains(TEXT("Hair_Cards")) || Name.EndsWith(TEXT("_Hair"));
        if(!HairSlot && !Name.EndsWith(TEXT("_Coat")) && !Name.EndsWith(TEXT("_Head_Shirt")))continue;
        auto* MID=Model->CreateDynamicMaterialInstance(I);
        if(!MID)continue;
        if(HairSlot)
        {
            MID->SetVectorParameterValue(TEXT("RootColor"),HairColor*.36f);
            MID->SetVectorParameterValue(TEXT("TipColor"),HairColor*1.35f);
            if(Name.Contains(TEXT("Hair_Cards")))MID->SetVectorParameterValue(TEXT("MidColor"),HairColor);
        }
        else if(Name.EndsWith(TEXT("_Coat")))
        {
            MID->SetVectorParameterValue(TEXT("ClothTint"),Dye);
            MID->SetVectorParameterValue(TEXT("MetalTintDragon"),Dye*.55f);
        }
        else MID->SetVectorParameterValue(TEXT("ShirtColor"),FMath::Lerp(Dye,FLinearColor::White,.51f));
    }
}
}

FName AValeWorld::PlaceFor(int32 Index) const
{
    const FValeResident& Resident = State().People[Index];
    switch (Resident.Place)
    {
        case EValePlace::Field: return TEXT("Field");
        case EValePlace::Mill: return TEXT("Mill");
        case EValePlace::Market: return TEXT("Market");
        case EValePlace::Bank: return TEXT("Bank");
        case EValePlace::Crossing: return TEXT("Crossing");
        case EValePlace::Bridge: return TEXT("East");
        case EValePlace::Fen:
            if (Index==2) return TEXT("RushNest");
            return State().Rush.Bed==1 ? TEXT("RushA") : TEXT("RushB");
        case EValePlace::Frame: return TEXT("RushFrame");
        default:
            if (Places.Contains(ValeResidents::Bedside(Index))) return ValeResidents::Bedside(Index);
            return *FString::Printf(TEXT("Home%d"), Index);
    }
}

void AValeWorld::BindPeople()
{
#if !UE_BUILD_SHIPPING
    int32 MarketCase=0;
    if (FParse::Value(FCommandLine::Get(),TEXT("ValeMarket="),MarketCase))
        Observer.Case=FMath::Max(MarketCase,0);
#endif
    // Find the installed room nearest each resident's own front path. Attach
    // four private waypoints to that path using the room's authored transform.
    // Repeated kit pieces elsewhere in the valley are not additional homes.
    FTransform Room[3];
    FVector Bed[3];
    double Best[]={1100.,1100.,1100.};
    static const FName Rooms[]={TEXT("SM_WF_Farm_Interior"),TEXT("SM_WF_Cottage_Interior"),TEXT("SM_WF_Keeper_Interior")};
    static const FName Doors[]={TEXT("Home0"),TEXT("Home1"),TEXT("Home2")};
    for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
    {
        const auto* Component=It->GetStaticMeshComponent();
        const UStaticMesh* Surface=Component?Component->GetStaticMesh():nullptr;
        if (!Surface) continue;
        for (int32 I=0; I<3; ++I)
        {
            if (Surface->GetFName()!=Rooms[I] || !Places.Contains(Doors[I])) continue;
            const double Gap=FVector::Dist2D(It->GetActorLocation(),Places[Doors[I]].Foot);
            if (Gap>=Best[I]) continue;
            Room[I]=It->GetActorTransform();
            Best[I]=Gap;
        }
    }
    for (int32 I=0; I<3; ++I)
    {
        if (Best[I]>=1100.) continue;
        // The box bed's linen surface and walking clearance are encoded in
        // Hamlet.hearth.settle and swept in the resident_study fixture.
        static constexpr double X[]={380.,320.,340.}, Y[]={520.,420.,380.};
        Bed[I]=FVector(X[I]-164.,-Y[I]+106.6,102.5);
        FName Last=Doors[I];
        auto Join=[&](FName Name,const FVector& Point)
        {
            FPlace Spot;
            Spot.Foot=Room[I].TransformPosition(Point);
            Spot.Links.Add(Last);
            Places[Last].Links.AddUnique(Name);
            Places.Add(Name,MoveTemp(Spot));
            Last=Name;
        };
        Join(*FString::Printf(TEXT("Porch%d"),I),FVector(-X[I]-182.,0.,6.));
        Join(*FString::Printf(TEXT("Hall%d"),I),FVector(8.,0.,32.));
        Join(*FString::Printf(TEXT("Aisle%d"),I),FVector(8.,Bed[I].Y+111.,32.));
        Join(ValeResidents::Bedside(I),FVector(Bed[I].X,Bed[I].Y+111.,32.));
    }
    // Two dead ends on existing paths. Keep all travel between the original
    // nodes unchanged. Each worker stands by the stems on their own side.
    auto Spur=[&](FName From,FName To,const FVector& Here)
    {
        if (!ensure(Places.Contains(From) && !Places.Contains(To))) return;
        FPlace Stop;
        Stop.Foot=Here;
        Stop.Links.Add(From);
        Places[From].Links.AddUnique(To);
        Places.Add(To,MoveTemp(Stop));
    };
    FName WaterPath=TEXT("Shore");
    for (int32 J=0; J<UE_ARRAY_COUNT(ValeFen::Shore); ++J)
    {
        const FName Next(*FString::Printf(TEXT("ToRushes%d"),J));
        Spur(WaterPath,Next,ValeFen::Shore[J]);
        WaterPath=Next;
    }
    Spur(WaterPath,TEXT("RushA"),ValeFen::People[0]);
    Spur(WaterPath,TEXT("RushNest"),ValeFen::People[1]);
    Spur(WaterPath,TEXT("RushB"),ValeFen::People[2]);
    Spur(TEXT("Fork"),TEXT("RushFrame"),ValeFen::Weaver);
    // Reuse the already retargeted local walk and rest clips. These are separate
    // mesh components, so no change touches the player's pose search or presets.
    for (int32 I=0; I<State().People.Num(); ++I)
    {
        FWalker& Walker = Walkers.AddDefaulted_GetRef();
        const FName Place = PlaceFor(I);
        const FPlace* Start = Places.Find(Place);
        if (!ensureMsgf(Start,TEXT("Missing place %s"),*Place.ToString())) continue;
        const bool bEcho = !State().People[I].Job.Contains(TEXT("mill"),ESearchCase::IgnoreCase);
        auto* Mesh = LoadObject<USkeletalMesh>(nullptr,bEcho?
            TEXT("/Game/Characters/Echo/Meshes/SKM_Echo.SKM_Echo"):
            TEXT("/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero.SKM_TwinBlast_ActionHero"));
        Walker.Walk = LoadObject<UAnimSequence>(nullptr,bEcho?
            TEXT("/Game/Vale/People/Courier_Echo.Courier_Echo"):
            TEXT("/Game/Vale/People/Courier_TwinBlast_Loop.Courier_TwinBlast_Loop"));
        Walker.Rest = LoadObject<UAnimSequence>(nullptr,bEcho?
            TEXT("/Game/Vale/People/PO_Idle.PO_Idle"):
            TEXT("/Game/Vale/People/Session_Idle_TwinBlast.Session_Idle_TwinBlast"));
        if (!ensure(Mesh && Walker.Walk.IsValid() && Walker.Rest.IsValid())) continue;
        Motions.Add(Walker.Walk.Get());
        Motions.Add(Walker.Rest.Get());
        auto* Body = NewObject<UValeResidentMesh>(this);
        Body->SetupAttachment(GetRootComponent());
        Body->SetSkeletalMeshAsset(Mesh);
        Body->SetDisablePostProcessBlueprint(true);
        Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Body->bSuppressNotifyEventDispatch = true;
        Body->SetCullDistance(14000.f);
        Body->SetRelativeScale3D(FVector(1. - .024*(I%3)));
        Body->RegisterComponent();
        ValeResidents::DressLocal(Body,I+2);
        if (bEcho)
        {
            auto* Hair=NewObject<USkeletalMeshComponent>(this);
            Hair->SetupAttachment(Body);
            Hair->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr,
                TEXT("/Game/Characters/Echo/Meshes/SKM_Echo_Hair.SKM_Echo_Hair")));
            Hair->SetDisablePostProcessBlueprint(true);
            Hair->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Hair->SetCullDistance(14000.f);
            Hair->RegisterComponent();
            ValeResidents::DressLocal(Hair,I+2);
            Hair->SetLeaderPoseComponent(Body);
        }
        else
        {
            // The original walk retarget leaves loose prop geometry at the origin.
            for (const FName Extra : { FName("weapon_l"),FName("weapon_r"),FName("ult_root"),
                                      FName("ult_weapon_l"),FName("ult_weapon_r"),FName("grenade") })
                if (Body->GetBoneIndex(Extra)!=INDEX_NONE) Body->HideBoneByName(Extra,PBO_None);
        }
        ValeOutfit::Apply(Body,I,bEcho);
        const bool bHasHouse=I<3 && Best[I]<1100.;
        Body->BeginDay(I,bHasHouse?&Room[I]:nullptr,bHasHouse?Bed[I]:FVector::ZeroVector);
        Walker.Node = Walker.Destination = Place;
        Walker.Mesh = Body;
        const FVector Offset=Place==TEXT("Market") || Place==TEXT("Mill")?ValeResidents::Landing(Place,I):FVector::ZeroVector;
        Body->SetWorldLocationAndRotation(Start->Foot+Offset,FRotator(0,40+121*I,0));
        Body->PlayAnimation(Walker.Rest.Get(),true);
        Body->SetPosition(Walker.Rest->GetPlayLength()*FMath::Frac(.618f*I),false);
        UE_LOG(LogTemp,Display,TEXT("Vale resident %s at %s (%s)"),*State().People[I].Name,*Place.ToString(),*Start->Foot.ToCompactString());
    }
}

// Dijkstra over authored footpaths. During a flood walkers can leave the ford,
// but entry closes and the longer bridge route stays available to pedestrians.
TArray<FName> AValeWorld::RouteTo(FName From, FName To) const
{
    if (!Places.Contains(From) || !Places.Contains(To) || From==To) return {};
    TMap<FName,double> Cost;
    TMap<FName,FName> Parent;
    TSet<FName> Done;
    Cost.Add(From,0.);
    for (;;)
    {
        FName At;
        double Best=TNumericLimits<double>::Max();
        for (const auto& Pair : Cost)
        {
            if (Done.Contains(Pair.Key) || Pair.Value>=Best) continue;
            Best=Pair.Value;
            At=Pair.Key;
        }
        if (At.IsNone()) return {};
        if (At==To) break;
        Done.Add(At);
        const FPlace& A = Places[At];
        for (FName Next : A.Links)
        {
            if (Done.Contains(Next) || !Places.Contains(Next)) continue;
            const FPlace& B = Places[Next];
            if (State().bFordClosed && B.bFord && !A.bFord) continue;
            double Distance=Best+FVector::Dist(A.Foot,B.Foot);
            if (Cost.Contains(Next) && Cost[Next]<=Distance) continue;
            Cost.Add(Next,Distance);
            Parent.Add(Next,At);
        }
    }
    TArray<FName> Nodes;
    for (FName At=To; At!=From; At=Parent.FindChecked(At)) Nodes.Insert(At,0);
    return Nodes;
}

void AValeWorld::MovePeople(float Seconds)
{
    const auto& Data = State();
    const FVector Here=Player->GetPawn()->GetActorLocation();
    const bool bReplan = bClosed != Data.bFordClosed;
    bClosed=Data.bFordClosed;
    // The logical decision runs with the valley clock, including while
    // unloaded. Only stage an exchange when the actual walkers have met.
    auto AtMarket=[&](int32 Index)
    {
        if (!Walkers.IsValidIndex(Index) || !Data.People.IsValidIndex(Index)) return false;
        const FWalker& W=Walkers[Index];
        return W.Node==TEXT("Market") && W.Mesh.IsValid() && W.Route.IsEmpty() &&
               Data.People[Index].Place==EValePlace::Market;
    };
    const bool bTogether=!Data.MarketLine.IsEmpty() && TalkPartner==INDEX_NONE && Reply.IsEmpty() &&
        AtMarket(0) && AtMarket(1) && (!Data.bMarketWarden || AtMarket(2)) &&
        FVector::DistSquared(ResidentAt(0),ResidentAt(1))<FMath::Square(360.);
    // One short sight line only within earshot and only during the exchange.
    const bool bInRange=bTogether && FVector::DistSquared(Here,ResidentAt(Data.MarketSpeaker))<FMath::Square(1060.);
    if (bInRange && !GetWorld()->LineTraceTestByChannel(Player->GetPawn()->GetPawnViewLocation(),
            ResidentAt(Data.MarketSpeaker)+FVector(0,0,145),ECC_Visibility,
            FCollisionQueryParams(SCENE_QUERY_STAT(ValeExchange),false,Player->GetPawn())))
    {
        if (MarketCaption!=Data.MarketLine)
        {
            MarketCaption=Data.MarketLine;
            UE_LOG(LogTemp,Display,TEXT("VALE_MARKET day %d turn %d %s"),Data.Day,Data.MarketTurn+1,*MarketCaption);
        }
    }
    else MarketCaption.Reset();
    for (int32 I=0; I<Walkers.Num(); ++I)
    {
        FWalker& W=Walkers[I];
        if (!W.Mesh.IsValid() || !Data.People.IsValidIndex(I)) continue;
        const FName Target=PlaceFor(I);
        FVector P=W.Mesh->GetComponentLocation();
        const FVector Toward=Here-P;
        const double Distance2=Toward.SizeSquared2D();
        const bool bClose=Distance2<FMath::Square(14500.);
        W.Delay-=Seconds;
        if (!bClose && W.Delay>0) continue;
        const float Dt=bClose ? Seconds : FMath::Min(.8f, .4f-W.Delay);
        W.Delay=bClose?0.f:.4f;
        if (W.Destination!=Target || bReplan)
        {
            // The exchange has three occupied landing spots. Rejoining at
            // its exact centre would put both trading partners in one spot.
            const bool bAtCounter=W.Node==TEXT("Market") && W.Route.IsEmpty() &&
                FVector::DistSquared2D(P,Places[W.Node].Foot+ValeResidents::Landing(W.Node,I))<FMath::Square(8.);
            W.Destination=Target;
            W.Route=RouteTo(W.Node,Target);
            // Return to the last safe junction before taking the alternate path.
            if (!bAtCounter && FVector::DistSquared2D(P,Places[W.Node].Foot)>FMath::Square(110.))
                W.Route.Insert(W.Node,0);
        }
        auto* Body=CastChecked<UValeResidentMesh>(W.Mesh.Get());
        const bool bTrading=bTogether && AtMarket(I);
        // A conversation must not pin the miller to the doorway while
        // a sack is removed from the skid and emptied into the hopper.
        const bool bOnShift=I==1 && (Body->Unloading() || (Data.MillDueMinute!=INDEX_NONE &&
            Data.People[I].Work==EValeWork::Grind && Data.People[I].SecondsLeft<=8.f));
        const bool bEngaged=!bOnShift && (I==TalkPartner || (I==Speaker && Distance2<FMath::Square(520.)));
        const bool bSpeak=(I==Speaker && bEngaged) || (bTrading && I==Data.MarketSpeaker);
        const FVector Eye=Player->GetPawn()->GetPawnViewLocation();
        const bool bLook=Body->TurnToVisitor(Eye,bEngaged,Dt);
        if (const FPlace* Mill=Places.Find(TEXT("Mill")))
        {
            const FVector Trade=I==0 && W.Node==TEXT("Market") && W.Route.IsEmpty()?
                (ValeResidents::Landing(W.Node,1)-ValeResidents::Landing(W.Node,0)).GetSafeNormal2D():
                FVector::ZeroVector;
            Body->Approach(Data,MillLoads,Mill->Foot,W.Node==TEXT("Mill") && W.Route.IsEmpty(),Trade,Dt);
        }
        if (Distance2<FMath::Square(1400.) && !Body->Asleep())
            ValeOutfit::Animate(Body,I,GetWorld()->GetTimeSeconds(),bSpeak);
        const bool bDock=Body->Unloading();
        // Give the carrier room to straighten before both leave for the mill.
        const bool bYielding=I==1 && W.Node==TEXT("Market") && W.Destination==TEXT("Mill") &&
            Walkers[0].Mesh.IsValid() && CastChecked<UValeResidentMesh>(Walkers[0].Mesh.Get())->Collecting();
        const bool bWalk=!bYielding && !bEngaged && !bSpeak && !Body->Asleep() && !Body->Collecting() &&
            (bDock?Body->DockWalk():!W.Route.IsEmpty());
        if (bWalk!=W.bMoving)
        {
            W.Mesh->PlayAnimation(bWalk?W.Walk.Get():W.Rest.Get(),true);
            W.Mesh->SetPlayRate(bWalk?Body->GaitRate():1.f);
            W.bMoving=bWalk;
        }
        FVector Facing=FVector::ZeroVector;
        if (bWalk)
        {
            const FName Next=bDock?NAME_None:W.Route[0];
            FVector Goal=bDock?Body->DockGoal():
                Places[Next].Foot+(W.Route.Num()==1?ValeResidents::Landing(Next,I):FVector::ZeroVector);
            bool bPassing=false;
            // Keep the outside of the square for the miller. The two legs
            // clear Iona's standing spot by 96 cm and the wall seat by 71 cm.
            const bool bDepart=W.Node==TEXT("Market") && Next==TEXT("Awning");
            const bool bReturn=W.Node==TEXT("Awning") && Next==TEXT("Market");
            if (I==1 && (bDepart || bReturn))
            {
                const FVector Start=Places[TEXT("Market")].Foot;
                const FVector Lane=(Places[TEXT("Awning")].Foot-Start).GetSafeNormal2D();
                const FVector Bend=Start+187.*Lane+142.*FVector(Lane.Y,-Lane.X,0.);
                const double Side=(P-Bend).Dot(Lane);
                bPassing=bDepart ? Side<-2. : Side>2.;
                if (bPassing) Goal=Bend;
            }
            const double Travel=(132.+I*5.)*Dt;
            Facing=(Goal-P).GetSafeNormal2D();
            const double D=FVector::Dist2D(P,Goal);
            P=FMath::Lerp(P,Goal,FMath::Min(1.,Travel/FMath::Max(D,.001)));
            if (!bDock && !bPassing && D<=Travel+1.) { W.Node=Next; W.Route.RemoveAt(0); }
            W.Stride+=FMath::Min(D,Travel);
        }
        else if (bYielding) Facing=(ResidentAt(0)-P).GetSafeNormal2D();
        else if (Body->Collecting()) Facing=Body->PickupFacing();
        else if (bDock && !Body->DockWalk()) Facing=Body->DockFacing();
        else if (bTrading)
        {
            const int32 Partner=I==Data.MarketSpeaker?Data.MarketListener:Data.MarketSpeaker;
            Facing=(ResidentAt(Partner)-P).GetSafeNormal2D();
        }
        else if (bLook && bEngaged) Facing=Toward.GetSafeNormal2D();
        else if (I<2 && W.Node==TEXT("Mill") && W.Route.IsEmpty() && Walkers.IsValidIndex(1) &&
                 Walkers[1-I].Node==TEXT("Mill") && Walkers[1-I].Route.IsEmpty() && Distance2>FMath::Square(315.))
            Facing=(ResidentAt(1-I)-P).GetSafeNormal2D();
        else if (W.Node==TEXT("RushFrame")) Facing=FVector::XAxisVector;
        else if (W.Node==TEXT("RushA") || W.Node==TEXT("RushB") || W.Node==TEXT("RushNest"))
            Facing=FVector::YAxisVector;
        else if (bLook) Facing=Toward.GetSafeNormal2D();
        else if (W.Node==TEXT("Field")) Facing=FVector(.85,-.54,0.);
        else if (W.Node==TEXT("Mill")) Facing=FVector(-1.,.34,0.);
        else if (W.Node==TEXT("Bank") || W.Node==TEXT("Crossing")) Facing=FVector(-.29,-1.,0.);
        FHitResult Hit;
        if (bWalk || W.Stride==0)
        {
            FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeFoot),false,this);
            Query.AddIgnoredActor(Player->GetPawn());
            if (GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,90),P-FVector(0,0,160),ECC_Pawn,Query)
                && Hit.ImpactNormal.Z>.66)
                P.Z=Hit.ImpactPoint.Z;
            W.Mesh->SetWorldLocation(P);
            W.Stride=FMath::Max(.001f,W.Stride);
        }
        if (!Facing.IsNearlyZero())
            W.Mesh->SetWorldRotation(FMath::RInterpConstantTo(W.Mesh->GetComponentRotation(),
                FRotator(0,Facing.Rotation().Yaw-90.,0),Dt,bTrading?174.f:(I==1?112.f:143.f)));
        Body->Act(Data,Dt,FMath::Sqrt(Distance2),Eye,!bWalk && W.Route.IsEmpty() && W.Node==Target,
                  bWalk,bTrading,bSpeak,bEngaged,W.Node==ValeResidents::Bedside(I),bWalk?&Hit:nullptr);
    }
#if !UE_BUILD_SHIPPING
    if (Observer.Case!=INDEX_NONE) WitnessMarket(Seconds);
    else if (!Walkers.IsEmpty() && Walkers[0].Mesh.IsValid())
    {
        int32 FenChapter=0;
        auto* Farmer=CastChecked<UValeResidentMesh>(Walkers[0].Mesh.Get());
        if (FParse::Param(FCommandLine::Get(),TEXT("ValeWorkers"))) Farmer->ReviewDay(*this,*Player.Get(),Seconds);
        else if (FParse::Value(FCommandLine::Get(),TEXT("ValeFen="),FenChapter))
            Farmer->ReviewHarvest(*this,Life,*Player.Get(),Seconds,FenChapter);
    }
#endif
}

FVector AValeWorld::ResidentAt(int32 Index) const
{
    return Walkers.IsValidIndex(Index) && Walkers[Index].Mesh.IsValid() ?
        Walkers[Index].Mesh->GetComponentLocation() : FVector::ZeroVector;
}

int32 AValeWorld::Nearby() const
{
    if (!Player.IsValid() || !Player->GetPawn()) return INDEX_NONE;
    const APawn* Pawn=Player->GetPawn();
    const FVector Here=Pawn->GetPawnViewLocation();
    int32 Found=INDEX_NONE;
    double Best=315.;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeTalk),false,Pawn);
    for (int32 I=0; I<Walkers.Num(); ++I)
    {
        if (!Walkers[I].Mesh.IsValid() || CastChecked<UValeResidentMesh>(Walkers[I].Mesh.Get())->Asleep()) continue;
        const FVector Head=ResidentAt(I)+FVector(0,0,146);
        const FVector D=Head-Here;
        if (D.Size()>=Best || D.GetSafeNormal2D().Dot(Player->GetControlRotation().Vector())<-.26) continue;
        if (GetWorld()->LineTraceTestByChannel(Here,Head,ECC_Visibility,Query)) continue;
        Best=D.Size();
        Found=I;
    }
    return Found;
}

FText AValeWorld::Hint() const
{
    if (!Reply.IsEmpty()) return FText::FromString(Reply);
    // Stay audible at conversational distance. E, X and T remain live, and
    // a deliberate interaction immediately takes precedence over the exchange.
    if (!MarketCaption.IsEmpty() && TalkPartner==INDEX_NONE) return FText::FromString(MarketCaption);
    const int32 At=Nearby();
    if (!State().People.IsValidIndex(At))
    {
        FName Signal=NearbySignal();
        if (Signal.IsNone())
        {
            if (Edge>0 && Player.IsValid() && Player->GetPawn())
            {
                const FVector Foot=Player->GetPawn()->GetActorLocation();
                const FString Harvest=FValeRushScene::At(State(),Foot);
                if (!Harvest.IsEmpty()) return FText::FromString(Harvest);
                const FVector AtEdge=Foot.GetAbs();
                if (FMath::Max(AtEdge.X,AtEdge.Y)>Edge-425.)
                    return FText::FromString(TEXT("Edge of the Aster Vale survey"));
            }
            return FText::GetEmpty();
        }
        const TCHAR* Action=Signal==TEXT("Tower") ? TEXT("Ring the warning bell") :
            Signal==TEXT("Tally") ? TEXT("Read the corn exchange book") :
            Signal==TEXT("OldBell") ? TEXT("Read the keystone") :
              Signal==TEXT("Orchard") || Signal==TEXT("Masons") ? TEXT("Read the old toll stone") :
            Signal==TEXT("Summit") || Signal==TEXT("Tarn") ? TEXT("Read the survey disc") : TEXT("Read the water gauge");
        return FText::FromString(FString::Printf(TEXT("E   /   X     %s"),Action));
    }
    if (At==2 && State().Rush.bCanMark && Walkers[At].Node==TEXT("RushNest") &&
        !Walkers[At].bMoving && Walkers[At].Route.IsEmpty())
        return FText::FromString(TEXT("E   /   X     Mark the nesting strip with Nell before 17:30   ·   T   Ask"));
    const FValeResident& Who=State().People[At];
    return FText::FromString(FString::Printf(TEXT("E   /   X     Speak with %s   ·   %s     T   Ask"),*Who.Name,*Who.Activity));
}

bool AValeWorld::Interact()
{
    const int32 At=Nearby();
    if (!State().People.IsValidIndex(At)) return ReadSignal(NearbySignal());
    const FString Name=State().People[At].Name;
    const bool bMark=At==2 && State().Rush.bCanMark && Walkers[At].Node==TEXT("RushNest") &&
        !Walkers[At].bMoving && Walkers[At].Route.IsEmpty();
    const FString Line=bMark ? Life.MarkRushes() : Life.Greet(At);
    Speaker=At;
    TalkUntil=GetWorld()->GetTimeSeconds()+7;
    Reply=Name+TEXT("    ")+Line;
    UE_LOG(LogTemp,Display,TEXT("Vale encounter %s meetings %d grain carried %d"),
        *Name, State().People[At].Meetings, State().bCarryingGrain);
    return true;
}

#if !UE_BUILD_SHIPPING
void AValeWorld::WitnessMarket(float Seconds)
{
    // One observer, no service, no progress file. Advance the shared clock
    // between lines. Keep ordinary gait and pathfinding for the resulting trip.
    FMarketObserver& O=Observer;
    APlayerController* PC=Player.Get();
    auto* Person=Cast<ACharacter>(PC->GetPawn());
    const FPlace* Square=Places.Find(TEXT("Market"));
    const FPlace* Mill=Places.Find(TEXT("Mill"));
    const int32 Worker=O.Case==2 ? 1 : 0;
    auto Finish=[&](bool bPass,const TCHAR* Check)
    {
        if (O.Camera.IsValid())
        {
            AActor* Restore=O.OriginalView.Get();
            if (!Restore) Restore=PC->GetPawn();
            if (Restore)
            {
                PC->SetViewTarget(Restore);
                if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
                bPass &= PC->GetViewTarget()==Restore;
            }
            O.Camera->Destroy();
        }
        O.Case=INDEX_NONE;
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK %s %s"),Check,bPass?TEXT("PASS"):TEXT("FAIL"));
        UE_LOG(LogTemp,Display,TEXT("VALE_RUN %s"),bPass?TEXT("PASS"):TEXT("FAIL"));
        UKismetSystemLibrary::QuitGame(this,PC,EQuitPreference::Quit,false);
    };
    if (!Person || !Square || !Mill || !Walkers.IsValidIndex(1) || State().bConnected)
        return Finish(false,TEXT("MarketSetup"));
    auto* Movement=Person->GetCharacterMovement();
    auto Next=[&](){++O.Step; O.Elapsed=0.f; O.bCaptured=false;};
    auto Capture=[&](const FString& Suffix)
    {
        const FString Name=FString::Printf(TEXT("Vale_Market%d_%s"),O.Case,*Suffix);
        UE_LOG(LogTemp,Display,TEXT("VALE_SHOT %s"),*Name);
        FScreenshotRequest::RequestScreenshot(Name+TEXT(".png"),true,false);
        O.bCaptured=true;
    };
    O.Elapsed+=FMath::Min(Seconds,.12f);
    if (!O.Step)
    {
        if (O.Elapsed<3.6f) return;
        if (!Life.ReviewMarket(0)) return Finish(false,TEXT("MarketArrival"));
        // Stand outside Bell Well. Keep the whole sight line clear of the winding drum.
        const FVector Origin=Square->Foot+FVector(-420,225,120);
        const FRotator Facing=FRotator(0.,(Square->Foot-Origin).Rotation().Yaw,0.);
        Movement->StopMovementImmediately();
        if (!Person->TeleportTo(Origin,Facing,false,false)) return Finish(false,TEXT("MarketWalkUp"));
        Movement->SetMovementMode(MOVE_Falling);
        PC->SetControlRotation(Facing);
        O.OriginalView=PC->GetViewTarget();
        const FVector Eye=Square->Foot+FVector(-329,31,151);
        const FRotator Look=(Square->Foot+FVector(0,0,106)-Eye).Rotation();
        FActorSpawnParameters Options;
        Options.ObjectFlags|=RF_Transient;
        ACameraActor* Camera=GetWorld()->SpawnActor<ACameraActor>(Eye,Look,Options);
        if (!Camera) return Finish(false,TEXT("MarketLens"));
        Camera->GetCameraComponent()->SetFieldOfView(72.f);
        Camera->GetCameraComponent()->SetConstraintAspectRatio(false);
        O.Camera=Camera;
        PC->SetViewTarget(Camera);
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        Next();
        return;
    }
    const FValeState& S=State();
    if (O.Step<=6)
    {
        if (O.Elapsed<(O.Step==1 ? 2.4f : 1.17f)) return;
        if (!O.bCaptured)
        {
            const double Earshot=FVector::Dist(Person->GetPawnViewLocation(),ResidentAt(S.MarketSpeaker)+FVector(0,0,145));
            if (!O.Camera.IsValid() || PC->GetViewTarget()!=O.Camera.Get() || !Movement->IsMovingOnGround() ||
                Earshot<315. || Earshot>770. || S.MarketTurn!=O.Step-1 || S.MarketLine.IsEmpty() ||
                S.MarketLine!=Hint().ToString() || Nearby()!=INDEX_NONE)
            {
                UE_LOG(LogTemp,Display,TEXT("VALE_MARKET range %.1f ground %d nearby %d turn %d hint %s"),
                    Earshot,Movement->IsMovingOnGround(),Nearby(),S.MarketTurn,*Hint().ToString());
                return Finish(false,TEXT("MarketEarshot"));
            }
            const auto* Body=Walkers[S.MarketSpeaker].Mesh.Get();
            const auto Toward=(ResidentAt(S.MarketListener)-ResidentAt(S.MarketSpeaker)).GetSafeNormal2D();
            if (!Body || Body->GetRightVector().Dot(Toward)<.92)
                return Finish(false,TEXT("MarketFacing"));
            if (!CastChecked<UValeResidentMesh>(Body)->Gesturing()) return Finish(false,TEXT("MarketGesture"));
            if (O.Step==6)
            {
                const bool bOffered=CastChecked<UValeResidentMesh>(Walkers[0].Mesh.Get())->Offered();
                if (bOffered!=(O.Case==1)) return Finish(false,TEXT("MarketOffer"));
                UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketOffer PASS on ground %d"),bOffered);
            }
            UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketTurn%d PASS range %.1f cm"),O.Step,Earshot);
            Capture(FString::Printf(TEXT("Turn%d"),O.Step));
            return;
        }
        if (O.Elapsed<(O.Step==1 ? 2.93f : 1.7f)) return;
        if (!Life.ReviewMarket(O.Step)) return Finish(false,TEXT("MarketDecision"));
        if (O.Step==6 && O.Camera.IsValid())
        {
            const FVector Pose=Square->Foot+FVector(-479,-248,185);
            O.Camera->SetActorLocationAndRotation(Pose,(Square->Foot+FVector(-42,-247,107)-Pose).Rotation());
            if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        Next();
        return;
    }
    if (O.Step==7)
    {
        // Test the whole approach, including the first strides past the other trader.
        if (FVector::DistSquared2D(ResidentAt(0),ResidentAt(1))<FMath::Square(62.))
            return Finish(false,TEXT("MarketPassing"));
        if (O.Elapsed<(O.Case==1?3.72f:2.45f)) return;
        const FWalker& W=Walkers[Worker];
        if (!O.bCaptured)
        {
            if (W.Destination!=TEXT("Mill") || !W.bMoving ||
                FVector::Dist2D(ResidentAt(Worker),Square->Foot)<130.)
                return Finish(false,TEXT("MarketDeparture"));
            const auto* Carrier=CastChecked<UValeResidentMesh>(W.Mesh.Get());
            if (!Carrier->Steps() || (O.Case==1 && !Carrier->Holding()))
                return Finish(false,TEXT("MarketLoad"));
            if (O.Case==1)
            {
                if (!Carrier->Collected()) return Finish(false,TEXT("MarketPickup"));
                UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketPickup PASS"));
            }
            UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketLoad PASS carrier %d steps %d"),Worker,Carrier->Steps());
            Capture(TEXT("Departure"));
            return;
        }
        if (O.Elapsed>39.f) return Finish(false,TEXT("MarketJourney"));
        if (O.Case==1 && (Walkers[1].bMoving || Walkers[1].Node!=TEXT("Mill"))) return;
        if (W.bMoving || W.Node!=TEXT("Mill") || FVector::Dist2D(ResidentAt(Worker),Mill->Foot)>135.) return;
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketJourney PASS worker %d at mill after %.2f s"),Worker,O.Elapsed);
        if (!O.Camera.IsValid()) return Finish(false,TEXT("MarketLens"));
        const FVector Pose=Mill->Foot+FVector(-437,-186,184);
        O.Camera->SetActorLocationAndRotation(Pose,(Mill->Foot+FVector(41,135,105)-Pose).Rotation());
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        Next();
        return;
    }
    auto VisibleStores=[&](bool bAfter)
    {
        // Count actual components after the ordinary exchange update. Do not
        // force a refresh here. A stalled exchange must fail this check even
        // when the simulation has already committed the correct transaction.
        const int32 Grain=bAfter || O.Case==2 ? 4 : 5;
        const int32 Stock=(O.Case==2)!=bAfter ? 3 : 2;
        const int32 Flour=bAfter && O.Case==2 ? 7 : 6;
        bool bBlue=false;
        auto Count=[&](const TArray<TWeakObjectPtr<AActor>>& Loads,int32 Expected,bool bMill) -> int32
        {
            if (Loads.Num()!=6) return INDEX_NONE;
            int32 Total=0;
            for (int32 I=0;I<Loads.Num();++I)
            {
                const AActor* Prop=Loads[I].Get();
                if (!Prop) return INDEX_NONE;
                const auto* Mesh=Prop->FindComponentByClass<UStaticMeshComponent>();
                if (!Mesh || !Mesh->IsRegistered() || !Mesh->GetStaticMesh()) return INDEX_NONE;
                const bool bVisible=!Prop->IsHidden() && Mesh->ShouldRender();
                if (bMill && I==2)
                    bBlue=bVisible && Mesh->GetStaticMesh()->GetFName()==TEXT("SM_WF_SackSeed");
                if (bVisible!=(I<Expected)) return INDEX_NONE;
                Total+=int32(bVisible);
            }
            return Total;
        };
        const int32 FarmCount=Count(FarmLoads,Grain,false);
        const int32 MillCount=Count(MillLoads,Stock,true);
        const FString Line=FString::Printf(TEXT("Farm  %d     Mill  %d\nFlour  %d "),Grain,Stock,Flour);
        const bool bLedger=LastAccount.Contains(Line) && ValeLedger::Matches(Tally.Get(),S,LastAccount);
        const bool bGood=FarmCount==Grain && MillCount==Stock && bBlue==(Stock==3) && bLedger &&
            S.Grain==Grain && S.MillStock==Stock && S.Flour==Flour;
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketStores%s %s farm %d mill %d blue %d ledger %d"),
            bAfter?TEXT("After"):TEXT("Before"),bGood?TEXT("PASS"):TEXT("FAIL"),
            FarmCount,MillCount,bBlue,bLedger);
        return bGood;
    };
    if (O.Step==8)
    {
        if (O.Elapsed<.92f) return;
        if (!O.bCaptured)
        {
            if (!VisibleStores(false)) return Finish(false,TEXT("MarketInventory"));
            return Capture(TEXT("Arrival"));
        }
        if (O.Elapsed<1.53f) return;
        // Skip the waiting time only. Drive the last seconds of an ordinary
        // delivery with the same fractional clock and walking speed as play.
        if (!Life.ReviewMarket(7,7.4f) || !O.Camera.IsValid()) return Finish(false,TEXT("MarketApproach"));
        const FVector Pose=Mill->Foot+FVector(-185,144,157);
        O.Camera->SetActorLocationAndRotation(Pose,(Mill->Foot+FVector(67,308,95)-Pose).Rotation());
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        Next();
        return;
    }
    auto* WorkerBody=CastChecked<UValeResidentMesh>(Walkers[Worker].Mesh.Get());
    if (O.Step==9)
    {
        const float Lead=FMath::Max(0.f,7.4f-O.Elapsed);
        if (!Life.ReviewMarket(7,Lead)) return Finish(false,TEXT("MarketFulfilment"));
        if (!O.bCaptured && Lead<.95f)
        {
            if (!WorkerBody->AtSkid() || MillLoads.Num()!=6 || !MillLoads[2].IsValid())
                return Finish(false,TEXT("MarketSkid"));
            const FVector Offset=MillLoads[2]->GetActorLocation()-ResidentAt(Worker);
            if (FMath::Abs(Offset.X-92.)>3.1 || FMath::Abs(Offset.Y)>3.1 ||
                WorkerBody->GetRightVector().Dot(FVector::XAxisVector)<.97)
                return Finish(false,TEXT("MarketSkidPlacement"));
            UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketSkid PASS worker %d at %.1f cm"),Worker,Offset.Size2D());
            return Capture(TEXT("Handoff"));
        }
        if (Lead>0.f) return;
        Next();
        return;
    }
    if (O.Step==11)
    {
        // Follow the same carrier through the mill doorway. The visitor is
        // inside on foot, within earshot and clear of the working aisle.
        if (O.bCaptured)
        {
            if (O.Elapsed>.73f) Finish(true,TEXT("Market"));
            return;
        }
        if (O.Elapsed>18.f) return Finish(false,TEXT("MarketChuteArrival"));
        if (!WorkerBody->Pouring()) return;
        double Error=0., Angle=0.;
        const bool bHandled=WorkerBody->CheckPour(Error,Angle);
        const double Earshot=FVector::Dist(Person->GetPawnViewLocation(),ResidentAt(Worker)+FVector(0,0,145));
        if (!bHandled || !O.Camera.IsValid() || PC->GetViewTarget()!=O.Camera.Get() ||
            !Movement->IsMovingOnGround() || !WorkerBody->WasRecentlyRendered(.53f) ||
            Earshot>580. || S.MillStock!=2 || S.Grain!=4 || S.Flour!=7)
        {
            UE_LOG(LogTemp,Display,TEXT("VALE_CHUTE present %d grip %.2f angle %.1f earshot %.1f"),
                bHandled,Error,Angle,Earshot);
            return Finish(false,TEXT("MarketPour"));
        }
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK MarketPour PASS worker %d error %.2f cm tilt %.1f deg"),Worker,Error,Angle);
        Capture(TEXT("Chute"));
        O.Elapsed=0.f;
        return;
    }
    if (!O.bCaptured)
    {
        if (O.Elapsed<2.76f) return;
        if (!WorkerBody->HandledLoad()) return Finish(false,TEXT("MarketHandoff"));
        if (!VisibleStores(true)) return Finish(false,TEXT("MarketInventory"));
        UE_LOG(LogTemp,Display,TEXT("VALE_MARKET route %d grain %d stock %d flour %d result %s"),
            O.Case,S.Grain,S.MillStock,S.Flour,*S.LastEvent);
        Capture(TEXT("Fulfilled"));
        return;
    }
    if (O.Elapsed<=3.36f) return;
    if (O.Case==1) return Finish(true,TEXT("Market"));
    if (!O.Camera.IsValid()) return Finish(false,TEXT("MarketChuteLens"));
    // The fitted chute lies across the room, below the daylight windows.
    const FVector Eye=Mill->Foot+FVector(415.,-196.,188.);
    const FVector Aim=Mill->Foot+FVector(716.5,-134.8,142.);
    const FVector Stand=Mill->Foot+FVector(373.,-72.,153.);
    const FRotator Facing(0,(Aim-Stand).Rotation().Yaw,0);
    Movement->StopMovementImmediately();
    if (!Person->TeleportTo(Stand,Facing,false,false)) return Finish(false,TEXT("MarketDoor"));
    Movement->SetMovementMode(MOVE_Falling);
    PC->SetControlRotation(Facing);
    O.Camera->SetActorLocationAndRotation(Eye,(Aim-Eye).Rotation());
    if (auto* Lens=Cast<ACameraActor>(O.Camera.Get()))
        Lens->GetCameraComponent()->SetFieldOfView(61.f);
    if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    Next();
}
#endif
