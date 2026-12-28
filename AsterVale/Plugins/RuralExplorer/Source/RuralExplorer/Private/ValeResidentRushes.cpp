#include "ValeResidentRushes.h"
#include "ValeResidentFenLayout.inl"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

namespace ValeFen
{
template<class T>
static T* Place(AActor& Owner,const TCHAR* Leaf,const FVector& Here,bool bSolid=false)
{
    const FString Model(Leaf);
    const TCHAR* Folder=Model.StartsWith(TEXT("SM_Vale_FeatherReed_")) ?
        TEXT("/Game/Vale/Biomes/Botany/") : TEXT("/Game/Vale/Hamlet/Residents/");
    auto* Asset=LoadObject<UStaticMesh>(nullptr,*(FString(Folder)+Model+TEXT(".")+Model));
    if (!ensure(Asset)) return nullptr;
    auto* Piece=NewObject<T>(&Owner);
    Piece->SetMobility(EComponentMobility::Movable);
    Piece->SetupAttachment(Owner.GetRootComponent());
    Piece->SetAbsolute(true,true,true);
    Piece->SetStaticMesh(Asset);
    Piece->SetWorldLocation(Here);
    if (bSolid) Piece->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Piece->SetCollisionEnabled(bSolid ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
    Piece->SetGenerateOverlapEvents(false);
    Piece->SetCanEverAffectNavigation(false);
    Piece->SetVisibility(bSolid);
    Piece->SetCullDistance(bSolid?16000.f:10500.f);
    Piece->RegisterComponent();
    return Piece;
}

static void Visible(UStaticMeshComponent* Piece,bool bShow)
{
    if (Piece && Piece->IsVisible()!=bShow) Piece->SetVisibility(bShow);
}
}

void FValeRushScene::Install(AActor& Owner)
{
    using namespace ValeFen;
    for (int32 I=0;I<3;++I)
    {
        auto* Bed=Place<UInstancedStaticMeshComponent>(Owner,I==1?TEXT("SM_Vale_FeatherReed_B"):
            TEXT("SM_Vale_FeatherReed_A"),Plots[I]);
        Standing[I]=Bed;
        if (Bed)
        {
            for (const FStem& Reed:Roots[I])
                Bed->AddInstance(FTransform(FRotator(0.,Reed.Heading,0.),Reed.Foot-Plots[I],FVector(Reed.Scale)));
        }
        Stubble[I]=Place<UStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Stubble"),Plots[I]);
    }
    Thread=Place<UStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Marker"),Peg);
    Frame=Place<UStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Frame"),Stack,true);
    Cover[0]=Place<UStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Plain"),Stack);
    Cover[1]=Place<UStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Madder"),Stack);
    Rail[0]=Place<UInstancedStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Binding"),Stack);
    Rail[1]=Place<UInstancedStaticMeshComponent>(Owner,TEXT("SM_WF_Rush_Seasoned"),Stack);
}

void FValeRushScene::Show(const FValeRushes& Crop)
{
    using ValeFen::Visible;
    const int32 Cut=Crop.Cut?Crop.Bed:0;
    const int32 Total=Crop.Rack&&!Crop.bFinished ? Crop.Bundles-Crop.Woven*Crop.Bundles/100 : 0;
    const int32 Dry=Total*Crop.Cured/100;
    const int32 Key=Cut+4*int32(Crop.Stake!=0)+8*Crop.Border+32*Total+256*Dry;
    if (Shown==Key) return;
    Shown=Key;
    for (int32 I=0; I<3; ++I)
    {
        const bool bStems=I==1 ? !Cut || Crop.Stake!=0 : Cut!=(I==0?1:2);
        Visible(Standing[I].Get(),bStems);
        Visible(Stubble[I].Get(),!bStems);
    }
    Visible(Thread.Get(),Crop.Stake!=0);
    for (int32 I=0; I<2; ++I)
    {
        Visible(Cover[I].Get(),Crop.Border==I+1);
        if (!Rail[I].IsValid()) continue;
        auto& Bank=*Rail[I].Get();
        Bank.ClearInstances();
        for (int32 J=0; J<Total; ++J)
        {
            if ((J<Dry)!=(I==1)) continue;
            const int32 Slot=J+int32(Crop.Bundles==4);
            Bank.AddInstance(FTransform(FRotator(81.45,180.,0.),FVector(267.1,14.8+42.2*Slot,62.)));
        }
        Visible(&Bank,Bank.GetInstanceCount()>0);
    }
}

FString FValeRushScene::At(const FValeState& State,const FVector& Here)
{
    const auto& R=State.Rush;
    if (FVector::DistSquared(Here,ValeFen::Peg)<FMath::Square(615.))
    {
        if (R.Cut)
            return R.Stake?TEXT("Snipe Fen    The wool marks the nesting strip you saved. New shoots will cover the cut in spring."):
                TEXT("Snipe Fen    The cutters left one bed standing. In spring the stubble will put up new shoots.");
        if (R.Stake)
            return TEXT("Snipe Fen    Four bundles this year. Red wool keeps the nesting strip out of the cut.");
        if (R.bCollecting)
            return TEXT("Snipe Fen    Meet Nell by the middle strip between 16:45 and 17:30 to spare the nesting rushes.");
        if (R.Screen)
            return TEXT("Snipe Fen    A fresh stand of rushes. The last harvest still shelters Greenbank's grain.");
        if (R.Tide)
            return TEXT("Snipe Fen    Nell waits for a clear afternoon and low water. Mark the nesting strip with her before the cut.");
        return TEXT("Snipe Fen    Each spring the waters rise. As they fall the cutters come to bind rushes here.");
    }
    if (FVector::DistSquared(Here,ValeFen::Stack)<FMath::Square(495.))
    {
        if (R.bCarrying)
            return TEXT("Greenbank    Rushes are coming from Snipe Fen. Sun and wind will dry them on this rail.");
        if (R.Rack && !R.bFinished)
        {
            if (!R.Ready)
                return FString::Printf(TEXT("Greenbank    %d bundles drying on the rail, %d%% cured. Rain sets them back."),R.Bundles,R.Cured);
            return FString::Printf(TEXT("Greenbank    Dry rushes. Iona works the bindings after 17:00 in fair weather. %d%% woven."),R.Woven);
        }
        if (R.Screen)
        {
            if (R.Saved) return TEXT("Greenbank    This red edge is your mark. The screen kept one extra sack dry in a poor harvest.");
            if (R.Border==2) return TEXT("Greenbank    Red wool marks the strip you saved. A tight weave keeps the worst of the rain off the grain.");
            return TEXT("Greenbank    Six bundles from Snipe Fen, woven into a wide screen for the grain.");
        }
        if (R.bCollecting)
            return TEXT("Greenbank    Iona and Nell are cutting at Snipe Fen. Mark the nesting rushes with Nell before 17:30.");
        return TEXT("Greenbank    A rail for rushes from Snipe Fen. After the floods Iona will weave a screen for the grain.");
    }
    return {};
}

#if !UE_BUILD_SHIPPING
bool FValeRushScene::Inspect(int Step) const
{
    if (!Frame.IsValid() || !Frame->IsVisible() || !Frame->IsCollisionEnabled() || !Thread.IsValid()) return false;
    int32 Green=0,Short=0,Mask=0;
    for (int32 I=0;I<3;++I)
    {
        if (!Standing[I].IsValid() || !Stubble[I].IsValid() || Standing[I]->GetInstanceCount()!=9 ||
            Standing[I]->IsVisible()==Stubble[I]->IsVisible()) return false;
        if (Stubble[I]->IsVisible()) { ++Short; Mask|=1<<I; }
        else Green+=Standing[I]->GetInstanceCount();
    }
    int32 Trim=0,Fresh=0,Gold=0;
    for (int32 I=0; I<2; ++I)
    {
        if (!Rail[I].IsValid() || !Cover[I].IsValid() ||
            Rail[I]->IsVisible()!=(Rail[I]->GetInstanceCount()>0)) return false;
        (I==0?Fresh:Gold)=Rail[I]->GetInstanceCount();
        if (Cover[I]->IsVisible()) Trim|=1<<I;
    }
    const bool bCut=Step>=3 && Step<=5, bMark=Step>=2 && Step<=5;
    const bool bPass=Green==(bCut?18:27) && Short==int32(bCut) && Mask==int32(bCut) &&
                     Thread->IsVisible()==bMark && !Fresh && Gold==(Step==4?4:0) && Trim==(Step>=5?2:0);
    UE_LOG(LogTemp,Display,TEXT("VALE_FEN view %d green %d cut %d thread %d fresh %d dry %d trim %d"),
        Step,Green,Short,Thread->IsVisible(),Fresh,Gold,Trim);
    return bPass;
}
#endif
