#include "ValeResidentMesh.h"

#include "ValeOccupationSound.h"
#include "TownSound.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Math/RotationMatrix.h"

namespace ValeCraft
{
static double Ease(double A,double B,double T)
{
    const double U=FMath::Clamp((T-A)/(B-A),0.,1.);
    return U*U*(3.-2.*U);
}

static UStaticMeshComponent* Prop(UValeResidentMesh& Body,const TCHAR* Name)
{
    const FString Model=FString(TEXT("SM_WF_"))+Name;
    const TCHAR* Folder=Model==TEXT("SM_WF_SackSeed")?
        TEXT("/Game/Vale/Hamlet/Meshes/"):TEXT("/Game/Vale/Hamlet/Residents/");
    auto* Asset=LoadObject<UStaticMesh>(nullptr,*(FString(Folder)+Model+TEXT(".")+Model));
    if (!ensure(Asset)) return nullptr;
    auto* Piece=NewObject<UStaticMeshComponent>(Body.GetOwner());
    Piece->SetMobility(EComponentMobility::Movable);
    Piece->SetupAttachment(&Body);
    Piece->SetStaticMesh(Asset);
    Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Piece->SetGenerateOverlapEvents(false);
    Piece->SetCanEverAffectNavigation(false);
    Piece->SetVisibility(false);
    Piece->SetCullDistance(3300.f);
    Piece->RegisterComponent();
    return Piece;
}
}

void UValeResidentMesh::BeginDay(int32 Local,const FTransform* Room,const FVector& BedCentre)
{
    Who=Local;
    Fit();
    Implement=ValeCraft::Prop(*this,Who==0?TEXT("Resident_Oats"):
                              Who==1?TEXT("Resident_Riddle"):TEXT("Resident_SoundingStaff"));
    if (Who<2) Burden=ValeCraft::Prop(*this,TEXT("SackSeed"));
    if (Who==0)
    {
        Harvest.Install(*GetOwner());
        FreshRushes=ValeCraft::Prop(*this,TEXT("Rush_Binding"));
        DryRushes=ValeCraft::Prop(*this,TEXT("Rush_Seasoned"));
    }
    if (Room)
    {
        bHasRoom=true;
        Bed=FTransform(Room->GetRotation(),Room->TransformPosition(BedCentre));
        Throw=ValeCraft::Prop(*this,Who==0?TEXT("Resident_Coverlet"):
                              Who==1?TEXT("Resident_MillersPlaid"):TEXT("Resident_TollCheck"));
        if (Throw.IsValid())
        {
            Throw->SetAbsolute(true,true,true);
            Throw->SetWorldTransform(Bed);
            Throw->SetCullDistance(5000.f);
        }
    }
    for (USceneComponent* Child:GetAttachChildren())
        if (Child && Child->ComponentHasTag(TEXT("Vale.Headwear")))
            Hat=Cast<UStaticMeshComponent>(Child);
    Phase=.87f*Who;
}

float UValeResidentMesh::GaitRate() const
{
    // Median sole travel measured over eight planted steps of each installed
    // 4.1 s clip. Keep the established route speeds and arrival times.
    return (132.f+5.f*Who)/((Who==1?173.6f:164.9f)*float(GetComponentScale().Z));
}

bool UValeResidentMesh::TurnToVisitor(const FVector& Eye,bool bEngaged,float Dt)
{
    const FVector HeadPoint=GetComponentLocation()+FVector(0,0,(Who==1?169.:152.)*GetComponentScale().Z);
    const double Range=FVector::DistSquared(HeadPoint,Eye);
    SightDelay-=Dt;
    if (Range>FMath::Square(530.) || Asleep()) bVisibleEye=false;
    else if (SightDelay<=0.f || (bEngaged && !bLastTalk))
    {
        SightDelay=.22f;
        const auto* PC=GetWorld()->GetFirstPlayerController();
        FCollisionQueryParams Trace(SCENE_QUERY_STAT(ValeResidentSight),false,GetOwner());
        if (PC && PC->GetPawn()) Trace.AddIgnoredActor(PC->GetPawn());
        bVisibleEye=!GetWorld()->LineTraceTestByChannel(HeadPoint,Eye,ECC_Visibility,Trace);
    }
    return bVisibleEye && (bEngaged || Range<FMath::Square(252.));
}

void UValeResidentMesh::Chores(const FValeState& State,float Dt,bool bDoing,bool bSpeaking)
{
    using ValeCraft::Ease;
    WorkWeight=FMath::FInterpConstantTo(WorkWeight,bDoing?1.f:0.f,Dt,2.4f);
    const EValeWork Task=State.People[Who].Work;
    const bool bGreen=Task==EValeWork::Cut || Task==EValeWork::ReturnRushes;
    const bool bGold=Task==EValeWork::Weave;
    auto* Tool=bGreen?FreshRushes.Get():bGold?DryRushes.Get():Implement.Get();
    for (UStaticMeshComponent* Other:{Implement.Get(),FreshRushes.Get(),DryRushes.Get()})
        if (Other && Other!=Tool && Other->IsVisible()) Other->SetVisibility(false);
    if (!Tool) return;
    if (WorkWeight<.02f || Asleep() || (!bDoing && Who==0 && Task!=EValeWork::Bind && !bGreen && !bGold))
    {
        Tool->SetVisibility(false);
        return;
    }
    const double Intensity=(1.-.84*Attentive)*(1.-.20*Glance);
    const double Raised=Ease(.05,.96,WorkWeight);
    const double Weight=Ease(.0,.93,WorkWeight);
    Speed=FMath::FInterpTo(Speed,bSpeaking?.14f:1.f,Dt,4.1f);
    Phase+=Dt*Speed;
    const double T=Phase;
    const double Breathe=FMath::Sin(1.69*T+Who);
    FTransform PoseOfTool;
    double Pulse=0.;
    if (bGold || bGreen)
    {
        PoseOfTool=Rushes(Task,T,Weight,Intensity,Pulse);
    }
    else if (Who==0)
    {
        // Left hand braces the binding while the right gathers, draws the
        // tie across and pulls the free end. Pause to inspect the knot.
        const double Beat=FMath::Fmod(T+.18*FMath::Sin(.67*T),5.37);
        const double Draw=(Ease(.35,1.39,Beat)-Ease(2.16,3.54,Beat))*Intensity;
        const double Tuck=(Ease(2.79,3.29,Beat)-Ease(3.64,4.16,Beat))*Intensity;
        const double Pull=(Ease(1.36,1.81,Beat)-Ease(1.98,2.58,Beat))*Intensity;
        Pose.Lean+=Weight*(5.+7.*Draw+4.*Tuck);
        Pose.Roll=Weight*(2.3*Draw-3.1*Pull);
        Pose.Turn+=Weight*(3.3-7.*Draw+4.*Pull);
        Pose.HeadPitch-=Weight*Intensity*(17.+7.*Draw);
        Pose.HeadYaw+=Weight*Intensity*(4.+9.*Pull-6.*Tuck);
        const FVector Centre(1.+3.*Pull,29.3+2.6*Draw,84.+Raised*(18.+10.*Draw+3.1*Tuck)+Breathe);
        PoseOfTool=FTransform(FRotator(14.+7.*Pull-9.*Draw,8.-9.*Tuck,12.*Draw),Centre);
        SetGrip(0,PoseOfTool.TransformPosition(FVector(8.7,-.7,-4.3)),.78,Weight);
        SetGrip(1,PoseOfTool.TransformPosition(FVector(-5.4-4.1*Pull+3.1*Tuck,-1.7-1.6*Pull,
                2.4+2.1*Draw-2.1*Tuck)),.65+.14*Pull,Weight,FVector(.29,1,-.24));
        Pulse=Pull;
    }
    else if (Who==1)
    {
        // A short, irregular series of transverse shakes, then a tipped
        // inspection. The wrists follow the two steam-bent hoop handles.
        const double Beat=FMath::Fmod(T,6.53);
        const double Shake=(Ease(.18,.71,Beat)-Ease(3.26,3.99,Beat))*Intensity;
        const double Tip=(Ease(3.84,4.73,Beat)-Ease(5.05,6.23,Beat))*Intensity;
        const double Stroke=FMath::Sin(12.23*T+.56*FMath::Sin(3.84*T));
        Pose.Lean+=Weight*(4.+3.7*Tip+2.*Shake);
        Pose.HeadPitch-=Weight*Intensity*(16.+4.*Shake+2.*Tip);
        Pose.Turn+=2.6*Shake*Stroke;
        Pose.Roll=1.86*Shake*Stroke;
        PoseOfTool=FTransform(FRotator(3.93*Stroke*Shake,3.*Shake*Stroke,3.5+11.7*Tip),
                      FVector(4.24*Shake*Stroke,39.-2.7*Tip,
                              101.+Raised*(15.6+7.6*Tip)+Shake*1.14*FMath::Sin(24.46*T)+Breathe*.62));
        for (int32 Side=0; Side<2; ++Side)
            SetGrip(Side,PoseOfTool.TransformPosition(FVector(Side?-26.6:26.6,0,0)),.94,Weight,
                    PoseOfTool.GetUnitAxis(EAxis::Y),PoseOfTool.GetUnitAxis(EAxis::Z));
        Pulse=Shake*Stroke;
    }
    else
    {
        // The pole's local origin is the brass tip. It comes to rest on
        // the bank. Her hand slides to the marked grip before the next test.
        const double Beat=FMath::Fmod(T,7.87);
        const double Lift=(Ease(.49,1.23,Beat)-Ease(1.47,2.23,Beat))*Intensity;
        const double Examine=(Ease(2.34,3.12,Beat)-Ease(4.64,5.63,Beat))*Intensity;
        const double Reach=(Ease(1.04,1.74,Beat)-Ease(4.98,6.29,Beat))*Intensity;
        Pose.Lean+=Weight*(2.4+7.*Examine);
        Pose.HeadPitch-=Intensity*Weight*(7.+14.*Examine+4.*Reach);
        Pose.HeadYaw+=Weight*(15.*Examine-11.*(1.-Reach))*Intensity;
        Pose.Turn+=Weight*Intensity*(2.6+4.9*Reach);
        FVector Toe(-26.-6.*Reach,31.+19.*Reach,.55+11.*Lift);
        // Keep the brass shoe on the actual bank. Probe only when her
        // hand or a turn has displaced the tip by another three centimetres.
        const FVector Start=GetComponentTransform().TransformPosition(FVector(Toe.X,Toe.Y,0));
        if (!bHasProbe || FVector::DistSquared(Start,ProbePosition)>FMath::Square(3.))
        {
            FHitResult Floor;
            FCollisionQueryParams Trace(SCENE_QUERY_STAT(ValeStaff),false,GetOwner());
            if (const auto* PC=GetWorld()->GetFirstPlayerController())
                if (PC->GetPawn()) Trace.AddIgnoredActor(PC->GetPawn());
            const bool bFound=GetWorld()->LineTraceSingleByChannel(Floor,Start+FVector(0,0,45),
                Start-FVector(0,0,62),ECC_Pawn,Trace);
            const double Height=bFound?GetComponentTransform().InverseTransformPosition(Floor.ImpactPoint).Z:0.;
            ProbeHeight=FMath::Clamp(Height,-34.,23.);
            ProbePosition=Start;
            bHasProbe=true;
        }
        Toe.Z+=ProbeHeight;
        const double Slide=FMath::Clamp(ProbeHeight,-10.,7.);
        const FVector Grip(-22.-1.4*Lift+6.1*Examine,22.+10.8*Reach-3.*Examine,116.8+10.*Lift+1.3*Breathe+Slide);
        PoseOfTool=FTransform(FRotationMatrix::MakeFromZ(Grip-Toe).ToQuat(),Toe);
        SetGrip(1,Grip,.93,Weight,FVector(.08,1,.17),PoseOfTool.GetUnitAxis(EAxis::Z));
        SetGrip(0,Grip-12.*PoseOfTool.GetUnitAxis(EAxis::Z),.66,Ease(.08,.81,Examine)*Weight,
                FVector(-.9,1,-.38),PoseOfTool.GetUnitAxis(EAxis::Z));
        Pulse=Beat>=2.16 && Beat<2.61?Intensity:0.;
    }
    Tool->SetRelativeTransform(PoseOfTool);
    Tool->SetVisibility(WorkWeight>.62f);
    if (Weight>.99 && Pulse>.68 && LastPulse<=.68 && Clock-LastWork>.98 && bDoing)
    {
        ++Handwork;
        LastWork=Clock;
        ValeOccupationSound::Play(this,Who,PoseOfTool.GetLocation());
    }
    LastPulse=Pulse;
}


void UValeResidentMesh::Attend(const FValeState& State,float Dt,bool bTrading,bool bSpeaking,bool bEngaged)
{
    using ValeCraft::Ease;
    const int32 Current=bTrading?State.MarketTurn:INDEX_NONE;
    if (Turn!=Current || bLastTalk!=bEngaged)
    {
        Turn=Current;
        bLastTalk=bEngaged;
        Addressed=Clock;
    }
    const double Age=Clock-Addressed;
    const bool bVoice=bSpeaking && (bTrading || bEngaged);
    const bool bEmptyHands=WorkWeight<.06f && CarryWeight<.04f && !Unloading() && !Asleep();
    // A proposition, caution, acceptance and invitation should read differently
    // even with captions off. One considered gesture per line, then a pause.
    const int32 Style=bTrading?Turn:(2+Who);
    const double Beat=Ease(.11,.78,Age)-Ease(2.46,3.54,Age);
    Gesture=FMath::FInterpTo(Gesture,bEmptyHands && bVoice?float(Beat):0.f,Dt,9.f);
    const double Nod=Ease(.18,.58,Age)-Ease(.63,.98,Age)+
                     .45*(Ease(.97,1.27,Age)-Ease(1.34,1.69,Age));
    if (bTrading || bEngaged)
    {
        const double Emphasis=bVoice?1.:.43;
        Pose.HeadPitch-=Emphasis*Nod*(Style==5?8.3:5.1);
        Pose.HeadYaw+=Emphasis*FMath::Sin(4.7*Age)*Beat*(Style==2?5.:2.);
        Pose.Lean+=1.38*Emphasis*Beat;
    }
    if (Gesture<.01f || !bEmptyHands) return;
    const int32 Side=(Style==1 || Style==4 || Who==2)?0:1;
    const double Sign=Side==0?1.:-1.;
    const double Amplitude=Gesture;
    const double Height=Who==1?117.:106.;
    const double Offer=FMath::Sin(2.78*Age+Style);
    const bool bWarn=Style==2 || Style==1;
    const bool bOpen=Style==0 || Style==3;
    Pose.Lean+=Amplitude*(bWarn?1.3:2.1);
    Pose.Turn+=Amplitude*Sign*6.;
    Pose.Roll+=Amplitude*Sign*1.95;
    const FVector Position(Sign*((bWarn?17.:22.)+5.*Offer),
                           (bOpen?39.:32.)+3.1*FMath::Sin(3.43*Age),Height+(bWarn?11.:3.)+3.1*Offer);
    const FVector Fingers(-.21*Sign,1.,bWarn?.54:.14);
    const FVector Thumb(Sign*(bOpen?-.52:.16),.09,1.);
    SetGrip(Side,Position,bWarn?-.075:.08,Amplitude,Fingers,Thumb);
    if (Style==0 || Style==4)
        SetGrip(1-Side,FVector(-Sign*27.,23.,Height-7.+2.*Offer),.13,.77*Amplitude,FVector(.2*Sign,1,.08));
}

void UValeResidentMesh::Sound(const FValeState& State,const FHitResult* Foot,bool bWalk,double Distance)
{
    if (!bWalk || Distance>1380. || !Foot || !Foot->IsValidBlockingHit())
    {
        LastBeat=-1.;
        return;
    }
    // Eight strikes in the installed 4.1 s walk. The sole settles around
    // 80 ms after the end of the swing. Use the actual playback phase.
    const double Film=GetPosition();
    const double Beat=FMath::FloorToDouble((Film+.4325)*8./4.1);
    const bool bPlant=(LastBeat>=0. && Beat!=LastBeat && Beat!=0.) ||
                      (LastBeat<0. && Film>.04 && Film<.21);
    LastBeat=Beat;
    if (!bPlant || Clock-LastStep<.32) return;
    LastStep=Clock;
    const auto* Floor=Cast<UStaticMeshComponent>(Foot->GetComponent());
    const FString Name=Floor?GetNameSafe(Floor->GetStaticMesh()):FString();
    using ECue=TownSound::ECue;
    const auto Cue=Name.Contains(TEXT("Crossing")) || Name.Contains(TEXT("Stone")) ? ECue::Stone :
        Name.StartsWith(TEXT("SM_WF_")) ? ECue::Timber :
        State.Wetness>.46 ? ECue::Mud : Who==0?ECue::Grass:ECue::Loam;
    const float Near=1.f-float(ValeCraft::Ease(780.,1380.,Distance));
    const FVector Ankle=GetSocketLocation((int32(Beat)&1)?TEXT("foot_l"):TEXT("foot_r"));
    const FVector P(Ankle.X,Ankle.Y,Foot->ImpactPoint.Z);
    TownSound::Play(GetOwner(),P,Cue,Near*(bVisibleLoad?.27f:.19f));
    ++StepCount;
}

void UValeResidentMesh::Act(const FValeState& State,float Dt,double Distance,const FVector& Eye,
                            bool bSettled,bool bWalking,bool bTrading,bool bSpeaking,
                            bool bEngaged,bool bInRoom,const FHitResult* Foot)
{
    using ValeCraft::Ease;
    Clock+=Dt;
    const EValeWork Work=State.People[Who].Work;
    if (Who==0) Harvest.Show(State.Rush);
    const bool bSleep=bSettled && bInRoom && Work==EValeWork::Sleep;
    bNeedsPose=Distance<3200. || bSleep || Asleep() || Unloading();
    if (!bNeedsPose)
    {
        if (Implement.IsValid()) Implement->SetVisibility(false);
        if (FreshRushes.IsValid()) FreshRushes->SetVisibility(false);
        if (DryRushes.IsValid()) DryRushes->SetVisibility(false);
        if (Burden.IsValid()) Burden->SetVisibility(false);
        LastBeat=-1.;
        return;
    }
    Pose=FStance();
    const bool bTask=!Unloading() && !Asleep() && !bTrading && (Work==EValeWork::ReturnRushes ||
        (bSettled && (Work==EValeWork::Bind || Work==EValeWork::Sound || Work==EValeWork::Sift ||
          Work==EValeWork::Cut || Work==EValeWork::Weave ||
          (Work==EValeWork::Grind && State.People[Who].SecondsLeft>8.f))));
    const double See=(bEngaged?1.:bVisibleEye?.82:0.);
    const double Interest=Ease(.18,.52,FMath::Cos(1.34*Clock+Who));
    Attentive=FMath::FInterpTo(Attentive,bEngaged?1.f:0.f,Dt,5.f);
    Glance=FMath::FInterpTo(Glance,bTrading || bWalking || bSleep?0.f:
        float(See*(bEngaged?1.:Interest)),Dt,4.2f);
    Chores(State,Dt,bTask,bSpeaking);
    Delivery(State,Dt,bWalking);
    if (Who==1 && (Stage==EStage::Tip || PourFrame!=INDEX_NONE)) PourGrain(Distance);
    Attend(State,Dt,bTrading,bSpeaking,bEngaged);
    if (Glance>.015f)
    {
        const FVector Aim=Eye-GetComponentLocation()-FVector(0,0,(Who==1?170.:155.)*GetComponentScale().Z);
        const FRotator Rotation=Aim.Rotation();
        const double Yaw=FRotator::NormalizeAxis(Rotation.Yaw-GetComponentRotation().Yaw-90.);
        const double Pitch=FMath::Clamp(Rotation.Pitch,-23.,23.);
        const double Weight=Glance*Ease(159.,99.,FMath::Abs(Yaw))*(1.-.78*Lower);
        Pose.HeadYaw=FMath::Lerp(Pose.HeadYaw,FMath::Clamp(Yaw,-46.,46.),Weight);
        Pose.HeadPitch=FMath::Lerp(Pose.HeadPitch,Pitch+Pose.Lean,Weight);
        Pose.Turn+=FMath::Clamp(Yaw*.2,-10.,10.)*Weight;
    }
    Night(Dt,bSleep);
    Sound(State,Foot,bWalking,Distance);
    bFirst=false;
}

#if !UE_BUILD_SHIPPING
bool UValeResidentMesh::Holding() const
{
    return bGripping && GripError<4.2 && ((Implement.IsValid() && Implement->IsVisible()) ||
           (FreshRushes.IsValid() && FreshRushes->IsVisible()) ||
           (DryRushes.IsValid() && DryRushes->IsVisible()) || (Burden.IsValid() && Burden->IsVisible()));
}
#endif
