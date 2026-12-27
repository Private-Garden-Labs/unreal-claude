#include "ValeResidentMesh.h"

#include "ValeOccupationSound.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

// Work beside the first six sacks. The exchange owns all permanent props.
// This actor holds a separate noncolliding load while it is in transit.
FVector UValeResidentMesh::DockGoal() const
{
    switch (Stage)
    {
        case EStage::Lane: case EStage::Back: return AlongLane;
        case EStage::Edge: case EStage::Skid: return Skid;
        case EStage::Aisle: case EStage::Leave: return Mill+FVector(718.4,0.,32.);
        case EStage::Chute: case EStage::Tip: return Mill+FVector(718.4,-83.,32.);
        default: return Mill;
    }
}

FVector UValeResidentMesh::DockFacing() const
{
    return Stage==EStage::Tip?-FVector::YAxisVector:FVector::XAxisVector;
}

void UValeResidentMesh::DisplayOffer(const FVector& MarketFacing)
{
    // One trace at the sample's actual landing. Keep it still in world
    // space while the farmer turns to answer a neighbour or a visitor.
    OfferFacing=MarketFacing;
    FVector Footing=GetComponentLocation()+47.*OfferFacing;
    FHitResult Floor;
    FCollisionQueryParams Trace(SCENE_QUERY_STAT(ValeSample),false,GetOwner());
    if (const auto* PC=GetWorld()->GetFirstPlayerController())
        if (PC->GetPawn()) Trace.AddIgnoredActor(PC->GetPawn());
    if (GetWorld()->LineTraceSingleByChannel(Floor,Footing+FVector(0,0,45),
        Footing-FVector(0,0,53),ECC_Pawn,Trace) && Floor.ImpactNormal.Z>.8)
        Footing.Z=Floor.ImpactPoint.Z;
    OfferPose=FTransform(FRotator(0,OfferFacing.Rotation().Yaw-102.,0),Footing);
    bOffered=true;
#if !UE_BUILD_SHIPPING
    bLifted=false;
#endif
}

void UValeResidentMesh::Approach(const FValeState& State,const TArray<TWeakObjectPtr<AActor>>& Loads,
                                 const FVector& Landing,bool bAtMill,const FVector& MarketFacing,float Dt)
{
    if (Who>1) return;
    const auto& R=State.People[Who];
    const bool bCarry=R.Work==EValeWork::Carry;
    const bool bPromise=bCarry || R.Work==EValeWork::Grind;
    if (Who==0)
    {
        if (PickupTime<1.38f) PickupTime+=Dt;
        const int32 Place=State.MillStock;
        AActor* Available=Loads.IsValidIndex(Place)?Loads[Place].Get():nullptr;
        if (R.Work==EValeWork::Offer && Waiting==EValeWork::Rest && !MarketFacing.IsNearlyZero() &&
            Burden.IsValid() && Available && Available->IsHidden())
        {
            if (const auto* Model=Available->FindComponentByClass<UStaticMeshComponent>())
                if (Model->GetStaticMesh())
                {
                    if (Slot.Get()!=Available || !bOffered)
                    {
                        Slot=Available;
                        Burden->SetStaticMesh(Model->GetStaticMesh());
                        DisplayOffer(MarketFacing);
                    }
                    return;
                }
        }
        // If a player accepts a sack or water closes the route before the
        // terms settle, withdraw the sample without staging any delivery.
        if (bOffered && bCarry && Available && Slot.Get()==Available)
            PickupTime=0.f;
        else if (!bCarry)
            PickupTime=2.f;
        bOffered=false;
    }
    auto Change=[&](EStage Next){ Stage=Next; StageTime=0.f; };
    const bool bArrival=bPromise && bAtMill;
    SiteTime=bArrival?SiteTime+Dt:0.f;
    if (Waiting==EValeWork::Rest && bPromise)
    {
        Waiting=R.Work;
        Mill=Landing;
        Before=State.MillStock;
        bTransferred=false;
        Deposited=0;
        bLowered=false;
        LoadTime=0.f;
        Slot.Reset();
        const int32 Place=bCarry?Before:Before-1;
        if (Loads.IsValidIndex(Place) && Loads[Place].IsValid())
        {
            AActor* Available=Loads[Place].Get();
            const auto* Mesh=Available->FindComponentByClass<UStaticMeshComponent>();
            if (Mesh && Mesh->GetStaticMesh() && Burden.IsValid())
            {
                Slot=Available;
                Deck=Available->GetActorTransform();
                Skid=Deck.GetLocation()-FVector(92.,0.,26.2);
                AlongLane=FVector(Mill.X-28.,Skid.Y,Mill.Z);
                Burden->SetStaticMesh(Mesh->GetStaticMesh());
            }
        }
    }

    // Only a live, witnessed change at the appointed slot can hand a sack
    // over. A cancellation, helper, late load or authority resync ends the
    // gesture without producing a second transaction.
    const bool bSend=Waiting==EValeWork::Carry;
    const int32 Delta=bSend?1:-1;
    if (Waiting!=EValeWork::Rest && !bTransferred && (!bPromise || Before!=State.MillStock))
    {
        bTransferred=!bPromise && Slot.IsValid() && AtSkid() && State.MillStock==Before+Delta;
        LoadTime=0.f;
        if (!bTransferred)
        {
            Waiting=EValeWork::Rest;
            Change(EStage::Away);
            Slot.Reset();
            return;
        }
    }
    if (bTransferred) LoadTime+=Dt;
    if (!Slot.IsValid() && Unloading()) Change(EStage::Away);
    if (!Unloading())
    {
        if (bArrival && Slot.IsValid() && (R.SecondsLeft<7.6f || (bSend && SiteTime>2.54f)))
            Change(EStage::Lane);
        return;
    }
    StageTime+=Dt;
    if (Stage==EStage::Skid && bTransferred)
    {
        if (bSend)
        {
            if (LoadTime>.68f)
            {
                Change(EStage::Away);
                Waiting=EValeWork::Rest;
            }
        }
        else if (LoadTime>2.14f) Change(EStage::Back);
        return;
    }
    if (Stage==EStage::Tip)
    {
        if (StageTime>3.78f) Change(EStage::Leave);
        return;
    }
    if (!DockWalk() || FVector::DistSquared2D(GetComponentLocation(),DockGoal())>FMath::Square(2.)) return;
    switch (Stage)
    {
        case EStage::Lane: Change(EStage::Edge); break;
        case EStage::Edge: Change(EStage::Skid); break;
        case EStage::Back: Change(EStage::Door); break;
        case EStage::Door: Change(EStage::Aisle); break;
        case EStage::Aisle: Change(EStage::Chute); break;
        case EStage::Chute: Change(EStage::Tip); break;
        case EStage::Leave: Change(EStage::Exit); break;
        case EStage::Exit:
            Change(EStage::Away);
            Waiting=EValeWork::Rest;
            break;
        default: break;
    }
}

void UValeResidentMesh::Delivery(const FValeState& State,float Dt,bool bWalking)
{
    if (Who>1 || !Burden.IsValid()) return;
    if (bOffered)
    {
        Burden->SetWorldTransform(OfferPose);
        Burden->SetVisibility(true);
        bVisibleLoad=false;
        CarryWeight=Lower=HandOff=0.f;
        return;
    }
    const auto& R=State.People[Who];
    const bool bSend=Waiting==EValeWork::Carry;
    const bool bMill=Waiting==EValeWork::Grind;
    const bool bTake=bMill && bTransferred && Unloading() && Slot.IsValid() && Slot->IsHidden() &&
        Stage!=EStage::Leave && Stage!=EStage::Exit;
    const bool bBring=bSend && (!bTransferred || (Slot.IsValid() && Slot->IsHidden()));
    const bool bTip=bTake && Stage==EStage::Tip;
    auto Ramp=[](double A,double B,double T)
    {
        return FMath::SmoothStep(0.,1.,FMath::Clamp((T-A)/(B-A),0.,1.));
    };
    const double Tilt=bTip?Ramp(.06,1.55,StageTime):0.;
    // Keep the open mouth in place until the last kernels have fallen.
    const double Empty=bTip?Ramp(2.36,3.13,StageTime):0.;
    const double Release=bTip?Ramp(2.24,3.04,StageTime):0.;
    const double Braced=Tilt*(1.-Release);
    const bool bShowSack=(bBring || bTake) && Empty<1.;
    const bool bReach=bMill && AtSkid() && R.SecondsLeft<1.9f;
    const bool bRecover=bSend && bTransferred && AtSkid();
    if (!bShowSack && !bReach && !bRecover && !bTip)
    {
        Burden->SetVisibility(false);
        bVisibleLoad=false;
        CarryWeight=0.f;
        Lower=HandOff=0.f;
        return;
    }
    if (bShowSack && !bVisibleLoad && bSend && !bFirst)
    {
        CarryWeight=0.f;
        bVisibleLoad=true;
    }
    bVisibleLoad=bShowSack;
    CarryWeight=FMath::FInterpConstantTo(CarryWeight,1.f,Dt,2.1f);
    const bool bPickingUp=Collecting();
    if (bFirst || bTake || bPickingUp) CarryWeight=1.f;
    const double Weight=Ramp(0.,.93,CarryWeight);
    const double Rock=bWalking?FMath::Sin(Clock*5.13):.41*FMath::Sin(Clock*1.63);
    const double Rest=Ramp(.06,1.31,StageTime);
    const double Settle=bSend?Rest*(1.-Ramp(1.41,2.23,StageTime)):0.;
    const double Finish=bTransferred?1.:Ramp(1.19,.12,R.SecondsLeft);
    const double Press=bTransferred?1.-Ramp(.03,.61,LoadTime):Ramp(2.17,1.24,R.SecondsLeft);
    const double Lowering=bSend?Rest:1.-Ramp(.89,2.07,LoadTime);
    Lower=AtSkid()?float(bSend?FMath::Max(Settle,Press):Lowering*Ramp(1.9,.54,R.SecondsLeft)):0.f;
    HandOff=AtSkid()?float(bSend?Finish:1.-Ramp(.23,.94,LoadTime)):0.f;
    const double Push=HandOff*Ramp(0.,.95,Lower);
    double Contact=Weight;
    if (bSend && AtSkid())
        Contact=FMath::Max(1.-Ramp(1.45,2.12,StageTime),Press)*(1.-Ramp(.03,.37,LoadTime));
    else if (bMill && AtSkid() && !bTransferred)
        Contact=Ramp(.41,1.,Lower);

    // Upright against the chest in transit. At the skid, guide the base
    // over the near lip, release, and slide it the last third of a metre.
    FTransform Bag(FRotator(-1.6*Rock,Who==0?-12.:8.,-6.+1.47*Rock),
                   FVector(1.32*Rock,Who==0?36.:39.,(Who==0?74.:83.)+1.41*Rock));
    const double Planted=bPickingUp?1.-Ramp(.54,1.34,PickupTime):0.;
    const double Kneel=Planted*Ramp(.02,.45,PickupTime);
    if (bPickingUp)
    {
        FTransform Blended;
        Blended.Blend(Bag,OfferPose.GetRelativeTransform(GetComponentTransform()),Planted);
        Bag=Blended;
        Contact=Ramp(.06,.51,PickupTime);
#if !UE_BUILD_SHIPPING
        if (PickupTime>.65f && PickupTime<1.17f && Holding() && GripCount==2 && GripError<=2.5)
            bLifted=true;
#endif
    }
    else if (AtSkid())
    {
        FTransform Down=Deck;
        Down.AddToTranslation(FVector(-34.*(1.-HandOff),0.,0.));
        FTransform Grounded=Down.GetRelativeTransform(GetComponentTransform());
        const double Alpha=bSend?Rest:Lowering;
        FTransform Blended;
        Blended.Blend(Bag,Grounded,Alpha);
        Bag=Blended;
        if (!bLowered && ((bSend && Rest>.97) || (bTake && HandOff<.66)))
        {
            ValeOccupationSound::Play(this,3,Bag.GetLocation());
            bLowered=true;
        }
        if (bTransferred && !Deposited)
        {
            ++Deposited;
            UE_LOG(LogTemp,Display,TEXT("VALE_HANDOFF resident %d from %d to %d on skid"),Who,Before,State.MillStock);
        }
    }
    else if (bTip)
    {
        // Pour over the receiving bag at the mill chute and fold the
        // slack cloth. Completed stock stays exclusively in the ledger.
        // Lower both hands towards the base as the mouth tips. The rear
        // foot holds its ground while Tom bends at the knees and waist.
        const double Fold=Ramp(2.32,3.17,StageTime);
        Bag=FTransform(FRotator(2.,0,Tilt*112.),FVector(-3.3*Tilt,39.-13.*Tilt,83.+34.*Tilt),
                       FVector(1.-.83*Fold,1.-.85*Fold,1.-.68*Empty));
        Contact=1.-Release;
        Pose.HeadPitch-=5.*Braced;
        if (StageTime>1.41f && bLowered)
        {
            ValeOccupationSound::Play(this,1,Bag.GetLocation());
            bLowered=false;
        }
    }
    Burden->SetRelativeTransform(Bag);
    Burden->SetVisibility(bShowSack && (CarryWeight>.58f || bTake));
    Pose.Lean+=2.*Contact+44.*Lower+15.*Push+19.*Braced+57.*Kneel;
    Pose.HeadPitch+=Lower*24.-9.*Contact+26.*Kneel;
    Pose.Squat=Lower*20.+4.*Push+3.*Braced+30.*Kneel;
    Pose.Lunge=Lower*3.5+20.*Push+4.*Braced+8.*Kneel;
    Pose.Roll+=Contact*Rock;
    for (int32 Side=0; Side<2; ++Side)
    {
        const double Sign=Side?-1.:1.;
        const FVector Hold=Bag.TransformPosition(FVector(Sign*19.3,-4.4-1.3*Tilt,25.+4.*Side-6.*Tilt));
        // The circular sack has a different seam orientation in every slot.
        // Always grip the near shoulder, irrespective of how it was stacked.
        const FVector Near=Bag.GetLocation()+FVector(Sign*(14.-5.*Push),-12.+.8*Push,44.+4.*Push);
        const FVector Handle=FMath::Lerp(Hold,Near,Ramp(0.,.8,Lower));
        const FVector Gather=Bag.GetLocation()+FVector(Sign*14.,-10.,46.);
        SetGrip(Side,FMath::Lerp(Handle,Gather,Planted),.35,Contact,
                FVector(-Sign*.17,1.,.08-.63*Lower-.72*Tilt-1.35*Planted));
    }
}

#if !UE_BUILD_SHIPPING
bool UValeResidentMesh::Offered() const
{
    return bOffered && Slot.IsValid() && Slot->IsHidden() && Burden.IsValid() && Burden->IsVisible() &&
           FVector::DistSquared(Burden->GetComponentLocation(),OfferPose.GetLocation())<1.;
}

bool UValeResidentMesh::CheckPour(double& Error,double& Angle) const
{
    Error=GripError;
    Angle=0.;
    if (!Pouring() || !bTransferred || !Slot.IsValid() || !Slot->IsHidden() ||
        !Burden.IsValid() || !Burden->IsVisible()) return false;
    const auto* Load=Slot->FindComponentByClass<UStaticMeshComponent>();
    if (!Load || !Load->GetStaticMesh() || Load->GetStaticMesh()!=Burden->GetStaticMesh()) return false;
    const FVector Up=Burden->GetUpVector();
    Angle=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Up.Z,-1.,1.)));
    const FVector Mouth=Burden->GetComponentTransform().TransformPosition(FVector(0,0,60));
    const FVector Dock=DockGoal();
    const FVector Target=Dock-FVector(0,84.2,0);
    return Holding() && GripCount==2 && GripError<=2.5 && Angle>104. && Angle<117. &&
        FVector::DistSquared2D(Dock,GetComponentLocation())<FMath::Square(3.) &&
        FVector::DistSquared2D(Mouth,Target)<FMath::Square(15.) && Up.Y<-.8 &&
        GetRightVector().Dot(-FVector::YAxisVector)>.97 && CheckGrain();
}
#endif
