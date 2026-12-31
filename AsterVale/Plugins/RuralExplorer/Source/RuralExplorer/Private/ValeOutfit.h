#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;

namespace ValeOutfit
{
    /** Apply resident clothing to an instance. Character presets and shared assets stay untouched. */
    void Apply(USkeletalMeshComponent* Model, int32 ResidentIndex, bool bEcho);

    /** Nearby expression and blink controls on the two individual rigs with facial shapes. */
    void Animate(USkeletalMeshComponent* Model, int32 ResidentIndex, double Time, bool bSpeaking);

    /** The same two for the four neighbours, by their own index from 0 to 3. */
    void ApplyNeighbour(USkeletalMeshComponent* Model, int32 Index, bool bEcho);
    void AnimateNeighbour(USkeletalMeshComponent* Model, int32 Index, double Time, bool bSpeaking);
}
