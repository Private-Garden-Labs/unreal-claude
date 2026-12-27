#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "BikeRider.generated.h"

// Ground below the ball of the supporting shoe, expressed in the leaned bike frame.
struct FBikeFooting
{
    FVector Point=FVector::ZeroVector;
    FVector Normal=FVector::UpVector;
    int32 Side=-1;
    double Weight=0;
};

// The same timeline runs forward to mount and backward to dismount.
// Time 0 is the captured walking pose, time 1 is the normal stopped pose.
struct FBikeTransfer
{
    double Time=1;
    FBikeFooting Outside;
    TArray<FTransform> Walk;
    FTransform CapsuleInFrame=FTransform::Identity;
};

// Both locomotion modes use the same post-process pose solver on the preset's
// existing body. X forward, Y right, Z up. Cycle is in complete strokes.
struct FStroke
{
    double Cycle=0,Effort=0,Immersion=0,Pitch=0,Turn=0,Blend=0;
};

UCLASS(Transient,NotBlueprintable)
class UBikeRider final : public UAnimInstance
{
    GENERATED_BODY()
public:
    void Landing(FBikeTransfer& Transfer,const FTransform& MeshInCapsule);
    void Swim(const FStroke& Stroke,const TArray<FTransform>& Walk);
    void Pose(double Crank,double Steering,double SaddleLift,double Effort,const FBikeFooting& Footing,const FBikeTransfer& Transfer);
    static FVector Grip(int32 Side,double Steering);
    static FVector Pedal(int32 Side,double Crank);
    static FVector Pivot() {return {38,0,86};}
    static FVector Bracket() {return {-11,0,32};}
    static FQuat MeshBasis() {return FRotator(0,-90,0).Quaternion();}
protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
