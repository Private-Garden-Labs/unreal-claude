#pragma once

#include "CoreMinimal.h"

class USceneComponent;
class USoundBase;

// One short mono call on a moving emitter. The caller retains the bank and
// chooses who calls, replies, and when quiet should return.
namespace ValeWildSound
{
    void Load(TArray<TObjectPtr<USoundBase>>& Sounds,const TCHAR* Kind);
    float Play(USceneComponent* Source,USoundBase* Wave,const FVector& Offset,float Gain,
               float Pitch,float Reach,FName Socket=NAME_None);
}
