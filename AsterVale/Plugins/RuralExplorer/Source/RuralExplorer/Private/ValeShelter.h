#pragma once

#include "CoreMinimal.h"

class UWorld;
class UStaticMeshComponent;

// A moving height field aligned to the fall of the rain. Shared by all the
// streaks in the 28 m cell. The water simulation uses its own surface traces.
struct FValeShelter
{
    // Both the airborne streaks and their surface impacts follow this
    // velocity in cm/s. Start above tall eaves and chamber roofs, even
    // when the eye or a water sample is well below the roof surface.
    static constexpr double SkyReachCm = 2150.;
    static FVector RainVelocity(double Wind)
    {
        return FVector(31., 42. + 190.*FMath::Clamp(Wind, 0., 1.), -1190.);
    }

    void Begin(UWorld* World,const FVector& Eye,const FVector& Velocity,float Dt);
    void AddRoof(const UStaticMeshComponent& Kit);
    // Fraction to the first authored slate plane, or 2 if the segment misses.
    double Roof(const FVector& Start,const FVector& End) const;
    int32 Panels() const { return Pitches.Num(); }
    double StopHeight(const FVector& Head) const;
    void Report(const FVector& Eye,int32 Count,int32 Hidden,int32 Nearby,int32 Exposed,double TimeMs);

    FVector Phase=FVector::ZeroVector;

private:
    struct FPitch
    {
        FVector A,Normal,Down,Across;
    };
    TArray<FPitch> Pitches;
    struct FSample
    {
        FIntPoint Address=FIntPoint::ZeroValue;
        double Z=0.;
        int32 Revision=0;
    };
    static constexpr int32 Half=19;
    static constexpr double Step=96.;
    static constexpr int32 Side=2*Half+1;
    static int32 Slot(int32 X,int32 Y) { return (X&63)+((Y&63)<<6); }
    TArray<FSample> Terrain;
    TArray<FIntPoint> Order;
    FVector Fall=FVector::ZeroVector;
    double Datum=0.;
    int32 Revision=0;
    int32 Cast=0;
#if !UE_BUILD_SHIPPING
    float UntilReport=0.f;
    int32 MaxTraces=0,Frames=0;
    double MaxMs=0.,SumMs=0.;
#endif
};
