#include "ExplorerViewport.h"

#if !UE_BUILD_SHIPPING
#include "AudioMixerBlueprintLibrary.h"
#include "ValeWorld.h"
#include "ValeFlock.h"
#include "ValeLedger.h"
#include "ValeSwifts.h"
#include "ValeResidentMesh.h"
#include "ValeLayers.h"
#include "ValeWater.h"
#include "ValeWalk.h"
#include "DistrictSwim.h"
#include "DistrictBikes.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Sound/SoundSubmix.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/SecureHash.h"
#include "RenderTimer.h"
#include "DynamicRHI.h"
#include "RHIStats.h"
#include "ContentStreaming.h"
#include "HAL/PlatformMemory.h"
#include "UnrealClient.h"
#include "SceneView.h"

namespace Explorer
{
    bool ClickMapForCheck(TSharedPtr<SWidget> Panel,int32 Key);
    bool ChangeDetailForCheck(TSharedPtr<SWidget> Panel);
    bool ZoomMapForCheck(TSharedPtr<SWidget> Panel);
    namespace Conversation
    {
        bool AnswerForCheck(TSharedPtr<SWidget> Active, bool bSend, FString& OutLine);
        bool MillForCheck(TSharedPtr<SWidget> Active, bool bSend, FString& OutLine);
    }
}

void UExplorerViewport::CheckVale(float DeltaSeconds,APlayerController* PC)
{
    static const TCHAR* Args=FCommandLine::Get();
    static const bool Tour=FParse::Param(Args,TEXT("ValeTour"));
    static const bool Check=FParse::Param(Args,TEXT("ValeCheck")) || FParse::Param(Args,TEXT("ExplorerCheck"));
    static const bool Profile=FParse::Param(Args,TEXT("ValeProfile"));
    static const bool Aerial=FParse::Param(Args,TEXT("ValeAerial"));
    static const bool Bend=FParse::Param(Args,TEXT("ValeReaches"));
    static const bool Scenery=FParse::Param(Args,TEXT("ValeScenery"));
    static const bool Gorge=Scenery && FParse::Param(Args,TEXT("SurveyGorge"));
    static const bool Room=FParse::Param(Args,TEXT("ValeChamber"));
    static const bool Paths=FParse::Param(Args,TEXT("ValePaths"));
    static const bool Bicycle=FParse::Param(Args,TEXT("ValeBicycle"));
    static const bool Story=FParse::Param(Args,TEXT("ValeStory"));
    static const bool Bed=FParse::Param(Args,TEXT("ValeDrowned"));
    static const bool Wings=FParse::Param(Args,TEXT("ValeSwifts"));
    static const bool Heft=FParse::Param(Args,TEXT("ValeFlock"));
    static const bool Belfry=FParse::Param(Args,TEXT("ValeBelfry"));
    static int32 TestSite=0;
    static const bool Layers=FParse::Value(Args,TEXT("ValeShelter="),TestSite);
    static const bool Heritage=FParse::Param(Args,TEXT("ValeHeritage"));
    static const bool Weather=FParse::Param(Args,TEXT("ValeWeather"));
    // Record only Unreal's own offline mix. No desktop or input-device capture.
    static const bool Listen=FParse::Param(Args,TEXT("ValeListen")) &&
        FParse::Param(Args,TEXT("NonRealtimeAudio")) && !Profile;
    static const bool Hike=FParse::Param(Args,TEXT("ValeHike"));
    static int32 Chapter=0;
    static const bool Social=FParse::Value(Args,TEXT("ValeSocial="),Chapter);
    static int32 MillDay=0;
    static const bool MillVisit=FParse::Value(Args,TEXT("ValeMiller="),MillDay);
    static const bool AnswerCheck=FParse::Param(Args,TEXT("ValeAnswerCheck"));
    static int32 Work=0;
    static const bool Bridge=FParse::Value(Args,TEXT("ValeBridge="),Work);
    static int32 Single=0;
    static const bool View=FParse::Value(Args,TEXT("ValeView="),Single);
    if ((!Tour && !Check && !Profile && !View && !Aerial && !Bend && !Scenery && !Room && !Social && !AnswerCheck && !MillVisit && !Paths && !Hike && !Bicycle && !Story && !Bed && !Weather && !Heritage && !Bridge && !Heft && !Wings && !Layers && !Belfry) || !Valley.IsValid()) return;

    static int32 Stage=0, Sample=0;
    static double Elapsed=0, Last=FPlatformTime::Seconds();
    static FString Csv(TEXT("stop,seconds,frameMs,gameMs,renderMs,gpuMs,draws,primitives,x,y,z\n"));
    static bool bFailed=false;
    const double Now=FPlatformTime::Seconds();
    const double Actual=Now-Last;
    Last=Now;
    Elapsed+=FMath::Min(Actual,.08);
    auto* Person=Cast<ACharacter>(PC->GetPawn());
    if (!Person) return;
    auto* Motion=Person->GetCharacterMovement();
    auto Assert=[&](bool bPass,const TCHAR* Name)
    {
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK %s %s"),Name,bPass?TEXT("PASS"):TEXT("FAIL"));
        if (!bPass) bFailed=true;
    };
    auto Key=[&](FKey K,EInputEvent E=IE_Pressed)
    {
        InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,E,
            E==IE_Released?0.f:1.f,false,FPlatformTime::Cycles64()));
    };
    auto Tap=[&](FKey K){ Key(K); Key(K,IE_Released); };
    auto Capture=[&](FString Label,bool bUI)
    {
        UE_LOG(LogTemp,Display,TEXT("VALE_SHOT %s character %d first %d at %s yaw %.2f"),
            *Label,ActiveCharacter,bFirstPerson,*Person->GetActorLocation().ToCompactString(),PC->GetControlRotation().Yaw);
        FScreenshotRequest::RequestScreenshot(Label+TEXT(".png"),bUI,false);
    };
    auto Gait=[&](float Target)
    {
        const double Speed=Person->GetVelocity().Size2D();
        UE_LOG(LogTemp,Display,TEXT("VALE_GAIT actual %.1f target %.1f cm/s"),Speed,Target);
        Assert(FMath::Abs(Speed-Target)<12.,TEXT("Gait"));
    };
    auto Ground=[&](int32 Stop)
    {
        FTransform Pose;
        FString Label;
        const bool bFound=AValeWorld::StopPose(GetWorld(),Stop,Pose,Label);
        const FVector Delta=Person->GetActorLocation()-Pose.GetLocation();
        const bool bSafe=bFound && Motion->IsMovingOnGround() && Delta.Size2D()<160. && Delta.Z>20. && Delta.Z<153.;
        UE_LOG(LogTemp,Display,TEXT("VALE_GROUND %d %s %s delta %s floor %s"),Stop,*Label,
            bSafe?TEXT("PASS"):TEXT("FAIL"),*Delta.ToCompactString(),*GetNameSafe(Motion->CurrentFloor.HitResult.GetActor()));
        bFailed |= !bSafe;
    };
    auto Next=[&](){++Stage;Elapsed=0;};
    auto MixStart=[&]()
    {
        if (Listen) UAudioMixerBlueprintLibrary::StartRecordingOutput(this,8.f);
    };
    auto MixStop=[&](int32 Index)
    {
        if (!Listen) return;
        const auto Name=FString::Printf(TEXT("Vale_%s_%02d"),Weather?TEXT("Front"):Heft?TEXT("Herd"):TEXT("Ear"),Index);
        UAudioMixerBlueprintLibrary::StopRecordingOutput(this,EAudioRecordingExportType::WavFile,Name,TEXT(""));
        UE_LOG(LogTemp,Display,TEXT("VALE_MIX %s palette %s"),*Name,*Valley->SoundState.ToString());
    };
    auto Finish=[&]()
    {
        UE_LOG(LogTemp,Display,TEXT("VALE_RUN %s"),bFailed?TEXT("FAIL"):TEXT("PASS"));
        QuitGame();
    };
    if (Stage==0)
    {
        if (Elapsed<3.5) return;
        PC->ConsoleCommand(TEXT("t.MaxFPS"));
        PC->ConsoleCommand(TEXT("r.ScreenPercentage"));
        PC->ConsoleCommand(TEXT("r.Shadow.Virtual.Enable"));
        PC->ConsoleCommand(TEXT("r.DynamicGlobalIlluminationMethod"));
        PC->ConsoleCommand(TEXT("r.Nanite"));
        PC->ConsoleCommand(TEXT("r.Streaming.PoolSize"));
        Ground(1);
        Assert(Avatar.IsValid() && Body.IsValid() && Person->GetMesh()->GetAnimInstance()!=nullptr,TEXT("Animation"));
        Assert(AtlasTexture!=nullptr,TEXT("Atlas"));
        Capture(TEXT("Vale_Opening"),true);
        Next(); return;
    }
    if (Room)
    {
        // This is a fixed listening survey. The independent trip up from
        // Millrace uses no cuts, stopping only on arrival under the rocks.
        struct FEar { double X,Y,Floor,Yaw,Pitch; };
        static constexpr FEar Listeners[]={
            {3.,-166.,17.861,-122.,-4.},
            {127.635,-286.068,57.049,-49.,15.},
            {154.09,-321.909,72.425,-33.,2.},
            {154.09,-321.909,72.425,-33.,2.},
            {127.635,-286.068,57.049,133.,-8.}
        };
        const FEar& Site=Listeners[Stage-1];
        auto& Vale=*Valley.Get();
        const bool bReturnOnly=Stage==4;
        if (Sample==0)
        {
            if (Elapsed<.85) return;
            if (!bFirstPerson) Tap(EKeys::V);
            Assert(Vale.FaultReturn && Vale.FaultReturn->SubmixEffectChain.Num()==1,TEXT("Convolution"));
            if (bFailed) { Finish();return; }
            if (!bReturnOnly)
            {
                Motion->StopMovementImmediately();
                Person->SetActorLocationAndRotation(FVector(Site.X,Site.Y,Site.Floor+1.12)*100.,
                    FRotator(0.,Site.Yaw,0.),false,nullptr,ETeleportType::TeleportPhysics);
                Motion->SetMovementMode(MOVE_Falling);
                PC->SetControlRotation(FRotator(Site.Pitch,Site.Yaw,0.));
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
            Sample=1; Elapsed=0; return;
        }
        USoundSubmix* Bus=bReturnOnly?Vale.FaultReturn.Get():nullptr;
        if (Sample==1)
        {
            if (Elapsed<2.8) return;
            Assert(Motion->IsMovingOnGround() && FMath::Abs(Person->GetActorLocation().Z-Site.Floor*100.-97.)<30.,
                TEXT("ListenerFooting"));
            if (Listen) UAudioMixerBlueprintLibrary::StartRecordingOutput(this,7.f,Bus);
            Sample=2; Elapsed=0; return;
        }
        if (Sample==2)
        {
            if (Elapsed<5.7) return;
            const auto Name=FString::Printf(TEXT("Vale_Room_%02d"),Stage);
            if (Listen) UAudioMixerBlueprintLibrary::StopRecordingOutput(this,EAudioRecordingExportType::WavFile,Name,TEXT(""),Bus);
            UE_LOG(LogTemp,Display,TEXT("VALE_MIX %s palette %s"),*Name,Bus?TEXT("Convolution"):*Vale.SoundState.ToString());
            UE_LOG(LogTemp,Display,TEXT("VALE_ROOM %d exposure %.4f send %.4f isolated %d at %s"),
                Stage,1.f-Vale.ShelterMix,Vale.ChamberMix,bReturnOnly,*Person->GetActorLocation().ToCompactString());
            const bool bChamber=Stage==3 || Stage==4;
            Assert(bChamber?Vale.ChamberMix>.57f:Vale.ChamberMix<.11f,TEXT("ChamberResponse"));
            Capture(Name,false);
            Sample=3; Elapsed=0; return;
        }
        if (Elapsed<.79) return;
        if (Stage>=UE_ARRAY_COUNT(Listeners)) { Finish();return; }
        Sample=0;
        Next();return;
    }
    if (Layers)
    {
        static FValeLayerComparison Survey;
        if (Stage==1 && Sample==0)
        {
            if (Elapsed<.54) return;
            if (TestSite<1 || TestSite>8 || !Survey.Begin(GetWorld()))
            {
                Assert(false,TEXT("LayerSurvey")); Finish(); return;
            }
            if (TestSite!=1) ExplorerMap(TestSite);
        }
        if (Sample==0)
        {
            Survey.Select(Stage-1);
            Sample=1; Elapsed=0; return;
        }
        if (Sample==1)
        {
            if (Elapsed<(Stage==1?5.:2.1)) return;
            Ground(TestSite);
            Sample=2; Elapsed=0; return;
        }
        if (Sample==2)
        {
            const FVector P=Person->GetActorLocation();
            Csv+=FString::Printf(TEXT("%d,%.4f,%.4f,%.4f,%.4f,%.4f,%d,%d,%.2f,%.2f,%.2f\n"),Stage,Elapsed,Actual*1000.,
                FPlatformTime::ToMilliseconds64(GGameThreadTime),FPlatformTime::ToMilliseconds64(GRenderThreadTime),
                FPlatformTime::ToMilliseconds64(RHIGetGPUFrameCycles()),GNumDrawCallsRHI[0],GNumPrimitivesDrawnRHI[0],P.X,P.Y,P.Z);
            if (Elapsed<2.77) return;
            if (Stage<=15) Capture(FString::Printf(TEXT("Vale_Layer_%02d"),Stage),false);
            Sample=3; Elapsed=0; return;
        }
        if (Elapsed<(Stage<=15?.47:.02)) return;
        if (Stage>=Survey.Size())
        {
            Survey.Finish();
            FFileHelper::SaveStringToFile(Csv,*(FPaths::ProjectSavedDir()/TEXT("ValeFrames.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            Finish(); return;
        }
        Sample=0;
        Next(); return;
    }
    if (Wings)
    {
        auto* Birds=Valley->Swifts.Get();
        if (!Birds) { Assert(false,TEXT("Flyway")); Finish(); return; }
        if (Stage>Birds->SurveySize())
        {
            Assert(Birds->Observe(PC,0,0),TEXT("FeedingBeats"));
            Finish(); return;
        }
        const int32 Step=Sample==0?0:Sample==1 && Elapsed>=2.46?2:1;
        if (!Birds->Observe(PC,Stage,Step)) { Assert(false,TEXT("SwiftPose")); Finish(); return; }
        if (!Step) { Sample=1; Elapsed=0; }
        if (Step==2)
        {
            Capture(FString::Printf(TEXT("Vale_Wing_%02d"),Stage),false);
            Sample=2;
        }
        if (Sample==2 && Elapsed>3.1) { Sample=0; Next(); }
        return;
    }
    if (Heft)
    {
        auto* Animals=Valley->Flock.Get();
        if (!Animals) { Assert(false,TEXT("Pasture")); Finish(); return; }
        if (Stage>20)
        {
            Assert(Animals->Observe(PC,0,0),TEXT("Pasture"));
            Finish(); return;
        }
        const int32 Step=Sample==0?0:Sample==1 && Elapsed>=2.36?2:1;
        if (!Step && (Stage==1 || Stage==7)) MixStart();
        if (!Animals->Observe(PC,Stage,Step)) { Assert(false,TEXT("FlockPose")); Finish(); return; }
        if (Step==0) { Sample=1; Elapsed=0; }
        if (Step==2)
        {
            if (Stage==5 || Stage==11) MixStop(Stage==5?1:2);
            Capture(FString::Printf(TEXT("Vale_Heft_%02d"),Stage),false);
            Sample=2;
        }
        if (Sample==2 && Elapsed>2.93) { Sample=0; Next(); }
        return;
    }
    if (Bridge)
    {
        if (Stage==1)
        {
            if (Elapsed<.55) return;
            const auto& S=Valley->State();
            Assert((Work==1 || Work==2) && S.BridgeRequested>0 && S.BridgeFunded>S.BridgeRequested &&
                S.BridgeOpened>S.BridgeFunded && S.BridgeWork==40 && S.bBridgeLit,TEXT("PublicWorks"));
            Assert(Valley->BridgeLanterns.Num()==4 && Valley->BridgeLights.Num()==2,TEXT("Lightworks"));
            for (auto& Item:Valley->BridgeLanterns)
                Assert(Item.IsValid() && !Item->IsHidden(),TEXT("LanternInstalled"));
            for (auto& Glow:Valley->BridgeLights)
                Assert(Glow.IsValid() && Glow->IsVisible() && Glow->Intensity>0,TEXT("BridgeLight"));
            SurveyCamera=FTransform(FRotator(-3.,-87.,0.),FVector(3765.,1720.,1168.));
            SurveyFOV=78;
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        else if (Stage==2)
        {
            if (Elapsed<4.2) return;
            Capture(FString::Printf(TEXT("Vale_Lamplight_%d"),Work),false);
        }
        else { if (Elapsed>.66) Finish(); return; }
        Next(); return;
    }
    if (Heritage)
    {
        if (!Swimming.IsValid()) { Assert(false,TEXT("SwimController")); Finish(); return; }
        // Take bearings from the third surviving span. Enter the lake away
        // from the arch, then drive a normal swim through the opening.
        const FVector Centre(-19612.92,-1146.52,0.);
        const FVector Way=FRotator(0.,-165.,0.).Vector();
        const FVector At=Person->GetActorLocation();
        const double Across=FVector::DotProduct(At-Centre,Way);
        auto Arrive=[&](FVector Point,FRotator Facing)
        {
            Motion->StopMovementImmediately();
            Person->SetActorLocationAndRotation(Point,FRotator(0,Facing.Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(Facing);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        };
        if (Stage==1)
        {
            if (Elapsed<.6) return;
            Arrive(FVector(-18552.,-5462.,655.),FRotator(-9.,141.,0));
            Motion->SetMovementMode(MOVE_Falling);
        }
        else if (Stage==2)
        {
            if (Elapsed<2.6) return;
            Assert(Valley->NearbySignal()==TEXT("Orchard"),TEXT("OrchardStone"));
            Tap(EKeys::E);
        }
        else if (Stage==3)
        {
            if (Elapsed<.7) return;
            Assert(Valley->Notice().Contains(TEXT("pear growers")),TEXT("Toll"));
            Capture(TEXT("Vale_Pears"),true);
        }
        else if (Stage==4)
        {
            if (Elapsed<1.) return;
            Arrive(Centre-Way*730.+FVector(0,0,428.),FRotator(-9.,-165.,0.));
            Motion->SetMovementMode(MOVE_Falling);
        }
        else if (Stage==5)
        {
            if (Elapsed<1.6) return;
            Assert(Swimming->Active(),TEXT("OpenLake"));
            Key(EKeys::C);
        }
        else if (Stage==6)
        {
            if (At.Z>136. && Elapsed<4.2) return;
            Key(EKeys::C,IE_Released);
            Assert(Swimming->Subsurface && At.Z<150.,TEXT("ArchDive"));
            PC->SetControlRotation(FRotator(2.,-165.,0.));
            Key(EKeys::W);
        }
        else if (Stage==7)
        {
            if (Elapsed<2.07) return;
            Capture(TEXT("Vale_DrownedRoad"),false);
        }
        else if (Stage==8)
        {
            if (Across<-20. && Elapsed<6.4) return;
            UE_LOG(LogTemp,Display,TEXT("VALE_ARCH centre %.1f at %s depth %.1f"),Across,*At.ToCompactString(),Swimming->Depth);
            Assert(Across>=-20. && Across<85. && At.Z<215. && Swimming->Subsurface,TEXT("BelowRoad"));
            Capture(TEXT("Vale_BelowArch"),false);
        }
        else if (Stage==9)
        {
            if (Across<560. && Elapsed<6.4) return;
            Key(EKeys::W,IE_Released);
            Assert(Across>=560. && Swimming->Subsurface,TEXT("ThroughArch"));
            Key(EKeys::SpaceBar);
        }
        else if (Stage==10)
        {
            if (Elapsed<3.6 || (Swimming->Subsurface && Elapsed<5.)) return;
            Key(EKeys::SpaceBar,IE_Released);
            Assert(!Swimming->Subsurface && Swimming->Active(),TEXT("OtherSide"));
            PC->SetControlRotation(FRotator(-6.,15.,0.));
        }
        else if (Stage==11)
        {
            if (Elapsed<1.51) return;
            Capture(TEXT("Vale_ArchCaps"),false);
        }
        else
        {
            if (Elapsed<.85) return;
            Finish(); return;
        }
        Next(); return;
    }
    if (Weather)
    {
        // The first day's front runs with the production climate, time and
        // supply model. The probe only skips the time between observations.
        static constexpr int32 Minutes[]={690,796,841,884,910,966,1100,1170,1320};
        auto& Vale=*Valley.Get();
        if (Sample==0)
        {
            if (Elapsed<.45) return;
            Assert(Vale.Life.ReviewUntil(Minutes[Stage-1]),TEXT("Clock"));
            MixStart();
            const bool bTown=Stage>6;
            SurveyCamera=bTown?
                FTransform(FRotator(-4.,-14.,0.),FVector(150.,880.,1230.)):
                FTransform(FRotator(-8.,83.,0.),FVector(-2780.,-2020.,963.));
            SurveyFOV=78;
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            Sample=1; Elapsed=0; return;
        }
        if (Sample==1)
        {
            if (Elapsed<5.4) return;
            const auto& S=Vale.State();
            const auto Route=Vale.RouteTo(TEXT("Flat"),TEXT("Shingle"));
            const bool bFord=Route.Contains(FName(TEXT("Ford")));
            const bool bBridge=Route.Contains(FName(TEXT("Crown")));
            UE_LOG(LogTemp,Display,TEXT("VALE_WEATHER %d hour %.3f sky %.2f daylight %.2f rain %.3f wet %.3f gauge %.3f closed %d gate %.3f ford %d bridge %d grain %d stock %d flour %d last %s"),
                Stage,S.Hour,S.Cloud,S.Daylight,S.Rain,S.Wetness,S.River,S.bFordClosed,Vale.RaiseGate,
                bFord,bBridge,S.Grain,S.MillStock,S.Flour,*S.LastEvent);
            Assert(Vale.Arms.Num()==2 && Vale.Tally && !Vale.LastAccount.IsEmpty(),TEXT("LedgerAndArms"));
            Assert(bFord==!S.bFordClosed && bBridge==S.bFordClosed,TEXT("Route"));
            Assert(FMath::IsNearlyEqual(Vale.RaiseGate,S.bFordClosed?0.f:1.f),TEXT("Barrier"));
            for (auto& Arm:Vale.Arms)
                Assert(Arm.IsValid() && Arm->GetActorEnableCollision()==S.bFordClosed &&
                    FMath::Abs(Arm->GetActorRotation().Pitch-(S.bFordClosed?0.f:82.f))<.1,TEXT("BarrierCollision"));
            Assert(Vale.Water.IsValid() && FMath::IsNearlyEqual(Vale.Water->RiverGauge,S.River,.025f),TEXT("RiverGauge"));
            Assert(S.People.Num()==3 && !S.bConnected,TEXT("LocalPeople"));
            for (const auto& Local:S.People)
                UE_LOG(LogTemp,Display,TEXT("VALE_SHIFT %d %s %s"),Stage,*Local.Name,*Local.Activity);
            if (Stage==1) Assert(!S.bFordClosed && !S.bFeedChoked && S.Daylight>.6f,TEXT("Clear"));
            if (Stage==3 || Stage==4)
                Assert(S.bFordClosed && S.bFeedChoked && S.People.IsValidIndex(2) &&
                    S.People[2].Place==EValePlace::Crossing,TEXT("HighWater"));
            if (Stage>=7) Assert(!S.bFordClosed && !S.bFeedChoked,TEXT("Reopened"));
            if (Stage==9) Assert(S.Daylight<.1f,TEXT("Night"));
            MixStop(Stage);
            Capture(FString::Printf(TEXT("Vale_Weather_%02d"),Stage),false);
            Sample=2; Elapsed=0; return;
        }
        if (Elapsed<.6) return;
        if (Stage>=UE_ARRAY_COUNT(Minutes)){ Finish(); return; }
        Sample=0; Next(); return;
    }
    if (Bicycle)
    {
        // Walk up to the bike from its left side. Leave input, transfers,
        // wheel contact and the riding camera in the normal game code.
        if (!Bikes.IsValid()) { Assert(false,TEXT("Bikes"));Finish();return; }
        auto& Bike=Bikes->Bikes[Sample];
        using EStage=ADistrictBikes::EStage;
        if (!Bike.Frame.IsValid() || Bike.HomeStop<1) { Assert(false,TEXT("Dock"));Finish();return; }
        if (Stage==1)
        {
            if (Elapsed<.6) return;
            FRotator Facing=Bike.Dock.Rotator();
            Facing.Pitch=Facing.Roll=0.;
            const FVector Side=Facing.RotateVector(FVector(-40,-140,120));
            Motion->StopMovementImmediately();
            Assert(Person->TeleportTo(Bike.Dock.GetLocation()+Side,Facing,false,false),TEXT("Approach"));
            Motion->SetMovementMode(MOVE_Falling);
            PC->SetControlRotation(FRotator(-13.,Facing.Yaw+30.,0));
        }
        else if (Stage==2)
        {
            if (Elapsed<1.6) return;
            Assert(Bikes->Nearby(Person)==Sample,TEXT("DockRange"));
            Capture(FString::Printf(TEXT("Vale_Bike%d_Approach"),Sample+1),true);
            Tap(EKeys::E);
        }
        else if (Stage==3)
        {
            if ((Bikes->Stage!=EStage::Riding || Elapsed<2.) && Elapsed<7.) return;
            Assert(Bikes->Stage==EStage::Riding && Bikes->MountIndex==Sample,TEXT("Mount"));
            if (bFailed) { Finish();return; }
            Tap(EKeys::Q);
            Key(EKeys::W);
        }
        else if (Stage==4)
        {
            if (Elapsed<1.3) return;
            const double Moved=FVector::Dist2D(Bike.Dock.GetLocation(),Bikes->Position);
            UE_LOG(LogTemp,Display,TEXT("VALE_CYCLE bike %d dock %d moved %.1f cm speed %.1f cm/s"),Sample+1,Bike.HomeStop,Moved,Bikes->Speed);
            Assert(Moved>80. && Bikes->Speed>50.,TEXT("Pedal"));
            Capture(FString::Printf(TEXT("Vale_Bike%d_Riding"),Sample+1),true);
            Key(EKeys::W,IE_Released); Key(EKeys::SpaceBar);
        }
        else if (Stage==5)
        {
            if (Elapsed<1.4) return;
            Assert(FMath::Abs(Bikes->Speed)<1.,TEXT("Brake"));
            Key(EKeys::SpaceBar,IE_Released); Tap(EKeys::V);
        }
        else if (Stage==6)
        {
            if (Elapsed<.96) return;
            Capture(FString::Printf(TEXT("Vale_Bike%d_View"),Sample+1),false);
            Tap(EKeys::V); Tap(EKeys::E);
        }
        else if (Stage==7)
        {
            if ((Bikes->Riding() || Elapsed<2.8) && Elapsed<6.) return;
            Assert(!Bikes->Riding() && Motion->IsMovingOnGround(),TEXT("Dismount"));
            ExplorerMap(Bike.HomeStop);
        }
        else
        {
            if (Elapsed<1.05) return;
            Ground(Bike.HomeStop);
            Assert(Bike.Frame->GetComponentLocation().Equals(Bike.Dock.GetLocation(),1.),TEXT("Recover"));
            if (++Sample>=3) { Finish(); return; }
            Stage=0;
        }
        Next();return;
    }
    if (Hike || Paths)
    {
        static FValeWalk Walk;
        static bool bRunning=false;
        static const bool Gully=FParse::Param(Args,TEXT("Greywash"));
        static int32 Waypoint=0;
        if (Stage==1)
        {
            if (Elapsed<.85) return;
            Assert(Walk.Read(),TEXT("SurveyFile"));
            if (bFailed) { Finish();return; }
            if (Paths)
            {
                Assert(Walk.Inspect(Person),TEXT("Passages"));
                const double Reach=AValeWorld::SurveyMetres(GetWorld())*50.-450.;
                for (const int32 Axis : {0,1})
                for (const int32 Sign : {-1,1})
                {
                    FVector From(0.,0.,50000.),To=From;
                    From[Axis]=Sign*(Reach-150.);
                    To[Axis]=Sign*(Reach+150.);
                    FHitResult Edge;
                    Assert(GetWorld()->LineTraceSingleByChannel(Edge,From,To,ECC_Pawn)
                        && Edge.GetActor()==Valley.Get(),TEXT("SurveyEdge"));
                }
            }
            if (!Hike) { Finish();return; }
            Key(EKeys::W);
            Next();return;
        }
        if (Stage==2)
        {
            int32 Visit=0;
            bool bSprint=false;
            const auto Result=Walk.Steer(PC,Person,DeltaSeconds,bSprint,Visit);
            if (Gully && Visit) Waypoint=Visit;
            if (Gully && (Waypoint==2 || Waypoint==3 || Waypoint>=7 || Waypoint==1)) bSprint=false;
            if (bSprint!=bRunning)
            {
                Key(EKeys::LeftShift,bSprint?IE_Pressed:IE_Released);
                bRunning=bSprint;
            }
            if (Visit)
            {
                if (Gully)
                {
                    if ((Visit==2 || Visit==7) && !bFirstPerson) Tap(EKeys::V);
                    if (Visit==4 && bFirstPerson) Tap(EKeys::V);
                }
                Capture(FString::Printf(TEXT("Vale_Route%02d_Stop%d"),++Sample,Visit),true);
            }
            if (Result==FValeWalk::EStep::Running && Elapsed<1100.) return;
            Key(EKeys::W,IE_Released);
            if (bRunning) Key(EKeys::LeftShift,IE_Released);
            if (Result!=FValeWalk::EStep::Arrived) Capture(TEXT("Vale_Obstruction"),true);
            Assert(Result==FValeWalk::EStep::Arrived,TEXT("Walk"));
            if (Gully)
            {
                const FVector Here=Person->GetActorLocation();
                Assert(Sample==8 && FVector::Dist2D(Here,FVector(15900,-32500,7400))<495. &&
                    Here.Z>7250. && Here.Z<7650. && Motion->IsMovingOnGround(),TEXT("SpringArrival"));
            }
            Next();return;
        }
        if (Elapsed>1.) Finish();
        return;
    }
    if (MillVisit)
    {
        // Two separate processes per world. Approach the residents at their
        // live positions, then use the normal interaction and Slate controls.
        constexpr int32 Iona=0, Tom=1;
        static const bool Linked=FParse::Param(Args,TEXT("ValeAI"));
        const auto& S=Valley->State();
        if (Stage==1 && Linked && !S.bConnected && Elapsed<18.) return;
        if ((MillDay!=1 && MillDay!=2) || S.Day!=MillDay || S.People.Num()!=3 ||
            Linked!=S.bConnected || !Valley->CanDiscussMill(Tom) ||
            Valley->CanDiscussMill(Iona) || Valley->CanAsk())
        {
            Assert(false,TEXT("MillWorld")); Finish(); return;
        }
        auto Approach=[&](int32 Target)
        {
            const FVector Goal=Valley->ResidentAt(Target);
            const FVector Here=Goal+(Target==Tom?FVector(-205,0,108):FVector(0,203,109));
            const FRotator Aim(-10.,(Goal-Here).Rotation().Yaw-13.,0.);
            Motion->StopMovementImmediately();
            Assert(Person->TeleportTo(Here,FRotator(0,Aim.Yaw,0),false,false),TEXT("MillApproach"));
            PC->SetControlRotation(Aim);
            Motion->SetMovementMode(MOVE_Falling);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        };
        auto Waiting=[&](double Delay)
        {
            return Elapsed<Delay || FScreenshotRequest::IsScreenshotRequested() ||
                ((S.bMeetingQueued || S.bAwaitingReply) && Elapsed<16.);
        };
        if (Stage==1)
        {
            if (Elapsed<.8) return;
            Assert(!S.bCarryingGrain && S.MillDueMinute==INDEX_NONE &&
                S.People[Tom].Meetings==(MillDay==1?0:2) && S.Flour==(MillDay==1?5:7),
                TEXT("MillBefore"));
            if (!bFirstPerson) Tap(EKeys::V);
            if (MillDay==2)
            {
                Assert(S.People[Tom].LastHelpDay==1 && S.People[Iona].Meetings==2,TEXT("MillRemembered"));
                Stage=4;
            }
            Approach(MillDay==1?Iona:Tom);
        }
        else if (Stage==2)
        {
            if (Waiting(2.1)) return;
            Assert(Valley->Nearby()==Iona && Motion->IsMovingOnGround(),TEXT("MillFarmer"));
            Tap(EKeys::E);
        }
        else if (Stage==3)
        {
            if (Waiting(.9)) return;
            Assert(S.People[Iona].Meetings==1 && !S.bCarryingGrain,TEXT("MillOffer"));
            Tap(EKeys::E);
        }
        else if (Stage==4)
        {
            if (Waiting(.9)) return;
            Assert(S.People[Iona].Meetings==2 && S.bCarryingGrain,TEXT("MillCarry"));
            Approach(Tom);
        }
        else if (Stage==5)
        {
            if (Waiting(2.1)) return;
            Assert(Valley->Nearby()==Tom && Motion->IsMovingOnGround(),TEXT("MillInReach"));
            if (MillDay==1)
            {
                Tap(EKeys::T);
                FString Blocked;
                Assert(Explorer::Conversation::MillForCheck(Conversation,true,Blocked) &&
                    Blocked.Contains(TEXT("leave the grain")) && S.bCarryingGrain &&
                    !S.People[Tom].Meetings && !S.bMeetingQueued,TEXT("MillNoImplicitTrade"));
                CloseConversation();
                Tap(EKeys::E);
            }
        }
        else if (Stage==6)
        {
            if (Waiting(1.15)) return;
            Assert(!S.bMeetingQueued && !S.bCarryingGrain && S.People[Tom].LastHelpDay==1 &&
                S.People[Tom].Meetings==MillDay && S.MillDueMinute==INDEX_NONE,TEXT("MillHandoff"));
            if (MillDay==1) Capture(TEXT("Vale_MillHandoff"),true);
        }
        else if (Stage==7)
        {
            if (Waiting(.65)) return;
            Tap(EKeys::T);
            Assert(Conversing(),TEXT("MillPanel"));
        }
        else if (Stage==8)
        {
            if (Waiting(.62)) return;
            FString Initial;
            Assert(Explorer::Conversation::MillForCheck(Conversation,true,Initial) &&
                S.bAwaitingReply==Linked && S.People[Tom].Meetings==MillDay+1,TEXT("MillQuestion"));
        }
        else if (Stage==9)
        {
            if (Waiting(1.52)) return;
            FString Shown;
            const bool bAnswer=Explorer::Conversation::MillForCheck(Conversation,false,Shown) &&
                !S.bMeetingQueued && !S.bAwaitingReply && S.People[Tom].Meetings==MillDay+1 &&
                (MillDay==1 ? S.MillDueMinute!=INDEX_NONE && Shown.Contains(TEXT("stones turn")) :
                    S.MillDueMinute==INDEX_NONE && Shown.Contains(TEXT("7 measures")));
            Assert(bAnswer,TEXT("MillVisible"));
            Assert(Valley->Drives.Num()==1 &&
                ValeLedger::MillMatches(Valley->Drives[0].Readout(),S),TEXT("MillSlate"));
            const FTCHARToUTF8 Text(*Shown);
            const auto Signature=FSHA1::HashBuffer(Text.Get(),Text.Length());
            UE_LOG(LogTemp,Display,TEXT("VALE_MILL day %d link %d meetings %d trust %d flour %d due %d sha1 %s"),
                S.Day,Linked,S.People[Tom].Meetings,S.People[Tom].Trust,S.Flour,S.MillDueMinute,*Signature.ToString());
            Capture(MillDay==1?TEXT("Vale_MillPromise"):TEXT("Vale_MillReturn"),true);
        }
        else if (Stage==10)
        {
            if (Waiting(.9)) return;
            if (MillDay==2 || Linked)
            {
                CloseConversation();
                Assert(!Conversing(),TEXT("MillClosed"));
                if (Linked || bFailed) { Finish();return; }
                // Skip the first day's job and join the same inspection below.
                Stage=17;
            }
            else
            {
                // Tom must be free to leave the conversation and collect his sack.
                Assert(Valley->Life.ReviewMillShift(),TEXT("MillShift"));
            }
        }
        else
        {
            auto* Worker=Cast<UValeResidentMesh>(Valley->Walkers[Tom].Mesh.Get());
            const auto* Mill=Valley->Places.Find(TEXT("Mill"));
            if (!Worker || !Mill || Elapsed>23.)
            {
                UE_LOG(LogTemp,Display,TEXT("VALE_MILL stalled at %d stock %d flour %d"),Stage,S.MillStock,S.Flour);
                Assert(false,TEXT("MillWorker")); Finish();return;
            }
            if (Stage==11)
            {
                if (S.People[Tom].SecondsLeft>2.f) return;
                if (Conversing()) CloseConversation();
                Assert(!Conversing(),TEXT("MillClosed"));
                Assert(Worker->AtSkid() && S.MillStock==3 && S.Flour==5,TEXT("MillSkid"));
                const FVector Aim=Valley->ResidentAt(Tom)+FVector(32.,0.,105.);
                PC->SetControlRotation((Aim-Person->GetPawnViewLocation()).Rotation());
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
            else if (Stage==12)
            {
                if (S.MillDueMinute!=INDEX_NONE) return;
                Assert(Worker->HandledLoad() && S.MillStock==2 && S.Flour==6,TEXT("MillStockChange"));
            }
            else if (Stage==13)
            {
                if (Waiting(1.7)) return;
                Assert(Worker->HandledLoad() && Worker->WasRecentlyRendered(.53f),TEXT("MillLift"));
                Capture(TEXT("Vale_MillLift"),true);
            }
            else if (Stage==14)
            {
                if (Waiting(1.6)) return;
                const FVector Stand=Mill->Foot+FVector(373.,-72.,153.);
                const FVector Aim=Mill->Foot+FVector(716.5,-134.8,142.);
                const FRotator Facing(-5.,(Aim-Stand).Rotation().Yaw,0.);
                Motion->StopMovementImmediately();
                Assert(Person->TeleportTo(Stand,FRotator(0.,Facing.Yaw,0.),false,false),TEXT("MillDoor"));
                Motion->SetMovementMode(MOVE_Falling);
                PC->SetControlRotation(Facing);
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
            else if (Stage==15)
            {
                if (!Worker->Pouring()) return;
                double Grip=0.,Angle=0.;
                Assert(Worker->CheckPour(Grip,Angle) && Motion->IsMovingOnGround() &&
                    Worker->WasRecentlyRendered(.53f) && S.MillStock==2 && S.Flour==6,TEXT("MillPour"));
                UE_LOG(LogTemp,Display,TEXT("VALE_MILL grip %.2f cm tilt %.1f deg stock %d flour %d"),
                    Grip,Angle,S.MillStock,S.Flour);
                Capture(TEXT("Vale_MillPour"),true);
            }
            else if (Stage==16)
            {
                if (Waiting(1.47)) return;
                const FVector Stand=Mill->Foot+FVector(553.,19.,153.);
                const FVector Aim=Mill->Foot+FVector(758.,-233.,244.);
                const FRotator Facing=(Aim-Stand).Rotation();
                Motion->StopMovementImmediately();
                Assert(Valley->Drives.Num()==1 && Valley->PitWheels.Num()==1 &&
                    Valley->PitWheels[0].IsValid() && !Valley->PitWheels[0]->IsCollisionEnabled() &&
                    Person->TeleportTo(Stand,FRotator(0.,Facing.Yaw,0.),false,false),TEXT("MillDrive"));
                Motion->SetMovementMode(MOVE_Falling);
                PC->SetControlRotation(FRotator(9.,Facing.Yaw,0.));
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
            else if (Stage==17)
            {
                const auto& Drive=Valley->Drives[0];
                if (Drive.AtHead()<4) return;
                Assert(Drive.Inspect(false) && Motion->IsMovingOnGround() &&
                    S.MillStock==2 && S.Flour==6,TEXT("MillHoist"));
                Capture(TEXT("Vale_MillHoist"),true);
            }
            else if (Stage==18)
            {
                if (MillDay==1)
                {
                    if (Waiting(5.)) return;
                    Assert(Valley->Drives[0].Inspect(true) && S.MillStock==2 &&
                        S.Flour==6 && !Worker->Feeding(),TEXT("MillDrained"));
                }
                // Stand at the same board after work and on tomorrow's visit.
                const FVector Stand=Mill->Foot+FVector(559.,-184.,151.);
                Motion->StopMovementImmediately();
                Assert(Person->TeleportTo(Stand,FRotator(0.,-44.,0.),false,false),TEXT("MillReadout"));
                Motion->SetMovementMode(MOVE_Falling);
                PC->SetControlRotation(FRotator(0.,-44.,0.));
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
            else if (Stage==19)
            {
                if (Waiting(2.5)) return;
                Assert(ValeLedger::MillMatches(Valley->Drives[0].Readout(),S) &&
                    S.Flour==5+MillDay && Motion->IsMovingOnGround(),TEXT("MillBalance"));
                UE_LOG(LogTemp,Display,TEXT("VALE_BOARD day %d sacks %d flour %d"),S.Day,S.MillStock,S.Flour);
                Capture(TEXT("Vale_MillBalance"),true);
            }
            else
            {
                if (Waiting(.85)) return;
                Finish(); return;
            }
        }
        if (bFailed) { Finish();return; }
        Next();return;
    }
    if (AnswerCheck)
    {
        // Only this development link accepts the fixed question. Every
        // reply still traverses the ordinary consent, queue and Slate path.
        static FString Greeting;
        static double Submitted=0.,Received=0.;
        static bool bPendingShot=false;
        const auto& S=Valley->State();
        constexpr int32 Nell=2;
        if (Stage==1)
        {
            if (Elapsed<.6 || (!Valley->CanAsk() && Elapsed<18.)) return;
            Assert(Valley->CanAsk() && S.bConnected && S.People.Num()==3 &&
                S.People[Nell].Id==TEXT("nell") && !S.People[Nell].Meetings && !S.bCarryingGrain,TEXT("AnswerLink"));
            if (bFailed) { Finish();return; }
            const FVector Goal=Valley->ResidentAt(Nell);
            // This shoulder rises 28 cm from Nell's mark. Let the visitor
            // settle from just above it with a clear view over the reeds.
            const FVector Here=Goal+FVector(-205.,40.,153.);
            const FRotator Aim(-18.,(Goal-Here).Rotation().Yaw-13.,0.);
            if (!bFirstPerson) Tap(EKeys::V);
            Motion->StopMovementImmediately();
            Assert(Person->TeleportTo(Here,FRotator(0.,Aim.Yaw,0.),false,false),TEXT("AnswerApproach"));
            PC->SetControlRotation(Aim);
            Motion->SetMovementMode(MOVE_Falling);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        else if (Stage==2)
        {
            if (Elapsed<2.1) return;
            Assert(Valley->Nearby()==Nell && Motion->IsMovingOnGround(),TEXT("AnswerInReach"));
            if (bFailed) { Finish();return; }
            Tap(EKeys::T);
            Assert(Explorer::Conversation::AnswerForCheck(Conversation,true,Greeting) && S.bAwaitingReply,
                   TEXT("AnswerPending"));
            Submitted=Now;
        }
        else if (Stage==3)
        {
            if (S.bConnected && S.bAwaitingReply && Now-Submitted<100.)
            {
                if (!bPendingShot && Elapsed>.28)
                {
                    Capture(TEXT("Vale_AnswerPending"),true);
                    bPendingShot=true;
                }
                return;
            }
            if (!Received) Received=Now;
            FString Displayed;
            const bool bReplied=S.bConnected && !S.bAwaitingReply && S.People.IsValidIndex(Nell) &&
                S.People[Nell].Meetings==1 && !S.bCarryingGrain &&
                Explorer::Conversation::AnswerForCheck(Conversation,false,Displayed) &&
                !Displayed.Equals(Greeting,ESearchCase::CaseSensitive);
            if ((!bReplied && Now-Received<.9) || Now-Received<.32 ||
                FScreenshotRequest::IsScreenshotRequested()) return;
            Assert(bReplied,TEXT("AnswerVisible"));
            if (bReplied)
            {
                // A digest for exact UTF-8 comparison. No dialogue, token or
                // request body in the game log.
                const FTCHARToUTF8 VisibleText(*Displayed);
                const auto Signature=FSHA1::HashBuffer(VisibleText.Get(),VisibleText.Length());
                UE_LOG(LogTemp,Display,TEXT("VALE_ANSWER nell sha1 %s wait %.2f seconds"),
                    *Signature.ToString(),Received-Submitted);
            }
            Capture(bReplied?TEXT("Vale_Answer"):TEXT("Vale_AnswerFallback"),true);
        }
        else
        {
            if (Elapsed<.84 || FScreenshotRequest::IsScreenshotRequested()) return;
            CloseConversation();
            Assert(!Conversing(),TEXT("AnswerClosed"));
            Finish();return;
        }
        if (bFailed && Stage<3) { CloseConversation();Finish();return; }
        Next();return;
    }
    if (Social)
    {
        int32 Series=0;
        const auto& S=Valley->State();
        if (Chapter<1 || Chapter>3 || S.People.Num()!=3 || !FParse::Value(Args,TEXT("ValeSeries="),Series) ||
            Series<=0 || FParse::Param(Args,TEXT("ValeServer")))
        {
            Assert(false,TEXT("ItineraryConfig")); Finish(); return;
        }
        const int32 Target=Chapter==2?1:0;
        const auto& Local=S.People[Target];
        if (Stage==1)
        {
            if (Elapsed<.58) return;
            Assert(S.bCarryingGrain==(Chapter==2),TEXT("InventoryBefore"));
            Assert(S.People[0].Meetings==(Chapter==1?0:2),TEXT("OldMeetings"));
            if (Chapter==3) Assert(S.People[0].Trust>=6 && S.People[1].Trust>=6,TEXT("RememberHelp"));
            const FVector Goal=Valley->ResidentAt(Target);
            const FVector Here=Goal+(Target==1?FVector(-205,0,108):FVector(0,203,109));
            const FRotator Aim(-5,(Goal-Here).Rotation().Yaw,0);
            Motion->StopMovementImmediately();
            Assert(Person->TeleportTo(Here,FRotator(0,Aim.Yaw,0),false,false),TEXT("Approach"));
            PC->SetControlRotation(Aim);
            Motion->SetMovementMode(MOVE_Falling);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        else if (Stage==2)
        {
            if (Elapsed<2.1) return;
            Assert(Valley->Nearby()==Target && Motion->IsMovingOnGround(),TEXT("ResidentInReach"));
            if (Chapter==1 && FParse::Param(Args,TEXT("ValeConversationCheck")))
                Assert(CheckConversation(),TEXT("LocalConversation"));
            Tap(EKeys::E);
        }
        else if (Stage==3)
        {
            if (Elapsed<1.6) return;
            Assert(Local.Meetings==(Chapter==3?3:1),TEXT("Conversation"));
            UE_LOG(LogTemp,Display,TEXT("VALE_TALK series %d chapter %d %s"),Series,Chapter,*Valley->Notice());
            Capture(FString::Printf(TEXT("Vale_Meeting%d"),Chapter),true);
        }
        else if (Stage==4)
        {
            if (Elapsed<1.) return;
            if (Chapter==1) Tap(EKeys::E);
        }
        else if (Stage==5)
        {
            if (Elapsed<.95) return;
            Assert(!Valley->Notice().IsEmpty() && S.bCarryingGrain==(Chapter==1),TEXT("InventoryAfter"));
            Assert(S.People[0].Meetings==(Chapter==3?3:2),TEXT("NewMeetings"));
            if (Chapter==3) Assert(Valley->Notice().Contains(TEXT("grain through")),TEXT("MemoryInSpeech"));
            UE_LOG(LogTemp,Display,TEXT("VALE_TALK meetings %d trust %d cargo %d %s"),Local.Meetings,
                Local.Trust,S.bCarryingGrain,*Valley->Notice());
            Capture(FString::Printf(TEXT("Vale_After%d"),Chapter),true);
        }
        else
        {
            if (Elapsed<.7) return;
            Finish();return;
        }
        Next();return;
    }
    if (Belfry)
    {
        static bool bCrossed=false;
        if (!bCrossed)
        {
            const auto* Tower=Valley->Signals.FindRef(TEXT("Tower")).Get();
            const auto* Bell=Valley->Signals.FindRef(TEXT("Bell")).Get();
            const auto* Line=Valley->Signals.FindRef(TEXT("Pull")).Get();
            const auto* Vane=Valley->Signals.FindRef(TEXT("Vane")).Get();
            if (!Tower || !Bell || !Line || !Vane) { Assert(false,TEXT("BellFrame")); Finish(); return; }
            const FVector Base=Tower->GetActorLocation();
            const FVector Offset=Person->GetActorLocation()-Base;
            static double MinVane=180.,MaxVane=-180.;
            const double Heading=Vane->GetActorRotation().Yaw;
            MinVane=FMath::Min(MinVane,Heading);
            MaxVane=FMath::Max(MaxVane,Heading);
            if (Stage==1)
            {
                if (Elapsed<.61) return;
                Motion->StopMovementImmediately();
                Person->SetActorLocationAndRotation(Base+FVector(-416.,0.,128.),FRotator::ZeroRotator,
                    false,nullptr,ETeleportType::TeleportPhysics);
                Motion->SetMovementMode(MOVE_Falling);
                if (!bFirstPerson) Tap(EKeys::V);
                PC->SetControlRotation(FRotator::ZeroRotator);
                PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
            else if (Stage==2)
            {
                if (Elapsed<2.87) return;
                Assert(Motion->IsMovingOnGround() && bFirstPerson,TEXT("BellApproach"));
                Capture(TEXT("Vale_BellEntry"),false);
            }
            else if (Stage==3)
            {
                if (Elapsed<.57) return;
                Key(EKeys::W);
            }
            else if (Stage==4)
            {
                if (Offset.X<-83. && Elapsed<4.2) return;
                Key(EKeys::W,IE_Released);
                Assert(FMath::Abs(Offset.X)<90. && FMath::Abs(Offset.Y)<34.,TEXT("ArchEntry"));
            }
            else if (Stage==5)
            {
                if (Elapsed<.8) return;
                Assert(Valley->NearbySignal()==TEXT("Tower"),TEXT("BellInReach"));
                PC->SetControlRotation(FRotator(-7.,21.,0.));
                Tap(EKeys::E);
            }
            else if (Stage==6)
            {
                if (Elapsed<.57) return;
                const double Since=GetWorld()->GetTimeSeconds()-Valley->StrikeTime;
                UE_LOG(LogTemp,Display,TEXT("VALE_BELL swing %.2f delay %.2f position %s"),
                    Bell->GetActorRotation().Pitch,Since,*Offset.ToCompactString());
                Assert(Since>=0 && Since<.5 && FMath::Abs(Bell->GetActorRotation().Pitch)>4.,TEXT("BellRings"));
                const double Lift=Line->GetActorLocation().Z-Base.Z-109.5;
                const double Angle=FMath::DegreesToRadians(Bell->GetActorRotation().Pitch);
                UE_LOG(LogTemp,Display,TEXT("VALE_PULL lift_cm %.3f radius_cm %.3f vane_deg %.2f..%.2f"),
                    Lift,FMath::Abs(Angle)>.001 ? Lift/Angle : 0.,MinVane,MaxVane);
                Assert(FMath::Abs(Lift)>6. && FMath::Abs(Lift-93.5*Angle)<.03,TEXT("BellPull"));
                Assert(MinVane>40. && MaxVane<98. && MaxVane-MinVane>.5,TEXT("WeatherVane"));
                Assert(Valley->Notice().Contains(TEXT("stroke")),TEXT("BellWarning"));
                Capture(TEXT("Vale_BellRope"),true);
            }
            else if (Stage==7)
            {
                if (Elapsed<1.53) return;
                PC->SetControlRotation(FRotator::ZeroRotator);
                Key(EKeys::W);
            }
            else
            {
                if (Offset.X<323. && Elapsed<4.2) return;
                Key(EKeys::W,IE_Released);
                Assert(Offset.X>=323. && FMath::Abs(Offset.Y)<58. && Motion->IsMovingOnGround(),TEXT("ArchExit"));
                bCrossed=true;
                Stage=0;
            }
            Next(); return;
        }
    }
    if (Aerial || Scenery || Story || Bend || Bed || Belfry)
    {
        // Absolute survey poses avoid the shoulder rig changing the reference of
        // a comparison. Heights are metres above the old mill gauge datum.
        struct FCamera {double X,Y,Z,Yaw,Pitch;float Fov;};
        static constexpr FCamera WatchCameras[]={
            {25.4,-12.1,10.86,-16,11,94}, {26.5,-19.3,10.69,62,2,80},
            {19.53,-6.45,11.02,-27.9,17,68}, {33.18,-13.32,11.14,12.,3.,79},
            {29.65,-7.41,12.42,-62,49,71}, {33.81,-9.6,20.23,-100,-7.,69},
            {37.5,-11.67,10.84,113.,1.3,65}, {38.,1.,11.67,-108.,-13.,75},
            {29.84,2.1,8.29,-92.,-1.,88}, {16.,-1.6,8.41,-5.,4.,72},
            {-198.9,12.41,8.31,108,11,78}, {-203.4,11.5,8.78,57,9,83}
        };
        static constexpr FCamera RiverCameras[]={
            {8,-5,32.3,0,-90,84}, {8,-5,87.3,0,-90,84}, {8,-5,15.3,0,-90,84},
            {14,-5,15.3,0,-90,84}, {110,-13,75,0,-90,77}, {129,-12,16.5,-18,6,94},
            {1,9,12.37,-14,-4,78}, {22,-1.2,9.3,16,-7,84}
        };
        static constexpr FCamera LandscapeCameras[]={
            {1.5,8.8,12.3,-13,-2,76}, {38,1.4,11.67,3,3,81},
            {71,9.8,10.96,-134,0,74}, {114,2.5,14.31,-30,9,78},
            {28,-33.5,10.75,-137,-3,75}, {38,19,11.65,46,-1,88},
            {14,-130,22.45,141,-4,82}, {-149,-55,8.03,136,2,80},
            {-79,63,7.86,49,0,77}, {51,163,83.8,-107,-19,84},
            {110,142,61.1,-124,-16,75}, {-55,88,137.,-38,-41,74},
            {287,-29,66.4,-60,2,84}, {-198,-67,44.,-24,-19,85}
        };
        // Look up each actual channel at eye level, across its walls, then
        // down from the brow and back toward the inhabited part of the valley.
        static constexpr FCamera GorgeCameras[]={
            {145.09,-304.53,66.94,-55,19,71}, {155.24,-319.59,73.31,-55,11,77},
            {153.63,-317.22,72.31,125,-6,82}, {137.53,-293.90,62.46,-121,34,73},
            {122.71,-278.03,55.85,-64,21,79}, {98.89,-252.49,46.45,-58,17,82},
            {29,-208,97.,-42,-8,66}, {147,-265,171.,-133,-49,78},
            {445.09,-133.98,95.03,-6,27,73}, {462.67,-135.34,103.57,-7,14,76},
            {430.43,-124.79,87.65,-41,21,84}, {423.75,-110.47,83.23,132,-7,72},
            {364.83,-98.12,62.84,1,14,74}, {342,-46,101.,-46,-9,73},
            {-81,102,19.,44,16,63}, {-43,39,66.,63,-13,70},
            {51,163,83.8,-107,-19,84}, {-79,63,7.86,49,0,77},
            {6.2,-160.31,19.92,-112,-13,70},{-.51,-163.74,17.92,-30,3,68},
            {157.42,-322.26,74.22,-60,11,65},{466.15,-135.45,105.13,-9,12,65},
            {149.85,-313.49,70.34,-51,20,73},{145.29,-304.68,66.97,127,-6,75}
        };
        static constexpr FCamera LifeCameras[]={
            {38.6,34.7,11.64,14,-4,64}, {42.4,28.7,11.65,7,0,85},
            {49.7,5.6,10.05,15,-9,73}, {61.5,4.7,9.3,124,3,80},
            {-11.1,-40,10.86,-133,-5,83}, {-15.7,-47.6,11.07,135,-6,89},
            {-27,-28,10.7,74,-5,74}, {25.4,-12.1,10.86,-16,11,94},
            {26.5,-19.3,10.69,62,2,80}, {-152,-64.7,10.38,-142,-4,79},
            {-163.9,-57.4,8.6,12,1,71}, {-88.5,69.9,7.35,81,-5,73},
            {-183.2,-55.65,7.33,106,-10,72}, {-180.6,-53.6,7.1,46,-18,79},
            {-183.7,-23.,1.15,-164,4,91}, {-193.43,-20.4,1.22,10,6,90},
            {-201.1,9.3,6.99,-73,-12,71}, {-198.9,12.41,8.31,108,11,78},
            {-18.231,-46.527,10.949,111.05,-13.16,64}, {64.727,28.732,12.214,150.82,-33.14,69},
            {28.864,23.691,11.992,-45.50,-51.89,59}, {28.305,26.634,11.815,131.62,-12.24,59},
            {-16.026,-45.920,11.026,-34.02,-12.17,62}, {-19.020,-47.660,10.770,129.23,-12.41,59},
            {29.657,24.867,11.906,-101.14,-24.36,58}, {44.145,28.601,11.426,3.8,-11.58,55},
            {52.895,12.769,10.652,-45.76,-5.52,72}
        };
        static constexpr FCamera BedCameras[]={
            {-195.028,-11.170,0,-165,3,74}, {-200.824,-12.723,-1,-165,-5,80},
            {-204.687,-13.758,-2.35,-165,10,78}, {-208.841,-14.871,-2.91,139,-8,79},
            {-209.441,-15.798,-2.85,-115,0,78}, {-204.706,-16.238,-2.1,-26,4,91},
            {-211.456,-25.355,-1.58,69,3,81}, {-199.788,-16.587,2.1,119,-20,83},
            {-205.265,-12.878,-.4,-145,1,73}, {-95.81,92.28,4.54,-24,1,84},
            {-91.620,93.620,4.14,103,10,76}, {-93.29,89.77,4.16,49,9,83},
            {140.368,-17.137,10.86,0,10,85}, {142.66,-18.48,10.61,-41,12,76},
            {-203.111,-10.149,-3.799,-145,1.94,79}, {-102.,97.,4.421,-27.9,-.57,69}
        };
        static constexpr FCamera StudyCameras[]={
            {-354.,54.,82.,0.,-90.,80.f},{-354.,54.,37.,0.,-90.,84.f},
            {-326.,80.,18.5,-136.,-21.,76.f},{-373.,64.,13.,-24.,-16.,82.f},
            {1.5,8.8,12.3,-13,-2,76.f}
        };
        const auto Cameras=Belfry?MakeConstArrayView(WatchCameras):Bed?MakeConstArrayView(BedCameras):Bend?MakeConstArrayView(StudyCameras):
            Aerial?MakeConstArrayView(RiverCameras):Story?MakeConstArrayView(LifeCameras):
            Gorge?MakeConstArrayView(GorgeCameras):MakeConstArrayView(LandscapeCameras);
        const int32 Count=Cameras.Num();
        const auto& C=Cameras[Stage-1];
        if (Sample==0)
        {
            if (Elapsed<.55) return;
            // Survey lenses can sit inside the player's head or right above
            // the start. Hide only that player's components from this view.
            // Keep the normal first-person head rig and actor state intact.
            TInlineComponentArray<UPrimitiveComponent*> SurveyParts;
            Person->GetComponents(SurveyParts,true);
            for (auto* Part : SurveyParts) PC->HiddenPrimitiveComponents.AddUnique(Part);
            SurveyCamera=FTransform(FRotator(C.Pitch,C.Yaw,0),FVector(C.X,C.Y,C.Z)*100.);
            SurveyFOV=C.Fov;
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            UE_LOG(LogTemp,Display,TEXT("VALE_CAMERA %d X=%.2f Y=%.2f Z=%.2f yaw=%.2f pitch=%.2f"),
                Stage,C.X,C.Y,C.Z,C.Yaw,C.Pitch);
            Sample=1;Elapsed=0;return;
        }
        if (Sample==1)
        {
            if (Elapsed<3.6) return;
            // Measure actual projection for landscape surveys. LocalPlayer
            // preserves vertical FOV at a different viewport aspect ratio.
            FSceneViewProjectionData Projection;
            if (auto* Local=PC->GetLocalPlayer(); Local && Viewport && Local->GetProjectionData(Viewport,Projection))
            {
                const FIntRect Bounds=Projection.GetConstrainedViewRect();
                const double Scale=Projection.ProjectionMatrix.M[0][0];
                UE_LOG(LogTemp,Display,TEXT("VALE_LENS %d size %dx%d FOV %.3f fx_px %.2f ratio %.5f"),
                    Stage,Bounds.Width(),Bounds.Height(),SurveyFOV,.5*Bounds.Width()*Scale,
                    Scale*FMath::Tan(FMath::DegreesToRadians(double(SurveyFOV)*.5)));
            }
            Capture(FString::Printf(TEXT("Vale_%s_%02d"),Belfry?TEXT("Bell"):Bed?TEXT("Deep"):Bend?TEXT("Study"):Aerial?TEXT("Water"):Story?TEXT("Life"):Gorge?TEXT("Gorge"):TEXT("Land"),Stage),false);
            Sample=2;Elapsed=0;return;
        }
        if (Elapsed<.6) return;
        if (Stage>=Count){ Finish();return; }
        Sample=0; Next();return;
    }
    if (Profile || View || Tour)
    {
        const int32 Stop=View?Single:Stage;
        if (Sample==0)
        {
            if (Elapsed<.45) return;
            if (Stage>1 || Stop!=1) ExplorerMap(Stop);
            ++Sample; Elapsed=0; return;
        }
        if (Sample==1)
        {
            if (Elapsed<(Profile?4.5:2.6)) return;
            Ground(Stop);
            MixStart();
            ++Sample; Elapsed=0; return;
        }
        if (Sample==2)
        {
            const FVector P=Person->GetActorLocation();
            Csv+=FString::Printf(TEXT("%d,%.4f,%.4f,%.4f,%.4f,%.4f,%d,%d,%.2f,%.2f,%.2f\n"),Stop,Elapsed,Actual*1000.,
                FPlatformTime::ToMilliseconds64(GGameThreadTime),FPlatformTime::ToMilliseconds64(GRenderThreadTime),
                FPlatformTime::ToMilliseconds64(RHIGetGPUFrameCycles()),GNumDrawCallsRHI[0],GNumPrimitivesDrawnRHI[0],P.X,P.Y,P.Z);
            if (Elapsed<(Profile?7.:Listen?6.:.65)) return;
            MixStop(Stop);
            FTextureMemoryStats Tex;
            RHIGetTextureMemoryStats(Tex);
            constexpr double MiB=1048576.;
            const auto& Manager=IStreamingManager::Get().GetRenderAssetStreamingManager();
            UE_LOG(LogTemp,Display,TEXT("VALE_STREAM stop %d pool %.1f required %.1f over %.1f streaming %.1f fixed %.1f RAM %.1f MiB"),
                Stop,Manager.GetPoolSize()/MiB,Manager.GetRequiredPoolSize()/MiB,Manager.GetMemoryOverBudget()/MiB,
                Tex.StreamingMemorySize/MiB,Tex.NonStreamingMemorySize/MiB,FPlatformMemory::GetStats().UsedPhysical/MiB);
            Capture(FString::Printf(TEXT("Vale_%02d"),Stop),false);
            ++Sample; Elapsed=0; return;
        }
        if (Elapsed<.6) return;
        if (Stage>=8 || View)
        {
            FFileHelper::SaveStringToFile(Csv,*(FPaths::ProjectSavedDir()/TEXT("ValeFrames.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            PC->ConsoleCommand(TEXT("stat streaming"));
            Finish(); return;
        }
        Sample=0; Next(); return;
    }
    if (Elapsed<(Stage==11?.28:Stage==3 || Stage==4 || Stage==5?1.6:1.04)) return;
    switch (Stage)
    {
    case 1: ExplorerMap(3); break;
    case 2: Ground(3); Key(EKeys::W); break;
    case 3: Gait(200); Key(EKeys::LeftShift); break;
    case 4: Gait(700); Key(EKeys::LeftShift,IE_Released); break;
    case 5: Gait(200); Key(EKeys::W,IE_Released); Tap(EKeys::V); break;
    case 6: Assert(bFirstPerson,TEXT("V")); Capture(TEXT("Vale_FirstPerson"),false); Tap(EKeys::Escape); break;
    case 7:
        if (Sample==0)
        {
            Assert(UGameplayStatics::IsGamePaused(this),TEXT("Pause"));
            Tap(EKeys::V);
            Sample=1; Elapsed=0.; return;
        }
        Assert(Body.IsValid() && !Body->IsBoneHiddenByName(TEXT("head")),TEXT("PausedHead"));
        PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);
        Sample=0;
        break;
    case 8:
#if PLATFORM_MAC
    {
        // Change the quality through the menu, look at it, then change it back.
        auto Pages=[]{ return IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.Virtual.MaxPhysicalPages"))->GetInt(); };
        if (Sample==0)
        {
            Assert(!bFirstPerson && PausePanel.IsValid(),TEXT("PausedCamera"));
            Assert(Detail()==1,TEXT("QualityDefault"));
            Assert(Explorer::ChangeDetailForCheck(PausePanel) && Detail()==0 && Pages()==2048,TEXT("QualityBalanced"));
            Sample=1; Elapsed=0.; return;
        }
        if (Sample==1)
        {
            Capture(TEXT("Vale_Settings"),true);
            Sample=2; Elapsed=0.; return;
        }
        Assert(Explorer::ChangeDetailForCheck(PausePanel) && Detail()==1 && Pages()==4096,TEXT("QualityHigh"));
        Sample=0;
        Tap(EKeys::Escape); break;
    }
#else
        Assert(!bFirstPerson && PausePanel.IsValid(),TEXT("PausedCamera")); Tap(EKeys::Escape); break;
#endif
    case 9: Assert(!UGameplayStatics::IsGamePaused(this),TEXT("Resume")); ExplorerMap(1); break;
    case 10: Key(EKeys::SpaceBar); break;
    case 11: Assert(Motion->IsFalling() && Person->GetVelocity().Z>0,TEXT("Jump")); Key(EKeys::SpaceBar,IE_Released); break;
    case 12: Key(EKeys::C); break;
    case 13: Assert(Person->bIsCrouched,TEXT("Crouch")); Key(EKeys::C,IE_Released); break;
    case 14: if (Person->bIsCrouched) Tap(EKeys::C); Tap(EKeys::M); break;
    case 15: if (ActiveCharacter!=SelectedCharacter && Elapsed<6.) return;
        Assert(ActiveCharacter==SelectedCharacter,TEXT("Character1")); Capture(TEXT("Vale_Character1"),false); Tap(EKeys::M); break;
    case 16: if (ActiveCharacter!=SelectedCharacter && Elapsed<6.) return;
        Assert(ActiveCharacter==SelectedCharacter,TEXT("Character2")); Capture(TEXT("Vale_Character2"),false); Tap(EKeys::M); break;
    case 17: if (ActiveCharacter!=SelectedCharacter && Elapsed<6.) return;
        Assert(ActiveCharacter==SelectedCharacter,TEXT("CharacterOriginal")); Tap(EKeys::Tab); break;
    case 18: Assert(PausePanel.IsValid() && bMapExpanded,TEXT("OpenSurvey")); Capture(TEXT("Vale_Survey"),true); break;
    case 19:
        if (Sample==0)
        {
            Assert(Explorer::ZoomMapForCheck(PausePanel),TEXT("ChartLayout"));
            Sample=1; Elapsed=0.; return;
        }
        if (Sample==1)
        {
            Capture(TEXT("Vale_SurveyDetail"),true);
            Sample=2; Elapsed=0.; return;
        }
        Assert(Explorer::ClickMapForCheck(PausePanel,2),TEXT("PickStop")); break;
    case 20: Ground(2); Tap(EKeys::H); break;
    case 21: Tap(EKeys::H); PC->ConsoleCommand(TEXT("t.MaxFPS")); break;
    case 22: Finish(); return;
    default: return;
    }
    Next();
}
#endif
