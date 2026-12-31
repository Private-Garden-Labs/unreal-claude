#include "ValeHearths.h"
#include "ValeWorld.h"

#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"

namespace
{
// Positions are metres in the survey of basin.py. Everything else is in the
// home's own frame, taken from the kit mesh that stands there.
struct FPlan
{
    const TCHAR* Name;
    const TCHAR* Kit;
    FVector2D At;
    FVector2D Half;       // room, metres
    int32 Person;
    float Dusk;           // sun height at which this household wants a lamp
    float Supper;         // hours either side of the shared meal times
    FVector Flue;         // chimney pot for a home without its own plume
    FVector Lantern;      // working light for an open building
    bool bOpen;
};

const FPlan Plans[]={
    {TEXT("Greenbank"),TEXT("SM_WF_Farm_Interior"),{-17.,-48.},{3.8,5.2},0,6.6f,-.2f,{0,0,0},{0,0,0},false},
    {TEXT("Millers Row"),TEXT("SM_WF_Cottage_Interior"),{65.,27.},{3.2,4.2},1,5.4f,.15f,{2.428,0.,8.257},{0,0,0},false},
    {TEXT("Toll House"),TEXT("SM_WF_Keeper_Interior"),{28.,25.},{3.4,3.8},2,3.1f,.25f,{0,0,0},{0,0,0},false},
    {TEXT("Shepherds Rest"),TEXT("SM_WF_Shepherd_Interior"),{292.,-24.},{3.2,4.2},3,7.8f,-.1f,{0,0,0},{0,0,0},false},
    {TEXT("Reed House"),TEXT("SM_WF_Cabin_Interior"),{-160.,-71.},{3.2,4.2},4,9.f,-.3f,{2.604,0.,7.847},{0,0,0},false},
    {TEXT("Corn Exchange"),TEXT("SM_WF_Exchange"),{47.,31.},{1.98,3.69},5,4.2f,0.f,{0,0,0},{-1.2,-3.05,1.95},true},
    {TEXT("Salt Loft"),TEXT("SM_WF_Salt_Shed"),{58.,39.},{1.95,2.57},6,7.2f,0.f,{0,0,0},{-.55,-1.2,2.15},true},
};

constexpr float FadeSeconds=.5f, FadeStep=1.f/30.f;
constexpr float Embers=80.f;      // real seconds, a little under half a village hour
constexpr float Kindle=26.f, Dwindle=38.f;
// The plume bends in world units, so a very small one would shear away.
constexpr float Wisp=.3f;

float Soften(float V)
{
    const float T=FMath::Clamp(V,0.f,1.f);
    return T*T*(3.f-2.f*T);
}

bool Within(const FTransform& Site,const FVector& Point,const FVector2D& Half,double Margin)
{
    const FVector Local=Site.InverseTransformPositionNoScale(Point);
    return FMath::Abs(Local.X)<=Half.X*100.+Margin && FMath::Abs(Local.Y)<=Half.Y*100.+Margin &&
        Local.Z>-150. && Local.Z<450.;
}
}

void FValeHearths::Start(AValeWorld& InWorld,TArray<TWeakObjectPtr<UPointLightComponent>>& Lamps)
{
    World=&InWorld;
    Shared=&Lamps;
    Survey();
    bClaimed=Claim(Lamps);
    int32 Lights=0,Stacks=0;
    for (const FHome& Home:Homes)
    {
        Lights+=Home.Lamps.Num();
        Stacks+=Home.Smoke.IsValid();
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_HEARTHS homes %d lamps %d smokes %d%s"),Homes.Num(),Lights,Stacks,
        bClaimed?TEXT(""):TEXT(" on the sun, no neighbours"));
}

void FValeHearths::Survey()
{
    Homes.Reset();
    UStaticMeshComponent* Kits[UE_ARRAY_COUNT(Plans)]={};
    double Near[UE_ARRAY_COUNT(Plans)];
    for (double& D:Near) D=FMath::Square(400.);
    TArray<UStaticMeshComponent*,TInlineAllocator<8>> Stacks;
    for (TActorIterator<AActor> It(World->GetWorld()); It; ++It)
    {
        if (!It->ActorHasTag(TEXT("Vale.Generated.Hamlet"))) continue;
        auto* Kit=Cast<UStaticMeshComponent>(It->GetRootComponent());
        if (!Kit || !Kit->GetStaticMesh()) continue;
        const FName Mesh=Kit->GetStaticMesh()->GetFName();
        if (Mesh==TEXT("SM_WF_SmokeStack")) { Stacks.Add(Kit); continue; }
        for (int32 I=0; I<UE_ARRAY_COUNT(Plans); ++I)
        {
            if (Mesh!=Plans[I].Kit) continue;
            const double D=FVector2D::DistSquared(FVector2D(Kit->GetComponentLocation()),Plans[I].At*100.);
            if (D<Near[I]) { Near[I]=D; Kits[I]=Kit; }
        }
    }
    for (int32 I=0; I<UE_ARRAY_COUNT(Plans); ++I)
    {
        if (!Kits[I]) continue;
        FHome& Home=Homes.AddDefaulted_GetRef();
        Home.Plan=I;
        Home.Site=FTransform(Kits[I]->GetComponentQuat(),Kits[I]->GetComponentLocation());
        for (auto* Stack:Stacks)
            if (FVector::DistSquared2D(Stack->GetComponentLocation(),Home.Site.GetLocation())<FMath::Square(350.))
                Home.Smoke=Stack;
    }
}

bool FValeHearths::Claim(TArray<TWeakObjectPtr<UPointLightComponent>>& Lamps)
{
    // The review modes with fixed staging keep the valley empty. Their
    // windows and smoke then stay exactly as authored.
    const bool bLived=World->Neighbours().Num()>0;
    UStaticMesh* Plume=nullptr;
    UMaterialInterface* Haze=nullptr;
    float Draw=22000.f;
    for (const FHome& Home:Homes)
        if (auto* Stack=Home.Smoke.Get())
        {
            Plume=Stack->GetStaticMesh();
            Haze=Stack->GetMaterial(0);
            Draw=Stack->LDMaxDrawDistance;
            break;
        }
    for (FHome& Home:Homes)
    {
        const FPlan& Plan=Plans[Home.Plan];
        Home.Lamps.Reset();
        for (int32 I=Lamps.Num()-1; I>=0; --I)
        {
            auto* Light=Lamps[I].Get();
            if (!Light || !Within(Home.Site,Light->GetComponentLocation(),Plan.Half,30.)) continue;
            Home.Lamps.Add({Light,Light->Intensity});
            if (bLived) Lamps.RemoveAt(I);
        }
        if (!bLived) continue;
        if (Home.Lamps.IsEmpty() && !Plan.Lantern.IsZero())
        {
            auto* Light=NewObject<UPointLightComponent>(World);
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetIntensityUnits(ELightUnits::Lumens);
            Light->SetIntensity(0.f);
            Light->SetAttenuationRadius(345.f);
            Light->SetLightColor(FLinearColor(1.f,.51f,.218f));
            Light->SetCastShadows(false);
            Light->SetVolumetricScatteringIntensity(0.f);
            Light->MaxDrawDistance=6500.f;
            Light->MaxDistanceFadeRange=1500.f;
            Light->SetVisibility(false);
            Light->SetWorldLocation(Home.Site.TransformPositionNoScale(Plan.Lantern*100.));
            Light->RegisterComponent();
            Home.Lamps.Add({Light,235.f});
        }
        if (auto* Stack=Home.Smoke.Get())
        {
            Home.Plume=Stack->GetRelativeScale3D();
            Stack->SetMobility(EComponentMobility::Movable);
        }
        else if (Plume && !Plan.Flue.IsZero())
        {
            auto* Added=NewObject<UStaticMeshComponent>(World);
            Added->SetMobility(EComponentMobility::Movable);
            Added->SetStaticMesh(Plume);
            Added->SetMaterial(0,Haze);
            Added->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Added->SetGenerateOverlapEvents(false);
            Added->SetCanEverAffectNavigation(false);
            Added->SetCastShadow(false);
            Added->SetCullDistance(Draw>0.f?Draw:22000.f);
            Added->SetVisibility(false);
            Added->SetWorldLocationAndRotation(Home.Site.TransformPositionNoScale(Plan.Flue*100.),Home.Site.GetRotation());
            Added->RegisterComponent();
            Home.Smoke=Added;
        }
    }
    return bLived;
}

void FValeHearths::Presence(const FHome& Home,bool& bIn,bool& bAsleep) const
{
    const FPlan& Plan=Plans[Home.Plan];
    bIn=bAsleep=false;
    if (Plan.Person<FValeVillage::FirstPerson)
    {
        if (!World->State().People.IsValidIndex(Plan.Person)) return;
        // The porch is outside. A room is not lit until the door has closed.
        bIn=Within(Home.Site,World->ResidentAt(Plan.Person),Plan.Half,0.);
        bAsleep=World->State().People[Plan.Person].Work==EValeWork::Sleep;
        return;
    }
    const int32 Local=Plan.Person-FValeVillage::FirstPerson;
    const FValeVillage& Village=World->Neighbours();
    if (Local>=Village.Num()) return;
    const FValeNeighbour& Who=Village.At(Local);
    if (!Who.bPresent) return;
    bAsleep=Who.bAsleep;
    bIn=Within(Home.Site,Who.Foot,Plan.Half,Plan.bOpen?120.:0.) ||
        (Who.bIndoors && FVector::DistSquared2D(Who.Foot,Home.Site.GetLocation())<FMath::Square(900.));
}

void FValeHearths::Update(float Seconds,float Altitude)
{
    if (!World || Homes.IsEmpty()) return;
    if (!bClaimed)
    {
        if (!Shared || World->Neighbours().Num()==0) return;
        bClaimed=Claim(*Shared);
        if (!bClaimed) return;
    }
    const FValeState& State=World->State();
    bool bFading=false;
    for (FHome& Home:Homes)
    {
        const FPlan& Plan=Plans[Home.Plan];
        bool bIn=false,bAsleep=false;
        Presence(Home,bIn,bAsleep);
        // Rain darkens a room early. The gap between on and off stops a lamp
        // from hunting while the sun sits on the threshold.
        const float Dusk=Plan.Dusk+3.f*State.Rain+(Home.bLit?.7f:0.f);
        const bool bDark=Altitude<Dusk;
        const bool bWant=bIn && !bAsleep && bDark;
        if (bWant==Home.bLit) Home.Change=0.f;
        else
        {
            Home.Change+=Seconds;
            const float Pause=bWant ? 1.1f+.23f*Home.Plan : bIn && bAsleep ? 7.f+.6f*Home.Plan : bDark ? 3.4f : 1.f;
            if (Home.Change>=Pause || !bSettled)
            {
                Home.bLit=bWant;
                Home.Change=0.f;
#if !UE_BUILD_SHIPPING
                UE_LOG(LogTemp,Display,TEXT("VALE_HEARTH %s light %s hour %.2f %s"),Plan.Name,
                    bWant?TEXT("on"):TEXT("off"),State.Hour,!bIn?TEXT("empty"):bAsleep?TEXT("asleep"):TEXT("awake"));
#endif
            }
        }
        if (!bSettled)
        {
            Home.Level=Home.bLit?1.f:0.f;
            Show(Home);
        }
        bFading|=Home.Level!=(Home.bLit?1.f:0.f);

        if (!Home.Smoke.IsValid()) continue;
        const float Clock=State.Hour-Plan.Supper;
        const bool bMeal=!bAsleep && ((Clock>5.75f && Clock<7.4f) || (Clock>17.6f && Clock<20.2f));
        const bool bFed=bMeal || (bIn && !bAsleep);
        Home.Ember=bFed?Embers:FMath::Max(0.f,Home.Ember-Seconds);
        const bool bBurning=bFed || (Home.Ember>0.f && bSettled);
        const float Before=Home.Fire;
        Home.Fire=!bSettled ? (bBurning?1.f:0.f) :
            FMath::FInterpConstantTo(Home.Fire,bBurning?1.f:0.f,Seconds,1.f/(bBurning?Kindle:Dwindle));
        if (Home.bSmoking!=bBurning)
        {
            Home.bSmoking=bBurning;
#if !UE_BUILD_SHIPPING
            UE_LOG(LogTemp,Display,TEXT("VALE_HEARTH %s smoke %s hour %.2f"),Plan.Name,
                bBurning?TEXT("rising"):TEXT("dying"),State.Hour);
#endif
        }
        if (!bSettled || Home.Fire!=Before) Puff(Home);
    }
    bSettled=true;
    if (bFading && !World->GetWorldTimerManager().IsTimerActive(Fader))
        World->GetWorldTimerManager().SetTimer(Fader,FTimerDelegate::CreateWeakLambda(World,[this]{Fade();}),FadeStep,true);
}

void FValeHearths::Fade()
{
    bool bMore=false;
    for (FHome& Home:Homes)
    {
        const float Target=Home.bLit?1.f:0.f;
        if (Home.Level==Target) continue;
        Home.Level=FMath::FInterpConstantTo(Home.Level,Target,FadeStep,1.f/FadeSeconds);
        Show(Home);
        bMore|=Home.Level!=Target;
    }
    if (!bMore && World) World->GetWorldTimerManager().ClearTimer(Fader);
}

void FValeHearths::Show(FHome& Home) const
{
    for (const FLamp& Lamp:Home.Lamps)
        if (auto* Light=Lamp.Light.Get())
        {
            Light->SetIntensity(Lamp.Full*Soften(Home.Level));
            Light->SetVisibility(Home.Level>0.f);
        }
}

void FValeHearths::Puff(FHome& Home) const
{
    auto* Plume=Home.Smoke.Get();
    if (!Plume) return;
    if (Home.Fire>0.f) Plume->SetRelativeScale3D(Home.Plume*FMath::Lerp(Wisp,1.f,Soften(Home.Fire)));
    Plume->SetVisibility(Home.Fire>0.f);
}

void FValeHearths::Stop()
{
    if (World) World->GetWorldTimerManager().ClearTimer(Fader);
    Homes.Reset();
    Shared=nullptr;
    World=nullptr;
    bClaimed=bSettled=false;
}
