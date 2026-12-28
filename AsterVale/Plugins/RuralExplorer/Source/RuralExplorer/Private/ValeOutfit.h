#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;

namespace ValeOutfit
{
    /** Apply resident clothing to an instance. Character presets and shared assets stay untouched. */
    void Apply(USkeletalMeshComponent* Model, int32 ResidentIndex, bool bEcho);

    /** Nearby expression and blink controls on the two individual rigs with facial shapes. */
    void Animate(USkeletalMeshComponent* Model, int32 ResidentIndex, double Time, bool bSpeaking);
}
