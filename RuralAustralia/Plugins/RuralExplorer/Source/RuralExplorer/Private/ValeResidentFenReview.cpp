#include "ValeResidentMesh.h"

#if !UE_BUILD_SHIPPING
#include "ValeWorld.h"
#include "ValeResidentFenLayout.inl"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetSystemLibrary.h"
#include "UnrealClient.h"

// Two launches and the production checkpoint. No actor is installed, removed
// or repositioned by the check except the observer pawn and its camera.
void UValeResidentMesh::ReviewHarvest(AValeWorld& World,FValeLife& Life,APlayerController& PC,float Dt,int32 Chapter)
{
    auto& O=Review;
    if (O.Step<0) return;
    auto Finish=[&](bool bPass,const TCHAR* Why)
    {
        if (O.Camera.IsValid())
        {
            AActor* Restore=O.Previous.Get();
            if (!Restore) Restore=PC.GetPawn();
            if (Restore)
            {
                PC.SetViewTarget(Restore);
                if (PC.PlayerCameraManager) PC.PlayerCameraManager->SetGameCameraCutThisFrame();
                bPass&=PC.GetViewTarget()==Restore;
            }
            O.Camera->Destroy();
        }
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK Fen%d %s %s step %d"),Chapter,bPass?TEXT("PASS"):TEXT("FAIL"),Why,O.Step);
        O.Step=-1;
        UE_LOG(LogTemp,Display,TEXT("VALE_RUN %s"),bPass?TEXT("PASS"):TEXT("FAIL"));
        UKismetSystemLibrary::QuitGame(&World,&PC,EQuitPreference::Quit,false);
    };
    ACharacter* Visitor=Cast<ACharacter>(PC.GetPawn());
    const FValeState& State=World.State();
    if (!Visitor || State.bConnected || State.People.Num()!=3 || (Chapter!=1 && Chapter!=2))
        return Finish(false,TEXT("Setup"));
    auto* Move=Visitor->GetCharacterMovement();
    O.Time+=FMath::Min(.13f,Dt);
    if (!O.Step)
    {
        if (O.Time<3.6f) return;
        O.Previous=PC.GetViewTarget();
        FActorSpawnParameters Options;
        Options.ObjectFlags|=RF_Transient;
        ACameraActor* Lens=GetWorld()->SpawnActor<ACameraActor>(Visitor->GetActorLocation(),FRotator::ZeroRotator,Options);
        if (!Lens) return Finish(false,TEXT("Camera"));
        Lens->GetCameraComponent()->SetConstraintAspectRatio(false);
        Lens->GetCameraComponent()->SetFieldOfView(59.f);
        O.Camera=Lens;
        O.Time=0;
        O.Step=Chapter==1?1:4;
        O.FirstMeeting=State.People[2].Meetings;
    }
    if (O.Step>Chapter*3) return Finish(true,TEXT("harvest"));
    const int32 I=O.Step-1;
    static const TCHAR* Views[]={TEXT("Beds"),TEXT("Refuge"),TEXT("Cut"),TEXT("Frame"),TEXT("Screen"),TEXT("Regrowth")};
    static const FVector Foot[]={
        {-8010.,6470.,717.7},{-8010.,6470.,717.7},{-8450.,6583.,697.3},
        {-1440.,-3710.,1032.8},{-1440.,-3710.,1032.8},{-7940.,6500.,717.7}
    };
    static const FVector Cameras[]={
        {-8480.,6290.,800.},{-8178.,6335.,804.},{-8446.,6350.,722.},
        {-913.,-3574.,1102.},{-1077.,-3490.,1107.},{-8496.,6424.,750.}
    };
    static const FVector Targets[]={
        {-8220.,6717.,694.},{-8194.,6727.,681.},{-8220.,6640.,689.},
        {-1122.,-3990.,1032.},{-1264.,-4019.,1053.},{-8194.,6800.,682.}
    };
    if (!O.Camera.IsValid()) return Finish(false,TEXT("LostLens"));
    if (!O.bPositioned)
    {
        const FRotator Facing(0.,(Targets[I]-Foot[I]).Rotation().Yaw,0.);
        Move->StopMovementImmediately();
        if (!Visitor->TeleportTo(Foot[I],Facing,false,false)) return Finish(false,TEXT("Arrival"));
        PC.SetControlRotation(Facing);
        O.Camera->SetActorLocationAndRotation(Cameras[I],(Targets[I]-Cameras[I]).Rotation());
        PC.SetViewTarget(O.Camera.Get());
        if (PC.PlayerCameraManager) PC.PlayerCameraManager->SetGameCameraCutThisFrame();
        if (O.Step==2 && (World.Nearby()!=2 || !World.Hint().ToString().Contains(TEXT("Mark the nesting")) ||
            !World.Interact() || !World.Notice().Contains(TEXT("red wool")))) return Finish(false,TEXT("Mark"));
        if (!Life.ReviewFen(O.Step)) return Finish(false,TEXT("Chronology"));
        O.bPositioned=true;
        O.Time=0;
        return;
    }
    const float Settle=O.Step==3?1.08f:O.Step==5?1.5f:2.41f;
    if (O.Time<Settle) return;
    if (!O.bCaptured)
    {
        if (PC.GetViewTarget()!=O.Camera.Get() || !Move->IsMovingOnGround() ||
            FVector::Dist2D(Visitor->GetActorLocation(),Foot[I])>49. || State.People[2].Meetings!=O.FirstMeeting)
            return Finish(false,TEXT("Visitor"));
        if (!Harvest.Inspect(O.Step)) return Finish(false,TEXT("Crop"));
        const auto& R=State.Rush;
        if (O.Step<=4)
        {
            const EValeWork Work=O.Step==3?EValeWork::ReturnRushes:O.Step==4?EValeWork::Weave:EValeWork::Cut;
            const auto* Tool=O.Step==4?DryRushes.Get():FreshRushes.Get();
            const bool bInView=WasRecentlyRendered(.53f) && Tool && Tool->IsVisible();
            const double Gap=FVector::Dist2D(World.ResidentAt(0),O.Step==4?ValeFen::Weaver:ValeFen::People[0]);
            UE_LOG(LogTemp,Display,TEXT("VALE_FEN hands %d grip %d error %.2f seen %d travel %.1f"),
                O.Step,GripCount,GripError,bInView,Gap);
            if (!bInView || !Holding() || GripCount!=2 || State.People[0].Work!=Work ||
                (O.Step==3?Gap<55. || Gap>260.:Gap>12.)) return Finish(false,TEXT("Worker"));
        }
        if (O.Step<=2 && (World.Nearby()!=2 || FVector::Dist2D(World.ResidentAt(2),ValeFen::People[1])>12.))
            return Finish(false,TEXT("Nest"));
        UE_LOG(LogTemp,Display,TEXT("VALE_FEN step %d day %d tide %d trip %d peg %d cut %d rack %d ready %d screen %d saved %d grain %d"),
            O.Step,State.Day,R.Tide,R.Trip,R.Stake,R.Cut,R.Rack,R.Ready,R.Screen,R.Saved,State.Grain);
        const FString Frame=FString::Printf(TEXT("Vale_Fen%d_%s"),Chapter,Views[I]);
        UE_LOG(LogTemp,Display,TEXT("VALE_SHOT %s"),*Frame);
        FScreenshotRequest::RequestScreenshot(Frame+TEXT(".png"),true,false);
        O.bCaptured=true;
        return;
    }
    if (O.Time>Settle+.92f && !FScreenshotRequest::IsScreenshotRequested())
    {
        O.bCaptured=false;
        O.bPositioned=false;
        O.Time=0;
        ++O.Step;
    }
}
#endif
