#include "ExplorerViewport.h"

#if !UE_BUILD_SHIPPING
#include "DistrictSwim.h"
#include "TownSound.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "InputKeyEventArgs.h"
#include "ProceduralMeshComponent.h"
#include "UnrealClient.h"

void UExplorerViewport::CheckSwimming(float DeltaSeconds,APlayerController* PC)
{
    static int32 Step=0,Errors=0;
    static FVector Start;
    static float Time=0;
    static int32 FloatingSteps=0;
    static const bool Film=FParse::Param(FCommandLine::Get(),TEXT("SwimFilm"));
    auto* Player=Cast<ACharacter>(PC->GetPawn());
    auto* Swim=Swimming.Get();
    if(!Player || !Swim || !Body.IsValid() || !Office())return;
    Time+=DeltaSeconds;
    auto* Move=Player->GetCharacterMovement();
    const FVector P=Player->GetActorLocation();
    const auto Key=[&](FKey K,bool Down=true){
        InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,Down?IE_Pressed:IE_Released,
            Down?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    const auto Check=[&](bool Ok){
        if(!Ok)
        {
            ++Errors;
            UE_LOG(LogTemp,Error,TEXT("SwimCheck step %d failed at %s"),Step,*P.ToString());
        }
    };
    const auto Next=[&](){
        UE_LOG(LogTemp,Display,TEXT("SwimCheck %d after %.2f s at %s, swimming %d depth %.0f velocity %s drift %s"),
            Step,Time,*P.ToString(),Swim->Active(),Swim->Depth,*Swim->Speed.ToString(),*Swim->Drift.ToString());
        ++Step;Time=0;
    };
    const auto Shot=[&](){if(!Film)PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
    if(Film && ((Step==2 && Swim->Age>1.3 && Swim->Active()) || (Step>=3 && Step<=6) ||
        (Step>=8 && Step<=9) || (Step>=13 && Step<=14) || (Step>=19 && Step<=20) ||
        (Step==23 && Time>1.2 && Time<6.7) || Step==24))
    {
        TownSound::FilmFrame();
        FScreenshotRequest::RequestScreenshot(false);
    }
    switch(Step)
    {
    case 0:
        if(Time<2.2)return;
        GEngine->Exec(GetWorld(),TEXT("t.MaxFPS"));
        ExplorerMap(8);Next();break;
    case 1:
        if(Time<1.6)return;
        Shot();Key(EKeys::W);Next();break;
    case 2:
        if(P.Y<36200 && Time<16)return;
        Check(Swim->Active() && P.Y>36190 && Swim->Pose.Effort>.9);
        Shot();Next();break;
    case 3:
        if(Time<1.2)return;
        Key(EKeys::C);Next();break;
    case 4:
        if(Time<2.05)return;
        Key(EKeys::C,false);
        Check(Swim->Depth>160);
        Shot();Next();break;
    case 5:
        if(Time<1.1)return;
        Key(EKeys::V);Next();break;
    case 6:
        if(Time>.5 && Time-DeltaSeconds<=.5)Shot();
        if(Time<.9)return;
        Check(bFirstPerson && Swim->Subsurface);
        Check(Swim->Shoal->GetProcMeshSection(0) && Swim->Shoal->GetProcMeshSection(0)->ProcVertexBuffer.Num()>0);
        Start=P;ExplorerMenu();Next();break;
    case 7:
        if(Time<.52)return;
        Check(PausePanel.IsValid() && FVector::Dist(P,Start)<7);
        CloseMenu();Key(EKeys::V);Key(EKeys::SpaceBar);Key(EKeys::W);Next();break;
    case 8:
        if(Time<2.32)return;
        Key(EKeys::SpaceBar,false);
        Check(!Swim->Subsurface && Swim->Depth<28);
        Shot();Next();break;
    case 9:
        if(Move->IsMovingOnGround() && P.Y>37700 &&
            FMath::Min(Body->GetSocketLocation(TEXT("foot_l")).Z,Body->GetSocketLocation(TEXT("foot_r")).Z)>P.Z-64)
            ++FloatingSteps;
        if(P.Y<38350 && Time<13)return;
        Key(EKeys::W,false);
        UE_LOG(LogTemp,Display,TEXT("SwimCheck high foot frames on landing %d"),FloatingSteps);
        Check(!Swim->Active() && P.Y>=38350 && FloatingSteps<4);
        Next();break;
    case 10:
        if(Time>.8 && Time-DeltaSeconds<=.8)Shot();
        if(Time<1)return;
        Check(Move->IsMovingOnGround() && FMath::IsNearlyEqual(Player->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight(),94.f));
        ExplorerMap(6);ExplorerCharacter(1);Next();break;
    case 11:
        if(Time<1.8)return;
        {
            const auto F=FWaterField::At({-30400,-2200,0},0.);
            Player->SetActorLocationAndRotation({F.Mid+210,-2200,F.Level-38},FRotator(0,90,0),false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(-7,90,0));
        }
        Next();break;
    case 12:
        if(Time<1.3)return;
        Check(Swim->Active() && SelectedCharacter==1);
        Start=P;Shot();Next();break;
    case 13:
        if(Time<5)return;
        Check(P.Y>Start.Y+350 && Swim->Active() && Swim->Pose.Effort<.1);
        Shot();Key(EKeys::C);Next();break;
    case 14:
        if(Time<1.65)return;
        Key(EKeys::C,false);
        Check(Swim->Depth>120);
        Shot();Next();break;
    case 15:
        if(Time<.5)return;
        ExplorerMap(8);ExplorerCharacter(2);Next();break;
    case 16:
        if(Time<1.7)return;
        Check(!Swim->Active() && Move->IsMovingOnGround() && SelectedCharacter==2);
        Player->SetActorLocationAndRotation({11700,37900,-225},FRotator(0,90,0),false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation(FRotator(-10,90,0));
        Key(EKeys::W);Key(EKeys::LeftShift);Next();break;
    case 17:
        if(Time<2.6)return;
        Check(Swim->Active() && Swim->Speed.Size2D()>180);
        Shot();Key(EKeys::LeftShift,false);Key(EKeys::W,false);Next();break;
    case 18:
        if(Time<.9)return;
        PC->SetControlRotation(FRotator(-6,0,0));
        Key(EKeys::D);Key(EKeys::C);Next();break;
    case 19:
        if(Time<2.55)return;
        Check(Swim->Depth>200);
        Key(EKeys::C,false);
        Shot();Next();break;
    case 20:
        if(Time<1.35)return;
        Check(Swim->Active() && Swim->Pose.Effort>.9 && Swim->Speed.Y>110);
        Shot();Key(EKeys::D,false);Next();break;
    case 21:
        if(Time<.27)return;
        ExplorerMap(5);Next();break;
    case 22:
        if(Time<1.6)return;
        {
            const auto F=FWaterField::At({-23300,-25900,0},0.);
            Player->SetActorLocationAndRotation({F.Mid,-25900,F.Level-40},FRotator(0,90,0),false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(-11,90,0));
        }
        Next();break;
    case 23:
        // Wait for the swimmer to clear the curtain and move into the pool.
        // Check progress again downstream so a snag on spray cannot pass.
        if(Time<9.9)return;
        Check(P.Y>-24500 && P.Z<3570 && Swim->Active() && Swim->Speed.Y>40);
        Start=P;
        PC->SetControlRotation(FRotator(2,-90,0));
        Next();break;
    case 24:
        if(Time<3.2)return;
        Check(P.Y>Start.Y+155 && Swim->Active());
        if(Film)TownSound::EndFilm();
        Shot();Next();break;
    case 25:
        if(Time<.32)return;
        ExplorerMap(1);Next();break;
    case 26:
        if(Time<1.3)return;
        Check(!Swim->Active() && Move->IsMovingOnGround() && !PC->IsMoveInputIgnored());
        UE_LOG(LogTemp,Display,TEXT("SwimCheck completed with %d errors"),Errors);
        QuitGame();Next();break;
    }
}
#endif
