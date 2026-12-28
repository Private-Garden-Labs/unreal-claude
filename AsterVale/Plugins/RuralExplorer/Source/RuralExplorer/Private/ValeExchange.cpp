#include "ValeWorld.h"

#include "ValeLedger.h"
#include "ProceduralMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

void AValeWorld::BindExchange(AActor* Prop)
{
    if (Prop->ActorHasTag(TEXT("Vale.Boom")))
        Arms.Add(Prop);
    if (Prop->ActorHasTag(TEXT("Vale.Bridge.Lantern")))
        BridgeLanterns.Add(Prop);
    if (Prop->ActorHasTag(TEXT("Vale.Bridge.Light")))
        if (auto* Light=Prop->FindComponentByClass<UPointLightComponent>()) BridgeLights.Add(Light);
    if (!Prop->ActorHasTag(TEXT("Vale.Generated.Stores"))) return;
    if (Prop->ActorHasTag(TEXT("Vale.Signal.Tally")))
        Tally=ValeLedger::Mount(*this,Prop->GetRootComponent());
    for (const FName Key:Prop->Tags)
    {
        FString Name=Key.ToString();
        if (!Name.RemoveFromStart(TEXT("Vale.Stock."))) continue;
        FString Site,Index;
        if (!Name.Split(TEXT("."),&Site,&Index) || !Index.IsNumeric()) continue;
        const int32 Slot=FCString::Atoi(*Index);
        if (Slot<0 || Slot>23 || (Site!=TEXT("Mill") && Site!=TEXT("Farm"))) continue;
        auto& Loads=Site==TEXT("Mill")?MillLoads:FarmLoads;
        if (Loads.Num()<=Slot) Loads.SetNum(Slot+1);
        ensure(!Loads[Slot].IsValid());
        Loads[Slot]=Prop;
    }
}

void AValeWorld::UpdateExchange(float Dt)
{
    const FValeState& S=State();
    const int8 Lighting=!S.bBridgeLit?0:S.Daylight<.24f?2:1;
    if (LanternState!=Lighting)
    {
        LanternState=Lighting;
        for (auto& Lamp:BridgeLanterns)
            if (Lamp.IsValid()) Lamp->SetActorHiddenInGame(Lighting==0);
        for (auto& Light:BridgeLights)
            if (Light.IsValid()) Light->SetVisibility(Lighting==2);
        UE_LOG(LogTemp,Display,TEXT("VALE_LANTERNS request %d funded %d work %d opened %d state %d meshes %d lights %d"),
            S.BridgeRequested,S.BridgeFunded,S.BridgeWork,S.BridgeOpened,Lighting,BridgeLanterns.Num(),BridgeLights.Num());
    }
    const float Target=S.bFordClosed?0.f:1.f;
    if (!FMath::IsNearlyEqual(RaiseGate,Target))
    {
        RaiseGate=RaiseGate<0?Target:FMath::FInterpConstantTo(RaiseGate,Target,Dt,.34f);
        const float Pitch=82.f*FMath::SmoothStep(0.f,1.f,RaiseGate);
        for (auto& Arm:Arms)
        {
            if (!Arm.IsValid()) continue;
            if (Arm->GetActorEnableCollision()) Arm->SetActorEnableCollision(false);
            Arm->SetActorRotation(FRotator(Pitch,Arm->GetActorRotation().Yaw,0.f));
        }
    }
    if (S.bFordClosed && RaiseGate==0 && Player.IsValid() && Player->GetPawn())
    {
        // Never swing a beam through a rider, or trap someone mid-crossing.
        // Leave the shoulders open. The central crossing closes to carts first.
        for (auto& Arm:Arms)
        {
            if (!Arm.IsValid() || Arm->GetActorEnableCollision()) continue;
            const FVector Local=Arm->GetActorTransform().InverseTransformPosition(Player->GetPawn()->GetActorLocation());
            if (FMath::Abs(Local.Y)>170. || Local.X<-153. || Local.X>470.)
                Arm->SetActorEnableCollision(true);
        }
    }
    if (AtmosphereTimer>0.f && !LastAccount.IsEmpty()) return;
    auto Book=ValeLedger::Account(S);
    if (LastAccount==Book) return;
    LastAccount=MoveTemp(Book);
    if (Tally) ValeLedger::Write(*Tally.Get(),S);
    for (const auto& Drive : Drives)
        if (auto* Board=Drive.Readout()) ValeLedger::WriteMill(*Board,S);
    auto Show=[&](auto& Loads,int32 Stock)
    {
        for (int32 I=0;I<Loads.Num();++I)
            if (Loads[I].IsValid()) Loads[I]->SetActorHiddenInGame(I>=Stock);
    };
    Show(MillLoads,S.MillStock);
    Show(FarmLoads,S.Grain);
    UE_LOG(LogTemp,Display,TEXT("VALE_STOCK day %d grain %d mill %d flour %d sold %d ford %d debris %d arms %d book %d"),
        S.Day,S.Grain,S.MillStock,S.Flour,S.Sold,S.bFordClosed,S.bFeedChoked,Arms.Num(),Tally!=nullptr);
}
