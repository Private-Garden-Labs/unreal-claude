#pragma once
#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING
class ACharacter;
class APlayerController;

// Development only. Read the export of Tools/Vale/walks.py, never the player save.
class FValeWalk
{
public:
    bool Read();
    bool Inspect(ACharacter* Player) const;
    enum class EStep { Running, Arrived, Stuck };
    EStep Steer(APlayerController* PC,ACharacter* Player,float Dt,bool& bSprint,int32& Visit);
private:
    struct FPoint { int32 Route; FVector P; };
    TArray<FPoint> Checks,Targets;
    int32 Index=0;
    float Stalled=0;
    double Best=1.e10;
}; 
#endif
