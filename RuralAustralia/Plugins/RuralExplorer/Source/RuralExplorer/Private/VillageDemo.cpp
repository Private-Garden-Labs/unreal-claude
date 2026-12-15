#include "VillageDemo.h"
#include "WorkspaceMeshes.h"
#include "Engine/StaticMeshActor.h"
#include "LandscapeProxy.h"

#include "Algo/Reverse.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogVillage,Log,All);
namespace Village
{
    // Match the post office author's right / inward / up axes.
    static FVector At(double X,double Y,double Z=0) { return {-Y,-X,Z}; }
    static const FColor Cream(255,239,197);
    static const FColor Mint(160,239,202);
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

USkeletalMeshComponent* AVillageDemo::Character(bool Echo,bool Walking)
{
    const TCHAR* MeshPath=Echo ? TEXT("/Game/Characters/Echo/Meshes/SKM_Echo.SKM_Echo") :
        TEXT("/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero.SKM_TwinBlast_ActionHero");
    const TCHAR* Motion=Walking ?
        (Echo ? TEXT("/Game/PostOffice/Courier_Echo.Courier_Echo") : TEXT("/Game/PostOffice/Courier_TwinBlast_Loop.Courier_TwinBlast_Loop")) :
        TEXT("/Game/PostOffice/PO_Idle.PO_Idle");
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
    Model->SetCullDistance(7300);
    Model->RegisterComponent();
    Model->PlayAnimation(Sequence,true);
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
        Hair->SetLeaderPoseComponent(Model);
    }
    return Model;
}

void AVillageDemo::Setup(bool bEU)
{
    using namespace Village;
    bEurope=bEU;
    Region=bEU ? TEXT("EU") : TEXT("US");
    const FString Town=Region+TEXT(" REGION");
    Label(At(0,-2536,572),0,61,Town,Cream);
    Label(At(0,-2463,572),180,45,TEXT("1    /    AGENTS HEADQUARTERS"),Cream);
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
    const int32 Stages[]={Balancer,Web,Queue,Cache};
    const int32 Along[]={-2500,-1785,-622,622};
    for(int32 J=0;J<4;++J)
        for(int32 Side:{-1,1})
        {
            const FString Title=Nodes[Stages[J]].Tier;
            Label(At(0,Along[J]+Side*33,J==0?415:493),Side<0?0:180,J==0?44:36,Title,Cream);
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
        House.Street=Wall(I==Balancer?-84:bEurope?-71:-286,I==Balancer?342:330,I==Balancer?39:48,Nodes[I].Name,Cream);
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
    auto* Model=Character(Echo,true);
    if(!Model)return;
    FRequest& Trip=Traffic.AddDefaulted_GetRef();
    Trip.From=From;
    Trip.To=To;
    Houses[From].Sent++;
    Houses[From].LastPeer=To;
    Trip.Courier=Model;
    Trip.Speed=157.f+((Ordinal*11)%34);
    const float Lane=315+(Ordinal%4)*69;
    auto Stop=[&](int32 I,float Depth)
    {
        const auto& H=Houses[I];
        const FVector Lateral=FVector::CrossProduct(H.Inward,FVector::UpVector);
        return H.Door+H.Inward*Depth+Lateral*((Ordinal%3-1)*42.);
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
    // Drive the looping sequence via the animation tick. Match the planted
    // foot velocity of each retarget to this courier's actual ground speed.
    Model->bEnableUpdateRateOptimizations=false;
    Model->AddTickPrerequisiteActor(this);
    const float GroundSpeed=Echo ? 165.36f:173.f;
    Model->SetPlayRate(Trip.Speed/GroundSpeed);
    Model->SetPosition(Model->GetSingleNodeInstance()->GetLength()*FMath::Frac(Ordinal*.175f),false);
    Trip.FootOffset=Echo ? .5f:-1.5f;
    Model->SetRelativeLocation(Trip.Path[0]);
    float Length=0;
    for(int32 J=1;J<Trip.Path.Num();++J) Length+=FVector::Distance(Trip.Path[J-1],Trip.Path[J]);
    Step(Trip,FMath::Frac(.17f+Ordinal*.381966f+(bEurope?.13f:0.f))*Length/Trip.Speed);
}

void AVillageDemo::Step(FRequest& Trip,float Seconds)
{
    auto* Model=Trip.Courier.Get();
    if(!Model)return;
    if(Trip.Wait>0)
    {
        Trip.Wait-=Seconds;
        if(Trip.Wait>0)return;
        Seconds=-Trip.Wait;
        Model->SetVisibility(true,true);
        Houses[Trip.From].Sent++;
        Houses[Trip.From].LastPeer=Trip.To;
        Houses[Trip.From].Dirty=true;
    }
    FVector P=Model->GetRelativeLocation();
    P.Z=0;
    float Budget=Seconds*Trip.Speed;
    FVector Facing=(Trip.Path[Trip.Next]-P).GetSafeNormal();
    while(Budget>0)
    {
        const FVector D=Trip.Path[Trip.Next]-P;
        const double Length=D.Size();
        if(Length>.001) Facing=D/Length;
        if(Length>Budget){P+=Facing*Budget;break;}
        P=Trip.Path[Trip.Next++];
        Budget-=Length;
        if(Trip.Next>=Trip.Path.Num())
        {
            // Complete the delivery inside the house, then send its reply back.
            Houses[Trip.To].Received++;
            Houses[Trip.To].LastPeer=Trip.From;
            Houses[Trip.To].Dirty=true;
            Swap(Trip.From,Trip.To);
            Algo::Reverse(Trip.Path);
            Trip.Next=1;
            Trip.Wait=1.3f;
            Model->SetVisibility(false,true);
            break;
        }
    }
    // US boardwalks and the EU paved street meet the interior at different depths.
    const double Edge=P.X>2040?P.Y-551.:bEurope ? FMath::Max(FMath::Abs(P.Y)-1030.,-P.X-2170.)
                              : FMath::Max(FMath::Abs(P.Y)-766.,-P.X-1916.);
    P.Z=Trip.FootOffset+FMath::Lerp(bEurope?5.:0.,7.,FMath::SmoothStep(-42.,42.,Edge));
    Model->SetRelativeLocationAndRotation(P,FRotator(0,Facing.Rotation().Yaw-90,0));
}

void AVillageDemo::UpdateBoards()
{
    for(int32 I=0;I<Houses.Num();++I)
    {
        auto& H=Houses[I];
        if(!H.Dirty)continue;
        H.Dirty=false;
        const bool Active=H.Agent.IsValid() && H.Agent->IsVisible();
        H.Counter->SetText(FText::FromString(FString::Printf(TEXT("Received  %03d        Sent  %03d"),H.Received,H.Sent)));
        const FString Peer=H.LastPeer!=INDEX_NONE ?
            FString::Printf(TEXT("Online   /   Last link   %s"),*Houses[H.LastPeer].Name):TEXT("Online   /   Awaiting traffic");
        H.Report->SetText(FText::FromString(Active ? FString(RegionServices::Nodes[I].Diagnostic):Peer));
        H.Prompt->SetText(FText::FromString(Active ? TEXT("F    Message     /     E    Hide"):TEXT("E    /    Call diagnostic agent")));
    }
}

void AVillageDemo::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    for(FRequest& Trip:Traffic) Step(Trip,DeltaSeconds);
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
            H.Street->SetText(FText::FromString(H.Name));
            H.Interior->SetText(FText::FromString(FString::Printf(TEXT("%s-%02d   /   %s"),*It->Region,I,*H.Name)));
            H.Tier->SetText(FText::FromString(Name.Left(18)+TEXT("    /    ")+Nodes[I].Tier));
            TArray<FString> Targets;
            for(auto Edge:Routes)if(Edge.From==I)Targets.Add(Caption(Edge.To));
            H.Links->SetText(FText::FromString(Targets.Num()?TEXT("TO    ")+FString::Join(Targets,TEXT("  /  ")):FString(TEXT("PERSISTENCE"))));
            H.Sent=H.Received=0;
            H.LastPeer=INDEX_NONE;
            H.Dirty=true;
            if(H.Agent.IsValid())H.Agent->SetVisibility(false,true);
        }
        It->UpdateBoards();
    }
}

FString AVillageDemo::DiagnosticContext(APlayerController* PC)
{
    if(!PC || !PC->GetPawn())return {};
    for(TActorIterator<AVillageDemo> It(PC->GetWorld());It;++It)
        for(const auto& House:It->Houses)
            if(House.Agent.IsValid() && House.Agent->IsVisible() &&
               FVector::Distance(PC->GetPawn()->GetActorLocation(),House.Agent->GetComponentLocation())<430)
                return It->Region+TEXT(" Region / ")+House.Name;
    return {};
}

bool AVillageDemo::ToggleAgent(APlayerController* PC)
{
    if(!PC || !PC->GetPawn())return false;
    for(TActorIterator<AVillageDemo> It(PC->GetWorld());It;++It)
    {
        const FVector P=It->GetActorTransform().InverseTransformPosition(PC->GetPawn()->GetActorLocation());
        for(int32 I=0;I<It->Houses.Num();++I)
        {
            FHouse& H=It->Houses[I];
            const FVector Offset=P-H.Door;
            const double Depth=FVector::DotProduct(Offset,H.Inward);
            const FVector Right=FVector::CrossProduct(FVector::UpVector,H.Inward);
            const bool Entry=I==RegionServices::Balancer;
            const double Width=FVector::DotProduct(Offset,Right);
            if(Depth<8 || Depth>764 || P.Z>355 || (Entry ? (Width< -356 || Width>132):FMath::Abs(Width)>480))continue;
            if(!H.Agent.IsValid())
            {
                H.Agent=It->Character(true,false);
                if(!H.Agent.IsValid())return false;
                // The rope, engine and produce bins project farther into the
                // room than the other counters. Keep a clear spot beside them.
                const bool Narrow=I==RegionServices::Queue || I==RegionServices::Worker || I==RegionServices::Cache;
                const double Stand=Entry?-184:Narrow?120:188;
                const FVector Feet=H.Door+H.Inward*436+Right*Stand+FVector(0,0,7.5);
                H.Agent->SetRelativeLocationAndRotation(Feet,FRotator(0,H.Inward.Rotation().Yaw-121,0));
            }
            else H.Agent->SetVisibility(!H.Agent->IsVisible(),true);
            H.Dirty=true;
            It->UpdateBoards();
            UE_LOG(LogVillage,Display,TEXT("%s %s diagnostic agent %d"),*It->Region,RegionServices::Nodes[I].Name,H.Agent->IsVisible());
            return true;
        }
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
        Name=H.Name;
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
