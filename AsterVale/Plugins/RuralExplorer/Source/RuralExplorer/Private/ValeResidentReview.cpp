#include "ValeResidentMesh.h"

#if !UE_BUILD_SHIPPING
#include "ValeWorld.h"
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

void UValeResidentMesh::ReviewDay(AValeWorld& World,APlayerController& PC,float Dt)
{
    // One observer, one real pawn. These views use the normal schedule,
    // movement, collision, tools, bone evaluation and interaction path.
    auto& O=Review;
    if (O.Step<0) return;
    auto Finish=[&](bool bPass,const TCHAR* Check)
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
        O.Step=-1;
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK %s %s"),Check,bPass?TEXT("PASS"):TEXT("FAIL"));
        UE_LOG(LogTemp,Display,TEXT("VALE_RUN %s"),bPass?TEXT("PASS"):TEXT("FAIL"));
        UKismetSystemLibrary::QuitGame(&World,&PC,EQuitPreference::Quit,false);
    };
    ACharacter* Visitor=Cast<ACharacter>(PC.GetPawn());
    const FValeState& State=World.State();
    if (!Visitor || State.bConnected || State.People.Num()!=3) return Finish(false,TEXT("WorkersSetup"));
    auto* Move=Visitor->GetCharacterMovement();
    O.Time+=FMath::Min(.13f,Dt);
    if (!O.Step)
    {
        if (O.Time<3.6f) return;
        O.bNight=State.People[0].Work==EValeWork::Sleep;
        O.Previous=PC.GetViewTarget();
        O.FirstMeeting=State.People[0].Meetings;
        FActorSpawnParameters Options;
        Options.ObjectFlags|=RF_Transient;
        ACameraActor* Lens=GetWorld()->SpawnActor<ACameraActor>(Visitor->GetActorLocation(),FRotator::ZeroRotator,Options);
        if (!Lens) return Finish(false,TEXT("WorkersCamera"));
        Lens->GetCameraComponent()->SetConstraintAspectRatio(false);
        Lens->GetCameraComponent()->SetFieldOfView(57.f);
        O.Camera=Lens;
        O.Time=0;
        O.Step=1;
    }
    const int32 Count=O.bNight?6:4;
    if (O.Step>Count) return Finish(true,O.bNight?TEXT("Sleep"):TEXT("Workers"));
    const int32 Scene=O.Step-1;
    const int32 Local=Scene%3;
    UValeResidentMesh* LocalBody=nullptr;
    TInlineComponentArray<UValeResidentMesh*> Residents;
    World.GetComponents(Residents);
    for (auto* Member:Residents) if (Member && Member->Who==Local) LocalBody=Member;
    if (!LocalBody || !O.Camera.IsValid()) return Finish(false,TEXT("WorkersRig"));
    const FVector Feet=World.ResidentAt(Local);
    static const TCHAR* DayNames[]={TEXT("Farm"),TEXT("Mill"),TEXT("Bank"),TEXT("Visitor")};
    static const TCHAR* NightNames[]={TEXT("Greenbank"),TEXT("MillersRow"),TEXT("TollHouse"),
        TEXT("GreenbankFoot"),TEXT("MillersRowFoot"),TEXT("TollHouseFoot")};
    const TCHAR* Name=O.bNight?NightNames[Scene]:DayNames[Scene];

    if (!O.bPositioned)
    {
        static const FVector At[]={{0,392,115},{-387,-85,118},{-336,81,112},{0,203,109}};
        static const FVector Camera[]={{302,22,141},{-315,173,158},{-227,-278,141},{206,145,151}};
        static const FVector Look[]={{12,-7,94},{-8,5,101},{-4,-6,92},{0,49,133}};
        const int32 Index=O.bNight?Local:Scene;
        FVector Stand=Feet+At[Index], Eye=Feet+Camera[Index], Aim=Feet+Look[Index];
        if (O.bNight)
        {
            if (!LocalBody->bHasRoom) return Finish(false,TEXT("WorkersHouse"));
            const auto& Mattress=LocalBody->Bed;
            Stand=Mattress.TransformPosition(FVector(-298.,165.,43.));
            const bool bFoot=Scene>=3;
            // Greenbank hangs corn by the wall to the left of the bed.
            const FVector Toe=Local==0?FVector(-225.,65.,102.):FVector(-233.,-57.,87.);
            Eye=Mattress.TransformPosition(bFoot?Toe:FVector(-96.,197.,76.));
            Aim=Mattress.TransformPosition(bFoot?FVector(-9.,0.,17.):FVector(22.,0.,18.));
        }
        const FRotator Facing(0,(Aim-Stand).Rotation().Yaw,0);
        Move->StopMovementImmediately();
        if (!Visitor->TeleportTo(Stand,Facing,false,false)) return Finish(false,TEXT("WorkersApproach"));
        Move->SetMovementMode(MOVE_Falling);
        PC.SetControlRotation(Facing);
        O.Camera->SetActorLocationAndRotation(Eye,(Aim-Eye).Rotation());
        PC.SetViewTarget(O.Camera.Get());
        if (PC.PlayerCameraManager) PC.PlayerCameraManager->SetGameCameraCutThisFrame();
        O.Time=0.f;
        O.bPositioned=true;
        O.bSpoke=false;
        O.Travel=0.;
        return;
    }
    if (!O.bNight && Scene==3 && !O.bSpoke && O.Time>1.3f)
    {
        if (World.Nearby()!=0 || !World.Interact()) return Finish(false,TEXT("WorkersMeeting"));
        O.bSpoke=true;
    }
    const FVector Wrist=LocalBody->GetSocketLocation(TEXT("hand_r"));
    if (O.Time<.68f) O.PreviousWrist=Wrist;
    else O.Travel=FMath::Max(O.Travel,(Wrist-O.PreviousWrist).Size());
    if (O.Time<3.08f) return;
    if (!O.bCaptured)
    {
        const FVector Position=LocalBody->GetSocketLocation(TEXT("head"));
        const double Range=(Visitor->GetPawnViewLocation()-Position).Size();
        const bool bHere=PC.GetViewTarget()==O.Camera.Get() && Move->IsMovingOnGround() &&
                         Range<640. && LocalBody->WasRecentlyRendered(.53f);
        if (O.bNight)
        {
            const FVector Offset=LocalBody->Bed.InverseTransformPosition(Position);
            const bool bLying=LocalBody->Asleep() && LocalBody->CheckBlanket() &&
                (!LocalBody->Hat.IsValid() || !LocalBody->Hat->IsVisible()) && World.Nearby()!=Local &&
                Offset.X>36. && Offset.X<94. && FMath::Abs(Offset.Y)<31. && Offset.Z>=0. && Offset.Z<39.;
            UE_LOG(LogTemp,Display,TEXT("VALE_ROOM %s head %s here %d asleep %d"),Name,*Offset.ToCompactString(),bHere,bLying);
            if (!bHere || !bLying) return Finish(false,TEXT("WorkersPillow"));
        }
        else
        {
            const auto& R=State.People[Local];
            const bool bPlace=R.Place==(Local==0?EValePlace::Field:Local==1?EValePlace::Mill:EValePlace::Bank);
            const bool bGreeting=Scene!=3 || (World.Nearby()==0 && !World.Notice().IsEmpty() &&
                R.Meetings==O.FirstMeeting+1 && LocalBody->Attentive>.88f &&
                LocalBody->GetRightVector().Dot((Visitor->GetActorLocation()-Feet).GetSafeNormal2D())>.94);
            const bool bHandling=LocalBody->Holding() && LocalBody->GripCount>=(Local==2?1:2);
            UE_LOG(LogTemp,Display,TEXT("VALE_WORK %s grip %d error %.2f wrist %.2f cm here %d contact %d greeting %d"),
                   Name,LocalBody->GripCount,LocalBody->GripError,O.Travel,bHere,bHandling,bGreeting);
            if (!bHere || !bPlace || !bHandling || !bGreeting || (Scene!=3 && O.Travel<.66))
                return Finish(false,TEXT("WorkersContact"));
        }
        const FString Frame=FString(TEXT("Vale_Workers_"))+Name;
        UE_LOG(LogTemp,Display,TEXT("VALE_SHOT %s"),*Frame);
        FScreenshotRequest::RequestScreenshot(Frame+TEXT(".png"),true,false);
        O.bCaptured=true;
        return;
    }
    if (O.Time>3.74f)
    {
        O.bPositioned=false;
        O.bCaptured=false;
        O.Time=0.f;
        ++O.Step;
    }
}
#endif
