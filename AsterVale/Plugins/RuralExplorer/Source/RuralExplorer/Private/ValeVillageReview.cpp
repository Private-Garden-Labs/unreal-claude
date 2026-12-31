#include "ValeVillage.h"

#if !UE_BUILD_SHIPPING
#include "ValeNeighbourMesh.h"
#include "ValeWorld.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetSystemLibrary.h"
#include "UnrealClient.h"

using Weirfold::Village::Deed;
using Weirfold::Village::Errand;
using Weirfold::Village::Wish;
using EWhere=Weirfold::Village::Spot;

void FValeVillage::Stage(int32 Minute,int32 Rain,bool bMove)
{
    // Let the ordinary clock run on to this minute when it is still ahead,
    // so the sun and the lamps agree with the people.
    for (int32 I=0; I<500; ++I)
    {
        const double Ahead=Minute-World->State().Hour*60.;
        if (Ahead<1.) break;
        World->Life.Tick(float(FMath::Clamp(Ahead*1.6,1.,60.)));
    }
    Review.bStaged=false;
    Review.Scene=Scene();
    Review.Scene.Minute=Minute;
    Review.Scene.Rain=Rain;
    Review.Scene.Closed=0;
    Review.bStaged=true;
    for (int32 Who=0; Who<Bodies.Num(); ++Who)
    {
        FBody& B=Bodies[Who];
        // Keep the first friendly wave out of the pictures of people at work.
        B.Greeted=Now();
        if (!bMove) continue;
        B.Wish=Wish::Continue;
        Place(Who,SpotFor(Who,Weirfold::Village::Now(Who,Review.Scene)));
    }
}

void FValeVillage::Stand(FName Node,const FVector& Toward,bool bShown)
{
    // The real visitor is always near, for distances, sight and sound. Out of
    // the frame it is only hidden, never removed.
    auto* Person=Cast<ACharacter>(World->Player->GetPawn());
    const auto* There=World->Places.Find(Node);
    if (!Person || !There) { Review.bPass=false; return; }
    const FRotator Facing(0.,(Toward-There->Foot).Rotation().Yaw,0.);
    Person->GetCharacterMovement()->StopMovementImmediately();
    Person->TeleportTo(There->Foot+FVector(0,0,Person->GetSimpleCollisionHalfHeight()+8.),Facing,false,true);
    Person->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    World->Player->SetControlRotation(Facing);
    TArray<AActor*> Worn;
    Person->GetAttachedActors(Worn,true,true);
    Worn.Add(Person);
    for (AActor* Piece:Worn) Piece->SetActorHiddenInGame(!bShown);
}

bool FValeVillage::Frame(const FVector& Subject,const FVector& Front,double Distance,double Rise,float Lens)
{
    // Take the most frontal view that no wall, post or roof gets in the way of.
    APlayerController* PC=World->Player.Get();
    if (!Review.Camera.IsValid())
    {
        FActorSpawnParameters Options;
        Options.ObjectFlags|=RF_Transient;
        Review.Camera=World->GetWorld()->SpawnActor<ACameraActor>(Subject,FRotator::ZeroRotator,Options);
        if (!Review.Camera.IsValid()) return false;
        Review.Camera->GetCameraComponent()->SetConstraintAspectRatio(false);
        Review.Before=PC->GetViewTarget();
    }
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeVillageLens),false,World);
    Query.AddIgnoredActor(PC->GetPawn());
    FVector Eye=Subject;
    bool bClear=false;
    for (const double Range:{1.,.78,.6})
    {
        for (const double Turn:{28.,-28.,52.,-52.,78.,-78.,104.,-104.,134.,-134.,165.})
        {
            const FVector Out=Front.GetSafeNormal2D().RotateAngleAxis(Turn,FVector::ZAxisVector);
            Eye=Subject+Out*Distance*Range+FVector(0,0,Rise);
            bClear=!World->GetWorld()->LineTraceTestByChannel(Subject+FVector(0,0,20.),Eye+Out*24.,ECC_Visibility,Query) &&
                !World->GetWorld()->LineTraceTestByChannel(Subject-FVector(0,0,34.),Eye,ECC_Visibility,Query);
            if (bClear) break;
        }
        if (bClear) break;
    }
    Review.Camera->GetCameraComponent()->SetFieldOfView(Lens);
    Review.Camera->SetActorLocationAndRotation(Eye,(Subject-Eye).Rotation());
    PC->SetViewTarget(Review.Camera.Get());
    if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    return bClear;
}

void FValeVillage::Measure(float Seconds)
{
    // Half a second at a time, so one long frame cannot decide it.
    Review.Window+=Seconds;
    // Only count strides on a straight stretch, not the turn before them.
    auto Striding=[this](int32 Who)
    {
        const FVector Front=Bodies[Who].Mesh->GetRightVector();
        return Neighbours[Who].bMoving && FVector2D(Front.X,Front.Y).Dot(Bodies[Who].Ahead)>.94;
    };
    for (int32 Who=0; Who<Bodies.Num(); ++Who) Review.bSteady[Who]&=Striding(Who);
    if (Review.Window<.5f) return;
    const FVector Visitor=FootOf(INDEX_NONE);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeVillageSole),false,World);
    Query.AddIgnoredActor(World->Player->GetPawn());
    for (int32 Who=0; Who<Bodies.Num(); ++Who)
    {
        const FVector Foot=Neighbours[Who].Foot;
        if (Review.bSteady[Who])
        {
            const double Speed=FVector::Dist2D(Foot,Review.From[Who])/Review.Window;
            Review.Slowest=FMath::Min(Review.Slowest,Speed);
            Review.Fastest=FMath::Max(Review.Fastest,Speed);
        }
        FHitResult Hit;
        if (FVector::DistSquared2D(Foot,Visitor)<FMath::Square(5000.) &&
            World->GetWorld()->LineTraceSingleByChannel(Hit,Foot+FVector(0,0,80),Foot-FVector(0,0,150),ECC_Pawn,Query))
        {
            Review.Deepest=FMath::Max(Review.Deepest,Hit.ImpactPoint.Z-Foot.Z);
            Review.Highest=FMath::Max(Review.Highest,Foot.Z-Hit.ImpactPoint.Z);
        }
        Review.From[Who]=Foot;
        Review.bSteady[Who]=Striding(Who);
    }
    Review.Window=0.f;
}

void FValeVillage::Witness(float Seconds)
{
    // One observer and one real pawn. Everything here uses the ordinary
    // routine, paths, movement and poses at a chosen hour.
    enum : int32 { Survey, Loft, Fold, Shore, Square, Stall, Speech, Company, Rain, Dusk, Night, Done };
    auto& R=Review;
    if (R.Step>=Done) return;
    APlayerController* PC=World->Player.Get();
    auto Check=[&](const TCHAR* Name,bool bGood,const FString& Detail=FString())
    {
        R.bPass&=bGood;
        UE_LOG(LogTemp,Display,TEXT("VALE_CHECK %s %s %s"),Name,bGood?TEXT("PASS"):TEXT("FAIL"),*Detail);
        return bGood;
    };
    auto Finish=[&]
    {
        R.Step=Done;
        if (AActor* Restore=R.Before.IsValid()?R.Before.Get():PC->GetPawn())
        {
            PC->SetViewTarget(Restore);
            if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        if (R.Camera.IsValid()) R.Camera->Destroy();
        UE_LOG(LogTemp,Display,TEXT("VALE_RUN %s"),R.bPass?TEXT("PASS"):TEXT("FAIL"));
        UKismetSystemLibrary::QuitGame(World,PC,EQuitPreference::Quit,false);
    };
    auto Capture=[&](const TCHAR* Suffix)
    {
        const FString Name=FString(TEXT("Vale_Village_"))+Suffix;
        UE_LOG(LogTemp,Display,TEXT("VALE_SHOT %s"),*Name);
        FScreenshotRequest::RequestScreenshot(Name+TEXT(".png"),false,false);
        R.bShot=true;
        R.Time=0.f;
    };
    auto Front=[&](int32 Who){ return Bodies[Who].Mesh->GetRightVector(); };
    auto Middle=[&](int32 Who,double Height){ return Neighbours[Who].Foot+FVector(0,0,Height); };
    auto Settled=[&](int32 Who,EWhere Where)
    {
        const Errand Task{0,Where,Weirfold::Village::Now(Who,R.Scene).Work,""};
        return !Neighbours[Who].bMoving && Bodies[Who].Route.IsEmpty() && Bodies[Who].Node==SpotFor(Who,Task).Node;
    };
    auto Next=[&]
    {
        ++R.Step;
        R.Time=0.f;
        R.bShot=false;
    };
    const float Step=FMath::Min(Seconds,.15f);
    R.Time+=Step;
    R.Total+=Step;
    if (R.Total>97.f)
    {
        Check(TEXT("VillageTime"),false,FString::Printf(TEXT("still on step %d"),R.Step));
        return Finish();
    }
    // The picture needs a moment to reach the disk before the view changes.
    constexpr float Written=.5f;

    switch (R.Step)
    {
        case Survey:
        {
            if (R.Time<3.6f) return;
            int32 Here=0;
            for (int32 Who=0; Who<Neighbours.Num(); ++Who) Here+=Neighbours[Who].bPresent && Bodies[Who].Mesh.IsValid();
            if (!Check(TEXT("VillagePresent"),Here==Weirfold::Village::Count,FString::Printf(TEXT("%d neighbours"),Here)) ||
                !Cast<ACharacter>(PC->GetPawn())) { R.bPass=false; return Finish(); }

            // Every standing place of anybody, from every neighbour's own bed.
            TSet<FName> Stands,Walked;
            int32 Lost=0;
            for (int32 Who=0; Who<Bodies.Num(); ++Who)
                for (int32 Where=1; Where<int32(EWhere::Limit); ++Where)
                    for (const auto& Day:Weirfold::Village::Folk[Who].Day)
                        if (Day.Until && int32(Day.Where)==Where) Stands.Add(SpotFor(Who,Day).Node);
            for (int32 Who=0; Who<Bodies.Num(); ++Who)
            {
                Stands.Add(SpotFor(Who,{0,EWhere::Awning,Deed::Shelter,""}).Node);
                Stands.Add(SpotFor(Who,{0,EWhere::Home,Deed::Rest,""}).Node);
            }
            for (int32 Who=0; Who<Bodies.Num(); ++Who)
            {
                const FName Home=SpotFor(Who,{0,EWhere::Home,Deed::Sleep,""}).Node;
                for (const FName Stand:Stands)
                {
                    const TArray<FName> Way=World->RouteTo(Home,Stand);
                    Lost+=Way.IsEmpty() && Stand!=Home;
                    Walked.Append(Way);
                }
            }
            Check(TEXT("VillageRoutes"),!Lost,FString::Printf(TEXT("%d places, %d unreachable, %d nodes"),Stands.Num(),Lost,Walked.Num()));

            FCollisionQueryParams Query(SCENE_QUERY_STAT(ValeVillageGround),false,World);
            Query.AddIgnoredActor(PC->GetPawn());
            int32 Bad=0;
            for (const FName Node:Walked)
            {
                const FVector Foot=World->Places[Node].Foot;
                FHitResult Hit;
                const bool bFloor=World->GetWorld()->LineTraceSingleByChannel(Hit,Foot+FVector(0,0,120),Foot-FVector(0,0,160),ECC_Pawn,Query);
                if (bFloor && Hit.ImpactNormal.Z>.66 && FMath::Abs(Hit.ImpactPoint.Z-Foot.Z)<60.) continue;
                if (++Bad<=6) UE_LOG(LogTemp,Display,TEXT("Vale neighbour path %s at %s has %s, normal %.2f, off by %.0f cm"),
                    *Node.ToString(),*Foot.ToCompactString(),bFloor?TEXT("a steep floor"):TEXT("no floor"),
                    Hit.ImpactNormal.Z,bFloor?Hit.ImpactPoint.Z-Foot.Z:0.);
            }
            Check(TEXT("VillageGround"),!Bad,FString::Printf(TEXT("%d of %d nodes off the ground"),Bad,Walked.Num()));
            Next();
            Stage(500,0,true);
            Stand(TEXT("LoftLane"),Neighbours[3].Foot,false);
            Frame(Middle(3,112.),Front(3),235.,34.,52.f);
            return;
        }
        case Loft:
            if (!R.bShot) { if (R.Time>4.2f) Capture(TEXT("Corin")); return; }
            if (R.Time<Written) return;
            Check(TEXT("VillageCorin"),Settled(3,EWhere::Loft),Neighbours[3].Activity);
            Next();
            Stand(TEXT("Fell26"),Neighbours[0].Foot,false);
            Frame(Middle(0,112.),Front(0),270.,36.,54.f);
            return;
        case Fold:
            if (!R.bShot) { if (R.Time>5.4f) Capture(TEXT("Wren")); return; }
            if (R.Time<Written) return;
            Check(TEXT("VillageWren"),Settled(0,EWhere::Fold),Neighbours[0].Activity);
            // Ask her down to the square, a longer walk than her promise lasts.
            Agree(0,Wish::Square);
            Next();
            Stand(TEXT("JettyMid"),Neighbours[1].Foot,false);
            Frame(Middle(1,108.),Front(1),265.,30.,56.f);
            return;
        case Shore:
            if (!R.bShot)
            {
                R.Scene.Minute=500+FMath::Min(Weirfold::Village::WishMinutes+5,int32(R.Time*9.f));
                if (R.Time>5.4f) Capture(TEXT("Osric"));
                return;
            }
            if (R.Time<Written) return;
            Check(TEXT("VillageErrand"),Bodies[0].Wish==Wish::Square && Neighbours[0].bMoving && Bodies[0].Goal!=NAME_None,
                FString::Printf(TEXT("%d minutes on, %s"),R.Scene.Minute-500,*Neighbours[0].Activity));
            Check(TEXT("VillageOsric"),Settled(1,EWhere::Shore),Neighbours[1].Activity);
            Next();
            Stage(730,0,true);
            Stand(TEXT("StallWay"),Neighbours[2].Foot,false);
            // From the green, with the exchange, the stalls and the wall seat.
            Frame(FVector(4450.,3080.,1105.),FVector(-1.,-.35,0.),830.,150.,74.f);
            return;
        case Square:
        {
            if (!R.bShot) { if (R.Time>4.4f) Capture(TEXT("Square")); return; }
            if (R.Time<Written) return;
            int32 Here=0;
            for (int32 Who=0; Who<Bodies.Num(); ++Who) Here+=Settled(Who,EWhere::Square);
            Check(TEXT("VillageSquare"),Here==Bodies.Num(),FString::Printf(TEXT("%d in the square"),Here));
            Next();
            Frame(Middle(2,112.),Front(2),225.,30.,50.f);
            return;
        }
        case Stall:
            if (!R.bShot) { if (R.Time>2.6f) Capture(TEXT("Maud")); return; }
            if (R.Time<Written) return;
            Check(TEXT("VillageMaud"),Settled(2,EWhere::Square),Neighbours[2].Activity);
            Next();
            Stand(TEXT("SaltWay"),Neighbours[1].Foot,true);
            Attend(1);
            Speak(1,FootOf(INDEX_NONE),6.f);
            {
                const FVector One=Neighbours[1].Foot,Two=FootOf(INDEX_NONE);
                const FVector Between=(Two-One).GetSafeNormal2D();
                Frame((One+Two)*.5+FVector(0,0,122.),FVector(Between.Y,-Between.X,0.),255.,22.,58.f);
            }
            return;
        case Speech:
        {
            if (!R.bShot) { if (R.Time>3.1f) Capture(TEXT("Conversation")); return; }
            if (R.Time<Written) return;
            const FVector Toward=(FootOf(INDEX_NONE)-Neighbours[1].Foot).GetSafeNormal2D();
            const double Faces=Front(1).Dot(Toward);
            Check(TEXT("VillageConversation"),!Neighbours[1].bMoving && Faces>.6,FString::Printf(TEXT("facing %.2f"),Faces));
            Attend(INDEX_NONE);
            Next();
            // Ask Corin along from his seat and wait for him by the green.
            Stand(TEXT("Fell2"),Neighbours[3].Foot,true);
            const bool bAgreed=Agree(3,Wish::Follow);
            Check(TEXT("VillageAgree"),bAgreed && Neighbours[3].bPresent && !Agree(3,Wish::Limit));
            Frame(World->Places[TEXT("Fell1")].Foot+FVector(0,0,110.),FVector(-.4,1.,0.),560.,90.,70.f);
            return;
        }
        case Company:
        {
            Measure(Seconds);
            const double Gap=FVector::Dist2D(Neighbours[3].Foot,FootOf(INDEX_NONE));
            if (!R.bShot)
            {
                if ((Neighbours[3].bMoving || Gap>430. || R.Time<4.f) && R.Time<21.f) return;
                Check(TEXT("VillageFollow"),Gap>150. && Gap<430. && !Neighbours[3].bMoving,
                    FString::Printf(TEXT("%.0f cm away after %.1f s, %s"),Gap,R.Time,*Neighbours[3].Activity));
                return Capture(TEXT("Follow"));
            }
            if (R.Time<Written) return;
            Next();
            // Now the same minute in heavy rain. They walk to shelter themselves.
            Stage(730,760,false);
            Stand(TEXT("StallWay"),Neighbours[2].Foot,false);
            Frame(FVector(4500.,3090.,1110.),FVector(-1.,-.2,0.),760.,120.,74.f);
            return;
        }
        case Rain:
        {
            Measure(Seconds);
            if (R.bShot)
            {
                if (R.Time<Written) return;
                Next();
                Stage(1182,0,true);
                Stand(TEXT("RestPorch"),Neighbours[0].Foot,false);
                const auto* Aisle=World->Places.Find(TEXT("RestAisle"));
                const FVector Look=Aisle?Aisle->Foot-Neighbours[0].Foot:Front(0);
                Frame(Middle(0,84.),Look,300.,52.,66.f);
                return;
            }
            int32 Dry=0;
            for (int32 Who=0; Who<Bodies.Num(); ++Who)
                Dry+=Settled(Who,EWhere::Awning) &&
                    World->RainCover.Roof(Neighbours[Who].Foot+FVector(0,0,205),Neighbours[Who].Foot+FVector(0,0,900))<=1.;
            if ((Dry<Bodies.Num() || R.Time<3.f) && R.Time<24.f) return;
            Check(TEXT("VillageShelter"),Dry==Bodies.Num(),FString::Printf(TEXT("%d under the roof after %.1f s"),Dry,R.Time));
            Check(TEXT("VillageGait"),R.Slowest>50. && R.Fastest<255. && R.Fastest>R.Slowest,
                FString::Printf(TEXT("%.0f to %.0f cm/s"),R.Slowest,R.Fastest));
            Check(TEXT("VillageSoles"),R.Deepest<=5. && R.Highest<=8.,
                FString::Printf(TEXT("%.1f cm deep, %.1f cm high"),R.Deepest,R.Highest));
            return Capture(TEXT("Shelter"));
        }
        case Dusk:
            if (!R.bShot) { if (R.Time>5.2f) Capture(TEXT("Home")); return; }
            if (R.Time<Written) return;
            Check(TEXT("VillageHome"),Settled(0,EWhere::Home) && Neighbours[0].bIndoors && !Neighbours[0].bAsleep,Neighbours[0].Activity);
            Next();
            Stage(1405,0,true);
            {
                // Over the foot of the box bed, from the middle of the room.
                const auto* Hall=World->Places.Find(TEXT("RestHall"));
                Frame(Middle(0,60.),Hall?Hall->Foot-Neighbours[0].Foot:Front(0),230.,95.,68.f);
            }
            return;
        case Night:
        {
            if (!R.bShot) { if (R.Time>3.4f) Capture(TEXT("Night")); return; }
            if (R.Time<Written) return;
            int32 Asleep=0;
            for (const auto& N:Neighbours) Asleep+=N.bAsleep && N.bIndoors && !N.bMoving;
            Check(TEXT("VillageNight"),Asleep==Neighbours.Num() && Bodies[2].bHidden && Bodies[3].bHidden,
                FString::Printf(TEXT("%d asleep"),Asleep));
            Next();
            return Finish();
        }
        default:
            return;
    }
}
#endif
