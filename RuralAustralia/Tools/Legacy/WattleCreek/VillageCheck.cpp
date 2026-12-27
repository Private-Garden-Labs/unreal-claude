#include "ExplorerViewport.h"

#if !UE_BUILD_SHIPPING
#include "Camera/CameraActor.h"
#include "VillageDemo.h"
#include "WattleCreek.h"
#include "DistrictBikes.h"
#include "BikeRider.h"
#include "PostOfficeDemo.h"
#include "AgentHeadquarters.h"
#include "Engine/TargetPoint.h"
#include "EngineUtils.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "UnrealClient.h"
#include "Widgets/SWidget.h"

namespace Explorer { bool ClickMapForCheck(TSharedPtr<SWidget> Panel,int32 Key); }

// Development-only tour. Exercise both travel shortcuts, walk through a real
// entrance in each town, toggle the local agent and return to the post office.
void UExplorerViewport::CheckVillages(float DeltaSeconds,APlayerController* PC)
{
    static int32 Step=0;
    static float Time=0;
    static TWeakObjectPtr<ACameraActor> Camera;
    auto* Player=Cast<ACharacter>(PC->GetPawn());
    if(!Player)return;
    auto Center=[&](int32 Side)
    {
        for(TActorIterator<ATargetPoint> It(GetWorld());It;++It)
            if(It->ActorHasTag(Side==1?TEXT("VillageEU"):TEXT("VillageUS")))return It->GetActorLocation();
        return FVector::ZeroVector;
    };
    // Exercise the real gameplay interactions in the disposable preview save.
    if(FParse::Param(FCommandLine::Get(),TEXT("TownCheck")))
    {
        if(!Headquarters.IsValid())return;
        Time+=DeltaSeconds;
        if(Time<(Step==0?4.f:1.6f))return;
        auto* HQ=Headquarters.Get();
        auto Check=[&](bool Ok){if(!Ok)UE_LOG(LogTemp,Error,TEXT("TownCheck failed at %d"),Step);};
        auto Shot=[&](){PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
        auto Press=[&](FKey K){InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,IE_Pressed,1,false,FPlatformTime::Cycles64()));};
        if(Step==0)
        {
            GEngine->Exec(GetWorld(),TEXT("t.MaxFPS"));
            GEngine->Exec(GetWorld(),TEXT("r.DynamicGlobalIlluminationMethod"));
            GEngine->Exec(GetWorld(),TEXT("r.Shadow.Virtual.Enable"));
            GEngine->Exec(GetWorld(),TEXT("r.ReflectionMethod"));
            Shot();
            Check(AVillageDemo::ParseStop(TEXT("I'll take that.\nSTOP 6"))==6 &&
                AVillageDemo::ParseStop(TEXT("STOP 9"))==INDEX_NONE && AVillageDemo::ParseStop(TEXT("DON'T STOP 4"))==INDEX_NONE);
            if(FParse::Param(FCommandLine::Get(),TEXT("RecallCheck")))
            {
                Check(HQ->Chapter==UE_ARRAY_COUNT(Wattle::Story) && HQ->Roster().Num()>=8);
                UE_LOG(LogTemp,Display,TEXT("TownCheck recall chapter %d team %d"),HQ->Chapter,HQ->Roster().Num());
                QuitGame();return;
            }
            Check(HQ->Chapter==INDEX_NONE);
        }
        else if(Step==1)ExplorerMap(2);
        else if(Step==2)Shot();
        else if(Step==3)
        {
            for(TActorIterator<AVillageDemo> It(GetWorld());It;++It)if(!It->bEurope)
            {
                for(auto& T:It->Traffic)
                {
                    FVector P=T.Courier->GetRelativeLocation();
                    if(FMath::Abs(P.Y)>470 || FMath::Abs(P.X)>1550)continue;
                    FVector Here=P+FVector(0,P.Y<0?147:-147,101);
                    Player->SetActorLocation(It->GetActorTransform().TransformPosition(Here),false,nullptr,ETeleportType::TeleportPhysics);
                    PC->SetControlRotation(It->GetActorTransform().TransformVector(P-Here+FVector(0,0,124)).Rotation());
                    Press(EKeys::E);
                    break;
                }
            }
            Check(HQ->Roster().Num()==2);
        }
        else if(Step==4)Shot();
        else if(Step==5)Press(EKeys::F);
        else if(Step==6){Check(PausePanel.IsValid());Shot();}
        else if(Step==7){CloseMenu();Press(EKeys::E);Check(HQ->Chapter==0);}
        else if(Step==8){ExplorerMap(3);}
        else if(Step==9)Shot();
        else if(Step<10+2*UE_ARRAY_COUNT(Wattle::Story))
        {
            const int32 Index=(Step-10)/2;
            const auto& Letter=Wattle::Story[Index];
            if(!(Step%2))
            {
                ExplorerMap(AVillageDemo::FirstUS+Wattle::Target(Index));
                for(TActorIterator<AVillageDemo> It(GetWorld());It;++It)if(int32(It->bEurope)==Letter.Street)
                {
                    const auto& H=It->Houses[Letter.Shop];
                    Player->SetActorLocation(It->GetActorTransform().TransformPosition(H.Door+H.Inward*207.+FVector(0,0,109)),false,nullptr,ETeleportType::TeleportPhysics);
                }
                Press(EKeys::E);
                Check(HQ->Chapter==Index+1);
            }
            else Shot();
        }
        else if(Step==10+2*UE_ARRAY_COUNT(Wattle::Story))QuickMap();
        else if(Step==11+2*UE_ARRAY_COUNT(Wattle::Story)){Shot();Check(PausePanel.IsValid());}
        else
        {
            int32 Runs=0;
            for(TActorIterator<AVillageDemo> It(GetWorld());It;++It)
                for(const auto& T:It->Traffic)Runs+=T.Runs;
            Check(Runs>8);
            UE_LOG(LogTemp,Display,TEXT("TownCheck end chapter %d team %d deliveries %d"),HQ->Chapter,HQ->Roster().Num(),Runs);
            QuitGame();
        }
        ++Step;Time=0;
        return;
    }
    // Inspect each frontage and its interior in both villages without
    // changing the player's saved view or placing camera actors on the map.
    if(FParse::Param(FCommandLine::Get(),TEXT("ServiceTour")))
    {
        static int32 Frame=0;
        constexpr int32 PerRegion=19;
        constexpr int32 Reel[]={0,4,5,8,10,1, 37,25,26,32,33,20,21,22};
        const bool Record=FParse::Param(FCommandLine::Get(),TEXT("ServiceFilm"));
        if(!Camera.IsValid())
        {
            Camera=GetWorld()->SpawnActor<ACameraActor>();
            PC->SetViewTarget(Camera.Get());
        }
        const int32 Views=Record?UE_ARRAY_COUNT(Reel):2*PerRegion;
        if(Step>=Views)
        {
            if(!Record)
            {
                // Check the cooked gate cabins too. Their geometry and
                // diagnostic characters are instantiated only at runtime.
                int32 Clear=0;
                for(TActorIterator<AVillageDemo> It(GetWorld());It;++It)
                    for(auto& House:It->Houses)
                    {
                        const auto FrameTransform=It->GetActorTransform();
                        const auto Inside=FrameTransform.TransformPosition(House.Door+House.Inward*258.+FVector(0,0,108));
                        Player->SetActorLocation(Inside,false,nullptr,ETeleportType::TeleportPhysics);
                        if(!AVillageDemo::ToggleAgent(PC) || !House.Agent.IsValid())continue;
                        const FVector CenterOfAgent=House.Agent->GetComponentLocation()+FVector(0,0,97);
                        const FCollisionQueryParams Query(SCENE_QUERY_STAT(ServiceSpace),false,Player);
                        const bool Blocked=GetWorld()->OverlapBlockingTestByChannel(CenterOfAgent,FQuat::Identity,
                            ECC_Pawn,FCollisionShape::MakeCapsule(40,94),Query);
                        if(Blocked)
                        {
                            UE_LOG(LogTemp,Error,TEXT("Blocked agent in %s %s"),*It->Region,*House.Name);
                        }
                        else ++Clear;
                        AVillageDemo::ToggleAgent(PC);
                    }
                UE_LOG(LogTemp,Display,TEXT("ServiceTour checked %d clear diagnostic positions"),Clear);
                if(Clear!=AVillageDemo::ServiceCount*2)UE_LOG(LogTemp,Error,TEXT("ServiceTour incomplete"));
            }
            QuitGame();return;
        }
        const int32 Index=Record?Reel[Step]:Step;
        const int32 Region=Index>=PerRegion?1:-1;
        const int32 View=Index%PerRegion;
        const auto Base=Center(Region);
        if(Base.IsZero())return;
        auto At=[&](double X,double Y,double Z){return Base+FVector(-Region*X,Region*Y,Z);};
        FVector Eye,Target;
        float Fov=78;
        if(View==0)
        {
            Eye=At(120,-1475,178);
            Target=At(-100,1500,362);
            Fov=87;
        }
        else if(View==1)
        {
            Eye=At(-144,501,326);
            Target=At(0,2180,492);
        }
        else if(View==2 || View==3)
        {
            Eye=View==2?At(-44,2260,161):At(104,2390,152);
            Target=View==2?At(94,2820,164):At(-374,2580,148);
            Fov=View==2?94:83;
        }
        else if(View<16)
        {
            const int32 I=(View-4)/2;
            const int32 S=I%2?1:-1;
            const int32 Y=(I/2-1)*1240;
            if(View%2==0)
            {
                Eye=At(-S*475,Y-465,I==2 || I==3?433:262);
                Target=At(S*1030,Y,Region>0?420:339);
                Fov=72;
            }
            else
            {
                Eye=At(S*1120,Y+S*38,164);
                Target=At(S*1560,Y+S*(I==0?217:-180),152);
                Fov=94;
            }
        }
        else if(View==16){Eye=At(371,-2082,191);Target=At(-682,-2460,337);}
        else if(View==17){Eye=At(-671,-2280,165);Target=At(-1110,-2564,157);Fov=94;}
        else {Eye=At(-615,-2159,1243);Target=At(0,610,321);Fov=88;}
        // Let exposure and temporal history settle before recording a shot.
        const int32 Warmup=Step==0?112:38;
        const int32 N=Frame++-Warmup;
        if(Record)
        {
            const double Mix=FMath::Max(N,0)/55.;
            const FVector Travel=(Target-Eye).GetSafeNormal();
            const FVector Slide=FVector::CrossProduct(FVector::UpVector,Travel);
            const bool Inside=View==2 || View==3 || (View>=5 && View<=15 && (View%2));
            if(View==0)Eye+=Travel*Mix*675.;
            else if(View==18)Eye+=Slide*Mix*578.+Travel*Mix*213.;
            else Eye+=Slide*(Mix-.5)*(Inside?108.:245.)+Travel*Mix*(Inside?34.:119.);
        }
        Camera->SetActorLocationAndRotation(Eye,(Target-Eye).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(Fov);
        if(N>=0)FScreenshotRequest::RequestScreenshot(false);
        if(N==(Record?55:0))
        {
            UE_LOG(LogTemp,Display,TEXT("ServiceTour %d"),Step);
            ++Step;Frame=0;
        }
        return;
    }
    // At 24 fps the two uninterrupted 11-second visits make a matched pair.
    static const bool bFilm=FParse::Param(FCommandLine::Get(),TEXT("VillageFilm"));
    if(bFilm)
    {
        static int32 Frame=-72;
        if(Frame>=528){QuitGame();return;}
        if(!Camera.IsValid())
        {
            Camera=GetWorld()->SpawnActor<ACameraActor>();
            PC->SetViewTarget(Camera.Get());
        }
        const int32 Region=Frame>=264 ? 1:-1;
        const int32 T=FMath::Max(0,Frame)%264;
        auto At=[&](double X,double Y,double Z)
        {
            return Center(Region)+FVector(-Region*X,Region*Y,Z);
        };
        FVector Eye,Target;
        float Fov;
        if(T<108)
        {
            const double Mix=double(T)/108;
            Eye=At(120-150*Mix,-2330+1065*Mix,395-220*Mix);
            Target=At(-70,1180,394);
            Fov=85;
        }
        else if(T<192)
        {
            const double Mix=double(T-108)/84;
            Eye=At(295,-927+586*Mix,155);
            Target=At(-986,135+220*Mix,226);
            Fov=78;
        }
        else
        {
            const double Mix=double(T-192)/72;
            Eye=At(-823+490*Mix,-2380,1045+359*Mix);
            Target=At(25,612,419);
            Fov=79;
        }
        Camera->SetActorLocationAndRotation(Eye,(Target-Eye).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(Fov);
        if(Frame++>=0)FScreenshotRequest::RequestScreenshot(false);
        return;
    }
    Time+=DeltaSeconds;
    auto Key=[&](FKey K)
    {
        InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,IE_Pressed,1,false,FPlatformTime::Cycles64()));
    };
    if(FParse::Param(FCommandLine::Get(),TEXT("BikeCheck")))
    {
        static int32 AvatarIndex=0;
        static FVector Start;
        static double Parked=0;
        static FVector PlantedAt,LastAnkle;
        static bool LiftShown=false;
        static double LargestStep=0;
        const bool Pad=AvatarIndex==1;
        const bool Eyes=FParse::Param(FCommandLine::Get(),TEXT("BikeEyes"));
        const bool Film=FParse::Param(FCommandLine::Get(),TEXT("BikeFilm"));
        auto Release=[&](FKey K)
        {
            InputKey(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,IE_Released,0,false,FPlatformTime::Cycles64()));
        };
        auto Axis=[&](FKey K,float V)
        {
            InputAxis(FInputKeyEventArgs(Viewport,FInputDeviceId::CreateFromInternalId(0),K,V,DeltaSeconds,1,FPlatformTime::Cycles64()));
        };
        auto Shot=[&](){if(!Film)PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
        if(Film && Pad && (Step==4 || Step==21))FScreenshotRequest::RequestScreenshot(false);
        auto Check=[&](bool Ok)
        {
            if(!Ok)UE_LOG(LogTemp,Error,TEXT("BikeCheck failed step %d preset %d position %s speed %.1f angle %.1f"),
                Step,AvatarIndex,*Player->GetActorLocation().ToString(),Bikes->Speed,Bikes->Steering);
        };
        if(!Bikes.IsValid())return;
        if(Step==0)
        {
            if(Time<4)return;
            Key(EKeys::Two);
            if(SelectedCharacter!=AvatarIndex)ExplorerCharacter(AvatarIndex);
        }
        else if(Step==1)
        {
            if(Time>15){Check(false);QuitGame();return;}
            if(Time<2 || !Body.IsValid() || ActiveCharacter!=AvatarIndex)return;
            PC->SetControlRotation(FRotator(-22,Pad?175:-5,0));
            Key(EKeys::V);
        }
        else
        {
            auto& Bike=Bikes->Bikes[1];
            using EStage=ADistrictBikes::EStage;
            static bool Verified=false;
            if((Step==4 || Step==21) && !Verified)
            {
                static FVector LastLocation,LastPelvis,LastHand;
                static double MaxMove=0,MaxBody=0,BodyAt=0,MaxHand=0,MaxSlip=0,High=0,ReleaseStep=0;
                static int32 Samples=0,NextShot=0,OnFoot=0;
                static double KneeDrop=DBL_MAX,HeelRise=DBL_MAX,MaxSwingStep=0;
                static FVector LastKnee,LastToe;
                const bool Boarding=Step==4;
                const auto State=Bikes->Stage;
                const bool Across=State==EStage::Mounting || State==EStage::Dismounting;
                const double T=Bikes->Transfer.Time;
                const auto Here=Player->GetActorLocation();
                const auto Pelvis=Body->GetSocketLocation(TEXT("pelvis"));
                const auto Wrist=Body->GetSocketLocation(TEXT("hand_r"));
                if(Samples++)
                {
                    MaxMove=FMath::Max(MaxMove,FVector::Distance(LastLocation,Here));
                    if(!Boarding && !Bikes->Riding())ReleaseStep=FMath::Max(ReleaseStep,FVector::Distance(LastHand,Wrist));
                    const double BodyStep=FVector::Distance(LastPelvis,Pelvis);
                    if(BodyStep>MaxBody){MaxBody=BodyStep;BodyAt=Across?T:(Boarding?-1.:-OnFoot-1.);}
                }
                LastHand=Wrist;
                LastLocation=Here;
                LastPelvis=Pelvis;
                if(Across)
                {
                    const double Progress=Boarding?T:1.-T;
                    if(Progress>=.055+NextShot*.11)
                    {
                        Shot();
                        ++NextShot;
                    }
                    if(T>.36 && T<.91)
                    {
                        const int32 Side=Bikes->SupportSide;
                        const FTransform& Frame=Bike.Frame->GetComponentTransform();
                        for(int32 S:{-1,1})
                        {
                            const auto Hand=Body->GetSocketLocation(S<0?TEXT("middle_01_l"):TEXT("middle_01_r"));
                            const auto Grip=Frame.TransformPosition(UBikeRider::Grip(S,0));
                            MaxHand=FMath::Max(MaxHand,FVector::Distance(Grip,Hand));
                        }
                        const FVector Plant=Body->GetSocketLocation(Side<0?TEXT("ball_l"):TEXT("ball_r"));
                        MaxSlip=FMath::Max(MaxSlip,FVector::Dist2D(Plant,Bikes->PlantPoint));
                        const FVector Swing=Frame.InverseTransformPosition(Body->GetSocketLocation(Side<0?TEXT("foot_r"):TEXT("foot_l")));
                        const auto Leg=[&](const TCHAR* Right,const TCHAR* Left)
                        {
                            return Frame.InverseTransformPosition(Body->GetSocketLocation(Side<0?Right:Left));
                        };
                        const FVector Hip=Leg(TEXT("thigh_r"),TEXT("thigh_l"));
                        const FVector Knee=Leg(TEXT("calf_r"),TEXT("calf_l"));
                        const FVector Toe=Leg(TEXT("ball_r"),TEXT("ball_l"));
                        if(FMath::Abs(Swing.Y)<12.)
                        {
                            High=FMath::Max(High,Swing.Z-92.-Bike.SaddleLift);
                            // The old inverted knee passed the ankle clearance check.
                            const double Fraction=(Knee-Hip).Size()/((Knee-Hip).Size()+(Swing-Knee).Size());
                            KneeDrop=FMath::Min(KneeDrop,FMath::Lerp(Hip.Z,Swing.Z,Fraction)-Knee.Z);
                            HeelRise=FMath::Min(HeelRise,Swing.Z-Knee.Z);
                        }
                        if(!LastKnee.IsZero())
                            MaxSwingStep=FMath::Max3(MaxSwingStep,FVector::Dist(LastKnee,Knee),FVector::Dist(LastToe,Toe));
                        LastKnee=Knee;
                        LastToe=Toe;
                    }
                }
                if(Time>8. || (Boarding && !Bikes->Riding())){Check(false);QuitGame();return;}
                if(Boarding?State!=EStage::Riding:Bikes->Riding())return;
                // Include the first few frames back on the normal preset.
                if(!Boarding && ++OnFoot<5)return;
                UE_LOG(LogTemp,Display,TEXT("Bike transfer %s preset %d side %d %.2fs max step %.2f pelvis %.2f at %.2f grip %.2f slip %.2f ankle clearance %.2f release step %.2f"),
                    Boarding?TEXT("on"):TEXT("off"),AvatarIndex,Bikes->SupportSide,Time,MaxMove,MaxBody,BodyAt,MaxHand,MaxSlip,High,ReleaseStep);
                UE_LOG(LogTemp,Display,TEXT("Bike swing preset %d knee below chord %.2f heel rise %.2f max joint step %.2f"),
                    AvatarIndex,KneeDrop,HeelRise,MaxSwingStep);
                Check(KneeDrop>2. && KneeDrop<15. && HeelRise>3. && MaxSwingStep<24.);
                LastKnee=FVector::ZeroVector;
                KneeDrop=HeelRise=DBL_MAX;
                MaxSwingStep=0;
                if(Boarding)Check(Bikes->SupportSide==(Pad?-1:1));
                Check(IsFirstPerson()==Eyes);
                Check(ReleaseStep<14 && MaxMove<15 && MaxBody<13 && High>10 && MaxHand<9 && MaxSlip<1.5 && NextShot>=8);
                MaxMove=MaxBody=MaxHand=MaxSlip=High=ReleaseStep=0;
                OnFoot=Samples=NextShot=0;
                Verified=true;Time=0;
                return;
            }
            if(Step>=5 && Step<=20 && !Bikes->Riding()){Check(false);QuitGame();return;}
            if(Pad && Step>=8 && Step<=15)
            {
                Axis(EKeys::Gamepad_LeftY,Step<=10?1:0);
                Axis(EKeys::Gamepad_LeftX,Step==9?-.74f:Step==10?.74f:0);
                Axis(EKeys::Gamepad_LeftTriggerAxis,Step==12?1:0);
            }
            if(Step==8 && Body.IsValid())
            {
                const FTransform& Frame=Bike.Frame->GetComponentTransform();
                const FVector Ankle=Frame.InverseTransformPosition(Body->GetSocketLocation(
                    Bikes->SupportSide<0?TEXT("foot_l"):TEXT("foot_r")));
                if(Bikes->PlantPhase>0)
                {
                    LargestStep=FMath::Max(LargestStep,FVector::Distance(Ankle,LastAnkle));
                    if(!LiftShown && Bikes->PlantWeight()<=.58)
                    {
                        LiftShown=true;
                        Shot();
                    }
                }
                LastAnkle=Ankle;
            }
            if(Time<(Step==8?1.1f:Step==9 || Step==10?.31f:Step==12?1.4f:.74f))return;
            auto Contacts=[&]()
            {
                if(!Body.IsValid()){Check(false);return;}
                auto ToFrame=[&](const TCHAR* Name)
                {
                    return Bike.Frame->GetComponentTransform().InverseTransformPosition(Body->GetSocketLocation(Name));
                };
                if(Step==4 || Step==13)
                {
                    double Gap=0;
                    for(auto Wheel:{Bike.Front,Bike.Rear})
                    {
                        const FVector Bottom=Wheel->GetComponentLocation()-Bike.Frame->GetUpVector()*36.5;
                        FHitResult Hit;
                        const FVector Up(0,0,30);
                        if(!GetWorld()->LineTraceSingleByChannel(Hit,Bottom+Up,Bottom-Up,ECC_Pawn,Bikes->TraceParams()))
                        {Check(false);continue;}
                        Gap=FMath::Max(Gap,FMath::Abs(Bottom.Z-Hit.ImpactPoint.Z));
                    }
                    UE_LOG(LogTemp,Display,TEXT("Bike tyre preset %d step %d vertical gap %.2f cm"),AvatarIndex,Step,Gap);
                    Check(Gap<1.5);
                }
                double Foot=0,Hand=0;
                for(int32 I=0;I<2;++I)
                {
                    const FVector P=Bike.Frame->GetComponentTransform().InverseTransformPosition(Bike.Pedals[I]->GetComponentLocation());
                    const FVector Grip=UBikeRider::Grip(I?1:-1,Bikes->Steering);
                    const TCHAR* Ball=I?TEXT("ball_r"):TEXT("ball_l");
                    if(Bikes->PlantPhase==1. && (I?1:-1)==Bikes->SupportSide)
                    {
                        const FVector Contact=Body->GetSocketLocation(Ball);
                        const FVector Delta=Contact-Bikes->PlantPoint;
                        const double Height=Delta.Dot(Bikes->PlantNormal);
                        const double Drift=FVector::VectorPlaneProject(Delta,Bikes->PlantNormal).Size();
                        UE_LOG(LogTemp,Display,TEXT("Bike ground preset %d step %d side %d height %.2f drift %.2f cm"),
                            AvatarIndex,Step,Bikes->SupportSide,Height,Drift);
                        Check(Height>=.3 && Height<4.2 && Drift<1.);
                        if(Step==4)PlantedAt=Contact;
                        if(Step==6)Check(FVector::Distance(PlantedAt,Contact)<.3);
                    }
                    else Foot=FMath::Max(Foot,FVector::Distance(ToFrame(Ball),P+FVector(0,0,3.6)));
                    Hand=FMath::Max(Hand,FVector::Distance(ToFrame(I?TEXT("middle_01_r"):TEXT("middle_01_l")),Grip));
                }
                UE_LOG(LogTemp,Display,TEXT("BikeFit preset %d step %d speed %.1f turn %.1f crank %.2f foot %.2f knuckle %.2f cm head %s"),
                    AvatarIndex,Step,Bikes->Speed,Bikes->Steering,Bike.Crank,Foot,Hand,*ToFrame(TEXT("head")).ToString());
                Check(Foot<6 && Hand<8);
                Check(Bikes->PlantPhase==(FMath::Abs(Bikes->Speed)<1.?1.:0.));
                if(AvatarIndex==0)
                    for(const TCHAR* Extra:{TEXT("weapon_l"),TEXT("weapon_r")})
                        if(Body->GetBoneIndex(Extra)>=0)Check(Body->GetSocketTransform(Extra).GetScale3D().IsNearlyZero());
            };
            switch(Step)
            {
            case 2:Shot();break;
            case 3:
                if(!Eyes)Key(EKeys::V);
                Key(Pad?EKeys::Gamepad_FaceButton_Left:EKeys::E);break;
            case 4:
                Verified=false;Start=Bikes->Position;Check(Bikes->Riding());Shot();Contacts();
                if(Film && Pad)
                {
                    Key(EKeys::Gamepad_FaceButton_Left);
                    Step=21;Time=0;return;
                }
                if(Eyes)Key(EKeys::V);
                break;
            case 5:Bikes->OrbitDelay=2;Bikes->OrbitYaw=-40*Bikes->SupportSide;break;
            case 6:Shot();Contacts();break;
            case 7:
                Check(FVector::Distance(Start,Bikes->Position)<1);Bikes->OrbitDelay=2;
                LastAnkle=Bike.Frame->GetComponentTransform().InverseTransformPosition(Body->GetSocketLocation(
                    Bikes->SupportSide<0?TEXT("foot_l"):TEXT("foot_r")));
                LiftShown=false;LargestStep=0;
                if(!Pad)Key(EKeys::W);break;
            case 8:
                Key(Pad?EKeys::Gamepad_RightShoulder:EKeys::Q);
                Check(Bikes->Speed>200 && FVector::Distance(Start,Bikes->Position)>100);
                UE_LOG(LogTemp,Display,TEXT("Bike push-off preset %d mid-swing %d max ankle step %.2f cm"),AvatarIndex,LiftShown,LargestStep);
                Check(LiftShown && LargestStep<15.);
                Shot();Contacts();if(!Pad)Key(EKeys::A);break;
            case 9:
                Check(Bikes->Steering< -3);Shot();Contacts();
                if(!Pad){Release(EKeys::A);Key(EKeys::D);}break;
            case 10:
                Check(Bikes->Steering>3);Shot();Contacts();
                if(!Pad){Release(EKeys::D);Release(EKeys::W);}
                Parked=Bike.Crank;break;
            case 11:
                Check(Bikes->Speed>100 && FMath::Abs(Parked-Bike.Crank)<.5);
                if(!Pad)Key(EKeys::SpaceBar);break;
            case 12:
                Check(FMath::Abs(Bikes->Speed)<1);
                if(!Pad)Release(EKeys::SpaceBar);
                else Axis(EKeys::Gamepad_LeftTriggerAxis,0);
                Bikes->OrbitYaw=0;Key(Pad?EKeys::Gamepad_FaceButton_Top:EKeys::V);
                break;
            case 13:Check(IsFirstPerson());Shot();Contacts();break;
            case 14:Key(EKeys::W);break;
            case 15:Check(Bikes->Speed>80);Shot();Contacts();Release(EKeys::W);Key(EKeys::SpaceBar);break;
            case 16:Release(EKeys::SpaceBar);Key(EKeys::Escape);break;
            case 17:Check(PausePanel.IsValid());Key(EKeys::Escape);Key(EKeys::V);Key(EKeys::S);break;
            case 18:Check(Bikes->Speed< -20 && !IsFirstPerson());Shot();Release(EKeys::S);break;
            case 19:Key(Pad?EKeys::W:EKeys::SpaceBar);break;
            case 20:
                // Ask to get off while still rolling on the gamepad pass.
                if(Pad)Check(Bikes->Speed>50);
                Release(Pad?EKeys::W:EKeys::SpaceBar);
                if(Eyes)Key(EKeys::V);
                Key(Pad?EKeys::Gamepad_FaceButton_Left:EKeys::E);break;
            case 21:
                Verified=false;
                Shot();Check(!Bikes->Riding() && !PC->IsMoveInputIgnored() && !PC->IsLookInputIgnored() &&
                    Body.IsValid() && !Cast<UBikeRider>(Body->GetPostProcessInstance()) && Player->GetCharacterMovement()->IsMovingOnGround());
                if(Film && Pad){QuitGame();return;}
                if(Eyes)Key(EKeys::V);
                Key(EKeys::E);break;
            case 22:
                Check(Bikes->Riding());Key(EKeys::One);break;
            case 23:
                Check(!Bikes->Riding() && Headquarters->AtHeadquarters(Player));
                UE_LOG(LogTemp,Display,TEXT("Completed bike preset %d"),AvatarIndex);
                if(++AvatarIndex==3){QuitGame();return;}
                Key(EKeys::Two);
                if(AvatarIndex==1)
                {
                    const auto& Dock=Bikes->Bikes[1].Dock;
                    Player->SetActorLocationAndRotation(Dock.TransformPosition({-80,-165,99}),FRotator(0,180,0),false,nullptr,ETeleportType::TeleportPhysics);
                }
                ExplorerCharacter(AvatarIndex);
                Step=1;Time=0;return;
            }
        }
        ++Step;Time=0;
        return;
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("CourierCheck")))
    {
        if(Step==4){QuitGame();return;}
        const bool EU=Step>=2;
        AVillageDemo* Town=nullptr;
        for(TActorIterator<AVillageDemo> It(GetWorld());It;++It)if(It->bEurope==EU)Town=*It;
        if(!Town || Time<1.)return;
        if(!Camera.IsValid())
        {
            Camera=GetWorld()->SpawnActor<ACameraActor>();
            Camera->GetCameraComponent()->SetFieldOfView(72);
            PC->SetViewTarget(Camera.Get());
        }
        // Track the actual rendered foot sockets of both couriers on a street run.
        auto& Trip=Town->Traffic[Step%2?5:2];
        USkeletalMeshComponent* Model=Trip.Courier.Get();
        if(!Model)return;
        const FVector P=Model->GetComponentLocation();
        const FVector F=Model->GetRightVector();
        const FVector Target=P+FVector(0,0,86);
        const FVector Eye=Target+Model->GetForwardVector()*292+F*56;
        Camera->SetActorLocationAndRotation(Eye,(Target-Eye).Rotation());
        static FVector LastP,LastA,LastB,LastF;
        static TArray<double> Slip;
        static int32 Shots=0;
        static double Swing=0,Travelled=0;
        const FVector A=Model->GetSocketLocation(TEXT("ball_l"));
        const FVector B=Model->GetSocketLocation(TEXT("ball_r"));
        const double D=FVector::Dist2D(P,LastP);
        const bool Valid=Time>1.55 && Model->IsVisible() && Model->WasRecentlyRendered(.08f) && D>.1 && D<15 && LastF.Dot(F)>.9999;
        if(Valid)
        {
            Travelled+=D;
            Swing=FMath::Max(Swing,FMath::Abs((A-B).Dot(F)));
            Slip.Add(FMath::Min(FVector::Dist2D(A,LastA),FVector::Dist2D(B,LastB))/D);
            if(Shots<6 && Travelled>60+Shots*38 && FMath::Abs(Model->GetRelativeLocation().Y)<740)
            {
                FScreenshotRequest::RequestScreenshot(false);++Shots;
            }
        }
        LastP=P;LastA=A;LastB=B;LastF=F;
        if((Travelled>475 && Shots==6) || Time>13.)
        {
            Slip.Sort();
            const double Median=Slip.IsEmpty()?100.:Slip[Slip.Num()/2];
            UE_LOG(LogTemp,Display,TEXT("Footfall %s route %d, %.0f cm sampled, stride %.1f cm, median slip %.3f, %d shots"),
                *Town->Region,Step%2?5:2,Travelled,Swing,Median,Shots);
            if(Travelled<290 || Median>.16 || Swing<56)UE_LOG(LogTemp,Error,TEXT("Bad courier stride at step %d"),Step);
            Time=0;Travelled=Swing=0;Shots=0;Slip.Reset();++Step;
        }
        return;
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("AgentCheck")))
    {
        if(Time<(Step==0?4.f:Step>=27 && Step<=34?.45f:.85f))return;
        auto Shot=[&](){PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
        auto Choose=[&](FKey K)
        {
            auto Panel=PausePanel;
            const FKeyEvent E(K,FModifierKeysState(),0,false,0,0);
            if(!Panel || !Panel->OnPreviewKeyDown(Panel->GetCachedGeometry(),E).IsEventHandled())
                UE_LOG(LogTemp,Error,TEXT("AgentCheck menu key failed at step %d"),Step);
        };
        auto Check=[&](bool Ok){
            if(!Ok)UE_LOG(LogTemp,Error,TEXT("AgentCheck failed at step %d"),Step);
        };
        auto Spawn=[&](bool Claude){
            Key(EKeys::E);
            Choose(Claude?EKeys::One:EKeys::Two);
        };
        auto Count=[&](){return Headquarters->Roster().Num();};
        auto Ground=[&](){
            Check(Player->GetCharacterMovement()->IsMovingOnGround() && Headquarters->AtHeadquarters(Player));
        };
        switch(Step)
        {
        case 0:Key(EKeys::One);break;
        case 1:Key(EKeys::E);break;
        case 2:Shot();break;
        case 3:Choose(EKeys::One);break;
        case 4:Ground();Check(Count()==2);Shot();break;
        case 5:Key(EKeys::LeftMouseButton);Check(Reading.IsValid());break;
        case 6:Shot();Key(EKeys::MouseScrollUp);break;
        case 7:Key(EKeys::LeftMouseButton);Spawn(true);break;
        case 8:Ground();Check(Count()==3 && Headquarters->Floor()==1);Shot();break;
        case 9:Key(EKeys::LeftMouseButton);Check(Reading.IsValid());Key(EKeys::MouseScrollUp);break;
        case 10:Shot();break;
        case 11:Key(EKeys::Escape);Spawn(false);break;
        case 12:Ground();Spawn(true);break;
        case 13:Ground();Spawn(false);break;
        case 14:Ground();Spawn(true);break;
        case 15:Ground();Spawn(false);break;
        case 16:Ground();Check(Count()==8);Shot();break;
        case 17:
            Key(EKeys::V);
            Player->SetActorLocation(Headquarters->GetActorLocation()+FVector(-600,1210,-1598));
            PC->SetControlRotation(FRotator(2,-90,0));break;
        case 18:Shot();break;
        case 19:Key(EKeys::E);break;
        case 20:Shot();break;
        case 21:Choose(EKeys::PageDown);break;
        case 22:Shot();break;
        case 23:Choose(EKeys::Enter);break;
        case 24:Ground();Check(Count()==8);Shot();break;
        case 25:
            if(Time<12)return;
            PC->SetControlRotation(FRotator(2,34,0));break;
        case 26:Shot();break;
        case 27:case 28:case 29:case 30:case 31:case 32:case 33:case 34:
            if(Step==27)
            {
                static int32 ViewStage=0;
                if(ViewStage==0)
                {
                    Key(EKeys::LeftMouseButton);Check(Reading.IsValid());
                    if(Reading.IsValid())Key(EKeys::MouseScrollDown);
                    Check(Headquarters->Find(7)->BrowserOffset==152 && Headquarters->Find(6)->BrowserOffset==0);
                    ++ViewStage;Time=0;return;
                }
                if(ViewStage==1){Shot();++ViewStage;Time=0;return;}
                if(Reading.IsValid())Key(EKeys::LeftMouseButton);
                Key(EKeys::V);
            }
            if(Step==29)
            {
                static int32 Inspected=0;
                Check(Headquarters->Occupied()==10 && Count()==10);
                if(Inspected==0)
                {
                    Key(EKeys::E);Choose(EKeys::R);++Inspected;Time=0;return;
                }
                if(Inspected==1)
                {
                    if(Time<1.6f)return;
                    Ground();Shot();++Inspected;Time=0;
                    UE_LOG(LogTemp,Display,TEXT("Control center rendered %d agents at once"),Headquarters->Occupied());
                    return;
                }
            }
            Ground();Spawn(Step%2==1);break;
        case 35:Ground();Check(Count()==16 && Headquarters->Floor()==2);Shot();break;
        case 36:Key(EKeys::Gamepad_FaceButton_Left);Choose(EKeys::Gamepad_DPad_Down);Choose(EKeys::Gamepad_DPad_Right);Choose(EKeys::Gamepad_FaceButton_Bottom);break;
        case 37:Check(Count()==16);Shot();break;
        case 38:Choose(EKeys::Gamepad_FaceButton_Bottom);break;
        case 39:Check(Count()==15 && !Headquarters->Find(1));Spawn(false);break;
        case 40:Ground();Check(Count()==16 && Headquarters->Floor()==0 && Headquarters->Find(17)->Slot==0);Shot();break;
        case 41:Key(EKeys::E);Choose(EKeys::Down);Choose(EKeys::Down);Choose(EKeys::Enter);break;
        case 42:Ground();Check(Headquarters->Floor()==1 && Headquarters->Find(2)->TerminalOffset==152 && Headquarters->Find(3)->TerminalOffset==152);
                Shot();break;
        case 43:Key(EKeys::One);break;
        case 44:Ground();Check(Headquarters->Floor()==0);break;
        case 45:case 49:ExplorerMap(Step==45?AVillageDemo::FirstUS:AVillageDemo::FirstEU);break;
        case 46:case 50:Shot();break;
        case 47:case 51:
        {
            const double Into=(Step==47?-1.:1.)*(Player->GetActorLocation().X-Center(Step==47?-1:1).X);
            if(Into<719 && Time<6)
            {
                Player->AddMovementInput(FVector(Step==47?-1.:1.,0,0),1);
                return;
            }
            Check(Into>=719);
            Key(EKeys::E);break;
        }
        case 48:case 52:Shot();break;
        default:QuitGame();
        }
        ++Step;
        Time=0;
        return;
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("WorkspaceCheck")))
    {
        constexpr int32 RouteSteps=AVillageDemo::ServiceCount*2*3;
        const int32 Stage=Step-RouteSteps+42;
        if(Time<(Step==0?4.f:Step<RouteSteps?.45f:.85f))return;
        auto Shot=[&](){PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);};
        auto Click=[&](int32 K)
        {
            if(!Explorer::ClickMapForCheck(PausePanel,K))
                UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck missing map target %d"),K);
        };
        auto AssertLock=[&](bool Active)
        {
            if(Reading.IsValid()!=Active || PC->IsMoveInputIgnored()!=Active || PC->IsLookInputIgnored()!=Active)
                UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck lock state failed at step %d"),Step);
        };
        if(Step<RouteSteps)
        {
            const int32 Target=AVillageDemo::FirstUS+Step/3;
            switch(Step%3)
            {
            case 0:
                if(Step)
                {
                    FVector P;
                    FRotator R;
                    if(!AVillageDemo::DestinationPose(GetWorld(),Target-1,P,R) ||
                        FVector::Dist2D(P,Player->GetActorLocation())>25 || !Player->GetCharacterMovement()->IsMovingOnGround())
                        UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck arrival failed for %d"),Target-1);
                }
                Key(Step%2 ? EKeys::Escape:EKeys::M);break;
            case 1:Click(Target>=AVillageDemo::FirstEU?-3:-2);break;
            case 2:Click(Target);break;
            }
        }
        else
        {
            switch(Stage)
            {
            case 42:
            {
                FVector P;
                FRotator R;
                if(PausePanel || !Player->GetCharacterMovement()->IsMovingOnGround() ||
                    !AVillageDemo::DestinationPose(GetWorld(),AVillageDemo::FirstEU+AVillageDemo::ServiceCount-1,P,R) ||
                    FVector::Dist2D(P,Player->GetActorLocation())>25)
                    UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck last arrival failed"));
                Shot();break;
            }
            case 43:Key(EKeys::One);break;
            case 44:Shot();break;
            case 45:Key(EKeys::LeftMouseButton);AssertLock(true);break;
            case 46:Shot();break;
            case 47:for(int32 I=0;I<6;++I)Key(EKeys::MouseScrollUp);break;
            case 48:Shot();break;
            case 49:Key(EKeys::MouseScrollDown);Key(EKeys::LeftMouseButton);AssertLock(false);break;
            case 50:
            {
                Key(EKeys::E);
                auto Panel=PausePanel;
                const FKeyEvent E(EKeys::One,FModifierKeysState(),0,false,0,0);
                if(Panel)Panel->OnPreviewKeyDown(Panel->GetCachedGeometry(),E);
                break;
            }
            case 51:
                if(Headquarters->Roster().Num()!=2)UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck spawn failed"));
                Key(EKeys::V);
                Player->SetActorLocation(Headquarters->GetActorLocation()+FVector(-789,450,98));
                PC->SetControlRotation(FRotator(0,148,0));break;
            case 52:Shot();break;
            case 53:Key(EKeys::LeftMouseButton);AssertLock(true);break;
            case 54:Shot();break;
            case 55:Key(EKeys::Escape);AssertLock(false);DismissSession(2);Key(EKeys::One);break;
            case 56:PC->SetControlRotation(FRotator(1,-139,0));break;
            case 57:if(Time<7)return;Shot();break;
            case 58:Key(EKeys::LeftMouseButton);AssertLock(true);break;
            case 59:Shot();break;
            case 60:for(int32 I=0;I<5;++I)Key(EKeys::MouseScrollDown);break;
            case 61:Shot();break;
            case 62:if(Time<14)return;AssertLock(true);Shot();break;
            case 63:Key(EKeys::M);AssertLock(false);break;
            case 64:Shot();break;
            case 65:Click(-2);break;
            case 66:Shot();break;
            case 67:Click(12);break;
            case 68:Shot();break;
            case 69:Key(EKeys::Escape);break;
            case 70:Shot();break;
            case 71:case 72:case 73:
            {
                auto Panel=PausePanel;
                const FKey K=Stage==71?EKeys::Tab:Stage==72?EKeys::Right:EKeys::Enter;
                const FKeyEvent E(K,FModifierKeysState(),0,false,0,0);
                if(!Panel || !Panel->OnPreviewKeyDown(Panel->GetCachedGeometry(),E).IsEventHandled())
                    UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck travel keys failed"));
                break;
            }
            case 74:
                if(PausePanel || Player->GetActorLocation().Y<10700)
                    UE_LOG(LogTemp,Error,TEXT("WorkspaceCheck EU keyboard travel failed"));
                Shot();break;
            case 75:Key(EKeys::M);break;
            case 76:
            {
                auto Panel=PausePanel;
                const FKeyEvent E(EKeys::Right,FModifierKeysState(),0,false,0,0);
                if(Panel)for(int32 I=0;I<3;++I)Panel->OnPreviewKeyDown(Panel->GetCachedGeometry(),E);
                break;
            }
            case 77:Shot();break;
            default:QuitGame();
            }
        }
        Time=0;
        ++Step;
        return;
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("DistrictWalk")))
    {
        // Follow each road on foot. Only the return to the start uses quick travel.
        static const TArray<TArray<FVector2D>> Trails={
            {{0,0},{0,-21},{2,-30},{6,-39},{13,-52},{19,-65},{22,-77},{23,-92},{23,-126}},
            {{0,0},{0,10},{-3,22},{-9,33},{-18,43},{-29,54},{-38,64},{-44,75},{-47,86},{-47,114}},
            {{11,0},{23,-2},{34,-6},{43,-12},{56,-19},{67,-23},{87,-24},{94,-24}}
        };
        static int32 Point=0;
        if(Step==0)
        {
            if(Time<4)return;
            Key(EKeys::LeftShift);
            Step=1;
            Time=0;
        }
        if(Step>Trails.Num()){QuitGame();return;}
        const auto& Route=Trails[Step-1];
        const FVector2D Delta=Route[Point]*100.-FVector2D(Player->GetActorLocation());
        if(Delta.Size()<115 || Time>22)
        {
            if(Time>22)
            {
                UE_LOG(LogTemp,Error,TEXT("DistrictWalk obstructed on route %d point %d"),Step,Point);
                Point=Route.Num()-1;
            }
            if(++Point==Route.Num())
            {
                UE_LOG(LogTemp,Display,TEXT("DistrictWalk route %d ended at %s"),Step,*Player->GetActorLocation().ToString());
                ++Step;
                Point=0;
                Player->GetCharacterMovement()->StopMovementImmediately();
                Player->SetActorLocation(FVector(500,0,507),false,nullptr,ETeleportType::TeleportPhysics);
            }
            Time=0;
        }
        else
        {
            const FVector Dir=FVector(Delta.GetSafeNormal(),0);
            PC->SetControlRotation(Dir.Rotation());
            Player->AddMovementInput(Dir,1);
        }
        return;
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("DistrictCheck")))
    {
        if(Time<(Step==0?6.f:1.55f))return;
        auto Shot=[&]{
            const FVector P=Player->GetActorLocation();
            UE_LOG(LogTemp,Display,TEXT("DistrictCheck %d at %s, paused %d, expanded %d"),Step,
                *P.ToString(),PausePanel.IsValid(),MapExpanded());
            PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);
        };
        auto Eye=[&](FVector Point, FVector Target){
            if(!Camera.IsValid())Camera=GetWorld()->SpawnActor<ACameraActor>();
            Camera->SetActorLocationAndRotation(Point,(Target-Point).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(75);
            PC->SetViewTarget(Camera.Get());
        };
        auto MenuKey=[&](FKey K)
        {
            auto Panel=PausePanel;
            const FKeyEvent E(K,FModifierKeysState(),0,false,0,0);
            if(!Panel || !Panel->OnPreviewKeyDown(Panel->GetCachedGeometry(),E).IsEventHandled())
                UE_LOG(LogTemp,Error,TEXT("DistrictCheck menu shortcut failed"));
        };
        switch(Step)
        {
        case 0:GEngine->Exec(GetWorld(),TEXT("t.MaxFPS"));Shot();break;
        case 1:Key(EKeys::Escape);break;
        case 2:Shot();break;
        case 3:MenuKey(EKeys::M);break;
        case 4:Shot();break;
        case 5:MenuKey(EKeys::M);Key(EKeys::V);break;
        case 6:Shot();break;
        case 7:Key(EKeys::V);Key(EKeys::Two);break;
        case 8:Key(EKeys::M);MenuKey(EKeys::Add);break;
        case 9:Shot();break;
        case 10:MenuKey(EKeys::Three);break;
        case 11:Key(EKeys::M);break;
        case 12:Shot();break;
        case 13:MenuKey(EKeys::Escape);Key(EKeys::One);break;
        case 14:Shot();break;
        case 15:Eye({1470,-777,1460},{-1180,-160,588});break;
        case 16:Shot();break;
        case 17:Eye({17900,-480,18700},{-940,0,290});break;
        case 18:Shot();break;
        case 19:Eye({780,-4120,1000},{2300,-12650,480});break;
        case 20:Shot();break;
        case 21:Eye({-2850,5300,820},{-4800,11430,540});break;
        case 22:Shot();break;
        case 23:Eye({-400,-660,622},{-1490,0,648});break;
        case 24:Shot();break;
        case 25:PC->SetViewTarget(Player);Key(EKeys::One);break;
        case 26:Shot();break;
        default:QuitGame();
        }
        Time=0;
        ++Step;
        return;
    }
    if(Step==0)
    {
        if(Time<2)return;
        GEngine->Exec(GetWorld(),TEXT("t.MaxFPS"));
        Key(EKeys::Escape);
    }
    else if(Step==1)
    {
        if(Time<.6f)return;
        PC->ConsoleCommand(TEXT("Shot SHOWUI"),true);
    }
    else if(Step==2)
    {
        if(Time<.7f)return;
        Key(EKeys::Escape);
    }
    else if(Step<25)
    {
        const int32 Region=Step>=14 ? 1:-1;
        const FVector Village=Center(Region);
        auto At=[&](double Across,double Distance,double Z=108){return Village+FVector(-Region*Across,Region*Distance,Z);};
        auto Move=[&](FVector Point,double Yaw,double Pitch)
        {
            Player->GetCharacterMovement()->StopMovementImmediately();
            Player->SetActorLocationAndRotation(Point,FRotator(0,Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(Pitch,Yaw,0));
        };
        auto Shot=[&]()
        {
            UE_LOG(LogTemp,Display,TEXT("VillageCheck %d at %s"),Step,*Player->GetActorLocation().ToString());
            FScreenshotRequest::RequestScreenshot(false);
        };
        if(Time<1.25f)return;
        switch((Step-3)%11)
        {
        case 0: Key(Region==1 ? EKeys::Three:EKeys::Two);break;
        case 1: if(Time<2.8f)return;Shot();break;
        case 2: Key(EKeys::V);break;
        case 3: Shot();break;
        case 4: Move(At(-470,-1240),Region==1?0:180,5);break;
        case 5: Shot();break;
        case 6:
            if(Time<6.7 && Region*(Player->GetActorLocation().X-Village.X)<1170)
            {
                Player->AddMovementInput(FVector(Region,0,0),1);
                return;
            }
            if(Region*(Player->GetActorLocation().X-Village.X)<1170)
                UE_LOG(LogTemp,Error,TEXT("VillageCheck failed to enter house"));
            Key(EKeys::E);break;
        case 7: Shot();break;
        case 8:
            Key(EKeys::E);Key(EKeys::V);
            if(!Camera.IsValid())Camera=GetWorld()->SpawnActor<ACameraActor>();
            Camera->SetActorLocationAndRotation(At(-650,-2350,1310),FRotator(-16,Region*90+12,0));
            Camera->GetCameraComponent()->SetFieldOfView(82);
            PC->SetViewTarget(Camera.Get());break;
        case 9: Shot();break;
        case 10: PC->SetViewTarget(Player);break;
        }
    }
    else if(Step==25)Key(EKeys::One);
    else if(Step==26)
    {
        if(Time<2.f)return;
        FScreenshotRequest::RequestScreenshot(false);
    }
    else if(Time>1)QuitGame();
    else return;
    Time=0;
    ++Step;
}
#endif
