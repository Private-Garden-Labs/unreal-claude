#pragma once

#include "CoreMinimal.h"
#include "DualSenseUSB.h"

class ADistrictBikes;
class APlayerController;

/** Single local player. The pawn, roster and bike remain authoritative. */
class FExplorerFeedback
{
public:
    FExplorerFeedback();
    void Tick(APlayerController* Player, float Seconds, const ADistrictBikes* Bikes,
              bool bReading, const FString& Notice);
    void Stop();
    void NewDevice(bool bIsGamepad);
    void CycleStrength();
    FText Status() const;
private:
    FDualSenseUSB WiredTriggers;
    void Output(float Low,float High,float Brake,float Pedal,int32 Left,int32 Right);
    TSharedPtr<class FExplorerImpulseMotors> Impulses;
    TWeakObjectPtr<APlayerController> Controller;
    uint64 LowHandle=0, HighHandle=0;
    int32 LeftLoad=0, RightLoad=0, Strength=2;
    bool bGamepad=false, bRead=false, bRide=false, bGrounded=false;
    float PrevSpeed=0, FallSpeed=0, FootPhase=0, Grade=0, Thump=0, Click=0, SecondTap=0;
    double StatusUntil=0;
    FString LastNotice;
};
