#pragma once
#include "CoreMinimal.h"

class UWorld;
class UWaterBodyComponent;

// World-space centimetres and cm/s. Lakes and oceans have zero half width and grade.
// Wet indicates the XY footprint. Use local terrain and capsule height when
// deciding whether a person is above, in, or underneath that water.
struct FWaterField
{
    bool Wet = false;
    int32 BodyIndex = INDEX_NONE;
    double Level = 0., Surface = 0., HalfWidth = 0., Grade = 0., Across = 0.;
    // Bank distance changes the run of a sloping reach through a bend.
    // Keep this visual derivative separate from the central flow grade.
    double BendScale = 1.;
    FVector Centre = FVector::ZeroVector;
    FVector Downstream = FVector::ZeroVector;
    FVector Current = FVector::ZeroVector;
    // Sampled once for a short-lived patch of open water so it can follow
    // the same wave train without another terrain or shoreline query.
    TWeakObjectPtr<UWaterBodyComponent> Waves;
    float WaveDepth = 0.f;
};

namespace ValeWater
{
    // Game-thread query against registered Epic Water bodies. Includes live
    // positions, river metadata, simple waves and exclusion volumes.
    FWaterField At(const UWorld* World, const FVector& Position);
}
