#include "VillageDemo.h"
#include "StreetTrees.h"
#include "Algo/Reverse.h"
#include "AgentHeadquarters.h"
#include "WattleCreek.h"
#include "TownSound.h"
#include "WorkspaceMeshes.h"
#include "Engine/StaticMeshActor.h"
#include "LandscapeProxy.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimNotifies/AnimNotify.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/StaticMesh.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

DEFINE_LOG_CATEGORY_STATIC(LogVillage,Log,All);
namespace Village
{
    // Match the post office author's right / inward / up axes.
    static FVector At(double X,double Y,double Z=0) { return {-Y,-X,Z}; }
    static const FColor Cream(255,239,197);
    static const FColor Mint(160,239,202);
    constexpr float StepRadius=600.f;
}

AVillageDemo::AVillageDemo()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Region")));
    PrimaryActorTick.bCanEverTick=true;
    SetActorEnableCollision(true);
}

void AVillageDemo::Start(UWorld* World)
{
    int32 Count=0;
    for(TActorIterator<ATargetPoint> It(World);It;++It)
    {
        // Landscape grass is generated at runtime, independently of placed foliage.
        if(It->ActorHasTag(TEXT("Catchment8")))
            ALandscapeProxy::AddExclusionBox(*It,FBox(FVector(-51100,28300,-1600),FVector(51100,51100,230)));
        if(It->ActorHasTag(TEXT("Catchment5")))
            ALandscapeProxy::AddExclusionBox(*It,FBox(FVector(-33300,-40500,2350),FVector(-13000,-16600,15500)));
        const bool Europe=It->ActorHasTag(TEXT("VillageEU"));
        if(!Europe && !It->ActorHasTag(TEXT("VillageUS"))) continue;
        const FVector Center=It->GetActorLocation()+FVector(0,Europe?300:-300,0);
        const FVector Extent(1920,3010,500);
        ALandscapeProxy::AddExclusionBox(*It,FBox(Center-Extent,Center+Extent));
        auto* VillageActor=World->SpawnActor<AVillageDemo>(It->GetActorLocation(),It->GetActorRotation());
        VillageActor->Setup(Europe);
        ++Count;
    }
    if(Count!=2) UE_LOG(LogVillage,Error,TEXT("Expected two village markers, found %d"),Count);
}

UTextRenderComponent* AVillageDemo::Label(FVector P,float Yaw,float Size,const FString& Line,FColor Ink)
{
    auto* Item=NewObject<UTextRenderComponent>(this);
    Item->SetupAttachment(GetRootComponent());
    Item->SetRelativeLocationAndRotation(P,FRotator(0,Yaw,0));
    Item->SetHorizontalAlignment(EHTA_Center);
    Item->SetVerticalAlignment(EVRTA_TextCenter);
    Item->SetWorldSize(Size);
    Item->SetTextRenderColor(Ink);
    Item->SetText(FText::FromString(Line));
    Item->SetCastShadow(false);
    Item->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Item->SetCullDistance(7800);
    Item->RegisterComponent();
    return Item;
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

USkeletalMeshComponent* AVillageDemo::Character(bool Echo,bool Walking,int32 Local)
{
    const TCHAR* MeshPath=Echo ? TEXT("/Game/Characters/Echo/Meshes/SKM_Echo.SKM_Echo") :
        TEXT("/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero.SKM_TwinBlast_ActionHero");
    const TCHAR* Motion=Walking ?
        (Echo ? TEXT("/Game/PostOffice/Courier_Echo.Courier_Echo") : TEXT("/Game/PostOffice/Courier_TwinBlast_Loop.Courier_TwinBlast_Loop")) :
        (Echo?TEXT("/Game/PostOffice/PO_Idle.PO_Idle"):TEXT("/Game/PostOffice/Session_Idle_TwinBlast.Session_Idle_TwinBlast"));
    auto* Mesh=LoadObject<USkeletalMesh>(nullptr,MeshPath);
    auto* Sequence=LoadObject<UAnimSequence>(nullptr,Motion);
    if(!Mesh || !Sequence)
    {
        UE_LOG(LogVillage,Error,TEXT("Missing courier asset %s / %s"),MeshPath,Motion);
        return nullptr;
    }
    auto* Model=NewObject<USkeletalMeshComponent>(this);
    Model->SetupAttachment(GetRootComponent());
    Model->SetSkeletalMeshAsset(Mesh);
    Model->SetDisablePostProcessBlueprint(true);
    Model->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Model->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPose;
    // The sample's walk notifies fall back to PlaySound2D on meshes without
    // the player foley component. Route courier contacts through Step instead.
    Model->bSuppressNotifyEventDispatch=Walking;
    Model->SetCullDistance(7300);
    Model->RegisterComponent();
    DressLocal(Model,Local);
    if(!Walking)Model->SetRelativeScale3D(FVector(.96+.012*(Local%7)));
    Model->PlayAnimation(Sequence,true);
    if(!Walking)Model->SetPosition(Sequence->GetPlayLength()*FMath::Frac(.618f*Local),false);
    if(!Echo)
    {
        // The raw character includes detached prop bones at the origin.
        // Suppress them on the courier instance only.
        for(FName Extra : {FName("weapon_l"),FName("weapon_r"),FName("ult_root"),
                           FName("ult_weapon_l"),FName("ult_weapon_r"),FName("grenade")})
            if(Model->GetBoneIndex(Extra)!=INDEX_NONE)Model->HideBoneByName(Extra,PBO_None);
    }
    if(Walking)
    {
        const FName Spine(TEXT("spine_04"));
        const FReferenceSkeleton& Ref=Mesh->GetRefSkeleton();
        const int32 Index=Ref.FindBoneIndex(Spine);
        if(Index!=INDEX_NONE)
        {
            FTransform Rest=FTransform::Identity;
            for(int32 I=Index; I!=INDEX_NONE; I=Ref.GetParentIndex(I))
                Rest*=Ref.GetRefBonePose()[I];
            const FVector Offset(0,Echo ? -17.5:-21.,Rest.GetTranslation().Z-5);
            auto* Pack=NewObject<UStaticMeshComponent>(this);
            Pack->SetupAttachment(Model,Spine);
            Pack->SetRelativeTransform(FTransform(FRotator(0,-90,0),Offset).GetRelativeTransform(Rest));
            Pack->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/PostOffice/SM_Courier_flat.SM_Courier_flat")));
            Pack->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Pack->SetCullDistance(5900);
            Pack->RegisterComponent();
        }
    }
    if(Echo)
    {
        auto* Hair=NewObject<USkeletalMeshComponent>(this);
        Hair->SetupAttachment(Model);
        Hair->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Characters/Echo/Meshes/SKM_Echo_Hair.SKM_Echo_Hair")));
        Hair->SetDisablePostProcessBlueprint(true);
        Hair->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Hair->SetCullDistance(7300);
        Hair->RegisterComponent();
        DressLocal(Hair,Local);
        Hair->SetLeaderPoseComponent(Model);
    }
    return Model;
}

void AVillageDemo::Setup(bool bEU)
{
    using namespace Village;
    bEurope=bEU;
    CourierStep=LoadObject<USoundBase>(nullptr,TEXT("/Game/Audio/Foley/MetaSounds/Presets/MSS_FoleySound_Walk.MSS_FoleySound_Walk"));
    StepRange=NewObject<USoundAttenuation>(this);
    auto& Falloff=StepRange->Attenuation;
    Falloff.bSpatialize=true;
    Falloff.bAttenuate=true;
    Falloff.AttenuationShapeExtents=FVector(120,0,0);
    Falloff.FalloffDistance=StepRadius-Falloff.AttenuationShapeExtents.X;
    StreetTrees::Plant(this,bEU);
    for(TActorIterator<AAgentHeadquarters> It(GetWorld());It;++It){Office=*It;break;}
    Region=bEU ? TEXT("EU") : TEXT("US");
    const FString Town=FString(Wattle::District[bEU]).ToUpper();
    Label(At(0,-2536,572),0,48,Town,Cream);
    Label(At(0,-2463,572),180,32,TEXT("WATTLE CREEK EXCHANGE"),Cream);
    if(bEurope) Label(At(0,2091,644),0,43,Town,Cream);
    else Label(At(-1027,2318,1217),0,44,Town,Cream);
    using namespace RegionServices;
    const auto* Group=bEU?TEXT("RoutingEU"):TEXT("RoutingUS");
    for(const TCHAR* Material:{TEXT("wood_floor_worn"),TEXT("large_sandstone_blocks"),TEXT("rough_wood"),TEXT("flat"),TEXT("corrugated_iron")})
        WorkspaceMeshes::Section(this,Group,Material);
    WorkspaceMeshes::Light(this,At(-992,-2408,263),820,527,true);
    for(TActorIterator<AStaticMeshActor> It(GetWorld());It;++It)
    {
        const FVector P=GetActorTransform().InverseTransformPosition(It->GetActorLocation());
        if(P.X<2130 || P.X>2790 || P.Y<494 || P.Y>1370)continue;
        auto* Mesh=It->GetStaticMeshComponent();
        if(Mesh && Mesh->GetStaticMesh() && Mesh->GetStaticMesh()->GetName().Contains(TEXT("GrassTree")))
            Mesh->SetVisibility(false);
    }
    for(int32 I=0;I<Count;++I)
    {
        FHouse& House=Houses.AddDefaulted_GetRef();
        const int32 Side=I==Database ? 0 : (I==Balancer || I%2 ? -1 : 1);
        House.Door=I==Balancer?At(-565,-2340):I==Database?At(0,2170):At(Side*1030,((I-1)/2-1)*1240);
        House.Inward=Side==0 ? At(0,1) : At(Side,0);
        const FVector Right=FVector::CrossProduct(FVector::UpVector,House.Inward);
        if(I==Database)
        {
            // Light the reading tables and the rows of books behind them.
            for(double X:{-266.,266.})
                for(double Y:{332.,483.})
                    WorkspaceMeshes::Light(this,House.Door+At(X,Y,184),132,275);
            if(bEU)WorkspaceMeshes::Light(this,House.Door+At(0,-370,642),720,741,true);
        }
        else if(I!=Balancer)
        {
            // Local pools of warm light on the machinery and shop counters.
            for(int32 S:{-1,1})
                WorkspaceMeshes::Light(this,House.Door+House.Inward*384.+Right*(S*246.)+FVector(0,0,245),319,332);
        }
        if(I!=Balancer)
        {
            for(int32 S:{-1,1})
                WorkspaceMeshes::Light(this,House.Door-House.Inward*112.+Right*(S*151.)+FVector(0,0,221),48,243);
        }
        auto Wall=[&](float Depth,float Height,float Size,const FString& Caption,FColor Ink)
        {
            const bool Entry=I==Balancer;
            const FVector Shift=Entry?At(0,-110):FVector::ZeroVector;
            return Label(House.Door+House.Inward*Depth+Shift+FVector(0,0,Height),Side*90.f,Entry?Size*.85f:Size,Caption,Ink);
        };
        House.Name=Nodes[I].Name;
        House.Street=Wall(I==Balancer?-84:bEurope?-71:-286,I==Balancer?342:330,I==Balancer?32:43,Wattle::Shops[bEU][I],Cream);
        House.Interior=Wall(724,271,33,FString::Printf(TEXT("%s-%02d   /   %s"),*Region,I,Nodes[I].Name),Cream);
        House.Tier=Wall(724,228,22,Nodes[I].Tier,Mint);
        const auto Links=Dependencies(I);
        House.Links=Wall(724,199,17,Links.IsEmpty()?TEXT("PERSISTENCE"):FString(TEXT("TO    "))+Links,Cream);
        House.Counter=Wall(724,162,24,TEXT(""),Cream);
        House.Report=Wall(724,126,22,TEXT(""),Mint);
        House.Prompt=Wall(724,80,26,TEXT("E    /    Call diagnostic agent"),Cream);
    }
    for(int32 J=0;J<UE_ARRAY_COUNT(Routes);++J) Dispatch(Routes[J].From,Routes[J].To,J);
    UpdateBoards();
    UE_LOG(LogVillage,Display,TEXT("%s ready with %d houses and %d routes"),*Region,Houses.Num(),Traffic.Num());
}

void AVillageDemo::Dispatch(int32 From,int32 To,int32 Ordinal)
{
    using namespace Village;
    const bool Echo=(Ordinal+(bEurope?1:0))%2==0;
    auto* Model=Character(Echo,true,Ordinal+(bEurope?Wattle::RoutesPerStreet:0));
    if(!Model)return;
    FRequest& Trip=Traffic.AddDefaulted_GetRef();
    Trip.From=From;
    Trip.To=To;
    Houses[From].Sent++;
    Houses[From].LastPeer=To;
    Trip.Courier=Model;
    Trip.Local=Ordinal+(bEurope?Wattle::RoutesPerStreet:0);
    Trip.Walk=Cast<UAnimSequence>(Model->GetSingleNodeInstance()->GetCurrentAsset());
    Trip.Rest=LoadObject<UAnimSequence>(nullptr,Echo?TEXT("/Game/PostOffice/PO_Idle.PO_Idle"):
        TEXT("/Game/PostOffice/Session_Idle_TwinBlast.Session_Idle_TwinBlast"));
    Motions.AddUnique(Trip.Walk.Get());
    Motions.AddUnique(Trip.Rest.Get());
    Trip.Speed=145.f+((Ordinal*11)%40);
    Plan(Trip);
    Model->bEnableUpdateRateOptimizations=false;
    Model->AddTickPrerequisiteActor(this);
    Model->SetPlayRate(Trip.Speed/(Echo?165.36f:173.f));
    Model->SetPosition(Model->GetSingleNodeInstance()->GetLength()*FMath::Frac(Ordinal*.175f),false);
    Trip.FootOffset=Echo ? .5f:-1.5f;
    Model->SetRelativeLocation(Trip.Path[0]);
    float Length=0;
    for(int32 J=1;J<Trip.Path.Num();++J) Length+=FVector::Distance(Trip.Path[J-1],Trip.Path[J]);
    Step(Trip,FMath::Frac(.17f+Ordinal*.381966f+(bEurope?.13f:0.f))*Length/Trip.Speed);
}

void AVillageDemo::Plan(FRequest& Trip)
{
    using namespace Village;
    const int32 Ordinal=Trip.Local%Wattle::RoutesPerStreet;
    const int32 From=FMath::Min(Trip.From,Trip.To),To=FMath::Max(Trip.From,Trip.To);
    Trip.Path.Reset();
    Trip.Next=1;
    const float Lane=252+(Ordinal%4)*62;
    auto Stop=[&](int32 I,float Depth)
    {
        const auto& H=Houses[I];
        const FVector Lateral=FVector::CrossProduct(H.Inward,FVector::UpVector);
        const double Offset=(Ordinal%3-1)*42.;
        return H.Door+H.Inward*Depth+Lateral*Offset;
    };
    // Route traffic down the two sides of the street. Cross between
    // building rows to clear the central well and the overhead sign posts.
    auto Side=[](int32 I){return I==RegionServices::Balancer || I%2 ? -1:1;};
    const bool Entry=From==RegionServices::Balancer;
    const int32 LaneSide=Entry?Side(To):Side(From);
    Trip.Path.Add(Stop(From,264));
    if(Entry)
    {
        Trip.Path.Add(Stop(From,-189));
        Trip.Path.Add(At(LaneSide*Lane,-2010));
    }
    else
    {
        Trip.Path.Add(Stop(From,-350));
        Trip.Path.Add(FVector(Trip.Path.Last().X,-LaneSide*Lane,0));
    }
    if(To==RegionServices::Database)
    {
        Trip.Path.Add(At(LaneSide*Lane,1570));
        Trip.Path.Add(Stop(To,-345));
    }
    else
    {
        const bool Across=LaneSide!=Side(To);
        const bool SameRow=!Entry && (From+1)/2==(To+1)/2;
        if(Across && (!SameRow || From==RegionServices::Queue))
        {
            const float Crossing=(From<3?-713.f:540.f)+Ordinal*7;
            Trip.Path.Add(At(LaneSide*Lane,Crossing));
            Trip.Path.Add(At(Side(To)*Lane,Crossing));
        }
        Trip.Path.Add(FVector(Stop(To,-350).X,-Side(To)*Lane,0));
        Trip.Path.Add(Stop(To,-350));
    }
    Trip.Path.Add(Stop(To,264));
    // Round the corners before measuring distance. The tangent now turns
    // with the body instead of making it slide sideways at each waypoint.
    const TArray<FVector> Stops=MoveTemp(Trip.Path);
    Trip.Path.Add(Stops[0]);
    for(int32 I=1;I+1<Stops.Num();++I)
    {
        const FVector In=Stops[I-1]-Stops[I],Out=Stops[I+1]-Stops[I];
        const double Cut=FMath::Min(195.,.47*FMath::Min(In.Size(),Out.Size()));
        if(Cut<1.)continue;
        const FVector A=In.GetSafeNormal()*Cut,B=Out.GetSafeNormal()*Cut;
        for(int32 J=0;J<=20;++J)
        {
            const double T=J/20.;
            Trip.Path.Add(Stops[I]+A*FMath::Square(1.-T)+B*FMath::Square(T));
        }
    }
    Trip.Path.Add(Stops.Last());
    if(From!=Trip.From)Algo::Reverse(Trip.Path);
}

// Each courier bids for a new job at handoff. Age increases priority, a
// reservation lowers it, and people favour their own trade and shift.
int32 AVillageDemo::Choose(FRequest& Trip)
{
    if(Office.IsValid())
        for(auto& Person:Office->Roster())if(Person->Resident==Trip.Local && Person->NextStop!=INDEX_NONE)
        {
            const int32 Order=Person->NextStop;
            Person->NextStop=INDEX_NONE;
            if(Houses.IsValidIndex(Order) && Order!=Trip.From)return Order;
        }
    const double Now=GetWorld()->GetTimeSeconds();
    const auto& Home=RegionServices::Routes[Trip.Local%Wattle::RoutesPerStreet];
    const int32 Shift=(int32(Now/110.)+int32(bEurope))%3;
    double Best=-DBL_MAX;
    int32 Choice=0;
    for(int32 I=0;I<Houses.Num();++I)
    {
        if(I==Trip.From)continue;
        int32 Inbound=0;
        for(const auto& Other:Traffic)if(&Trip!=&Other && Other.To==I)++Inbound;
        const double Distance=FVector::Dist2D(Houses[I].Door,Houses[Trip.From].Door);
        const double Age=Now-Houses[I].DeliveredAt;
        const double Score=Age-14*Inbound-Distance*.002+
            (Home.From==I || Home.To==I?9.:0.)+(I==1+Shift*2?6.:0.)+
            4.*FMath::Sin(Trip.Local*13.+I*7.+Trip.Runs);
        if(Score>Best){Best=Score;Choice=I;}
    }
    return Choice;
}

void AVillageDemo::Pose(FRequest& Trip,bool Idle)
{
    if(Trip.Idle==Idle || !Trip.Rest.IsValid() || !Trip.Walk.IsValid())return;
    Trip.Idle=Idle;
    auto* Model=Trip.Courier.Get();
    Model->PlayAnimation(Idle?Trip.Rest.Get():Trip.Walk.Get(),true);
    Model->SetPlayRate(Idle?1.f:Trip.Speed/(Trip.FootOffset>0?165.36f:173.f));
    if(Idle)Model->SetPosition(.21f*(Trip.Local%7),false);
}

void AVillageDemo::PlayCourierStep(USkeletalMeshComponent* Model) const
{
    // Each courier ticks after this actor. Read the last completed pose's
    // foot contacts before the mesh clears its queue for the next update.
    const auto* Anim=Model->GetSingleNodeInstance();
    if(!Anim || !CourierStep)return;
    static const FName Left(TEXT("BP_AnimNotify_FoleyEvent_Walk_L_C"));
    static const FName Right(TEXT("BP_AnimNotify_FoleyEvent_Walk_R_C"));
    for(const auto& Ref:Anim->NotifyQueue.AnimNotifies)
    {
        const auto* Event=Ref.GetNotify();
        if(!Event || !Event->Notify)continue;
        const FName Type=Event->Notify->GetClass()->GetFName();
        if(Type!=Left && Type!=Right)continue;
        const FVector Feet=Model->GetComponentLocation();
        if(UGameplayStatics::AreAnyListenersWithinRange(this,Feet,Village::StepRadius))
            UGameplayStatics::PlaySoundAtLocation(this,CourierStep,Feet,.16f,1.f,0.f,StepRange);
        break;
    }
}

void AVillageDemo::Step(FRequest& Trip,float Seconds)
{
    auto* Model=Trip.Courier.Get();
    if(!Model)return;
    if(!Trip.Idle)PlayCourierStep(Model);
    const auto* Player=GetWorld()->GetFirstPlayerController();
    const APawn* Pawn=Player?Player->GetPawn():nullptr;
    const FVector Here=Model->GetRelativeLocation();
    const FVector Visitor=Pawn?GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation()):FVector(1e6);
    auto Face=[&](FVector Direction)
    {
        const FRotator Rotation(0,Direction.Rotation().Yaw-90,0);
        Model->SetRelativeRotation(FMath::RInterpConstantTo(Model->GetRelativeRotation(),Rotation,Seconds,245.f));
    };
    if(Trip.Chat>0)
    {
        Trip.Chat=FMath::Max(0.f,Trip.Chat-Seconds);
        if(FVector::Dist2D(Visitor,Here)<475)
        {
            Pose(Trip,true);
            Face(Visitor-Here);
            return;
        }
        Trip.Chat=0;
    }
    if(Trip.Wait>0)
    {
        Trip.Wait-=Seconds;
        if(Trip.Wait>0)
        {
            Face(-Houses[Trip.To].Inward);
            return;
        }
        Trip.From=Trip.To;
        Trip.To=Choose(Trip);
        Plan(Trip);
        Houses[Trip.From].Sent++;
        Houses[Trip.From].LastPeer=Trip.To;
        Houses[Trip.From].Dirty=true;
    }
    FVector P=Here-Trip.Offset;
    P.Z=0;
    FVector Facing=(Trip.Path[Trip.Next]-P).GetSafeNormal();
    FVector Dodge=FVector::ZeroVector;
    const bool Street=FMath::Abs(P.Y)<510 && P.X>-1750 && P.X<1950;
    if(Seconds<.3f)
    {
        // Keep the lane centre independent of the sidestep so it cannot
        // accumulate into a shortcut through a wall. People at a doorway
        // wait their turn. In the street, oncoming walkers keep left.
        bool Blocked=false;
        const FVector Left=FVector::CrossProduct(Facing,FVector::UpVector);
        auto Avoid=[&](FVector Other,bool Priority)
        {
            const FVector Delta=(Other-P)*FVector(1,1,0);
            const double Ahead=Delta.Dot(Facing), Across=Delta.Dot(Left);
            if(Ahead< -40 || Ahead>182 || FMath::Abs(Across)>88)return;
            if(Street)
            {
                const double Sign=Across>12?-1.:1.;
                const double Width=(1.-FMath::SmoothStep(64.,182.,Ahead))*(92.-FMath::Abs(Across));
                if(Width>Dodge.Size())Dodge=Left*Sign*Width;
            }
            else if(Priority && Ahead>5 && Ahead<114 && FMath::Abs(Across)<61)Blocked=true;
        };
        if(FMath::Abs(Here.Z-Visitor.Z)<245)Avoid(Visitor,true);
        for(const auto& Other:Traffic)if(&Trip!=&Other && Other.Courier.IsValid())
            Avoid(Other.Courier->GetRelativeLocation(),Other.Local<Trip.Local && !Other.Idle);
        if(Trip.Alert>0)
        {
            Trip.Alert-=Seconds;
            if(Street && FMath::Abs(P.Y)>175)
                Dodge=FVector(0,FMath::Sign(P.Y)*FMath::Min(112.,510.-FMath::Abs(P.Y)),0);
        }
        Trip.Yield=Blocked?Trip.Yield+Seconds:0;
        if(Trip.Yield>0 && Trip.Yield<1.6f){Pose(Trip,true);Face(Facing);return;}
    }
    Pose(Trip,false);
    Trip.Offset=FMath::VInterpConstantTo(Trip.Offset,Dodge,Seconds,128.f);
    float Budget=Seconds*Trip.Speed;
    while(Budget>0)
    {
        const FVector D=Trip.Path[Trip.Next]-P;
        const double Length=D.Size();
        if(Length>.001)Facing=D/Length;
        if(Length>Budget){P+=Facing*Budget;break;}
        P=Trip.Path[Trip.Next++];
        Budget-=Length;
        if(Trip.Next>=Trip.Path.Num())
        {
            auto& Destination=Houses[Trip.To];
            ++Destination.Received;
            Destination.DeliveredAt=GetWorld()->GetTimeSeconds();
            Destination.LastPeer=Trip.From;
            Destination.Dirty=true;
            if(Trip.To==RegionServices::Web || Trip.To==RegionServices::API)
                TownSound::Play(this,GetActorTransform().TransformPosition(P+FVector(0,0,96)),
                    Trip.To==RegionServices::Web?TownSound::ECue::PrintingPress:TownSound::ECue::Telegraph,.48f);
            ++Trip.Runs;
            Trip.Wait=2.7f+float((Trip.Local*3+Trip.Runs)%6);
            Trip.Offset=FVector::ZeroVector;
            Pose(Trip,true);
            break;
        }
    }
    P+=Trip.Offset;
    const double Edge=P.X>2040?P.Y-551.:bEurope ? FMath::Max(FMath::Abs(P.Y)-1030.,-P.X-2170.)
                              : FMath::Max(FMath::Abs(P.Y)-766.,-P.X-1916.);
    P.Z=Trip.FootOffset+FMath::Lerp(bEurope?5.:0.,7.,FMath::SmoothStep(-42.,42.,Edge));
    Model->SetRelativeLocation(P);
    Face(Facing);
}

void AVillageDemo::UpdateBoards()
{
    for(int32 I=0;I<Houses.Num();++I)
    {
        auto& H=Houses[I];
        if(!H.Dirty)continue;
        H.Dirty=false;
        const bool Active=H.Agent.IsValid() && H.Agent->IsVisible();
        const bool Terminal=Active && H.Diagnostic;
        H.Interior->SetText(FText::FromString(Terminal?FString::Printf(TEXT("%s-%02d   /   %s"),*Region,I,*H.Name):
            FString(Wattle::Shops[bEurope][I])));
        H.Tier->SetText(FText::FromString(Terminal?H.ServiceLine:FString(Wattle::District[bEurope]).ToUpper()));
        H.Links->SetText(FText::FromString(Terminal?H.ServiceLinks:FString(TEXT("WATTLE CREEK    /    DAILY MAIL"))));
        H.Counter->SetText(FText::FromString(FString::Printf(TEXT("Received  %03d        Sent  %03d"),H.Received,H.Sent)));
        const FString Peer=H.LastPeer!=INDEX_NONE ?
            FString::Printf(TEXT("Last stop    /    %s"),Wattle::Shops[bEurope][H.LastPeer]):TEXT("Awaiting the morning post");
        H.Report->SetText(FText::FromString(Terminal ? FString(RegionServices::Nodes[I].Diagnostic):Peer));
        const int32 Local=Wattle::Couriers+int32(bEurope)*ServiceCount+I;
        const FString Person=Wattle::Locals[Local];
        H.Prompt->SetText(FText::FromString(Active ? TEXT("F    /    Message ")+Person:TEXT("E    /    Ring for ")+Person));
        if(!Terminal && Office.IsValid() && Office->Chapter==UE_ARRAY_COUNT(Wattle::Story) && (I==1 || I==7))
            H.Report->SetText(FText::FromString(TEXT("Flood edition    /    Sixteen riders")));
    }
}

void AVillageDemo::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    for(FRequest& Trip:Traffic) Step(Trip,DeltaSeconds);
    auto* PC=GetWorld()->GetFirstPlayerController();
    if(PC && PC->GetPawn())
        for(auto& House:Houses)if(House.Agent.IsValid() && House.Agent->IsVisible())
        {
            const FVector Local=GetActorTransform().InverseTransformPosition(PC->GetPawn()->GetActorLocation());
            const FVector Toward=Local-House.Agent->GetRelativeLocation();
            const double Yaw=Toward.Size2D()<460?Toward.Rotation().Yaw-90:House.Inward.Rotation().Yaw-121;
            House.Agent->SetRelativeRotation(FMath::RInterpConstantTo(House.Agent->GetRelativeRotation(),
                FRotator(0,Yaw,0),DeltaSeconds,115.f));
        }
    Refresh+=DeltaSeconds;
    if(Refresh>=1.f){Refresh=0; UpdateBoards();}
}

void AVillageDemo::BindProject(UWorld* World,const FString& Name,const TArray<FString>& Services)
{
    using namespace RegionServices;
    for(TActorIterator<AVillageDemo> It(World);It;++It)
    {
        auto Caption=[&](int32 Index)->FString
        {
            return Services.IsValidIndex(Index) && !Services[Index].IsEmpty() ?
                Services[Index].Left(16).ToUpper():FString(Nodes[Index].Name);
        };
        for(int32 I=0;I<It->Houses.Num();++I)
        {
            auto& H=It->Houses[I];
            H.Name=Caption(I);
            H.ServiceLine=Name.Left(18)+TEXT("    /    ")+Nodes[I].Tier;
            H.Diagnostic=false;
            TArray<FString> Targets;
            for(auto Edge:Routes)if(Edge.From==I)Targets.Add(Caption(Edge.To));
            H.ServiceLinks=Targets.Num()?TEXT("TO    ")+FString::Join(Targets,TEXT("  /  ")):FString(TEXT("PERSISTENCE"));
            H.Sent=H.Received=0;
            H.LastPeer=INDEX_NONE;
            H.Dirty=true;
            if(H.Agent.IsValid())H.Agent->SetVisibility(false,true);
        }
        It->UpdateBoards();
    }
}

int32 AVillageDemo::Inside(const APawn* Player) const
{
    const FVector P=GetActorTransform().InverseTransformPosition(Player->GetActorLocation());
    if(P.Z>355 || P.Z<0)return INDEX_NONE;
    for(int32 I=0;I<Houses.Num();++I)
    {
        const FHouse& H=Houses[I];
        const FVector Offset=P-H.Door;
        const double Depth=Offset.Dot(H.Inward);
        const double Width=Offset.Dot(FVector::CrossProduct(FVector::UpVector,H.Inward));
        if(Depth<8 || Depth>764 || (I==RegionServices::Balancer ? (Width< -356 || Width>132):FMath::Abs(Width)>480))continue;
        return I;
    }
    return INDEX_NONE;
}

void AVillageDemo::Attend(int32 I)
{
    FHouse& H=Houses[I];
    if(!H.Agent.IsValid())
    {
        const int32 Trade=I+int32(bEurope)*ServiceCount;
        const bool Echo=bEurope?(I==0 || I==1 || I==4 || I==7):(I==2 || I==3 || I==5 || I==7);
        H.Agent=Character(Echo,false,Wattle::Couriers+Trade);
        if(!H.Agent.IsValid())return;
        const bool Narrow=I==RegionServices::Queue || I==RegionServices::Worker || I==RegionServices::Cache;
        const double Stand=I==RegionServices::Balancer?-184:Narrow?120:188;
        const FVector Right=FVector::CrossProduct(FVector::UpVector,H.Inward);
        const FVector Feet=H.Door+H.Inward*436+Right*Stand+FVector(0,0,7.5);
        H.Agent->SetRelativeLocationAndRotation(Feet,FRotator(0,H.Inward.Rotation().Yaw-121,0));
    }
    else H.Agent->SetVisibility(true,true);
    H.Dirty=true;
    UpdateBoards();
}

bool AVillageDemo::ToggleAgent(APlayerController* PC)
{
    if(!PC || !PC->GetPawn())return false;
    for(TActorIterator<AVillageDemo> It(PC->GetWorld());It;++It)
    {
        const int32 I=It->Inside(PC->GetPawn());
        if(I==INDEX_NONE)continue;
        FHouse& H=It->Houses[I];
        H.Diagnostic=true;
        if(H.Agent.IsValid() && H.Agent->IsVisible())
        {
            H.Agent->SetVisibility(false,true);
            H.Dirty=true;
            It->UpdateBoards();
        }
        else It->Attend(I);
        return true;
    }
    return false;
}

bool AVillageDemo::ServicePose(UWorld* World,int32 Key,FVector& Position,FRotator& Look,FVector& Roof,FString& Name)
{
    if(!World || !IsService(Key))return false;
    const bool EU=Key>=FirstEU;
    const int32 Index=Key-(EU?FirstEU:FirstUS);
    for(TActorIterator<AVillageDemo> It(World);It;++It)
    {
        if(It->bEurope!=EU || !It->Houses.IsValidIndex(Index))continue;
        const auto& H=It->Houses[Index];
        const auto& Frame=It->GetActorTransform();
        // Keep the arrival in the street, clear of the boardwalk posts.
        Position=Frame.TransformPosition(H.Door-H.Inward*465+FVector(0,0,108));
        Look=Frame.TransformVectorNoScale(H.Inward).Rotation();
        Look.Pitch=7;
        Roof=Frame.TransformPosition(H.Door+H.Inward*392);
        Name=Wattle::Shops[EU][Index];
        return true;
    }
    return false;
}

bool AVillageDemo::DestinationPose(UWorld* World,int32 Destination,FVector& Position,FRotator& Look)
{
    if(!World)return false;
    if(IsService(Destination))
    {
        FVector Roof;
        FString Name;
        return ServicePose(World,Destination,Position,Look,Roof,Name);
    }
    if(Destination>=4 && Destination<=8)
    {
        const FName Marker(*FString::Printf(TEXT("Catchment%d"),Destination));
        for(TActorIterator<ATargetPoint> It(World);It;++It)
        {
            if(!It->ActorHasTag(Marker))continue;
            Position=It->GetActorLocation();
            Look=It->GetActorRotation();
            return true;
        }
        return false;
    }
    if(Destination<1 || Destination>3)return false;
    const FName Tag=Destination==2 ? TEXT("VillageUS") : Destination==3 ? TEXT("VillageEU") : TEXT("WattleCreek");
    for(TActorIterator<ATargetPoint> It(World);It;++It)
    {
        if(!It->ActorHasTag(Tag))continue;
        const FTransform Anchor=It->GetActorTransform();
        const FVector Delta=Destination==1 ? Village::At(-10,540,103):Village::At(0,-3070,107);
        Position=Anchor.TransformPosition(Delta);
        Look=FRotator(Destination==1 ? -2:12,Destination==1 ? 175.5 : Anchor.Rotator().Yaw+180,0);
        return true;
    }
    return false;
}

bool AVillageDemo::Travel(APlayerController* PC,int32 Destination)
{
    ACharacter* Player=PC ? Cast<ACharacter>(PC->GetPawn()):nullptr;
    FVector Pos;
    FRotator Look;
    if(!Player || !DestinationPose(PC->GetWorld(),Destination,Pos,Look))return false;
    Player->GetCharacterMovement()->StopMovementImmediately();
    Player->SetActorLocationAndRotation(Pos,FRotator(0,Look.Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
    PC->SetControlRotation(Look);
    if(PC->PlayerCameraManager)PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    UE_LOG(LogVillage,Display,TEXT("Travel %d to %s"),Destination,*Pos.ToString());
    return true;
}
