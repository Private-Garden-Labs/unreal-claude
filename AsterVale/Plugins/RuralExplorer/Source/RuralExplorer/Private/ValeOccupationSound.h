#pragma once

#include "CoreMinimal.h"

class USceneComponent;

namespace ValeOccupationSound
{
    // One small mono texture at a contact. No streaming, voice generation or
    // replication. The same seed gives the same contact on a second launch.
    void Play(USceneComponent* Body,int32 Action,const FVector& Contact);
}
