#pragma once

#include "CoreMinimal.h"

class AValeWorld;
class UProceduralMeshComponent;
struct FLinearColor;

// Small lives in the open ground around the visitor. Birdsong follows the
// hour, crickets and an owl take the night, and finches leave the lane when
// somebody walks into them.
class FValeNature final
{
public:
    void Start(AValeWorld& World);
    void Update(float Seconds);
    void Stop();
    // The bronze bell carries over the whole valley floor.
    void Startle(const FVector& Source, float Reach);

private:
    static constexpr int32 Charms = 2, Finches = 9, Singers = 3, Crickets = 4;

    struct FSinger
    {
        FVector Perch = FVector::ZeroVector;
        int32 Voice = 0, Take = 0, Phrases = 0;
        float Next = 0.f;
    };
    struct FCricket
    {
        FVector At = FVector::ZeroVector;
        float Next = 0.f, Pitch = 1.f;
        int32 Take = 0;
        bool bPlaced = false;
    };

    enum class EAct : uint8 { Away, Ground, Leaving, Flight };
    struct FFinch
    {
        TWeakObjectPtr<UProceduralMeshComponent> Body, Wings[2];
        EAct Act = EAct::Away;
        // Standing. The plane under the last landing carries short hops.
        FVector Foot = FVector::ZeroVector, Anchor = FVector::ZeroVector, Normal = FVector::UpVector;
        FVector HopFrom = FVector::ZeroVector, HopTo = FVector::ZeroVector;
        float Heading = 0.f, Turn = 0.f, Pause = 0.f, Hop = -1.f, Peck = -1.f;
        int32 Hops = 0, Pecks = 0;
        // Flying
        FVector Path[4];
        FVector Landing = FVector::UpVector;
        float Time = 0.f, Span = 1.f, Wait = 0.f, Beat = 0.f, Tilt = 0.f;
        bool bGone = false;                // this flight ends out of sight
    };
    struct FCharm
    {
        int32 First = 0, Count = 0;
        FVector Centre = FVector::ZeroVector;
        float Rest = 0.f;                  // before looking for a place again
        bool bOut = false;
    };

    void BuildFinches();
    void Sing(float Seconds);
    bool PerchFor(FSinger& Singer, const FVector& Ear);
    void Call(int32 Voice, int32 Take, const FVector& At, float Gain, float Pitch, float Reach);

    void Flit(float Seconds);
    void Settle(FCharm& Charm, const FVector& Eye, const FVector& View, const FVector& Visitor, float Pace);
    bool FindGround(const FVector& About, double Near, double Far, const FVector* Away,
                    const FVector& Eye, const FVector& View, const FVector& Visitor, bool bUnseen, FVector& Place);
    bool Ground(const FVector& At, double Above, FVector& Hit, FVector& Normal) const;
    void Flush(FCharm& Charm, const FVector& Source, const TCHAR* Cause);
    void Launch(FFinch& Bird, const FVector& To, const FVector& Normal);
    void Stand(FFinch& Bird, const FVector& At, const FVector& Normal);
    void Forage(FFinch& Bird, float Dt);
    void Fly(FFinch& Bird, float Dt);
    void Hide(FFinch& Bird);
    bool Tread(const FVector& At, FLinearColor& Layer) const;
    FVector Scatter(const FVector& Centre, double Reach);

    AValeWorld* World = nullptr;
    FRandomStream Random;
    TArray<FVector> Trees;
    TArray<FBox2D> Buildings;
    FSinger Choir[Singers];
    FCricket Bed[Crickets];
    FFinch Birds[Finches];
    FCharm Groups[Charms];
    float Clock = 0.f, SongTimer = 0.f, ScareTimer = 0.f, OwlAt = 0.f, StillFor = 0.f, Hush = 0.f;
    bool bFinches = false;
#if !UE_BUILD_SHIPPING
    bool bNarrate = false;
#endif
};
