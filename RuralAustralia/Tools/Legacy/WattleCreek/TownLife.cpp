#include "VillageDemo.h"
#include "WattleCreek.h"
#include "TownSound.h"
#include "AgentHeadquarters.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Engine/World.h"
#include "EngineUtils.h"

void AVillageDemo::Bell(const APawn* Player)
{
    if(!Player)return;
    for(TActorIterator<AVillageDemo> It(Player->GetWorld());It;++It)
        for(auto& Person:It->Traffic)if(Person.Courier.IsValid() &&
            FVector::DistSquared(Person.Courier->GetComponentLocation(),Player->GetActorLocation())<FMath::Square(850.))
        {
            Person.Chat=0;
            Person.Alert=2.2f;
        }
}

int32 AVillageDemo::Nearby(const APawn* Player) const
{
    const FVector P=Player->GetActorLocation();
    if(FVector::DistSquared2D(P,GetActorLocation())>FMath::Square(4000.))return INDEX_NONE;
    int32 Pick=INDEX_NONE;
    double Score=275;
    for(int32 I=0;I<Traffic.Num();++I)
    {
        const auto& T=Traffic[I];
        if(!T.Courier.IsValid())continue;
        const FVector To=T.Courier->GetComponentLocation()+FVector(0,0,112);
        const double Distance=FVector::Distance(To,P);
        if(Distance>275)continue;
        const double Cost=Distance-(T.Chat>0?135.:0.);
        if(Cost>=Score)continue;
        FCollisionQueryParams Trace(SCENE_QUERY_STAT(StreetTalk),false,Player);
        if(GetWorld()->LineTraceTestByChannel(Player->GetPawnViewLocation(),To,ECC_Visibility,Trace))continue;
        Score=Cost;
        Pick=I;
    }
    return Pick;
}

FString AVillageDemo::Hint(const APawn* Player,const AAgentHeadquarters* HQ)
{
    if(!Player || !HQ)return {};
    const int32 Target=Wattle::Target(HQ->Chapter);
    for(TActorIterator<AVillageDemo> It(Player->GetWorld());It;++It)
    {
        const int32 I=It->Inside(Player);
        if(I!=INDEX_NONE)
        {
            const int32 Index=I+int32(It->bEurope)*ServiceCount;
            const auto& Shop=It->Houses[I];
            const bool Here=Shop.Agent.IsValid() && Shop.Agent->IsVisible();
            const FString Title=FString(Wattle::Locals[Wattle::Couriers+Index])+TEXT("   /   ")+Wattle::Roles[I];
            if(Index==Target)return Title+TEXT("     E / X   Hand over ")+Wattle::Story[HQ->Chapter].Item;
            return Title+(Here?TEXT("     F / A   Message     E / X   Say goodbye"):TEXT("     E / X   Ring bell"));
        }
        const int32 J=It->Nearby(Player);
        if(J!=INDEX_NONE)
        {
            const auto& T=It->Traffic[J];
            const FString Who=FString(Wattle::Locals[T.Local])+TEXT("    /    ")+Wattle::Shops[It->bEurope][T.To];
            if(T.Chat>0 && HQ->Chapter<0)return Who+TEXT("     E / X   Take flood photograph     F / A   Message");
            return Who+(T.Chat>0?TEXT("     E / X   Say goodbye     F / A   Message"):TEXT("     E / X   Greet     F / A   Message"));
        }
    }
    if(Target!=INDEX_NONE)
    {
        FVector Entry,Roof;
        FRotator Facing;
        FString Shop;
        if(ServicePose(Player->GetWorld(),Target+FirstUS,Entry,Facing,Roof,Shop))
            return FString::Printf(TEXT("%s    /    %s   ·   %s    /    %.0f m    M   Map"),
                Wattle::Story[HQ->Chapter].Item,Wattle::District[Target/ServiceCount],*Shop,
                FVector::Dist2D(Player->GetActorLocation(),Entry)/100.);
    }
    if(HQ->Chapter<0 && Player->GetWorld()->GetTimeSeconds()<20 &&
       Player->GetActorLocation().SizeSquared2D()<FMath::Square(18500.))
        return TEXT("Wattle Creek     /     2   Redgum Yard     3   Bell Street     /     E or X   Greet a courier");
    return {};
}

bool AVillageDemo::Interact(APlayerController* PC,AAgentHeadquarters* HQ)
{
    if(!PC || !PC->GetPawn() || !HQ)return false;
    for(TActorIterator<AVillageDemo> It(PC->GetWorld());It;++It)
    {
        const int32 I=It->Inside(PC->GetPawn());
        if(I!=INDEX_NONE)
        {
            const int32 Index=I+int32(It->bEurope)*ServiceCount;
            if(Index!=Wattle::Target(HQ->Chapter))
            {
                if(!It->Houses[I].Agent.IsValid() || !It->Houses[I].Agent->IsVisible())
                    TownSound::Play(*It,It->GetActorTransform().TransformPosition(It->Houses[I].Door+FVector(0,0,180)),TownSound::ECue::Counter);
                return ToggleAgent(PC);
            }
            It->Houses[I].Diagnostic=false;
            It->Attend(I);
            HQ->Speaker=It->Houses[I].Agent;
            HQ->SpeakingUntil=PC->GetWorld()->GetTimeSeconds()+5.5;
            const int32 Local=Wattle::Couriers+Index;
            HQ->Meet(Local,FString(Wattle::District[It->bEurope])+TEXT("   /   ")+Wattle::Shops[It->bEurope][I]);
            const auto& Letter=Wattle::Story[HQ->Chapter++];
            HQ->Notify(FString(Wattle::Locals[Local])+TEXT("    “")+Letter.Reply+TEXT("”"),6.f);
            HQ->Remember();
            TownSound::Play(*It,It->GetActorTransform().TransformPosition(It->Houses[I].Door+FVector(0,0,170)),
                HQ->Chapter==UE_ARRAY_COUNT(Wattle::Story)?TownSound::ECue::Done:TownSound::ECue::Letter);
            for(TActorIterator<AVillageDemo> Other(PC->GetWorld());Other;++Other)
                for(auto& House:Other->Houses)House.Dirty=true;
            return true;
        }
        const int32 J=It->Nearby(PC->GetPawn());
        if(J==INDEX_NONE)continue;
        auto& T=It->Traffic[J];
        if(T.Chat>0)
        {
            if(HQ->Chapter<0)
            {
                HQ->Chapter=0;
                HQ->Sender=T.Local;
                TownSound::Play(*It,T.Courier->GetComponentLocation()+FVector(0,0,110),TownSound::ECue::Letter);
                HQ->Notify(TEXT("The flood edition    /    Take the photograph to the library on Bell Street."),4.f);
                HQ->Remember();
            }
            T.Chat=0;
            HQ->SpeakingUntil=0;
            return true;
        }
        T.Chat=15;
        HQ->Speaker=T.Courier;
        HQ->SpeakingUntil=PC->GetWorld()->GetTimeSeconds()+8.;
        const auto Agent=HQ->Find(HQ->Meet(T.Local,FString(Wattle::District[It->bEurope])+TEXT("   /   Courier")));
        const TCHAR* Hello=Agent->Encounters>1?TEXT("Good to see you again."):TEXT("G'day.");
        FString Line;
        if(HQ->Chapter<0)Line=TEXT("Can you take this photo to the library? The date looks wrong.");
        else if(HQ->Chapter==UE_ARRAY_COUNT(Wattle::Story))
            Line=T.Local==HQ->Sender?TEXT("I bought three copies. That's my nan in the photograph."):TEXT("Did you see the riders on the front page?");
        else Line=FString::Printf(TEXT("I'm on my way to %s. Your next stop is %s."),Wattle::Shops[It->bEurope][T.To],
            Wattle::Shops[Wattle::Story[HQ->Chapter].Street][Wattle::Story[HQ->Chapter].Shop]);
        HQ->Notify(Agent->Person()+TEXT("    “")+Hello+TEXT(" ")+Line+TEXT("”"),3.f);
        return true;
    }
    return false;
}

int32 AVillageDemo::Talk(APlayerController* PC,AAgentHeadquarters* HQ)
{
    if(!PC || !PC->GetPawn() || !HQ)return 0;
    for(TActorIterator<AVillageDemo> It(PC->GetWorld());It;++It)
    {
        const int32 I=It->Inside(PC->GetPawn());
        const FString Street=FString(Wattle::District[It->bEurope])+TEXT("   /   ");
        if(I!=INDEX_NONE)
        {
            auto& H=It->Houses[I];
            if(!H.Agent.IsValid() || !H.Agent->IsVisible())return 0;
            H.Diagnostic=H.Dirty=true;
            It->UpdateBoards();
            return HQ->Meet(Wattle::Couriers+I+ServiceCount*int32(It->bEurope),Street+Wattle::Shops[It->bEurope][I]);
        }
        const int32 J=It->Nearby(PC->GetPawn());
        if(J==INDEX_NONE)continue;
        auto& T=It->Traffic[J];
        if(T.Chat>0)
            for(const auto& A:HQ->Roster())if(A->Resident==T.Local)return A->Id;
        T.Chat=8;
        return HQ->Meet(T.Local,Street+TEXT("Courier"));
    }
    return 0;
}

bool AVillageDemo::VisitResident(APlayerController* PC,int32 Resident)
{
    // Arrive on safe pavement at the next stop. Never teleport into a pedestrian.
    const int32 Street=Wattle::Street(Resident);
    for(TActorIterator<AVillageDemo> It(PC->GetWorld());It;++It)
    {
        if(int32(It->bEurope)!=Street)continue;
        if(Resident>=Wattle::Couriers)
        {
            const int32 I=(Resident-Wattle::Couriers)%ServiceCount;
            It->Attend(I);
            return Travel(PC,FirstUS+Resident-Wattle::Couriers);
        }
        for(const auto& T:It->Traffic)if(T.Local==Resident)
            return Travel(PC,FirstUS+Street*ServiceCount+T.To);
    }
    return false;
}

FString AVillageDemo::Situation(UWorld* World,int32 Resident)
{
    const int32 Street=Wattle::Street(Resident);
    for(TActorIterator<AVillageDemo> It(World);It;++It)
    {
        if(int32(It->bEurope)!=Street)continue;
        if(Resident>=Wattle::Couriers)
        {
            const int32 I=(Resident-Wattle::Couriers)%ServiceCount;
            const auto& House=It->Houses[I];
            return FString::Printf(TEXT("Your shop is %s. Simulated service %s / %s. Deliveries in %d, out %d."),
                Wattle::Shops[Street][I],*It->Region,*House.Name,House.Received,House.Sent);
        }
        for(const auto& T:It->Traffic)if(T.Local==Resident)
        {
            FString State=FString::Printf(TEXT("Taking mail from %s to %s. You have completed %d deliveries this shift. "),
                Wattle::Shops[Street][T.From],Wattle::Shops[Street][T.To],T.Runs);
            State+=TEXT("Only if the player asks you to choose a delivery, end your answer with a single line STOP n where n is one shop number. ");
            for(int32 I=0;I<It->Houses.Num();++I)if(I!=T.To)
                State+=FString::Printf(TEXT("%d %s waiting %.0fs. "),I,Wattle::Shops[Street][I],
                    World->GetTimeSeconds()-It->Houses[I].DeliveredAt);
            return State;
        }
    }
    return {};
}

int32 AVillageDemo::ParseStop(const FString& Reply)
{
    // Regular courier orders are a single bounded shop index.
    const FString Last=Reply.TrimStartAndEnd().Right(7);
    for(int32 I=0;I<ServiceCount;++I)
    {
        const FString Code=FString::Printf(TEXT("STOP %d"),I);
        if(Last==Code || Last==TEXT("\n")+Code)return I;
    }
    return INDEX_NONE;
}
