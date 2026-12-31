#pragma once

#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "ValeLife.h"
#include "ValeResidentRushes.h"
#include "ValeResidentMesh.generated.h"

class APlayerController;
class AValeWorld;
class UStaticMeshComponent;
class UProceduralMeshComponent;

// Once per NPC. The sample's player rig, animation assets, cloth, headwear
// and skin remain shared. Only this component's evaluated pose is adjusted.
UCLASS(Transient, NotBlueprintable)
class UValeResidentMesh : public USkeletalMeshComponent
{
    GENERATED_BODY()
public:
    void BeginDay(int32 Local, const FTransform* Room, const FVector& BedCentre);
    void Approach(const FValeState& State, const TArray<TWeakObjectPtr<AActor>>& Loads,
                  const FVector& Mill, bool bAtMill, const FVector& MarketFacing, float Dt);
    enum class EStage : uint8 { Away, Lane, Edge, Skid, Back, Door, Aisle, Chute, Tip, Leave, Exit };
    bool AtSkid() const { return Stage==EStage::Skid; }
    bool Unloading() const { return Stage!=EStage::Away; }
    bool DockWalk() const { return Unloading() && !AtSkid() && Stage!=EStage::Tip; }
    bool Collecting() const { return PickupTime<1.38f && Waiting==EValeWork::Carry && !Unloading(); }
    FVector PickupFacing() const { return OfferFacing; }
    bool Asleep() const { return SleepWeight>.025f; }
    bool TurnToVisitor(const FVector& Eye, bool bEngaged, float Dt);
    FVector DockGoal() const;
    FVector DockFacing() const;
    FVector GrainTarget() const { return DockGoal()+FVector(1.71,-80.24,66.55); }
    bool Feeding() const
    {
        return bTransferred && Stage==EStage::Tip && StageTime>=1.46f && StageTime<2.27f;
    }
    void Act(const FValeState& State, float Dt, double Distance, const FVector& Eye,
             bool bSettled, bool bWalking, bool bTrading, bool bSpeaking,
             bool bEngaged, bool bInRoom, const FHitResult* Foot);
    float GaitRate() const;

#if !UE_BUILD_SHIPPING
    void ReviewDay(AValeWorld& World, APlayerController& PC, float Dt);
    void ReviewHarvest(AValeWorld& World,FValeLife& Life,APlayerController& PC,float Dt,int32 Chapter);
    bool Gesturing() const { return Gesture>.26f && bGripping; }
    bool Holding() const;
    bool HandledLoad() const { return bTransferred; }
    bool Offered() const;
    bool Collected() const { return bLifted; }
    bool Pouring() const { return Stage==EStage::Tip && StageTime>=1.72f && StageTime<2.21f; }
    bool CheckPour(double& Error,double& Angle) const;
    int32 Steps() const { return StepCount; }
#endif

protected:
    // Neighbours share this solver with their own daily work.
    virtual void FinalizeBoneTransform() override;

    struct FPart
    {
        int32 Joint=INDEX_NONE;
        TArray<int32> Branch;
    };
    struct FLimb
    {
        FPart Upper, Lower, Hand, Twist[3], Digits[4][3], Thumb;
    };
    struct FReach
    {
        FVector Contact=FVector::ZeroVector;
        FVector Along=FVector::YAxisVector, Across=FVector::ZAxisVector;
        float Curl=0, Weight=0;
    };
    struct FStance
    {
        FReach Hands[2];
        double Lean=0, Turn=0, Roll=0, HeadPitch=0, HeadYaw=0, Squat=0, Lunge=0;
        FTransform Body=FTransform::Identity;
    } Pose;
    FLimb Arm[2], Leg[2];
    FPart Pelvis, Spine, Chest, Neck, Head;
    FPart EyeCentre[2], UpperLid[2], LowerLid[2];
    bool bRig=false, bNeedsPose=false, bGripping=false;
    void Fit();
    void WorkHands(TArray<FTransform>& Space, int32 Side);
    void WorkLegs(TArray<FTransform>& Space);
    static void Rotate(TArray<FTransform>& Space,const FPart& Joint,const FQuat& Delta);
    void SetGrip(int32 Side,const FVector& Point,double Curl,double Weight,
                 const FVector& Along=FVector::YAxisVector,const FVector& Thumb=FVector::ZAxisVector);

    int32 Who=0;
    TWeakObjectPtr<UStaticMeshComponent> Implement, Burden, Throw, Hat, FreshRushes, DryRushes;
    FValeRushScene Harvest;
    TWeakObjectPtr<UProceduralMeshComponent> Spill;
    int32 PourFrame=INDEX_NONE;
    void PourGrain(double Distance);
    FTransform Rushes(EValeWork Task,double T,double Weight,double Energy,double& Pulse);
    FTransform Bed=FTransform::Identity, Deck=FTransform::Identity;
    FVector Skid=FVector::ZeroVector, Mill=FVector::ZeroVector, AlongLane=FVector::ZeroVector;
    EStage Stage=EStage::Away;
    TWeakObjectPtr<AActor> Slot;
    EValeWork Waiting=EValeWork::Rest;
    FTransform OfferPose=FTransform::Identity;
    FVector OfferFacing=FVector::YAxisVector;
    float PickupTime=2.f;
    bool bOffered=false;
    void DisplayOffer(const FVector& MarketFacing);
    FVector ProbePosition=FVector::ZeroVector;
    double ProbeHeight=0.;
    bool bHasProbe=false;
    double Clock=0, LastStep=0, LastWork=0, Addressed=0;
    double LastBeat=-1., LastPulse=0.;
    float Attentive=0, Glance=0, Gesture=0, SleepWeight=0, SiteTime=0;
    float Phase=0, Speed=1, CarryWeight=0, Lower=0, HandOff=0, LoadTime=0;
    float SightDelay=0, WorkWeight=0, StageTime=0;
    int32 Turn=INDEX_NONE, Before=0, GripCount=0, StepCount=0, Handwork=0;
    double GripError=0;
    bool bVisibleEye=false, bHasRoom=false, bFirst=true, bLowered=false;
    bool bTransferred=false, bVisibleLoad=false, bLastTalk=false;
    int32 Deposited=0;
    void Chores(const FValeState& State,float Dt, bool bDoing, bool bSpeaking);
    void Attend(const FValeState& State,float Dt,bool bTrading,bool bSpeaking,bool bEngaged);
    void Delivery(const FValeState& State,float Dt,bool bWalking);
    void Sound(const FValeState& State,const FHitResult* Foot,bool bWalk,double Distance);
    void Night(float Dt,bool bRest);
    void DrawBlanket(bool bCover);
    void CloseLids(TArray<FTransform>& Space);
    TArray<FIntPoint> Covered; // Previously visible material slots and their LOD.
    bool bTucked=false;
    double LidGap=0.;

#if !UE_BUILD_SHIPPING
    bool CheckBlanket();
    bool CheckGrain() const;
    bool bLifted=false;
    struct FReview
    {
        int32 Step=0, FirstMeeting=0;
        float Time=0;
        bool bCaptured=false, bNight=false, bPositioned=false, bSpoke=false;
        FVector PreviousWrist=FVector::ZeroVector;
        double Travel=0.;
        TWeakObjectPtr<AActor> Previous, Camera;
    } Review;
#endif
};
