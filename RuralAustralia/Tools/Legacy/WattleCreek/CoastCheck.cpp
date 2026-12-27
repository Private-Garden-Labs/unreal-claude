#include "ExplorerViewport.h"

#if !UE_BUILD_SHIPPING
#include "VillageDemo.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "UnrealClient.h"

namespace Explorer { bool ClickMapForCheck(TSharedPtr<SWidget> Panel,int32 Key); }

void UExplorerViewport::CheckCoast(float DeltaSeconds,APlayerController* PC)
{
    static int32 Step=0,Errors=0;
    static float Age=0;
    static TWeakObjectPtr<ACameraActor> Camera;
    auto* Player=Cast<ACharacter>(PC->GetPawn());
    if(!Player || !Office())return;
    Age+=DeltaSeconds;
    if(FParse::Param(FCommandLine::Get(),TEXT("CoastFilm")))
    {
        // Fixed-step camera passes. Warm up each new view before capturing the
        // moving surface so that temporal reflections have history at the cut.
        if(Age<2.5)return;
        struct FPass { FVector Start,End,Look,Finish; float Fov; };
        const FPass Passes[]={
            {{-138,-73,117},{-188,-166,95},{-253,-287,64},{-245,-299,75},78},
            {{-229,-218,42},{-234,-222,40.5},{-234,-254,47},{-235,-252,45},85},
            {{-302,24,4.7},{-305,14,2.4},{-304,-5,2.2},{-304,-5,2.1},71},
            {{-108,203,111},{-131,260,86},{-200,305,1},{-185,351,1},72},
            {{92,345,1.52},{83,347,1.73},{35,417,6},{31,421,5},68}
        };
        constexpr int32 Warm=24,Frames=84;
        const int32 Pass=Step/(Frames+Warm),Local=Step%(Frames+Warm);
        if(Pass>=UE_ARRAY_COUNT(Passes)){QuitGame();return;}
        const auto& Move=Passes[Pass];
        if(!Camera.IsValid())
        {
            Camera=GetWorld()->SpawnActor<ACameraActor>();
            PC->SetViewTarget(Camera.Get());
        }
        if(Local==0)
        {
            Camera->GetCameraComponent()->SetFieldOfView(Move.Fov);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        const double T=FMath::Max(0.,double(Local-Warm+1)/Frames);
        const FVector From=FMath::Lerp(Move.Start,Move.End,T);
        Camera->SetActorLocationAndRotation(From*100,(FMath::Lerp(Move.Look,Move.Finish,T)-From).Rotation());
        if(Local>=Warm)FScreenshotRequest::RequestScreenshot(false);
        ++Step;
        return;
    }
    const auto Check=[&](bool Ok){
        if(!Ok)
        {
            ++Errors;
            UE_LOG(LogTemp,Error,TEXT("CoastCheck step %d at %s"),Step,*Player->GetActorLocation().ToString());
        }
    };
    const auto Key=[&](FKey K){
        InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,IE_Pressed,1.f,false,FPlatformTime::Cycles64()));
    };
    const auto Shot=[&](){PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
    const auto Validate=[&](int32 Stop){
        FVector Goal;
        FRotator Facing;
        auto* Move=Player->GetCharacterMovement();
        Check(!PausePanel && AVillageDemo::DestinationPose(GetWorld(),Stop,Goal,Facing) &&
            FVector::Dist(Player->GetActorLocation(),Goal)<36 && Move->IsMovingOnGround());
        UE_LOG(LogTemp,Display,TEXT("CoastCheck %d %s on %s"),Stop,*Player->GetActorLocation().ToString(),
            *GetNameSafe(Move->CurrentFloor.HitResult.GetActor()));
    };
    if(Step==0)
    {
        if(Age<3)return;
        GEngine->Exec(GetWorld(),TEXT("t.MaxFPS"));
        Key(EKeys::M);
    }
    else if(Step==1)
    {
        if(Age<.4)return;
        Shot();
    }
    else if(Step<=16)
    {
        const int32 Target=4+(Step-2)/3;
        switch((Step-2)%3)
        {
        case 0:
            if(Age<.3)return;
            if(!Explorer::ClickMapForCheck(PausePanel,Target)){Check(false);ExplorerMap(Target);}
            break;
        case 1:
            if(Age<1.6f)return;
            Validate(Target);
            Check(ShowMiniMap());
            Shot();
            break;
        case 2:
            if(Age<.25)return;
            Key(Target==8?EKeys::Escape:EKeys::M);
            break;
        }
    }
    else if(Step==17)
    {
        if(Age<.3)return;
        Shot();
    }
    else if(Step==18)
    {
        if(Age<.25)return;
        Check(Explorer::ClickMapForCheck(PausePanel,6));
        Key(EKeys::H);
        Check(!ShowMiniMap());
        double Prev=0;
        bool Continuous=true;
        for(int32 I=-1500;I<=1500;I+=12)
        {
            const FVector P(-30400+I,-400,0);
            FHitResult Floor;
            FCollisionQueryParams Query(SCENE_QUERY_STAT(DroversDeck),false,Player);
            if(!GetWorld()->LineTraceSingleByChannel(Floor,P+FVector(0,0,350),P-FVector(0,0,100),ECC_Pawn,Query)
               || (I>-1500 && FMath::Abs(Floor.ImpactPoint.Z-Prev)>12.))Continuous=false;
            Prev=Floor.ImpactPoint.Z;
        }
        Check(Continuous);
        // Check for collision with the old fence and stock road below the span.
        FHitResult Obstruction;
        Check(!GetWorld()->LineTraceSingleByChannel(Obstruction,FVector(-30200,-1400,99),
            FVector(-30200,1300,99),ECC_Pawn,FCollisionQueryParams(SCENE_QUERY_STAT(DroversChannel),false,Player)));
    }
    else if(Step<=23)
    {
        if(Age<(Step==19?.8:1.55))return;
        if(Step==19)
        {
            Validate(6);
            Camera=GetWorld()->SpawnActor<ACameraActor>();
            Camera->GetCameraComponent()->SetFieldOfView(72);
            PC->SetViewTarget(Camera.Get());
        }
        else FScreenshotRequest::RequestScreenshot(false);
        const FVector Eyes[]={{-228,-218,42},{-301,21,5.1},{-110,208,120},{-94,-30,236},{86,348,1.3}};
        const FVector Focus[]={{-234,-254,47},{-305,-5,1.8},{-185,319,2},{-253,-217,26},{36,423,7}};
        const int32 I=Step-19;
        Camera->SetActorLocationAndRotation(Eyes[I]*100,(Focus[I]-Eyes[I]).Rotation());
        PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    else if(Step==24)
    {
        if(Age<1.6)return;
        FScreenshotRequest::RequestScreenshot(false);
    }
    else if(Step==25)
    {
        if(Age<.3)return;
        PC->SetViewTarget(Player);
        Key(EKeys::Four);
    }
    else if(Step<=30)
    {
        if(Age<.8)return;
        Validate(Step-22);
        const FKey Stops[]={EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight,EKeys::One};
        Key(Stops[Step-26]);
    }
    else
    {
        if(Age<1)return;
        Validate(1);
        UE_LOG(LogTemp,Display,TEXT("CoastCheck completed with %d errors"),Errors);
        QuitGame();
    }
    Age=0;
    ++Step;
}
#endif
