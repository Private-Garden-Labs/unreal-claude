#pragma once

#include "CoreMinimal.h"

class APlayerController;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;
class UWorld;

// A frame of contact data costs eight float4s. The previous frame feeds
// the material's velocity pass. This lives only as long as its world.
class FValeMeadow
{
public:
    UMaterialParameterCollection* Start(UWorld& World);
    bool Begin(APlayerController& Viewer, float Seconds);
    bool Close(const FVector& Point) const;
    void Resident(int32 Index, const FVector& Feet);
    void Graze(int32 Index, const FVector& Mouth, float Strength);
    void Hoof(int32 Index, int32 Leg, const FVector& Foot);
    void Finish();
    void Clear();
    void Stop();

private:
    struct FTouch
    {
        int32 Key=0;
        FVector Position=FVector::ZeroVector;
        float Weight=0;
        double Score=0.;
    };
    struct FSample
    {
        FVector Position=FVector::ZeroVector;
        float Age=0;
    };

    static constexpr int32 HistorySize=16;
    static constexpr int32 Visitors=4;
    static constexpr int32 Slots=1+3+Visitors;
    TWeakObjectPtr<UMaterialParameterCollectionInstance> Buffer;
    FSample History[HistorySize];
    FTouch Feet[3], Nearby[Visitors], Best[Visitors];
    FLinearColor Last[Slots], Older[Slots];
    FVector Eye=FVector::ZeroVector;
    int32 HistoryCount=0, NumBest=0;
    float Dt=0;
    bool bCut=false;

    void Step(APlayerController& Viewer);
    void Offer(int32 Key, const FVector& Position, float Weight);
    void Publish(const FLinearColor (&Current)[Slots]);
#if !UE_BUILD_SHIPPING
    bool bMeasure=false;
    uint64 Began=0;
    double TotalUs=0.;
    int32 Frames=0, Active=0, Walker=0, Browsing=0, Planted=0, Sprinting=0, Cuts=0;
    float MaxArea=0.f;
#endif
};
