#include "ValeWalk.h"

#if !UE_BUILD_SHIPPING
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

bool FValeWalk::Read()
{
    TArray<FString> Rows;
    const auto Source=FPaths::ProjectSavedDir()/(FParse::Param(FCommandLine::Get(),TEXT("Greywash"))?
        TEXT("ValeChecks/Greywash.csv"):TEXT("ValeChecks/Walks.csv"));
    if (!FFileHelper::LoadFileToStringArray(Rows,*Source) || Rows.IsEmpty() ||
        Rows[0]!=TEXT("group,x,y,z,width") || Rows.Num()>100000)
    {
        UE_LOG(LogTemp,Error,TEXT("VALE_PATH Expected a current walks.py survey at %s"),*Source);
        return false;
    }
    TSet<int32> Visits;
    for (int32 I=1; I<Rows.Num(); ++I)
    {
        TArray<FString> Fields;
        if (Rows[I].ParseIntoArray(Fields,TEXT(","),false)!=5) return false;
        int32 Group=0;
        FVector P(0.);
        if (!LexTryParseString(Group,*Fields[0]) || !LexTryParseString(P.X,*Fields[1]) ||
            !LexTryParseString(P.Y,*Fields[2]) || !LexTryParseString(P.Z,*Fields[3]) ||
            Group==0 || Group < -9 || P.ContainsNaN() || P.GetAbsMax()>60000.) return false;
        if (Group>0) Checks.Add({Group,P});
        else
        {
            Targets.Add({-1-Group,P});
            if (Group < -1) Visits.Add(-1-Group);
        }
    }
    UE_LOG(LogTemp,Display,TEXT("VALE_PATH %d probes and %d steering targets through %d places"),
        Checks.Num(),Targets.Num(),Visits.Num());
    return Checks.Num()>0 && Visits.Num()==8;
}

bool FValeWalk::Inspect(ACharacter* Player) const
{
    const auto* Movement=Player->GetCharacterMovement();
    const auto* Capsule=Player->GetCapsuleComponent();
    const float Radius=Capsule->GetScaledCapsuleRadius();
    const float Height=Capsule->GetScaledCapsuleHalfHeight();
    const auto Channel=Capsule->GetCollisionObjectType();
    FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeLane),false,Player);
    TArray<AActor*> Attached;
    Player->GetAttachedActors(Attached,true,true);
    Query.AddIgnoredActors(Attached);
    UWorld* World=Player->GetWorld();
    // Check floor and headroom separately. Ignore shallow steps at the toes,
    // respecting the player's actual walking surface and response channels.
    const float Step=FMath::Clamp(Movement->MaxStepHeight,12.f,44.f);
    const auto Shape=FCollisionShape::MakeCapsule(Radius,Height-Step*.5f);
    FString Report(TEXT("route,x,y,ground,actual,gradeZ,issue,actor,mesh,instance\n"));
    int32 Last=0,Errors=0;
    FVector Previous(0.);
    double Distance=0.;
    for (const auto& Probe:Checks)
    {
        FHitResult Floor,Obstacle;
        const FVector X=Probe.P;
        const bool bFloor=World->LineTraceSingleByChannel(Floor,X+FVector(0,0,Step+2.),
            X-FVector(0,0,58.),Channel,Query,Responses);
        const FVector Foot=bFloor?Floor.ImpactPoint:X;
        const FVector Centre=Foot+FVector(0,0,Height+Step*.5+2.);
        const auto From=Last==Probe.Route?Previous:Centre;
        if (Last==Probe.Route) Distance+=FVector::Distance(From,Centre);
        const bool bHit=World->SweepSingleByChannel(Obstacle,From,Centre,FQuat::Identity,Channel,Shape,Query,Responses);
        const TCHAR* Issue=!bFloor?TEXT("Void"):!Movement->IsWalkable(Floor)?TEXT("Slope"):
            bHit?TEXT("Blocked"):FMath::Abs(From.Z-Centre.Z)>Step?TEXT("Step"):TEXT("");
        const auto& Hit=bHit?Obstacle:Floor;
        const auto* Component=Cast<UStaticMeshComponent>(Hit.GetComponent());
        const UStaticMesh* Mesh=Component?Component->GetStaticMesh():nullptr;
        const auto Row=FString::Printf(TEXT("%d,%.1f,%.1f,%.1f,%.1f,%.3f,%s,%s,%s,%d\n"),
            Probe.Route,X.X,X.Y,X.Z,Foot.Z,Floor.ImpactNormal.Z,Issue,*GetNameSafe(Hit.GetActor()),
            *GetNameSafe(Mesh),Hit.Item);
        Report+=Row;
        if (*Issue && ++Errors<=25) UE_LOG(LogTemp,Display,TEXT("VALE_PATH %s"),*Row.TrimEnd());
        Last=Probe.Route;
        Previous=Centre;
    }
    const auto Path=FPaths::ProjectSavedDir()/TEXT("ValeChecks/Passage.csv");
    const bool bWrote=FFileHelper::SaveStringToFile(Report,*Path,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    UE_LOG(LogTemp,Display,TEXT("VALE_PATH %.1f m, %d checks, %d issues, capsule %.1f / %.1f cm, step %.1f cm"),
        Distance/100.,Checks.Num(),Errors,Radius,Height,Step);
    return !Errors && bWrote;
}

FValeWalk::EStep FValeWalk::Steer(APlayerController* PC,ACharacter* Player,float Dt,bool& bSprint,int32& Visit)
{
    Visit=0;
    const auto Here=Player->GetActorLocation();
    while (Index<Targets.Num())
    {
        const auto& Next=Targets[Index];
        const double D=FVector::Dist2D(Here,Next.P);
        if (D < 108.)
        {
            Best=1.e10;
            Stalled=0;
            ++Index;
            if (Next.Route)
            {
                UE_LOG(LogTemp,Display,TEXT("VALE_WALK Reached %d at %s"),Next.Route,*Here.ToCompactString());
                Visit=Next.Route;
                break;
            }
            continue;
        }
        if (D<Best-4.) { Best=D; Stalled=0; }
        else Stalled+=Dt;
        if (Stalled>4.5f || D>850.)
        {
            UE_LOG(LogTemp,Display,TEXT("VALE_WALK Blocked at %s on node %d, target %s distance %.0f"),
                *Here.ToCompactString(),Index,*Next.P.ToCompactString(),D);
            return EStep::Stuck;
        }
        break;
    }
    if (Index==Targets.Num()) return EStep::Arrived;
    const FVector P=Targets[Index].P;
    FVector ToTarget=(P-Here).GetSafeNormal2D();
    // Ease to walking pace for tight bends before pressing on up the track.
    double Bend=1.;
    if (Targets.IsValidIndex(Index+1))
    {
        const FVector Beyond=Targets[Index+1].P;
        Bend=ToTarget.Dot((Beyond-P).GetSafeNormal2D());
        if (Bend>.80 && FVector::Dist2D(Here,Beyond)<325.)
            ToTarget=(Beyond-Here).GetSafeNormal2D();
    }
    const auto Look=PC->GetControlRotation();
    const FRotator Desired(-7.,ToTarget.Rotation().Yaw,0.);
    const double Angle=FMath::Abs(FMath::FindDeltaAngleDegrees(Look.Yaw,Desired.Yaw));
    bSprint=Bend>.78 && Angle<26.;
    PC->SetControlRotation(FMath::RInterpConstantTo(Look,Desired,Dt,290.f));
    return EStep::Running;
}
#endif
