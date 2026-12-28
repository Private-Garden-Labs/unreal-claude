#pragma once

#include "CoreMinimal.h"

class AActor;
class USoundSubmix;

// One-shot sounds are cached as mono PCM. Each emitter gets its own queue.
namespace TownSound
{
    enum class ECue : uint8 { Counter, Letter, PrintingPress, Telegraph, Bicycle, Done, Splash, Bubbles, FloodBell,
        Grass, Stone, Loam, Timber, Mud, Leaves };
    void Play(AActor* Owner,const FVector& Location,ECue Cue,float Gain=1.f,
              USoundSubmix* Return=nullptr,float Amount=0.f);
#if !UE_BUILD_SHIPPING
    void FilmFrame();
    void EndFilm();
#endif
}
