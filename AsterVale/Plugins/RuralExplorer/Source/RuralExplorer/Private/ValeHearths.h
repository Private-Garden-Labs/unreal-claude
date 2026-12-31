#pragma once

#include "CoreMinimal.h"
#include "TimerManager.h"

class AValeWorld;
class UPointLightComponent;
class UStaticMeshComponent;

// Windows and chimneys follow the people who live behind them. A home is lit
// while somebody is in and awake, and smokes while there is a fire to feed.
class FValeHearths final
{
public:
    // Takes over the lamps that belong to a home. The rest stay on the sun.
    // With no neighbours in the valley every lamp keeps following the sun.
    void Start(AValeWorld& World, TArray<TWeakObjectPtr<UPointLightComponent>>& Lamps);
    // Altitude is the sun's height in degrees.
    void Update(float Seconds, float Altitude);
    void Stop();

private:
    struct FLamp
    {
        TWeakObjectPtr<UPointLightComponent> Light;
        float Full = 0.f;
    };
    struct FHome
    {
        int32 Plan = 0;                // row in the table of homes
        FTransform Site;
        TArray<FLamp, TInlineAllocator<2>> Lamps;
        TWeakObjectPtr<UStaticMeshComponent> Smoke;
        FVector Plume = FVector::OneVector;
        float Level = 0.f, Change = 0.f;
        float Fire = 0.f, Ember = 0.f;
        bool bLit = false, bSmoking = false;
    };

    void Survey();
    bool Claim(TArray<TWeakObjectPtr<UPointLightComponent>>& Lamps);
    void Presence(const FHome& Home, bool& bIn, bool& bAsleep) const;
    void Fade();
    void Show(FHome& Home) const;
    void Puff(FHome& Home) const;

    AValeWorld* World = nullptr;
    TArray<TWeakObjectPtr<UPointLightComponent>>* Shared = nullptr;
    TArray<FHome> Homes;
    FTimerHandle Fader;
    bool bClaimed = false, bSettled = false;
};
